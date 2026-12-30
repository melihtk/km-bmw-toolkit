"""Isolated protocol tests. Every network operation uses an in-memory double."""
import threading
import time
import unittest
from unittest.mock import patch, MagicMock

from kmtoolkit import f22 as x


FIN = "TEST" * 3 + "A1234"
CARD = (4, "169.254.20.2")
IP = "169.254.20.3"
GATE = x.Gateway(CARD, IP, FIN)
LEVELS = b"".join(b"F020" + bytes([y, 7, 2, 13]) for y in (22, 21, 20)) + bytes(22)
WIFI = (b"\1\1\0\0", b"\1", b"\1\0\0")


def cards():
    return {CARD: "Test"}


def frame(payload, kind=1):
    return len(payload).to_bytes(4, "big") + kind.to_bytes(2, "big") + payload


def gateway(fin=FIN):
    return frame(b"DIAGADR10" + b"X"*6 + b"A"*12 + b"Y"*6 + fin.encode(), 17)


def reply(pair, payload):
    ecu, did = pair
    return frame(bytes([ecu, 244, 98]) + did.to_bytes(2, "big") + payload)


def stream(fin=FIN, levels=LEVELS):
    return reply(x.VIN, fin.encode()) + reply(x.VCM, levels)


def wire(sock, data):
    sock.__enter__.return_value = sock
    buf = bytearray(data)

    def recv(size):
        n = min(size, 3)
        chunk = bytes(buf[:n])
        del buf[:n]
        return chunk
    sock.recv.side_effect = recv


class Protocol(unittest.TestCase):
    def setUp(self):
        self.cancel = threading.Event()
        patcher = patch.object(x.socket, "socket")
        self.network = patcher.start()
        self.addCleanup(patcher.stop)
        self.sock = self.network.return_value
        self.sock.__enter__.return_value = self.sock
        self.gateway = x.Gateway(CARD, IP, FIN)

    def measure(self, data, evo=True):
        wire(self.sock, data)
        return x.snapshot(self.gateway, cards, self.cancel, True, evo)

    def test_permissions_and_timeout(self):
        with self.assertRaises(ValueError):
            x.discover(CARD, cards, self.cancel, None, False)
        for g, ok in [(self.gateway, False), (x.Gateway(CARD, IP, FIN, time.monotonic()-61), True),
                      (x.Gateway(CARD, "127.0.0.1", FIN), True)]:
            with self.assertRaises(ValueError):
                x.snapshot(g, cards, self.cancel, ok, True)
        self.cancel.set()
        with self.assertRaises(ValueError):
            self.measure(b"")
        self.network.assert_not_called()

    def test_invalid_operation(self):
        with self.assertRaises(ValueError):
            x._read(self.sock, (0x10, 0), self.cancel)
        self.sock.sendall.assert_not_called()

    def test_all_reads_with_ack_pending_fragmentation(self):
        ack = frame(bytes.fromhex("f41022f190"), 2)
        wait = frame(bytes.fromhex("10f47f2278"))
        info = self.measure(ack + wait + stream() + b"".join(map(reply, x.WLAN, WIFI)))
        self.assertEqual(info.levels, tuple(f"F020-{n}-07-525" for n in (22, 21, 20)))
        self.assertEqual(info.flags[2], (True, False, False))
        self.assertIn("aktiven WLAN-Modus", x.describe(info))
        self.assertNotIn(FIN, x.describe(info) + repr(info) + repr(GATE))
        self.assertEqual([c.args[0].hex() for c in self.sock.sendall.call_args_list],
            ["000000050001f4" + s for s in ("1022f190", "1022100b", "6322d1fa", "6322d0a3", "6322d0a4")])
        self.sock.connect.assert_called_once_with((IP, 6801))
        self.sock.__exit__.assert_called_once()

    def test_only_vcm(self):
        info = self.measure(stream(), False)
        self.assertEqual(self.sock.sendall.call_count, 2)
        self.assertIn("nicht bestätigt", x.describe(info))

    def test_different_vehicle(self):
        with self.assertRaisesRegex(ValueError, "FIN"):
            self.measure(stream(FIN[:-1]+"0"))
        self.assertEqual(self.sock.sendall.call_count, 1)
        self.sock.__exit__.assert_called_once()

    def test_wrong_interface_or_address(self):
        for addr in [("127.0.0.1", 6811), (IP, 6801), (CARD[1], 6811)]:
            with self.assertRaises(ValueError):
                x._gateway(gateway(), addr, CARD, cards, lambda *_: None)
        with self.assertRaises(ValueError):
            x.snapshot(self.gateway, dict, self.cancel, True, True)
        self.network.assert_not_called()

    def test_two_gateways(self):
        self.sock.sendto.return_value = 6
        self.sock.recvfrom.side_effect = [(gateway(), (IP, 6811)), (gateway(), ("169.254.20.9", 6811))]
        with self.assertRaisesRegex(ValueError, "Mehrere"):
            x.discover(CARD, cards, self.cancel, lambda *_: None, True)
        self.sock.sendto.assert_called_once_with(x.IDENT, ("169.254.255.255", 6811))
        self.sock.sendall.assert_not_called()

    def test_timeout_and_unplug(self):
        for cause in (TimeoutError(), ConnectionError()):
            self.sock.connect.side_effect = cause
            with self.assertRaises(type(cause)):
                self.measure(b"")
        self.sock.connect.side_effect = None
        with self.assertRaises(ConnectionError):
            self.measure(stream()[:-2])
        self.assertEqual(self.sock.__exit__.call_count, 3)

    def test_timeout_during_wifi(self):
        wire(self.sock, stream())
        receive = self.sock.recv.side_effect
        clock = [0]

        def timed(size):
            value = receive(size)
            if value:
                return value
            clock[0] += 1
            raise TimeoutError()

        self.sock.recv.side_effect = timed
        with patch.object(x.time, "monotonic", side_effect=lambda: self.gateway.seen+clock[0]):
            data = x.snapshot(self.gateway, cards, self.cancel, True, True)
        self.assertIn("Zeitlimit", x.describe(data))
        self.assertEqual(self.sock.sendall.call_count, 3)
        self.assertIsNone(data.flags[1][0])

    def test_negative_and_unsupported(self):
        info = self.measure(stream() + frame(bytes.fromhex("63f47f2231")) * 3)
        self.assertEqual(len(info.notes), 3)
        self.assertIn("Hardware bleibt offen", x.describe(info))
        self.assertEqual(self.sock.sendall.call_count, 5)

    def test_bad_wire_data(self):
        for data in (frame(bytes.fromhex("63f462f190")), frame(bytes.fromhex("10f462100b")),
                     frame(b"bad", 2), frame(b"bad", 0x40), frame(bytes(129)),
                     frame(bytes.fromhex("10f47f2278")) * 6):
            with self.assertRaises((TimeoutError, ValueError)):
                self.measure(data)

    def test_no_date_or_platform_guesses(self):
        for data in (LEVELS[:-1], LEVELS.replace(b"F020", b"F025"), bytes(46),
                     LEVELS[:5]+bytes([13])+LEVELS[6:], LEVELS[:6]+b"\xff\xff"+LEVELS[8:]):
            with self.assertRaises(ValueError):
                x.decode_levels(data)
        with self.assertRaises(ValueError):
            self.measure(stream(levels=bytes(46)))
        self.assertEqual(self.sock.sendall.call_count, 2)

    def test_unknown_not_off(self):
        self.assertEqual(x.decode_wifi(x.ACTIVATION, b"\xff"), (None,))
        for raw in (b"", b"\1\0\0\0", b"\0\1\0\0", b"\2\0\0\0"):
            with self.assertRaises(ValueError):
                x.decode_wifi(x.EQUIPMENT, raw)
        info = self.measure(stream()+b"".join(map(reply, x.WLAN, (WIFI[0], b"\0", WIFI[2]))))
        self.assertIn("Widersprüchliche", x.describe(info))


