import time
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PySide6.QtCore import QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog
from kmtoolkit.desktop import Manager
from kmtoolkit import ecu_files as e


class EcuTest(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.a=self.root/"private name.bin"
        self.b=self.root/"anderes ä.bin"
        self.a.write_bytes(b"abc")
        self.b.write_bytes(b"abd")
        self.paths={"original":self.a,"comparison":self.b}
        self.manual={"ECU":"TEST","HW":"","SW":"1"}
        self.report=e.inspect(self.paths,self.manual)

    def test_known_hash(self):
        self.assertEqual(self.report["measured"]["original"],{"bytes":3,"sha256":"ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"})
        self.assertFalse(self.report["size_and_sha256_match"])
        self.assertIsNone(self.report["manual_unverified"]["HW"])
        self.assertFalse(self.report["compatibility_verified"])
        self.assertFalse(self.report["manufacturer_query"])
        self.assertNotIn("private name",json.dumps(self.report))
        self.assertIsNone(e.inspect({"original":self.a},self.manual)["size_and_sha256_match"])

    def test_independent_copy(self):
        self.b.write_bytes(b"abc")
        self.assertTrue(e.inspect(self.paths,self.manual)["size_and_sha256_match"])
        with self.assertRaises(ValueError):
            e.inspect(dict(self.paths,comparison=self.a),self.manual)

    def test_archive(self):
        dest=e.save(self.paths,self.manual,self.report,self.root,True)
        for key,src in self.paths.items():
            self.assertEqual((dest/(key+".bin")).read_bytes(),src.read_bytes())
        self.assertEqual(self.a.read_bytes(),b"abc")
        self.assertEqual(json.loads((dest/"report.json").read_bytes())["measured"],self.report["measured"])

    def test_stale(self):
        self.b.write_bytes(b"xyz")
        for archival in (True,False):
            with self.assertRaises(ValueError):
                e.save(self.paths,self.manual,self.report,self.root if archival else self.root/"test.json",archival)
        self.assertEqual(len(list(self.root.iterdir())),2)

    def test_no_overwrite(self):
        path=self.root/"report.json"
        path.write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            e.save(self.paths,self.manual,self.report,path,False)
        self.assertEqual(path.read_bytes(),b"keep")

    def test_limits(self):
        with patch.object(e,"MAX_SIZE",2),self.assertRaises(ValueError):
            e.digest(self.a)
        self.a.write_bytes(b"")
        for path in (self.a,self.root,Path("relative"),Path("//server/share/f")):
            with self.assertRaises(ValueError):
                e.digest(path)

    def test_link(self):
        link=self.root/"redirect"
        try:link.symlink_to(self.a)
        except OSError:self.skipTest("no symlink permission")
        with self.assertRaises(ValueError):e.digest(link)

    def test_reject_bad_copy(self):
        real=e.digest
        def bad(path,output=None):
            result,stamp=real(path,output)
            if path.name=="original.bin":result["sha256"]="bad"
            return result,stamp
        with patch.object(e,"digest",side_effect=bad),self.assertRaises(ValueError):
            e.save(self.paths,self.manual,self.report,self.root,True)
        self.assertEqual(set(self.root.iterdir()),set(self.paths.values()))

    def test_desktop_flow(self):
        app=QApplication.instance() or QApplication([])
        win=Manager()
        win.show()
        errors=[]
        def wait(d):
            for _ in range(300):
                if d.task is None:return
                app.processEvents()
                # Yield the GIL to the Python file worker on Windows.
                time.sleep(.025)
            self.fail("UI timeout")
        def interact(d):
            try:
                self.assertIsInstance(d,e.EcuFiles)
                with patch.object(QFileDialog,"getOpenFileName",side_effect=[(str(self.a),""),(str(self.b),"")]):
                    for key in self.paths:d.buttons[key].click()
                d.manual["ECU"].setText("TEST")
                d.buttons["check"].click()
                wait(d)
                self.assertTrue(d.buttons["copy"].isEnabled())
                with patch.object(QFileDialog,"getExistingDirectory",return_value=str(self.root)):
                    d.buttons["copy"].click()
                    wait(d)
                self.assertEqual(next(self.root.glob("KM-ECU-*/original.bin")).read_bytes(),b"abc")
                file=self.root/"test.json"
                with patch.object(QFileDialog,"getSaveFileName",return_value=(str(file),"")):
                    d.buttons["export"].click()
                    wait(d)
                self.assertEqual(json.loads(file.read_text())["manual_unverified"]["ECU"],"TEST")
                d.manual["SW"].setText("changed")
                self.assertFalse(d.buttons["export"].isEnabled())
                self.assertFalse(hasattr(d,"docs"))
                d.buttons["clear"].click()
                self.assertFalse(d.paths)
            except Exception as ex:errors.append(ex)
            finally:
                if d.task is not None:
                    d.pool.shutdown(wait=True)
                    d.finish()
                d.reject()
        # Cold Windows construction can dispatch timers before a modal exists.
        original=e.EcuFiles.exec
        seen=[]
        def execute(d):
            seen.append(True)
            QTimer.singleShot(50,lambda:interact(d))
            return original(d)
        with patch.object(e.EcuFiles,"exec",execute):
            win.ecu_files.click()
        self.assertEqual(seen,[True])
        if errors:raise errors[0]
        win.close()
