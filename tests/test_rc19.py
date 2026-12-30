"""ENET inventory against an in-memory gateway on a real stream socket. No vehicle data."""
import os
from pathlib import Path
import random
import socket
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from kmtoolkit import ecu_ident, ecu_scan as x, f22

FIN = "TEST" * 3 + "A1234"
CARD = (4, "169.254.20.2")
IP = "169.254.20.3"
PAIR = socket.socketpair


def cards():
    return {CARD: "Test"}


def svk(*entries, pad=5):
    rows = b"".join(bytes([k]) + bytes.fromhex(n) + bytes(v) for k, n, v in entries)
    return b"\x01\x01" + len(entries).to_bytes(2, "big") + bytes(3 + pad) + rows


DME = svk((1, "00001A2B", (1, 2, 3)), (8, "00001A2C", (4, 5, 60)), (5, "00001A2D", (255, 255, 255)))
FAULTS = bytes.fromhex("ff 1a2b3c 2f 1a2b3d 50 1a2b3e 08 1a2b3f 04")


class Gateway(threading.Thread):
    """Answers like a gateway: echo frame, then the controller response."""
    def __init__(self, answers, ecus, fin=FIN):
        super().__init__(daemon=True)
        self.answers = {(0x10, bytes.fromhex("22f190")): [b"\x62\xf1\x90" + fin.encode()],
                        (0x10, x.LIST): [b"\x62\x3f\x07" + len(ecus).to_bytes(2, "big") + bytes(ecus)], **answers}
        self.sent, self.control = [], []
        self.client, self.peer = PAIR()
        self.start()

    def frame(self, payload, kind=1):
        self.peer.sendall(len(payload).to_bytes(4, "big") + kind.to_bytes(2, "big") + payload)

    def run(self):
        try:
            with self.peer, self.peer.makefile("rb") as stream:
                self.serve(stream)
        except OSError:
            pass        # The client closed first.

    def serve(self, stream):
        while head := stream.read(6):
            size, kind = int.from_bytes(head[:4], "big"), int.from_bytes(head[4:], "big")
            body = stream.read(size)
            if kind != 1:
                self.control.append((kind, body))
                continue
            ecu, request = body[1], body[2:]
            self.sent.append((ecu, request))
            self.frame(body[:5], 2)
            queue = self.answers.get((ecu, request), [bytes([0x7F, request[0], 0x31])])
            item = queue.pop(0) if len(queue) > 1 else queue[0]
            for part in item if isinstance(item, list) else [item]:
                if callable(part):
                    part(self)
                elif part is not None:
                    self.frame(bytes([ecu, 0xF4]) + part)


class Client:
    """Real stream, without binding or connecting to a network."""
    def __init__(self, sock):
        self.sock = sock
    def __enter__(self):
        return self
    def __exit__(self, *_):
        self.sock.close()
    def connect(self, address):
        assert address == (IP, 6801)
    def __getattr__(self, name):
        return getattr(self.sock, name)


def run(answers, ecus=(0x10, 0x12), fin=FIN, wait=.3, cancel=None):
    server = Gateway(answers, ecus, fin)
    original = x.ask
    with patch.object(x.socket, "socket", return_value=Client(server.client)), \
         patch.object(f22, "_bind"), \
         patch.object(x, "ask", lambda *a, **k: original(*a, **{**k, "wait": wait})):
        try:
            doc = x.scan(f22.Gateway(CARD, IP, FIN), cards, cancel or threading.Event(), True)
        finally:
            server.client.close()
            server.join(2)
    return doc, server


def good(ecu):
    return {(ecu, x.SVK): [b"\x62\xf1\x01" + DME], (ecu, x.FAULTS): [b"\x59\x02" + FAULTS]}


