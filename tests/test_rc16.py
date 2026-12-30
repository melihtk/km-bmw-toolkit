"""RC16 isolated inputs, never register a serial device or open a real profile."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PySide6.QtWidgets import QApplication,QFileDialog
from kmtoolkit import archive,records,diagnosis as d,reports as r,binary_view
from kmtoolkit.casebook import CaseBook,Snapshots
from kmtoolkit.workshop import Workshop,compare_pdf

ELM="ELM327 v2.2"


def fixture(value=15,t=0):
    return r.from_doc({"source":"private metadata","schema":"km.diagnostics/1",
        "measured_at":f"2026-01-02T00:00:{t:02d}Z",
        "readings":{"dpf_pressure":{"value":value,"unit":"mbar"},
                    "regeneration":{"value":"private status","unit":"status"},
                    "egr_faults":{"value":["P0401"],"unit":"codes"}}})


class Desktop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def test_adapter_binding(self):
        with patch.object(d,"ports",return_value=["COM99"]),patch.object(d.adapters,"invoke") as hw:
            with self.assertRaisesRegex(d.ReadFailure,"changed"):d.snapshot("COM99","38400")
            hw.assert_not_called()
            hw.return_value=json.dumps({"identity":"ELM327 v1.5"})
            with self.assertRaisesRegex(d.ReadFailure,"changed"):d.snapshot("COM99","38400",expected=ELM)
            self.assertEqual(hw.call_args.args[1]["KM_EXPECTED_ELM"],ELM)
            self.assertLess(d.READ.index("KM_EXPECTED_ELM"),d.READ.index("0100"))

    def test_two_confirmations_and_expiry(self):
        with patch.object(d,"ports",return_value=["COM99"]),patch.object(d,"snapshot",return_value=ELM) as read:
            w=d.Reader(None)
            self.addCleanup(w.close)
            w.port.setCurrentIndex(1)
            w.rate.setCurrentIndex(1)
            for box in (w.model,w.rate,w.protocol,w.port):
                self.assertIsNone(w.approved)
                w.confirm.setChecked(True)
                self.assertFalse(w.read.isEnabled())
                w.probe.click()
                self.assertEqual(w.approved,ELM)
                self.assertFalse(w.confirm.isChecked() or w.read.isEnabled())
                w.confirm.setChecked(True)
                self.assertTrue(w.read.isEnabled())
                box.setCurrentIndex(0 if box is w.port else box.currentIndex()+1)
            self.assertIsNone(w.approved)
            w.port.setCurrentIndex(1)
            w.confirm.setChecked(True)
            w.probe.click()
            w.confirm.setChecked(True)
            w.deadline=0
            w.read.click()
            self.assertIsNone(w.approved)
            self.assertTrue(all(call.args[2] for call in read.call_args_list))
            self.assertFalse(w.confirm.isChecked() or w.read.isEnabled())

    def test_discard_changed_reply(self):
        with patch.object(d,"ports",return_value=["COM99"]),patch.object(d,"snapshot",side_effect=[ELM,d.ReadFailure("changed")]) as read:
            w=d.Reader(None)
            self.addCleanup(w.close)
            w.port.setCurrentIndex(1)
            w.rate.setCurrentIndex(1)
            for btn in (w.probe,w.read):
                w.confirm.setChecked(True)
                btn.click()
            self.assertEqual(read.call_args.args[-1],ELM)
            self.assertFalse(w.approved or w.report or w.samples or w.read.isEnabled() or w.save.isEnabled())

    def test_navigation(self):
        from PySide6.QtCore import QTimer
        from kmtoolkit.desktop import Manager
        from kmtoolkit.home import Home
        seen=[]
        def inspect():
            dialog=self.app.activeModalWidget()
            try:
                if isinstance(dialog,Workshop):
                    seen.append("workshop")
                    dialog.input.setPlainText("P0401")
                    dialog.analyse.click()
                    QTimer.singleShot(60,inspect)
                    dialog.book.click()
                elif isinstance(dialog,CaseBook):
                    seen.append(("book",dialog.add.isEnabled(),dialog.pair.isEnabled()))
                elif isinstance(dialog,Snapshots):
                    seen.append(("restore",dialog.recover.isEnabled()))
            finally:
                if dialog:dialog.reject()
        with patch.object(records,"read",return_value=dict(cases={})),patch.object(archive,"available",return_value=[]),patch.object(d,"snapshot") as hw:
            h=Home(Manager())
            self.addCleanup(h.close)
            h.show()
            QTimer.singleShot(60,inspect)
            h.workshop.click()
            QTimer.singleShot(60,inspect)
            next(a for a in h.menu.actions() if "Daten sichern" in a.text()).trigger()
            hw.assert_not_called()
        self.assertEqual(seen,["workshop",("book",True,False),("restore",False)])

    def test_comparison(self):
        a,b=[r.from_doc(r.redacted(x)) for x in (fixture(),fixture(21,3))]
        rows=records.differences(a,b)
        self.assertIn("+6",[x[-1] for x in rows])
        self.assertTrue(compare_pdf(dict(a=dict(source="Import",report=a),b=dict(source="ISTA",report=b),
                                         comparison=rows)).startswith(b"%PDF-"))
        b["signals"][0]["unit"]="other"
        self.assertEqual(sum(row[-1]=="offen" for row in records.differences(a,b)),2)
        a,b=[r.parse("Adresse "+n+": Engine\nP0401") for n in ("01","02")]
        self.assertEqual(len(records.differences(a,b)),2)
        self.assertTrue(all("fehlt im Auszug" in row for row in records.differences(a,b)))


class Local(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        tmp=tempfile.TemporaryDirectory(prefix="KM Akte ä ")
        self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name).resolve()
        self.path=self.base/archive.CASES

    def add(self,value=15):
        return records.append(self.base,"323","",[fixture(value)],"Import")

    def test_book_and_exports(self):
        w=Workshop()
        self.addCleanup(w.close)
        for i in range(2):
            w.reset()
            w.display(fixture(15+i,i))
            b=CaseBook(w,self.base)
            self.addCleanup(b.close)
            if not i:b.number.setText("123456789")
            else:
                b.cases.setCurrentIndex(1)
                b.source.setCurrentText("ISTA")
            b.add.click()
            self.assertEqual(len(b.rows),i+1,b.status.text())
        self.assertEqual(b.grid.rowCount(),2)
        self.assertTrue(b.pair.isEnabled())
        for ext,widget in (("json",b.json),("pdf",b.pdf)):
            path=self.base/("report."+ext)
            with patch.object(QFileDialog,"getSaveFileName",return_value=(str(path),"")):
                widget.click()
                raw=path.read_bytes()
                widget.click()
                self.assertEqual(raw,path.read_bytes())
            if ext=="pdf":self.assertTrue(raw.startswith(b"%PDF"))
            else:
                self.assertNotIn(b"123456789",raw)
                self.assertNotIn(b"private",raw)
                self.assertEqual(json.loads(raw)["b"]["source"],"ISTA")
        b.pair.click()
        w.reset()
        w.display(b.chosen[0])
        w.append(b.chosen[1])
        self.assertEqual(len(w.plot.points),2)

    def test_duplicate_and_wrong_car(self):
        self.add()
        old=self.path.read_bytes()
        with self.assertRaises(ValueError):self.add()
        with self.assertRaises(ValueError):records.append(self.base,"323",next(iter(records.CARS-{""})),[fixture(18)],"Import")
        with self.assertRaises(ValueError):records.append(self.base,"customer","",[fixture()],"Import")
        self.assertEqual(self.path.read_bytes(),old)
        self.assertNotIn(b"private",old)

    def test_backup_restore_and_undo(self):
        self.add()
        db=binary_view.catalog(self.base/archive.REFS)
        report=self.base/"user.pdf"
        report.write_bytes(b"untouched")
        a=archive.capture(self.base)
        tag=archive.backup(self.base)
        self.add(19)
        b=archive.capture(self.base)
        undo=archive.restore(self.base,tag)
        self.assertEqual(archive.capture(self.base),a)
        archive.restore(self.base,undo)
        self.assertEqual(archive.capture(self.base),b)
        self.assertEqual(report.read_bytes(),b"untouched")
        self.assertTrue(db.exists())
        self.assertFalse((self.base/archive.BUCKET/tag/report.name).exists())

    def test_restore_guard(self):
        self.add()
        dialog=Snapshots(None,self.base)
        self.addCleanup(dialog.close)
        dialog.create.click()
        self.assertFalse(dialog.recover.isEnabled())
        self.add(17)
        dialog.confirm.click()
        self.assertTrue(dialog.recover.isEnabled())
        dialog.recover.click()
        self.assertFalse(dialog.recover.isEnabled())
        self.assertEqual(len(records.read(self.base)["cases"]["323"]["measurements"]),1)

    def test_rollback_on_write_error(self):
        self.add()
        db=binary_view.catalog(self.base/archive.REFS)
        tag=archive.backup(self.base)
        self.add(16)
        db.unlink()
        original=self.path.read_bytes()
        writer=archive.write
        def fail(p,data):
            if p==db:raise OSError("isolated write failure")
            writer(p,data)
        with patch.object(archive,"write",side_effect=fail),self.assertRaises(OSError):
            archive.restore(self.base,tag)
        self.assertEqual(original,self.path.read_bytes())
        self.assertFalse(db.exists())

    def test_tamper_and_busy(self):
        self.add()
        tag=archive.backup(self.base)
        (self.base/archive.BUCKET/tag/archive.CASES).write_bytes(self.path.read_bytes()+b" ")
        with self.assertRaises(ValueError):archive.restore(self.base,tag)
        with self.assertRaises(ValueError):archive.restore(self.base,"..")
        with archive.locked(self.base),self.assertRaises(ValueError):archive.backup(self.base)
        (self.base/(archive.REFS+"-wal")).touch()
        with self.assertRaises(ValueError):archive.backup(self.base)
