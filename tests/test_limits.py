from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from threading import get_ident
import os,time
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PySide6.QtWidgets import QApplication,QProgressDialog
from PySide6.QtCore import QTimer,Qt
from kmtoolkit import limits,tal_inventory as tal
from kmtoolkit.desktop import Manager,Scan
from test_tal_inventory import part,line

class GuardTests(TestCase):
 def test_depth(self):
  with self.assertRaisesRegex(ValueError,"tief"):
   tal.parse_tal_bytes(b"<tal>"+b"<x>"*10000+b"</x>"*10000+b"</tal>")
 def test_nodes(self):
  with self.assertRaisesRegex(ValueError,"Elemente"):
   tal.parse_tal_bytes(b"<tal>"+b"<x/>"*100000+b"</tal>")
 def test_refs(self):
  with self.assertRaisesRegex(ValueError,"Referenzen"):
   tal.parse_tal_bytes(("<tal>"+line(part()*4097)+"</tal>").encode())
 def test_width(self):
  with self.assertRaisesRegex(ValueError,"lang"):
   tal.parse_tal_bytes(b'<tal id="'+b'a'*1025+b'"/>')
 def test_files(self):
  with TemporaryDirectory() as t:
   root=Path(t)/"swe"
   sub=root/"ibad"
   sub.mkdir(parents=True)
   for x in range(4):(sub/str(x)).touch()
   for kind,n in (("CLASS_ENTRIES",2),("TOTAL_ENTRIES",3),("ROOT_ENTRIES",0)):
    with patch.object(limits,kind,n),self.assertRaisesRegex(ValueError,"Grenze"):
     tal._files_in_class(root,"IBAD")
 def test_plain(self):
  payload='<img src="file:///invalid"><b>xx</b>'
  self.assertNotIn("<img",limits.tooltip(payload))
  app=QApplication.instance() or QApplication([])
  w=Manager()
  for label in (w.detail,w.notice,w.files,w.empty,w.status):
   self.assertEqual(label.textFormat(),Qt.PlainText)
  w.close()
 def test_cancel(self):
  app=QApplication.instance() or QApplication([])
  w=Manager()
  w.paths["TAL"]=Path("unused")
  worker=[]
  def slow(self,paths,stop):
   limits.state.cancel=stop
   worker.append(get_ident())
   for i in range(200):
    limits.checkpoint()
    time.sleep(.005)
   raise RuntimeError("timeout")
  def cancel():
   dialog=w.findChild(QProgressDialog)
   dialog.canceled.emit()
  QTimer.singleShot(40,cancel)
  with patch.object(Scan,"scan",slow):w.reload()
  self.assertNotEqual(worker[0],get_ident())
  self.assertIn("abgebrochen",w.error)
  w.render()
  self.assertFalse(w.save.isEnabled())
  w.paths.clear()
  w.reload()
  self.assertEqual(w.error,"")
  w.close()

 def test_svt_depth(self):
  from kmtoolkit.headunit_evidence import parse_svt_bytes
  with self.assertRaisesRegex(ValueError,"tief"):
   parse_svt_bytes(b"<svt>"+b"<x>"*65+b"</x>"*65+b"</svt>")
