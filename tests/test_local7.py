import json, sqlite3, tempfile, time, unittest
from pathlib import Path
from unittest.mock import patch
from PySide6.QtCore import QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog
from kmtoolkit import binary_view as b, ecu_files as e, case_file as c
from kmtoolkit.desktop import Manager


class Local7(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.a=self.root/"source.bin"
        self.x=self.root/"second.bin"
        self.db=self.root/"local.sqlite3"
        self.a.write_bytes(b"abcde")
        self.x.write_bytes(b"axcdxy")
        self.paths={"original":self.a,"comparison":self.x}
        self.m={"ECU":"TEST","HW":"H","SW":"S"}
        self.r=e.inspect(self.paths,self.m)
        self.ref=self.r["measured"]["original"]

    def test_windows_changed_before_open(self):
        time.sleep(.025)
        self.a.write_bytes(b"12345")
        self.assertEqual(e.digest(self.a)[0]["bytes"],5)
        with self.assertRaises(ValueError):b.inspect_page(self.a,self.ref)

    def test_hex(self):
        page,hits,more=b.inspect_page(self.a,self.ref,1,b.pattern("62 63","Hex"))
        self.assertEqual(hits,[1])
        self.assertFalse(more)
        self.assertIn("00000001",page)
        self.assertIn("bcde",page)
        for needle in ("ZZ","0","11"*65):
            with self.assertRaises(ValueError):b.pattern(needle,"Hex")
        with self.assertRaises(ValueError):b.inspect_page(self.a,self.ref,5)

    def test_overlap(self):
        self.a.write_bytes(b"x"*(b.CHUNK-1)+b"ABABA")
        page,hits,_=b.inspect_page(self.a,e.digest(self.a)[0],0,b.pattern("ABA","ASCII"))
        self.assertEqual(hits,[b.CHUNK-1,b.CHUNK+1])
        self.assertEqual(len(page.splitlines()),16)
        self.assertTrue(b.inspect_page(self.a,e.digest(self.a)[0],0,b"x")[2])

    def test_ranges(self):
        d=self.r["byte_comparison"]
        self.assertEqual(d["ranges"],[dict(start=1,end_exclusive=2),dict(start=4,end_exclusive=5)])
        self.assertEqual((d["different_bytes"],d["equal_bytes"],d["tail"]["only_in"]),(3,3,"comparison"))
        self.x.write_bytes(b"abcde")
        self.assertEqual(e.inspect(self.paths,self.m)["byte_comparison"]["different_bytes"],0)
        self.x.write_bytes(b"a")
        self.assertEqual(e.inspect(self.paths,self.m)["byte_comparison"]["tail"]["only_in"],"original")

    def test_long(self):
        self.a.write_bytes(bytes(b.CHUNK+20))
        self.x.write_bytes(b"\x01"*(b.CHUNK+20))
        self.assertEqual(e.inspect(self.paths,self.m)["byte_comparison"]["ranges"],[dict(start=0,end_exclusive=b.CHUNK+20)])
        self.x.write_bytes(b"\x01\x00"*((b.CHUNK+20)//2))
        d=e.inspect(self.paths,self.m)["byte_comparison"]
        self.assertTrue(d["ranges_truncated"])
        self.assertEqual(d["changed_in_common"],(b.CHUNK+20)//2)
        self.assertEqual(len(d["ranges"]),128)

    def test_database(self):
        self.assertIsNone(b.lookup(self.db,self.ref,self.m))
        b.register(self.db,self.ref,self.m,"test report")
        with self.assertRaises(ValueError):b.register(self.db,self.ref,self.m,"other")
        self.assertTrue(b.lookup(self.db,self.ref,self.m)["manual_match"])
        self.assertFalse(b.lookup(self.db,self.ref,dict(self.m,SW="s"))["manual_match"])
        self.assertIsNone(b.lookup(self.db,self.ref,dict(self.m,SW=""))["manual_match"])
        self.assertIsNone(b.lookup(self.db,self.r["measured"]["comparison"],self.m))
        db=sqlite3.connect(self.db)
        db.execute("PRAGMA user_version=2")
        db.close()
        with self.assertRaises(ValueError):b.catalog(self.db)

    def test_diagnostics(self):
        p=self.root/"test.json"
        data=dict(schema="km.diagnostics/1",source="test",measured_at="test",
            readings={"dpf_pressure":dict(unit="mbar",value=1)})
        p.write_text(json.dumps(data))
        self.assertEqual(c.diagnostics(p)["readings"],data["readings"])
        for bad in [dict(unit="bar",value=2),dict(unit="mbar",value=True),dict(unit="mbar",value=float("nan"))]:
            data["readings"]["dpf_pressure"]=bad
            p.write_text(json.dumps(data))
            with self.assertRaises(ValueError):c.diagnostics(p)
        p.write_text('{"duplicate":1,"duplicate":2}')
        with self.assertRaises(ValueError):c.diagnostics(p)

    def test_case(self):
        f=dict.fromkeys(c.FIELDS,"")
        f.update(original_source="a",comparison_source="b")
        with self.assertRaises(ValueError):c.build(self.m,f,"Motor",c.STATES[-1],None)
        f.update(power_before="105,5")
        with self.assertRaises(ValueError):c.build(self.m,f,"Motor","Offen",None)
        f.update(power_after="106",measurement_source="test")
        self.assertEqual(c.build(self.m,f,"Motor","Offen",None)["measurements"]["power"]["before"],105.5)

    def test_flow(self):
        app=QApplication.instance() or QApplication([])
        win=Manager()
        win.show()
        errors=[]
        def wait(d):
            for _ in range(600):
                if d.task is None:return
                QTest.qWait(15)
            self.fail("timeout")
        def edit():
            dlg=app.activeModalWidget()
            try:
                dlg.kind.setCurrentIndex(1)
                for name,v in dict(original_source="A",comparison_source="B",torque_before="20",torque_after="21",measurement_source="test").items():
                    dlg.fields[name].setText(v)
                p=self.root/"diag.json"
                p.write_text(json.dumps(dict(schema="km.diagnostics/1",source="test",measured_at="test",
                    readings=dict(scr_faults=dict(unit="codes",value=["TEST"])))))
                with patch.object(QFileDialog,"getOpenFileName",return_value=(str(p),"")):
                    dlg.load.click()
                dlg.commit()
                self.assertTrue(dlg.record)
            except Exception as ex:
                errors.append(ex)
                dlg.reject()
        def use():
            d=app.activeModalWidget()
            d.dbpath=self.db
            try:
                with patch.object(QFileDialog,"getOpenFileName",side_effect=[(str(p),"") for p in (self.a,self.x)]):
                    d.buttons["original"].click()
                    d.buttons["comparison"].click()
                for key,v in self.m.items():d.manual[key].setText(v)
                d.buttons["check"].click()
                wait(d)
                d.source.setText("fixture")
                d.add.click()
                wait(d)
                self.assertTrue(d.report["local_references"]["original"]["manual_match"])
                d.query.setText("61")
                d.show_page.click()
                wait(d)
                self.assertIn("Treffer",d.output.toPlainText())
                d.summary.click()
                QTimer.singleShot(50,edit)
                d.buttons["case"].click()
                p=self.root/"case.json"
                with patch.object(QFileDialog,"getSaveFileName",return_value=(str(p),"")):
                    d.buttons["export"].click()
                    wait(d)
                result=json.loads(p.read_bytes())
                self.assertEqual(result["case"]["controller"],"Getriebe / TCU")
                self.assertEqual(result["case"]["diagnosis"]["origin"],"import_unverified_not_live")
                self.assertFalse(result["case"]["release_verified"])
                self.assertEqual(self.a.read_bytes(),b"abcde")
                self.assertEqual(self.x.read_bytes(),b"axcdxy")
            except Exception as ex:errors.append(ex)
            finally:d.reject()
        QTimer.singleShot(50,use)
        win.ecu_files.click()
        win.close()
        if errors:raise errors[0]

