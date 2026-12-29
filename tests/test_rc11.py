import unittest,tempfile,time
from unittest.mock import patch,Mock
from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer
from kmtoolkit import bmw as b
from kmtoolkit.connections import Connections

FIN="TEST"*3+"A"+"1234"  # synthetic, no vehicle
CARD=(7,"169.254.1.10")
TARGET="169.254.2.30"
def frame(fin=FIN):
    payload=b"DIAGADR10"+b"XXXXXX"+b"0123456789AB"+b"YYYYYY"+fin.encode()
    return len(payload).to_bytes(4,"big")+b"\x00\x11"+payload

class BMWTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"output.txt"
        for key,val in [("cards",{CARD:"Fixture"}),("socket.socket",Mock())]:
            p=patch("kmtoolkit.bmw."+key,return_value=val)
            m=p.start()
            self.addCleanup(p.stop)
            if key=="cards":self.cards=m
            else:self.open=m
        self.w=b.BMW(None,True)
        self.addCleanup(self.w.reject)

    def ready(self):
        w=self.w
        w.model.setCurrentIndex(w.model.findData("F22"))
        w.card.setCurrentIndex(1)
        w.fin.setText(FIN)
        w.target.setText(TARGET)
        w.confirm.setChecked(True)
        self.open.return_value.send.return_value=6
        w.go.click()
        return self.open.return_value

    def test_gate(self):
        for args in [(CARD,TARGET,FIN,"F22",False),(None,TARGET,FIN,"F22",True),
                     (CARD,TARGET,FIN,"E92",True),(CARD,TARGET,"X","F22",True)]:
            with self.assertRaises(ValueError):b.request(*args)
        for target in ("example.org","127.0.0.1","169.254.255.255",CARD[1],"224.0.0.1"):
            with self.assertRaises(ValueError):b.request(CARD,target,FIN,"F22",True)
        self.open.assert_not_called()

    def test_ident(self):
        s=self.ready()
        s.bind.assert_called_once_with((CARD[1],0))
        s.connect.assert_called_once_with((TARGET,6811))
        s.send.assert_called_once_with(bytes.fromhex("000000000011"))
        s.recv.return_value=frame()
        self.w.poll()
        self.assertIn("stimmt",self.w.result.toPlainText())
        self.assertNotIn(FIN,self.w.result.toPlainText())
        s.close.assert_called_once()
        self.w.card.setCurrentIndex(0)
        self.assertNotIn("stimmt",self.w.result.toPlainText())

    def test_wrong(self):
        for data in [frame()[:-1],frame().replace(b"DIAG",b"XXXX"),frame(FIN[:-1]+"5"),frame("I"*17),b""]:
            with self.assertRaises(ValueError):b.reply(data,FIN)

    def test_cancel(self):
        s=self.ready()
        self.w.reject()
        s.close.assert_called_once()
        self.assertFalse(self.w.timer.isActive())
        self.assertFalse(self.w.fin.text())

    def test_timeout(self):
        s=self.ready()
        s.recv.side_effect=BlockingIOError
        self.w.poll()
        self.w.deadline=0
        self.w.poll()
        s.close.assert_called_once()
        self.assertIn("Zeit",self.w.result.toPlainText())

    def test_loss(self):
        s=self.ready()
        self.cards.return_value={}
        s.recv.return_value=frame()
        self.w.poll()
        self.assertIn("verloren",self.w.result.toPlainText())
        s.close.assert_called_once()

    def test_read(self):
        self.path.write_text("JOB: IDENT\nVariant: TEST\nDATASET: 0\nVARIANTE: TEST\nDATASET: 1\nFG_NR: "+FIN+"\nSW_NR: 123\nF_ORT_NR: 017\n",encoding="utf8")
        d=Connections(None,"kcan")
        seen=[]
        def use():
            win=self.app.activeModalWidget()
            with patch.object(b.QFileDialog,"getOpenFileName",return_value=(str(self.path),"")):
                win.go.click()
                seen.append(win.result.toPlainText())
                win.reject()
        QTimer.singleShot(0,use)
        d.bmw.click()
        self.assertIn("SW_NR   123",seen[0])
        self.assertIn("F_ORT_NR",seen[0])
        self.assertNotIn(FIN,seen[0])
        self.open.assert_not_called()

    def test_bad(self):
        for tail in ("","SW_NR: 2\nSW_NR: 3","FIN: "+FIN[:-1]+"0","BAUREIHE: E92",
                "VARIANTE: X\nDATASET: 2\nVARIANTE: Y","ECU: X\nDATASET: 1\nECU: X","JOB_STATUS: ERROR\nECU: X"):
            self.path.write_text("JOB: IDENT\nDATASET: 1\n"+tail,encoding="utf8")
            with self.assertRaises(ValueError):b.report(self.path,FIN,"F22")
        self.path.write_bytes(b"")
        with self.assertRaises(ValueError):b.report(self.path)