class Scan(unittest.TestCase):
    def test_complete_inventory_and_only_read_services(self):
        doc, server = run({**good(0x10), **good(0x12)})
        self.assertTrue(doc["complete"])
        row = doc["ecus"][1]
        self.assertEqual(row["address"], "12")
        self.assertIn("SWFL_00001A2C_004_005_060", row["units"])
        self.assertEqual([(f["code"], f["state"]) for f in row["faults"]],
                         [("1A2B3C", "aktuell"), ("1A2B3E", "gespeichert"), ("1A2B3F", "sporadisch")])
        self.assertEqual(row["untested"], 1)
        self.assertEqual({r for _, r in server.sent}, {bytes.fromhex("22f190"), x.LIST, x.SVK, x.FAULTS})
        self.assertNotIn(FIN, x.dumps(doc).decode() + x.describe(doc))
        self.assertNotIn(FIN[-7:], x.dumps(doc).decode())
        self.assertEqual(x.loads(x.dumps(doc)), doc)

    def test_write_requests_are_refused_before_the_socket(self):
        for ecu, req in [(0x12, bytes.fromhex(v)) for v in
                         ("14ffffff", "1003", "2ef19000", "31010203", "2701", "3400", "1101", "223f07", "22f190")] + [(0xF4, x.SVK), (0xFF, x.SVK)]:
            with self.assertRaises(ValueError):
                x.ask(None, ecu, req, threading.Event(), set())

    def test_sleeping_controller_gets_one_retry(self):
        late = b"\x62\xf1\x01" + DME
        doc, server = run({**good(0x10), **good(0x29), (0x12, x.SVK): [None, [late, late]],
                           (0x12, x.FAULTS): [b"\x59\x02" + FAULTS]}, (0x10, 0x12, 0x29))
        row = doc["ecus"][1]
        self.assertTrue(row["answered"] and row["units"] and row["faults"])
        self.assertEqual(server.sent.count((0x12, x.SVK)), 2)

    def test_late_answer_never_lands_at_another_controller(self):
        def stale(server):
            server.frame(b"\x12\xf4\x62\xf1\x01" + DME)
        other = svk((8, "0000BEEF", (1, 1, 1)))
        doc, _ = run({**good(0x10), (0x12, x.SVK): [None], (0x29, x.SVK): [[stale, b"\x62\xf1\x01" + other]],
                      (0x29, x.FAULTS): [b"\x59\x02\xff"]}, (0x10, 0x12, 0x29))
        self.assertEqual(doc["ecus"][2]["units"], ["SWFL_0000BEEF_001_001_001"])
        self.assertEqual(doc["ecus"][2]["faults"], [])
        self.assertEqual((doc["ecus"][1]["answered"], doc["ecus"][1]["faults"]), (False, None))
        self.assertIn("Keine Antwort.", doc["ecus"][1]["notes"])
        self.assertIn("Fehlerspeicher bei 1 Steuergeräten offen", x.describe(doc))

    def test_pending_alive_check_and_large_answer(self):
        many = b"\x59\x02\xff" + b"".join(i.to_bytes(3, "big") + b"\x50" for i in range(1000))
        def alive(server):
            server.frame(b"\x00\xf4", 0x12)
        doc, server = run({**good(0x10), (0x12, x.SVK): [[b"\x7f\x22\x78", alive, b"\x62\xf1\x01" + DME]],
                           (0x12, x.FAULTS): [many]})
        self.assertEqual((doc["ecus"][1]["faults"], doc["ecus"][1]["untested"]), ([], 1000))
        self.assertEqual(server.control, [(0x13, b"\x00\xf4")])

    def test_refusal_stays_open(self):
        doc, _ = run(good(0x10))
        row = doc["ecus"][1]
        self.assertEqual((row["answered"], row["units"], row["faults"]), (True, None, None))
        self.assertEqual(len(row["notes"]), 2)

    def test_foreign_vehicle_and_bad_lists(self):
        with self.assertRaisesRegex(ValueError, "FIN"):
            run({}, fin=FIN[:-1] + "0")
        with self.assertRaisesRegex(ValueError, "keine Steuergeräteliste"):
            run({(0x10, x.LIST): [b"\x7f\x22\x31"]})
        for raw in (b"", b"\0\0", b"\0\2\x10", b"\0\2\x10\x10", b"\0\1\x12", b"\0\x51" + bytes(range(81))):
            with self.assertRaises(ValueError):
                x.decode_list(raw)
        self.assertEqual(x.decode_list(b"\0\3\x10\x12\xdf"), (0x10, 0x12))

    def test_foreign_tester_stops(self):
        def other(server):
            server.frame(b"\x60\xf4\x62\xf1\x01" + DME)
        with self.assertRaisesRegex(ValueError, "zweites Diagnoseprogramm"):
            run({(0x10, x.SVK): [[other]]})
        def wrong(server):
            server.frame(b"\x10\xf1\x62\xf1\x01")
        with self.assertRaises(ValueError):
            run({(0x10, x.SVK): [[wrong]]})

    def test_cancel_disconnect_and_broken_frame(self):
        stop = threading.Event()
        with self.assertRaises(ValueError):
            run({(0x10, x.SVK): [[lambda s: stop.set()]]}, cancel=stop)
        with self.assertRaises(OSError):
            run({(0x10, x.SVK): [[lambda s: s.peer.shutdown(socket.SHUT_RDWR)]]})
        with self.assertRaisesRegex(ValueError, "Rahmen"):
            run({(0x10, x.SVK): [[lambda s: s.peer.sendall(b"\x00\x01\x00\x00\x00\x01")]]})

    def test_not_confirmed(self):
        with patch.object(x.socket, "socket") as net:
            for gate, ok in ((f22.Gateway(CARD, IP, FIN), False), (f22.Gateway(CARD, IP, FIN, time.monotonic() - 61), True),
                             (f22.Gateway(CARD, "127.0.0.1", FIN), True)):
                with self.assertRaises(ValueError):
                    x.scan(gate, cards, threading.Event(), ok)
            net.assert_not_called()