class Interface(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        from kmtoolkit import bmw
        from kmtoolkit.f22_ui import F22
        for obj, attr in ((bmw, "cards"), (x.socket, "socket")):
            p = patch.object(obj, attr)
            setattr(self, attr, p.start())
            self.addCleanup(p.stop)
        self.cards.return_value = cards()
        self.dialog = F22()
        self.addCleanup(self.dialog.reject)

    def test_entry(self):
        from kmtoolkit.connections import Connections
        from PySide6.QtCore import QTimer
        wizard = Connections(None, "enet")
        seen = []

        def check():
            popup = self.app.activeModalWidget()
            seen.append((popup.go.isEnabled(), popup.pending, popup.status.text()))
            popup.reject()

        QTimer.singleShot(0, check)
        wizard.f22.click()
        self.assertEqual(seen, [(False, None, "Nicht verbunden")])
        wizard.choice.setCurrentIndex(wizard.choice.findData("kcan"))
        self.assertTrue(wizard.f22.isHidden())
        wizard.reject()
        self.socket.assert_not_called()

    def test_confirm_read_and_remove(self):
        w = self.dialog
        self.assertFalse(w.go.isEnabled())
        self.socket.assert_not_called()
        w.consent.setChecked(True)
        w.evo.setChecked(True)
        with patch.object(x, "discover", return_value=x.Gateway(CARD, IP, FIN)):
            w.go.click()
            w.pending.result(timeout=2)
            w.poll()
        self.assertIn(FIN[-7:], w.status.text())
        self.assertNotIn(FIN, w.status.text())
        self.socket.assert_not_called()
        wire(self.socket.return_value, stream()+b"".join(map(reply, x.WLAN, WIFI)))
        w.go.click()
        w.pending.result(timeout=2)
        w.poll()
        self.assertIn("F020-22", w.result.toPlainText())
        self.assertNotIn(FIN[-7:], w.status.text()+w.result.toPlainText())
        self.cards.return_value = {}
        w.poll()
        self.assertNotIn("F020", w.result.toPlainText())
        self.assertIsNone(w.gateway)
        self.assertFalse(w.go.isEnabled())

    def test_no_vehicle_and_bad_ident(self):
        from kmtoolkit.bmw import reply as check
        g = x._gateway(gateway(), (IP, 6811), CARD, cards, check)
        self.assertEqual(g.fin, FIN)
        with self.assertRaises(ValueError):
            x._gateway(gateway("I"*17), (IP, 6811), CARD, cards, check)
        self.cards.return_value = {}
        self.dialog.reload()
        self.dialog.consent.setChecked(True)
        self.assertFalse(self.dialog.go.isEnabled())
        self.socket.assert_not_called()
