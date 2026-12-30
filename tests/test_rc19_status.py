"""Workshop status, protocol quality and user entry paths. No vehicle required."""
from copy import deepcopy
import json
import threading
import time
import unittest
from unittest.mock import patch

from test_rc19 import run, good, FIN, CARD, IP, cards
from kmtoolkit import ecu_scan as x, f22


class Quality(unittest.TestCase):
    def test_refused_is_not_clear(self):
        full, _ = run({**good(0x10), **good(0x12)})
        part, _ = run(good(0x10))
        self.assertFalse(part["complete"])
        self.assertTrue(part["ecus"][1]["answered"])
        self.assertIsNone(part["ecus"][1]["faults"])
        diff = "\n".join(x.differences(full, part))
        self.assertIn("nicht vergleichbar", diff)
        self.assertNotIn("−", diff)
        part["complete"] = True
        self.assertFalse(x.loads(json.dumps(part).encode())["complete"])

    def test_reserved_addresses_not_contacted(self):
        doc, wire = run(good(0x10), (0x10, 0xDF, 0xF4, 0xFF))
        self.assertFalse(doc["complete"])
        self.assertEqual({addr for addr, _ in wire.sent}, {0x10})
        self.assertIn("reservierte", x.describe(doc))

    def test_restricted_mask_keeps_comparison_open(self):
        full, _ = run({**good(0x10), **good(0x12)})
        part, _ = run({**good(0x10), **good(0x12), (0x12, x.FAULTS): [b"\x59\x02\x01"]})
        self.assertFalse(part["complete"])
        self.assertIn("nicht vergleichbar", "\n".join(x.differences(full, part)))
        for data in ("00", "01 123456 08", "ff 123456 01 123456 02"):
            with self.assertRaises(ValueError):
                x.decode_faults(bytes.fromhex(data))

    def test_old_reports_and_change_of_status(self):
        doc, _ = run({**good(0x10), **good(0x12)})
        self.assertEqual(doc, x.loads(x.dumps(doc).replace(b"ausstehend", b"sporadisch")))
        changed = deepcopy(doc)
        row = changed["ecus"][1]
        row["faults"][0].update(status="08", state="gespeichert")
        self.assertIn("Status 2F → 08", "\n".join(x.differences(doc, changed)))
        for invalid in (dict(answered=False), dict(units={}), dict(units="")):
            broken = deepcopy(doc)
            broken["ecus"][0].update(invalid)
            with self.assertRaises(ValueError):
                x.loads(json.dumps(broken).encode())

    def test_unknown_wifi_does_not_guess(self):
        with self.assertRaisesRegex(ValueError, "2 statt 3"):
            f22.decode_wifi(f22.MODES, bytes([0, 0]))
        with self.assertRaisesRegex(ValueError, "Position 2"):
            f22.decode_wifi(f22.MODES, bytes([0, 7, 0]))

    def test_confirmation_only_for_matching_fin(self):
        stop = threading.Event()
        stop.verified = threading.Event()
        with self.assertRaises(ValueError):
            run({}, fin=FIN[:-1]+"9", cancel=stop)
        self.assertFalse(stop.verified.is_set())
        run(good(0x10), (0x10,), cancel=stop)
        self.assertTrue(stop.verified.is_set())


