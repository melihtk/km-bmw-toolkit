"""Synthetic fixtures only. No connection, local files or personal inventory required."""
import unittest
from pathlib import Path
import hashlib
from unittest.mock import patch

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (QApplication, QFileDialog, QLineEdit,
                               QPlainTextEdit, QPushButton, QTableWidget)
from kmtoolkit import vehicles as v, diagnosis, ecu_files, obd_log
from kmtoolkit.catalog import REFERENCE
from kmtoolkit.desktop import Manager
from kmtoolkit.home import Home, MODELS, PAGE


class VehicleTests(unittest.TestCase):
    def test_pinned_index(self):
        self.assertEqual((v.MAKES, v.NAMES, len(v.MODELS)), (142, 2377, 4642))
        self.assertEqual(len(set(v.MODELS)), len(v.MODELS))
        for row in v.MODELS:
            self.assertTrue(row.brand and row.model and row.series)
            self.assertRegex(row.since, r"^[0-9]{4}$")
            if row.until:
                self.assertRegex(row.until, r"^[0-9]{4}$")
                self.assertLessEqual(row.since, row.until)
            self.assertFalse(row.context()["verified"])
            self.assertIsNone(row.context()["type"])

    def test_navigation_only(self):
        linked = [r for r in v.MODELS if v.candidates(r)]
        self.assertEqual(len(linked), 9)
        self.assertEqual({u for row in linked for u in v.candidates(row)}, set(REFERENCE))
        golf = next(r for r in linked if r.brand == "Volkswagen")
        self.assertEqual(v.candidates(golf, "2010")[0].part, "0281016406")
        self.assertFalse(v.candidates(golf, "2008"))
        self.assertFalse(v.candidates(golf, "2024"))
        for r in v.MODELS:
            if r.brand == "Volkswagen" and r != golf:
                self.assertFalse(v.candidates(r))

    def test_manual(self):
        other = v.manual("BMW", "Series 2", "F22/F23", "2015")
        self.assertFalse(v.candidates(other))
        self.assertEqual(other.context()["selection"], "manual")
        self.assertFalse(other.in_year("2014"))
        for args in (("", "A"), ("X", ""), ("x", "Z", "", "202X"),
                     ("M", "<b>"), ("x", "Y"*17), ("x", "A"*49), ("x\nY", "A")):
            with self.assertRaises(ValueError):
                v.manual(*args)

    def test_file_context(self):
        initial = {"local_references": {"original": {"ECU": "TEST"}}}
        for vehicle in (v.manual("Marque", "Urban"), v.MODELS[0]):
            report = ecu_files.bind(initial.copy(), vehicle.context())
            self.assertIsNone(report["type_label_match"])
            self.assertIsNone(report["catalog_selection"]["part"])
            self.assertFalse(report["catalog_selection"]["verified"])
        self.assertTrue(ecu_files.bind(initial.copy(), {"type": "TEST"})["type_label_match"])

    def test_eight_standard_readings(self):
        frames = ("41 00 18 3B 80 00\n4104FF\n41 05 50\n410B64\n41 0C 0F A1\n"
                  "410D00\n410F00\n411004D2\n411133")
        rows = obd_log.parse(frames)
        self.assertEqual([r["value"] for r in rows], [100, 40, 100, 1000.25, 0, -40, 12.34, 20])
        self.assertEqual([r["unit"] for r in rows], ["%", "°C", "kPa", "U/min", "km/h", "°C", "g/s", "%"])

    def test_no_invented_values(self):
        rows = obd_log.parse("410000100000")
        self.assertTrue(rows[3]["supported"])
        self.assertFalse(rows[4]["supported"])
        self.assertTrue(all(r["value"] is None for r in rows))

    def test_bad_frames(self):
        for text in ("", "NO DATA", "410C1234", "410000000000\n410D00", "410000000000\n410000000000",
                     "4100FFFFFFFF\n410C00", "4100FFFFFFFF\n410D01\n410D02", "7E8 06 41 00 18 3B 80 00",
                     "4100FFFFFFFF\n411201", "4100FFFFFFFF\n440000", "4100FFFFFFFF\n410d00\n"+" "*1024):
            with self.assertRaises(ValueError):
                obd_log.parse(text)


class IntegratedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        guard = patch.object(diagnosis, "snapshot")
        self.reader = guard.start()
        self.addCleanup(guard.stop)
        self.addCleanup(self.reader.assert_not_called)
        self.h = Home(Manager())
        self.h.resize(1230, 850)
        self.h.show()
        self.app.processEvents()
        self.addCleanup(self.h.close)

    def test_start_and_pages(self):
        h = self.h
        self.assertEqual(h.source.currentIndex(), MODELS)
        self.assertEqual(len(h.results), 4642)
        self.assertEqual(len(h.rows), PAGE)
        h.table.selectRow(0)
        h.next.click()
        self.assertIsNone(h.chosen)
        self.assertEqual(h.rows[0], v.MODELS[PAGE])
        h.prev.click()
        self.assertEqual(h.offset, 0)
        h.page_at(4600)
        self.assertEqual(len(h.rows), 42)
        self.assertFalse(h.next.isEnabled())
        h.resize(850, 620)
        self.app.processEvents()
        self.assertFalse(h.table.isColumnHidden(2))
        self.assertTrue(h.table.isColumnHidden(4))

    def test_make_model_generation(self):
        h = self.h
        h.filters["brand"].setCurrentText("Volkswagen")
        h.filters["model"].setCurrentText("Golf")
        self.assertEqual(len(h.rows), 9)
        h.filters["series"].setCurrentText("Mk6 (Type 5K)")
        self.assertEqual(len(h.rows), 1)
        h.table.selectRow(0)
        h.actions["family"].click()
        self.assertEqual(h.source.currentIndex(), 0)
        self.assertEqual([r.part for r in h.rows], ["0281016406"])
        self.assertIsNone(h.chosen)
        h.reset.click()
        self.assertEqual(len(h.rows), 16)
        h.source.setCurrentIndex(MODELS)
        h.group.setCurrentIndex(1)
        self.assertEqual(len(h.rows), 9)
        h.table.selectRow(0)
        h.forget()
        self.assertIsNone(h.chosen)
        self.assertEqual(h.source.count(), 3)

    def test_aliases_and_reset(self):
        h = self.h
        for term, make in [("vw golf", "Volkswagen"), ("Škoda", "Skoda"), ("citroen", "Citroën"),
                           ("MB W203", "Mercedes-Benz"), ("BMW 2er F22", "BMW"), ("Tesla", "Tesla")]:
            h.search.setText(term)
            self.assertEqual({r.brand for r in h.rows}, {make})
            self.assertIsNone(h.chosen)
            h.table.selectRow(0)
        self.assertTrue(h.actions["family"].isHidden())
        self.assertTrue(h.actions["ecu"].isVisible())
        h.search.setText("NO-SUCH-CAR-123")
        self.assertIsNone(h.chosen)
        self.assertTrue(all(b.isHidden() for b in h.actions.values()))

    def test_manual_dialog_and_file_picker(self):
        h = self.h
        def enter():
            d = self.app.activeModalWidget()
            try:
                for e, value in zip(d.findChildren(QLineEdit), ("Make", "City", "X", "2020", "E")):
                    e.setText(value)
                d.findChild(QPushButton).click()
            finally:
                if d.isVisible():
                    d.reject()
        QTimer.singleShot(30, enter)
        h.add_vehicle.click()
        self.assertTrue(h.chosen.manual)
        with patch.object(ecu_files.EcuFiles, "set_vehicle", autospec=True) as selected, \
                patch.object(QFileDialog, "getOpenFileName", return_value=("", "")):
            h.actions["ecu"].click()
            self.assertEqual(selected.call_args.args[1], h.chosen)
        h.drop_vehicle()
        self.assertIsNone(h.chosen)
        self.assertEqual(len(h.results), 4642)

    def test_compare_local_examples(self):
        # Exercise the actual dialog, worker, hashes and result binding with two
        # shipped text fixtures only. Neither file is firmware.
        examples = Path(__file__).resolve().parents[1] / "docs"
        paths = [examples / ("KM-Beispiel." + ext) for ext in ("csv", "json")]
        h = self.h
        h.search.setText("Tesla")
        h.table.selectRow(0)
        seen = []
        attempts = 0

        def inspect():
            nonlocal attempts
            d = self.app.activeModalWidget()
            attempts += 1
            if d.task is not None and attempts < 300:
                QTimer.singleShot(30, inspect)
                return
            seen.append(d.report)
            if d.task is None:
                d.reject()
            else:
                d.done(0)  # Bound a failed test instead of leaving a modal loop running.

        with patch.object(QFileDialog, "getOpenFileName", side_effect=[(str(p), "") for p in paths]):
            QTimer.singleShot(60, inspect)
            h.actions["compare"].click()
        report, = seen
        self.assertIsNotNone(report)
        self.assertEqual(report["catalog_selection"]["brand"], "Tesla")
        self.assertFalse(report["compatibility_verified"])
        self.assertFalse(report["size_and_sha256_match"])
        self.assertIsNone(report["type_label_match"])
        for role, p in zip(("original", "comparison"), paths):
            self.assertEqual(report["measured"][role]["sha256"], hashlib.sha256(p.read_bytes()).hexdigest())

    def test_ecu_and_inventory_switch(self):
        h = self.h
        h.source.setCurrentIndex(0)
        for key, text in zip(h.filters, ("Pkw","BMW","F22","220d xDrive","B47")):
            h.filters[key].setCurrentText(text)
        self.assertEqual(len(h.rows), 3)
        h.table.selectRow(1)
        self.assertTrue(h.actions["advanced"].isVisible())
        h.group.setCurrentText("Motor")
        self.assertIsNone(h.chosen)
        h.year.setCurrentText("2015")
        self.assertEqual({r.part for r in h.rows}, {"0281019963","0281032209"})
        h.reset.click()
        h.search.setText("0281 019 963")
        self.assertEqual(len(h.rows), 1)
        h.personal = [REFERENCE[0]]
        h.source.setCurrentIndex(1)
        self.assertEqual(h.rows, h.personal)
        h.imported = [REFERENCE[3]]
        h.source.addItem("Eigener Bericht")
        h.source.setCurrentIndex(3)
        self.assertEqual(h.rows, h.imported)
        h.forget()
        self.assertFalse(h.imported)
        h.source.setCurrentIndex(MODELS)
        self.assertEqual(len(h.results), 4642)

    def test_obd_dialog_clears_old_data(self):
        seen = []
        def check():
            d = self.app.activeModalWidget()
            try:
                raw = d.findChild(QPlainTextEdit)
                table = d.findChild(QTableWidget)
                raw.setPlainText("410000100000\n410C0FA0")
                d.findChild(QPushButton).click()
                seen.append(table.item(3, 2).text())
                raw.setPlainText("NO DATA")
                seen.append(table.rowCount())
                d.findChild(QPushButton).click()
                seen.append(table.rowCount())
            finally:
                d.reject()
        QTimer.singleShot(40, check)
        self.h.obd_log.click()
        self.assertEqual(seen, ["1000 U/min", 0, 0])
