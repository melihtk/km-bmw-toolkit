import unittest,subprocess,struct,json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from windows import setup
from kmtoolkit import diagnosis as d,obd_info as info
from kmtoolkit.desktop import Manager
from kmtoolkit.home import Home
from kmtoolkit.brand import write_icon,SIZES

def packet(cmd,value):
    b=bytes([73,int(cmd[2:],16),1])+value
    wire=b.hex() if len(b)<=7 else f"{len(b):03X}\r0: "+b[:6].hex()+"".join(
        f"\r{i+1}: "+b[start:start+7].hex() for i,start in enumerate(range(6,len(b),7)))
    return dict(protocol="A6",mask="49 00 54 40 00 00",answer=wire,identity="ELM327 v1.5")

class NewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])

    def test_catalog(self):
        for cmd,v in [("0904",b"TEST".ljust(16,b"\0")),("090A",b"ECU-TEST".ljust(20)),("0902",b"X"*17),("0906",bytes.fromhex("FEEDC0DE"))]:
            row=info.report(packet(cmd,v),cmd,"test")
            self.assertEqual(row["values"],[v.hex().upper() if cmd=="0906" else v.decode().rstrip(" \0")])

    def test_bad_frame(self):
        sample=packet("0904",b"A"*16)
        for data in [dict(mask="490000000000"),dict(protocol="3"),dict(answer=sample["answer"]+"\r"+sample["answer"]),
                dict(answer=sample["answer"][:-2]),dict(answer=sample["answer"].replace("1:","2:")),
                dict(answer="7E8 49 04"),dict(answer="NO DATA"),dict(answer="AA"*301)]:
            with self.assertRaises(ValueError):info.report({**sample,**data},"0904","test")

    def test_faults(self):
        r=dict(protocol="6",mask="410080000000",state="410182000000",answer="43 02 01 33 C1 23")
        self.assertEqual(info.report(r,"03","test")["values"],["P0133","U0123"])
        for a in ("4300","43020133","430201330133","430201330000","43020133C123\r4300"):
            with self.assertRaises(ValueError):info.report(dict(r,answer=a),"03","test")
        with self.assertRaises(ValueError):info.report(r,"04","test")

    def test_flow(self):
        with patch.object(d,"ports",return_value=["COM98"]):
            w=d.Reader(None)
            w.port.setCurrentIndex(1)
            w.rate.setCurrentIndex(1)
            for mode,v in [("0906",b"ABCD"),("0902",b"X"*17)]:
                w.service.setCurrentIndex(w.service.findData(mode))
                w.confirm.click()
                with patch.object(d,"snapshot",return_value="ELM327 v1.5"):w.probe.click()
                w.confirm.click()
                data=packet(mode,v)
                with patch.object(d,"snapshot",return_value=info.report(data,mode,"ELM327 v1.5")) as fn:
                    w.read.click()
                    fn.assert_called_once_with("COM98","38400",False,mode,False,"ELM327 v1.5")
                    self.assertEqual(w.save.isEnabled(),mode!="0902")
                    self.assertEqual(w.report is None,mode=="0902")
                w.confirm.click()
                with patch.object(d,"snapshot",side_effect=subprocess.TimeoutExpired("read",19)):
                    w.read.click()
                self.assertFalse(w.save.isEnabled())
                self.assertIn("Zeitüberschreitung",w.view.toPlainText())
                self.assertIsNone(w.report)
            w.close()

    def test_setup_no_change(self):
        with TemporaryDirectory() as td,patch.object(setup,"install") as fn:
            w=setup.Wizard(Path(td))
            w.show()
            w.go.click()
            w.desktop.click()
            w.go.click()
            self.assertFalse(w.go.isEnabled())
            w.confirm.click()
            w.back.click()
            w.go.click()
            self.assertFalse(w.confirm.isChecked())
            w.cancel.click()
            fn.assert_not_called()
            self.assertFalse(list(Path(td).iterdir()))

    def test_setup_result(self):
        for error in (None,ValueError("Prüffehler")):
            with TemporaryDirectory() as td,patch.object(setup,"install",return_value=[],side_effect=error) as fn:
                w=setup.Wizard(Path(td))
                w.show()
                w.go.click()
                w.go.click()
                w.confirm.click()
                w.go.click()
                for _ in range(100):
                    if w.index==4:break
                    QTest.qWait(20)
                self.assertEqual(w.index,4)
                self.assertEqual(w.title.text(),"Installation gestoppt" if error else "Installation abgeschlossen")
                fn.assert_called_once()
                w.close()

    def test_start(self):
        with patch.object(d,"snapshot") as fn:
            h=Home(Manager())
            h.show()
            self.app.processEvents()
            self.assertEqual(h.currentIndex(),0)
            h.actions["advanced"].click()
            self.assertEqual(h.currentIndex(),1)
            h.back.click()
            self.assertEqual(h.currentIndex(),0)
            fn.assert_not_called()
            h.close()

    def test_windows_icon(self):
        with TemporaryDirectory() as td:
            p=Path(td)/"km.ico"
            write_icon(p)
            b=p.read_bytes()
            self.assertEqual(struct.unpack("<HHH",b[:6]),(0,1,len(SIZES)))
            for i,n in enumerate(SIZES):
                x,y,_,_,_,_,length,start=struct.unpack_from("<BBBBHHII",b,6+16*i)
                self.assertEqual((x,y),(n%256,n%256))
                self.assertTrue(b[start:start+length].startswith(b"\x89PNG"))