class Screen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        from kmtoolkit import bmw
        from kmtoolkit.desktop import Manager
        from kmtoolkit.home import Home
        self.cards = self.enterContext(patch.object(bmw, "cards", return_value=cards()))
        self.discover = self.enterContext(patch.object(f22, "discover", return_value=f22.Gateway(CARD, IP, FIN)))
        self.home = Home(Manager())
        self.home.show()
        self.app.processEvents()
        self.bar = self.home.link
        self.addCleanup(self.home.deleteLater)
        self.addCleanup(self.home.close)
        self.addCleanup(self.bar.watch.stop)

    def dialog(self):
        from kmtoolkit.f22_ui import F22
        d = F22(self.home)
        self.addCleanup(d.reject)
        d.consent.setChecked(True)
        return d

    def complete(self, d):
        d.go.click()
        self.assertIsNotNone(d.pending)
        d.pending.result(3)
        d.poll()

    def test_passive_open_narrow_desktop_and_no_link(self):
        from PySide6.QtWidgets import QWidget
        # The hosted Windows desktop can be only 1024 px wide. Exercise its
        # actual top-level window first, then both layouts on a child surface.
        self.home.resize(855, 590)
        self.app.processEvents()
        self.assertEqual(self.home.width(), 855)
        self.assertEqual(self.home.grid_width, 4)
        frame = QWidget()
        frame.resize(855, 590)
        self.addCleanup(frame.deleteLater)
        self.home.setParent(frame)
        self.home.show()
        frame.show()
        for size in ((855, 590), (1240, 790)):
            self.home.resize(*size)
            self.app.processEvents()
            self.assertEqual(self.home.width(), size[0])
            self.assertEqual(self.home.grid_width, 4 if size[0] == 855 else 7)
            for b in self.home.shortcuts:
                self.assertTrue(b.isVisible() and b.isEnabled())
                self.assertLessEqual(b.mapTo(self.home, b.rect().topRight()).x(), self.home.width())
            self.assertIn("Ethernet bereit", self.bar.hint.text())
            self.assertEqual(self.bar.phase, "idle")
            self.assertFalse(self.bar.last.isEnabled())
        self.cards.return_value = {}
        self.bar.refresh()
        self.assertIn("Kein passender", self.bar.hint.text())
        self.assertFalse(self.dialog().go.isEnabled())
        self.discover.assert_not_called()

    def test_direct_f22_acknowledge_confirm_result_and_unplug(self):
        from kmtoolkit.f22_ui import F22
        reading = f22.Reading(("F020-20-03-500",)*3, ((None,)*4, (False,), (None,)*3), ("Offen",))
        seen = []
        def check(d):
            d.consent.setChecked(True)
            d.evo.setChecked(True)
            self.complete(d)
            seen.append(self.bar.phase)
            self.complete(d)
            seen.append(self.bar.phase)
            d.reject()
        with patch.object(f22, "snapshot", return_value=reading), patch.object(F22, "exec", check):
            self.home.f22.click()
        self.assertEqual(seen, ["found", "partial"])
        self.assertTrue(self.bar.last.isEnabled())
        self.assertIn(reading.levels[0], self.bar.body)
        self.assertNotIn(FIN[-7:], self.bar.body + self.bar.hint.text())
        self.assertTrue(self.bar.stamp)
        self.assertFalse(self.home.reading)
        self.cards.return_value = {}
        self.bar.refresh()
        self.assertEqual(self.bar.phase, "lost")
        self.assertFalse(self.bar.body)
        self.assertFalse(self.bar.last.isEnabled())
        self.bar.clear.click()
        self.assertEqual(self.bar.phase, "idle")

    def test_scan_via_toolbar_and_recall(self):
        from kmtoolkit.ecu_scan_ui import EcuScan
        from PySide6.QtWidgets import QDialog, QPlainTextEdit
        doc, _ = run({**good(0x10), **good(0x12)})
        seen = []
        def check(d):
            d.consent.setChecked(True)
            self.complete(d)
            self.complete(d)
            seen.append(d.save.isEnabled())
            d.reject()
        with patch.object(x, "scan", return_value=doc), patch.object(EcuScan, "exec", check):
            self.home.scan.click()
        self.assertEqual(seen, [True])
        self.assertEqual(self.bar.phase, "done")
        self.assertIn("2/2", self.bar.hint.text())
        with patch.object(QDialog, "exec", lambda d: seen.append(d.findChild(QPlainTextEdit).toPlainText())):
            self.bar.last.click()
        self.assertEqual(seen[-1], x.describe(doc))
        self.assertNotIn(FIN[-7:], seen[-1])
        self.bar.clear.click()
        self.assertFalse(self.bar.last.isEnabled())

    def test_cancel_during_read_and_ignore_late_result(self):
        d = self.dialog()
        self.complete(d)
        entered, release = threading.Event(), threading.Event()
        def waiting(gateway, interfaces, stop, confirmed, evo):
            stop.verified.set()
            entered.set()
            release.wait(3)
        try:
            with patch.object(f22, "snapshot", waiting):
                d.go.click()
                task, stop = d.pending, d.cancel
                self.assertTrue(entered.wait(2))
                d.poll()
                self.assertEqual(self.bar.phase, "verified")
                d.abort.click()
                self.assertTrue(stop.is_set())
                self.assertFalse(d.consent.isChecked())
        finally:
            release.set()
        task.result(3)
        d.poll()
        self.assertFalse(stop.verified.is_set())
        self.assertEqual(self.bar.phase, "fail")
        self.assertFalse(self.bar.last.isEnabled())

    def test_expired_or_removed_while_waiting(self):
        d = self.dialog()
        d.evo.setChecked(True)
        self.complete(d)
        d.gateway = f22.Gateway(CARD, IP, FIN, time.monotonic()-61)
        d.poll()
        self.assertIsNone(d.gateway)
        self.assertEqual(self.bar.phase, "fail")
        self.complete(d)
        self.cards.return_value = {}
        d.poll()
        self.assertEqual(self.bar.phase, "lost")
        self.assertFalse(d.evo.isChecked())
        self.assertFalse(d.go.isEnabled())

    def test_old_scan_progress_never_reaches_next_session(self):
        from kmtoolkit.ecu_scan_ui import EcuScan
        d = EcuScan(self.home)
        self.addCleanup(d.reject)
        first = d.cancel
        d.consent.setChecked(True)
        self.complete(d)
        d.report(first, 0, 2, "obsolete")
        d.poll()
        self.assertNotIn("obsolete", d.step + d.status.text())

    def test_cancel_adapter_selection_preserves_choice(self):
        from kmtoolkit.connections import Connections
        self.home.method = "enet"
        def close(d):
            d.choice.setCurrentIndex(d.choice.findData("elm"))
            return 0
        with patch.object(Connections, "exec", close):
            self.home.connect_btn.click()
        self.assertEqual(self.home.method, "enet")
        self.assertEqual(self.bar.phase, "idle")

    def test_timeout_removes_old_result(self):
        self.bar.update_status("done", "ENET", "Test", CARD, "alt")
        self.discover.side_effect = TimeoutError()
        d = self.dialog()
        d.go.click()
        self.assertIsInstance(d.pending.exception(3), TimeoutError)
        d.poll()
        self.assertEqual(self.bar.phase, "fail")
        self.assertIn("Zeitüberschreitung", self.bar.hint.text())
        self.assertFalse(self.bar.last.isEnabled())
        self.assertFalse(self.bar.body)

    def test_obd_button_and_cancel_no_success(self):
        from kmtoolkit.diagnosis import Reader
        seen = []
        with patch.object(Reader, "exec", lambda d: seen.append(d.probe.objectName())):
            self.home.obd.click()
        self.assertEqual(seen, ["main"])
        self.assertEqual(self.bar.phase, "idle")
        self.assertTrue(self.home.updates.isEnabled())
        self.discover.assert_not_called()