class Data(unittest.TestCase):
    def test_svk_layouts(self):
        for pad in (0, 5, 13):
            self.assertEqual(len(x.decode_svk(svk((1, "00000001", (1, 2, 3)), (0x55, "0000000F", (1, 0, 0)), pad=pad))), 2)
        for raw in (b"", bytes(4), svk((0x55, "00000001", (1, 2, 3))), DME[:20], svk((0, "00000000", (0, 0, 0)))):
            with self.assertRaises(ValueError):
                x.decode_svk(raw)

    def test_random_bytes_never_crash(self):
        rnd = random.Random(19)
        for _ in range(4000):
            raw = rnd.randbytes(rnd.randrange(60))
            for decode in (x.decode_list, x.decode_svk, x.decode_faults):
                try:
                    decode(raw)
                except ValueError:
                    pass

    def test_comparison_does_not_invent_changes(self):
        old, _ = run({**good(0x10), **good(0x12)})
        new, _ = run({**good(0x10), (0x12, x.SVK): [b"\x62\xf1\x01" + svk((8, "00001A2C", (4, 5, 61)))],
                      (0x12, x.FAULTS): [b"\x7f\x19\x22"]})
        self.assertEqual(x.differences(old, old), [])
        text = "\n".join(x.differences(old, new))
        self.assertIn("Software + SWFL_00001A2C_004_005_061", text)
        self.assertIn("Fehler nicht vergleichbar", text)
        self.assertNotIn("Fehler −", text)

    def test_import_is_strict(self):
        doc, _ = run({**good(0x10), **good(0x12)})
        raw = x.dumps(doc)
        for bad in (b"", b"[]", b"{}", raw.replace(b"km.ecu.scan/1", b"km.ecu.scan/9"), raw.replace(b'"12"', b'"10"'),
                    raw.replace(b"aktuell", b"behoben"), raw.replace(b"SWFL_", b"../x_"), b'{"schema":1,"schema":2}'):
            with self.assertRaises(ValueError):
                x.loads(bad)


