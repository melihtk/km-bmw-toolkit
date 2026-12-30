import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication,QFileDialog
from kmtoolkit import diagnosis as d
from kmtoolkit.desktop import Manager

SAMPLE=dict(identity="ATI\rELM327 v1.5",caps="0100\r41 00 00 18 00 00",
            **{"010C":"010C\r41 0C 0F A1","010D":"41 0D 00"})

class TestRC5(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def dialog(self):
        with patch.object(d,'ports',return_value=['COM98']):
            w=d.Reader(None)
        w.port.setCurrentIndex(1)
        w.rate.setCurrentIndex(1)
        w.confirm.setChecked(True)
        self.addCleanup(w.close)
        return w

    def test_readonly_start(self):
        w=Manager()
        w.show()
        seen=[]
        def inspect():
            dlg=self.app.activeModalWidget()
            if isinstance(dlg,d.Reader):
                seen.append((dlg.status.text(),dlg.save.isEnabled(),dlg.probe.isEnabled()))
                dlg.reject()
        with patch.object(d,'ports',return_value=[]),patch.object(d,'snapshot') as fn:
            QTimer.singleShot(50,inspect)
            w.diagnosis.click()
            fn.assert_not_called()
        self.assertEqual(seen,[('Nicht verbunden',False,False)])
        w.close()

    def test_port_refresh(self):
        w=self.dialog()
        with patch.object(d,'ports',return_value=[]),patch.object(d,'snapshot') as fn:
            w.refresh.click()
            self.assertFalse(w.read.isEnabled() or w.probe.isEnabled() or w.confirm.isChecked())
            fn.assert_not_called()
            self.assertIn('Kein serieller Port',w.view.toPlainText())

    def test_probe_only(self):
        w=self.dialog()
        with patch.object(d,'snapshot',return_value='ELM327 v1.5') as fn:
            w.probe.click()
            fn.assert_called_once_with("COM98","38400",True)
        self.assertFalse(w.save.isEnabled() or w.read.isEnabled())
        self.assertIn("Fahrzeug nicht abgefragt",w.view.toPlainText())
        self.assertLess(d.READ.index("KM_ONLY_ADAPTER"),d.READ.index("Read-Reply '0100'"))

    def verify_adapter(self,w):
        w.confirm.setChecked(True)
        with patch.object(d,'snapshot',return_value='ELM327 v1.5'):
            w.probe.click()
        w.confirm.setChecked(True)
        self.assertTrue(w.read.isEnabled())

    def test_export_and_failure(self):
        w=self.dialog()
        self.verify_adapter(w)
        with patch.object(d,"snapshot",return_value=d.measurement(SAMPLE)):
            w.read.click()
        self.assertTrue(w.save.isEnabled())
        with TemporaryDirectory() as root:
            path=Path(root)/'Messung ä.json'
            with patch.object(QFileDialog,'getSaveFileName',return_value=(str(path),'')):
                w.save.click()
                report=json.loads(path.read_text())
                self.assertEqual([s["value"] for s in report["sensors"]],[None,1000.25,0])
                self.assertFalse(report["vehicle_identified"])
                self.assertNotIn("COM98",path.read_text())
                path.write_text("old")
                w.save.click()
                self.assertEqual(path.read_text(),"old")
        for stage in d.ERRORS:
            if not w.approved:self.verify_adapter(w)
            with patch.object(d,'snapshot',side_effect=d.ReadFailure(stage)):
                w.confirm.setChecked(True)
                w.read.click()
            self.assertEqual(w.view.toPlainText(),d.ERRORS[stage])
            self.assertIsNone(w.report)
            self.assertFalse(w.save.isEnabled())
            self.assertFalse(w.confirm.isChecked())

    def test_invalid(self):
        for caps in ("41 00 00 00 00 00","41 00 00\r18 00 00","41 00 00 18 00 00\r41 00 00 18 00 00"):
            with self.assertRaises(ValueError): d.measurement(dict(SAMPLE,caps=caps))
        for rpm in ('NO DATA','41 0C 00','41 0D 00 00','41 0C 00 00\r41 0C 00 00'):
            with self.assertRaises(ValueError):d.measurement(dict(SAMPLE,**{'010C':rpm}))

    def test_timeout(self):
        w=self.dialog()
        self.verify_adapter(w)
        with patch.object(d,'snapshot',side_effect=d.subprocess.TimeoutExpired('test',19)):
            w.read.click()
        self.assertIn("Zeitüberschreitung",w.view.toPlainText())
        self.assertFalse(w.save.isEnabled())
        self.assertTrue(w.refresh.isEnabled())
