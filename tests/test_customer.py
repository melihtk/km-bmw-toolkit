import unittest
from unittest.mock import patch
from kmtoolkit import diagnosis as d
from kmtoolkit.desktop import Manager
from PySide6.QtWidgets import QApplication
import json

class Tests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.app=QApplication.instance() or QApplication([])
 def test_normal(self):
  w=Manager()
  w.show()
  self.app.processEvents()
  self.assertFalse(w.example.isVisible() or w.lab.isVisible())
  self.assertTrue(w.diagnosis.isVisible())
  with patch.object(d,'ports',return_value=[]),patch.object(d,'snapshot') as fn:
   dlg=d.Reader(w)
   dlg.confirm.setChecked(True)
   dlg.read.click()
   self.assertEqual(dlg.status.text(),'Nicht verbunden')
   self.assertFalse(dlg.read.isEnabled())
   fn.assert_not_called()
  w.close()
 def test_single(self):
  raw=dict(identity="ELM327 v1.5",caps="41 00 08 18 00 00")
  raw.update({"0105":"41 05 50","010C":"41 0C 0F A0","010D":"41 0D 00"})
  rows=d.decode(raw)
  self.assertIn("40 °C",rows[0])
  self.assertIn("1000 U/min",rows[1])
  self.assertIn("0 km/h",rows[2])
  for key,value in [("identity","???"),("caps","410000000000"),("0105","NO DATA"),("010C","410C0000\r410C0000"),("010D","410500")]:
   with self.assertRaises(ValueError): d.decode(dict(raw,**{key:value}))
 def test_no_scan(self):
  with patch.object(d,"ports",return_value=[]),patch.object(d.subprocess,"run") as run:
   with self.assertRaises(ValueError):d.snapshot("COM99","38400")
   run.assert_not_called()
 def test_inventory(self):
  unit=dict(series="TEST",address="T1",ecu="BODY",hardware="HW",software="SW",domain="comfort_alarm",lock_ack="off",source="fixture")
  opt=dict(unit,feature="lock_ack",comparison="on")
  def view(rows,options):
   return d.inventory(json.dumps(dict(schema="km.inventory/1",series="TEST",units=rows,options=options)))
  self.assertIn("Original off",view([unit],[opt])[-1])
  for field in ("software","hardware","series","ecu","address","domain","feature"):
   self.assertIn("Keine passende",view([unit],[dict(opt,**{field:"wrong"})])[-1])
  for key in ("DME","DDE","EGS"):
   self.assertIn("Keine passende",view([dict(unit,ecu=key)],[dict(opt,ecu=key)])[-1])
  with self.assertRaises(ValueError):view([unit,unit],[])
  with self.assertRaises(ValueError):view([unit],[opt,opt])
  with self.assertRaises(ValueError):d.inventory(b'{}'*1000000)
 def test_error_clear(self):
  with patch.object(d,"ports",return_value=["COM98"]),patch.object(d,"snapshot",side_effect=ValueError()):
   w=d.Reader(None)
   w.port.setCurrentIndex(1)
   w.rate.setCurrentIndex(1)
   w.confirm.setChecked(True)
   with patch.object(d,"snapshot",return_value="ELM327 v1.5"):w.probe.click()
   w.confirm.setChecked(True)
   w.read.click()
   self.assertFalse(w.confirm.isChecked())
   self.assertIn("Keine eindeutige",w.view.toPlainText())
   self.assertEqual(w.status.text(),"Nicht verbunden")