class Files(unittest.TestCase):
    def identify(self, data):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td).resolve() / "a.bin"
            path.write_bytes(data)
            return ecu_ident.identify(path, {"bytes": len(data)})

    def test_identifiers_across_block_border(self):
        noise = bytes(range(128, 256))
        blob = bytearray(noise * (2 * ecu_ident.BLOCK // 128 + 8))
        for text, pos in ((b"EDC17_C50", 300), (b"0281099999", ecu_ident.BLOCK - 5), (b"1037000001", 2 * ecu_ident.BLOCK - 3),
                          (b"102810999990", 900)):
            blob[pos:pos + len(text)] = text
        item = self.identify(bytes(blob))
        self.assertEqual(item["text_hits"], {"type": ["EDC17_C50"], "bosch_hw": ["0281099999"], "bosch_sw": ["1037000001"]})
        self.assertFalse(item["verified"] or item["vehicle_number_present"])

    def test_vehicle_number_is_never_printed(self):
        number = b"WBA" + b"T" * 10 + b"1234"
        item = self.identify(b"\0" * 9 + number + b"\0" * 900)
        self.assertTrue(item["vehicle_number_present"])
        self.assertNotIn(number.decode(), str(item) + "".join(ecu_ident.describe(item)))
        self.assertIn("90 %", "".join(ecu_ident.describe(item)))

    def test_packed_and_unknown(self):
        text = "".join(ecu_ident.describe(self.identify(random.Random(1).randbytes(200000))))
        self.assertIn("verschlüsselt", text)


class Interface(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_two_steps_save_and_unplug(self):
        from kmtoolkit import bmw
        from kmtoolkit.ecu_scan_ui import EcuScan, QFileDialog
        with patch.object(bmw, "cards", return_value=cards()) as plugged, \
             patch.object(f22, "discover", return_value=f22.Gateway(CARD, IP, FIN)) as find, \
             patch.object(x, "scan") as read, tempfile.TemporaryDirectory() as td:
            read.return_value = SAMPLE
            w = EcuScan()
            self.addCleanup(w.close)
            self.assertFalse(w.go.isEnabled() or w.save.isEnabled())
            w.go.click()
            find.assert_not_called()
            w.consent.setChecked(True)
            w.go.click()
            w.pending.result(2)
            w.poll()
            read.assert_not_called()
            self.assertIn(FIN[-7:], w.status.text())
            w.go.click()
            w.pending.result(2)
            w.poll()
            read.assert_called_once()
            self.assertIn("1A2B3C", w.result.toPlainText())
            self.assertTrue(w.save.isEnabled())
            target = Path(td).resolve() / "stand.json"
            with patch.object(QFileDialog, "getSaveFileName", return_value=(str(target), "")):
                w.export()
                self.assertEqual(x.loads(target.read_bytes()), SAMPLE)
                w.export()
                self.assertIn("existiert bereits", w.status.text())
            with patch.object(QFileDialog, "getOpenFileName", return_value=(str(target), "")):
                w.diff()
            self.assertIn("Keine Unterschiede", w.result.toPlainText())
            plugged.return_value = {}
            w.poll()
            self.assertNotIn("1A2B3C", w.result.toPlainText())
            self.assertFalse(w.save.isEnabled() or w.go.isEnabled())

    def test_entry_in_connection_assistant(self):
        from kmtoolkit.connections import Connections
        w = Connections(None, "enet")
        self.addCleanup(w.close)
        self.assertFalse(w.scan.isHidden())
        w.choice.setCurrentIndex(w.choice.findData("file"))
        self.assertTrue(w.scan.isHidden())


SAMPLE = run({**good(0x10), **good(0x12)})[0]

if __name__ == "__main__":
    unittest.main()
