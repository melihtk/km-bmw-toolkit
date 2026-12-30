import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication,QFileDialog
from PySide6.QtTest import QTest
from kmtoolkit import ecu_files as ef,diagnosis as dg,binary_view
from kmtoolkit.desktop import Manager
from kmtoolkit.home import Home
from kmtoolkit.catalog import REFERENCE,from_report

class CatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.a=self.root/"test.bin"
        self.a.write_bytes(b"KM TEST EDC17C50")
        self.paths={"original":self.a}
        self.empty=dict(ECU="",HW="",SW="")

    def home(self):
        h=Home(Manager())
        h.source.setCurrentIndex(0)  # ECU catalogue
        h.show()
        self.app.processEvents()
        self.addCleanup(h.close)
        return h

    def test_filters(self):
        h=self.home()
        for name,v in zip(h.filters,["Pkw","BMW","F22","220d xDrive","B47"]):
            h.filters[name].setCurrentText(v)
        self.assertEqual(len(h.rows),3)
        h.table.selectRow(0)
        self.assertTrue(h.actions["compare"].isVisible())
        h.table.selectRow(1)
        self.assertTrue(h.actions["advanced"].isVisible())
        self.assertFalse(h.actions["compare"].isVisible())
        h.group.setCurrentText("Motor")
        self.assertIsNone(h.chosen)
        h.search.setText("M57")
        self.assertEqual(h.table.rowCount(),0)
        self.assertTrue(all(b.isHidden() for b in h.actions.values()))
        h.reset.click()
        for q,kind in [("Bosch M57","EDC16CP35"),("egs","EGS"),("EDC17C50","EDC17C50")]:
            h.search.setText(q)
            self.assertEqual({r.kind for r in h.rows},{kind})
        h.resize(855,600)
        self.app.processEvents()
        self.assertTrue(h.table.isColumnHidden(4))
        h.resize(1220,780)
        self.app.processEvents()
        self.assertFalse(h.table.isColumnHidden(4))

    def test_inventory(self):
        h=self.home()
        u=dict(series="Test",address="A",ecu="TEST",hardware="H",software="S",source="fixture",category="Kombi",supplier="Beispiel")
        data=dict(schema="km.inventory/1",series="Test",brand="TEST",units=[u])
        self.a.write_text(json.dumps(data))
        with patch.object(QFileDialog,"getOpenFileName",return_value=(str(self.a),"")):
            h.importer.click()
            h.table.selectRow(0)
            self.assertTrue(h.chosen.imported)
            self.assertEqual(h.chosen.category,"Kombi")
            self.assertTrue(h.actions["coding"].isVisible())
            self.assertFalse(h.actions["ecu"].isVisible())
            self.a.write_text("{}")
            h.importer.click()
            self.assertIsNone(h.raw)
            self.assertIsNone(h.chosen)
            self.assertIn("fehlgeschlagen",h.count.text())
        with self.assertRaises(ValueError):from_report(json.dumps(dict(data,brand="a\nb")).encode())

    def test_no_port_or_binding(self):
        h=self.home()
        h.table.selectRow(0)
        seen=[]
        def close():
            w=self.app.activeModalWidget()
            seen.append((w.read.isEnabled(),w.service.currentData(),w.report))
            w.reject()
        with patch.object(dg,"ports",return_value=[]),patch.object(dg,"snapshot") as fn:
            QTimer.singleShot(40,close)
            h.menu.actions()[2].trigger()
            fn.assert_not_called()
        self.assertEqual(seen,[(False,"03",None)])
        self.assertIsNone(h.raw)
        self.assertIn("Nicht verbunden" if h.width()>950 else "Offline",h.connection.text())

    def test_disconnect(self):
        with patch.object(dg,"ports",return_value=["COM93"]):
            d=dg.Reader(None)
            d.port.setCurrentIndex(1)
            d.rate.setCurrentIndex(1)
            d.confirm.click()
            self.assertFalse(d.read.isEnabled())
            with patch.object(dg,"snapshot",return_value="ELM327 v1.5"):
                d.probe.click()
            self.assertFalse(d.confirm.isChecked())
            d.confirm.click()
            with patch.object(dg,"snapshot",return_value=dg.measurement(dict(identity="ELM327 v1.5",caps="410008000000",**{"0105":"410550"}))):
                d.read.click()
            self.assertIsNotNone(d.report)
        with patch.object(dg,"ports",return_value=[]):d.refresh.click()
        self.assertIsNone(d.report)
        self.assertIsNone(d.approved)
        self.assertFalse(d.samples or d.history or d.read.isEnabled())
        self.assertFalse(d.save.isEnabled())
        self.assertNotIn("40 °C",d.view.toPlainText())
        d.close()

    def test_pick_and_export(self):
        h=self.home()
        h.table.selectRow(0)
        data=[]
        def close():
            d=self.app.activeModalWidget()
            if d.task is not None:
                QTimer.singleShot(20,close)
                return
            data.append(d.report)
            d.reject()
        with patch.object(QFileDialog,"getOpenFileName",return_value=(str(self.a),"")):
            for b in (h.actions["ecu"],h.open_original):
                QTimer.singleShot(60,close)
                b.click()
        self.assertFalse(data[0]["catalog_selection"]["verified"])
        self.assertIsNone(data[0]["type_label_match"])
        self.assertNotIn("catalog_selection",data[1])
        self.assertFalse(any(data[0]["manual_unverified"].values()))
        dest=self.root/"saved.json"
        ef.save(self.paths,self.empty,data[0],dest,False)
        self.assertFalse(json.loads(dest.read_text())["compatibility_verified"])

    def test_signatures(self):
        for value,hint in [(b"KM EDC17C50","Unbekannt"),(b":00000001FF\r\n","Intel HEX"),(b":00000001FE","Unbekannt"),(b"S9030000FC","S-Record"),(b"PK\x03\x04","ZIP")]:
            self.a.write_bytes(value)
            r=ef.inspect(self.paths,self.empty)
            self.assertTrue(r["file_hints"]["original"].startswith(hint))
            self.assertIsNone(r["local_references"]["original"])

    def test_reference(self):
        db=self.root/"test.db"
        binary_view.register(db,ef.digest(self.a)[0],dict(ECU="TEST",HW="H",SW="S"),"fixture")
        for key,match in [("TEST",True),("EDC17C50",False)]:
            r=ef.bind(ef.inspect(self.paths,self.empty,db),{"type":key})
            self.assertIs(r["type_label_match"],match)
            self.assertFalse(r["compatibility_verified"])
        self.a.write_bytes(b"KM TEST EDC17C51")
        self.assertIsNone(ef.inspect(self.paths,self.empty,db)["local_references"]["original"])

    def test_backup(self):
        folder=ef.save(self.paths,self.empty,ef.inspect(self.paths,self.empty),self.root,True)
        d=ef.EcuFiles(None)
        d.dbpath=self.root/"refs.db"
        for altered in (False,True):
            if altered:(folder/"original.bin").write_bytes(b"KM TEST EDC17C51")
            d.open_backup(folder)
            for _ in range(150):
                if d.task is None:break
                QTest.qWait(25)
            self.assertEqual(d.report is None,altered)
            self.assertEqual(d.buttons["export"].isEnabled(),not altered)
            self.assertEqual(bool(d.paths),not altered)
        (folder/"report.json").write_text('{"schema":"km.ecu.files/2","measured":{"../evil":{}}}')
        d.open_backup(folder)
        self.assertIsNone(d.report)
        d.close()

    def test_diagnostics_import(self):
        from PySide6.QtWidgets import QPlainTextEdit
        h=self.home()
        seen=[]
        def capture():
            d=self.app.activeModalWidget()
            seen.append(d.findChild(QPlainTextEdit).toPlainText())
            d.close()
        with patch.object(QFileDialog,"getOpenFileName",return_value=(str(self.a),"")):
            for unit in ("mbar","bar"):
                self.a.write_text(json.dumps(dict(schema="km.diagnostics/1",source="fixture",measured_at="test",
                    readings={"dpf_pressure":dict(value=15,unit=unit)})))
                QTimer.singleShot(50,capture)
                h.diagnostics()
        self.assertIn("15 mbar",seen[0])
        self.assertIn("SCR   ·   nicht im Bericht",seen[0])
        self.assertIn("Ungültig",seen[1])
        self.assertNotIn("15 mbar",seen[1])
