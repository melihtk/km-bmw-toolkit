"""Exercise the actual widgets with Qt events and an offline list."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from importlib.util import find_spec

os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
if not find_spec("PySide6"):
    raise unittest.SkipTest("Requires Desktop Qt")
from PySide6.QtCore import Qt, QSettings, QAbstractAnimation
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog
from kmtoolkit.desktop import Manager

class CockpitTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir=Path(tmp.name)
        self.pref=QSettings(str(self.dir/'settings.ini'),QSettings.Format.IniFormat)
        m=patch("kmtoolkit.desktop.QSettings",return_value=self.pref)
        m.start()
        self.addCleanup(m.stop)
        self.w=Manager(internal=True)
        self.w.resize(1120,760)
        self.w.show()
        self.addCleanup(self.w.close)
        QTest.qWait(25)

    def click(self,widget):
        QTest.mouseClick(widget,Qt.MouseButton.LeftButton)
        QApplication.processEvents()

    def profile(self,index):
        nav=self.w.nav
        QTest.mouseClick(nav.viewport(),Qt.MouseButton.LeftButton,
                         pos=nav.visualItemRect(nav.item(index)).center())

    def test_animation_moves_and_stops(self):
        w=self.w
        pos=w.nav.marker.y()
        self.profile(4)
        QTest.qWait(55)
        self.assertGreater(w.nav.marker.y(),pos)
        self.assertTrue(0<w.car.phase<1)
        QTest.qWait(480)
        self.assertEqual(w.car.phase,1)
        self.assertEqual(w.nav.slide.state(),QAbstractAnimation.State.Stopped)
        self.assertEqual(w.car.anim.state(),QAbstractAnimation.State.Stopped)
        self.assertEqual(w.title.text(),"CIC")
        self.assertIsNone(w.record["live_check"])

    def test_motion_preference(self):
        w=self.w
        self.click(w.reduce)
        self.profile(3)
        self.assertTrue(self.pref.value("reduceMotion",False,type=bool))
        self.assertEqual(w.nav.slide.state(),QAbstractAnimation.State.Stopped)
        self.assertEqual(w.car.anim.state(),QAbstractAnimation.State.Stopped)
        w.inputs["Log"].animate(1.)
        self.assertEqual(w.inputs["Log"].amount,1.)
        self.assertEqual(w.inputs["Log"].anim.state(),QAbstractAnimation.State.Stopped)

    def test_real_search_and_unfiltered_export(self):
        w=self.w
        self.click(w.example)
        self.assertEqual(w.model.rowCount(),15)
        self.assertTrue(w.numbers["FEHLT"].text().startswith("—"))
        QTest.keyClicks(w.search,"ibad")
        self.assertEqual(w.model.rowCount(),4)
        self.assertIn("IBAD",w.detail.text())
        self.assertIn("kein bestätigter Bedarf",w.note.text())
        out=self.dir/"result.json"
        with patch.object(QFileDialog,"getSaveFileName",return_value=(str(out),"")):
            self.click(w.json_save)
        data=json.loads(out.read_text())
        self.assertEqual(len(data["swe_comparison"]["files"]),15)
        self.assertIn("list_provenance",data)
        self.assertIsNone(data["swe_comparison"]["missing_names"])
        self.assertFalse(data["compatibility_verified"])

    def test_filter_clear_and_report(self):
        w=self.w
        self.click(w.example)
        w.filter.setCurrentIndex(1)
        self.assertEqual(w.model.rowCount(),0)
        self.assertTrue(w.empty.isVisible())
        w.filter.setCurrentIndex(2)
        self.assertEqual(w.model.rowCount(),15)
        w.tabs.setCurrentIndex(1)
        self.assertIn("ibad_fa000001",w.body.toPlainText())
        self.click(w.reset)
        self.assertEqual(w.model.rowCount(),0)
        self.assertTrue(w.example.isVisible())
        self.assertFalse(w.json_save.isEnabled())

    def test_all_profiles_and_compact_layout(self):
        w=self.w
        w.resize(1024,650)
        self.click(w.example)
        for i in range(7):
            w.nav.setCurrentRow(i)
            self.assertIsNone(w.hu)
            self.assertEqual(w.model.rowCount(),15)
            self.assertFalse(w.hmi.isEnabled())
        QTest.qWait(35)
        self.assertGreater(w.table.width(),640)
        self.assertGreater(w.table.columnWidth(0),245)
        self.assertTrue(all(b.width()>140 for b in w.inputs.values()))
