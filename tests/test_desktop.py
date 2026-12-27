import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from importlib.util import find_spec
if not find_spec("PySide6"):
    raise unittest.SkipTest("Desktop-Tests benötigen PySide6-Essentials")
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox
from kmtoolkit.desktop import Manager, FAMILIES, identify
from test_headunit_evidence import part, svt, ecu
from test_tal_inventory import tal, line, part as target


class DesktopTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.w = Manager(internal=True)
        self.w.show()
        self.addCleanup(self.w.close)
        self.xml = self.root / "synthetisch.xml"
        self.swe = self.root / "swe"
        (self.swe / "swfl").mkdir(parents=True)

    def load(self, key, path):
        with patch.object(QFileDialog, "getOpenFileName", return_value=(str(path), "")), \
             patch.object(QFileDialog, "getExistingDirectory", return_value=str(path)):
            self.w.inputs[key].click()
            self.app.processEvents()

    def head(self, key="HU_NBT2"):
        self.xml.write_text(svt(ecu(key, part("HWEL","FA000011",(1,1,6)) +
                                    part("BTLD","FA000022",(1,56,1)))), encoding="utf8")
        self.load("SVT", self.xml)

    def test_all_profiles(self):
        for i, key in enumerate(FAMILIES):
            self.head(key)
            self.assertEqual(self.w.nav.currentRow(), i)
            self.assertEqual(self.w.hmi.isEnabled(), key == "HU_NBT2")

    def test_evo(self):
        self.head()
        self.assertIn("FEHLT", self.w.status.text())
        self.w.hmi.setCurrentIndex(1)
        self.assertIn("v1.2.5 — NICHT PASSEND", self.w.body.toPlainText())
        if os.getenv("KM_CAPTURE"):
            self.w.grab().save(os.environ["KM_CAPTURE"])
        for index in (2,3):
            self.w.hmi.setCurrentIndex(index)
            self.assertIn("BESTEHENDEM CARPLAY", self.w.status.text())
        self.head()
        self.assertEqual(self.w.hmi.currentIndex(), 0)

    def test_no_forced_mapping(self):
        self.head()
        self.w.nav.setCurrentRow(0)
        self.assertIn("Abweichendes",self.w.status.text())
        self.assertEqual(self.w.hu.base_variant, "HU_NBT2")
        self.assertFalse(self.w.hmi.isEnabled())

    def test_invalidated(self):
        self.head()
        self.xml.write_text("<svt>")
        self.w.check.click()
        self.assertIsNone(self.w.hu)
        self.assertNotIn("HWEL", self.w.body.toPlainText())
        self.assertIn("nicht auswertbar", self.w.status.text())

    def test_tal(self):
        self.head()
        path = self.root / "tal.xml"
        path.write_text(tal(line(target(), base="HU_CIC")))
        self.load("TAL", path)
        self.assertIn("Dateistatus offen",self.w.inventory)
        self.load("SWE", self.swe)
        self.assertIn("FEHLT 2",self.w.inventory)
        self.assertIn("HU_CIC",self.w.inventory)
        self.assertIn("NICHT eindeutig", self.w.inventory)
        self.assertEqual(self.w.hu.base_variant, "HU_NBT2")
        (self.swe/"swfl"/"swfl_1234abcd.bin.001_002_003").touch()
        self.w.check.click()
        self.assertIn("FEHLT 1",self.w.inventory)
        self.w.reset.click()
        self.assertFalse(self.w.save.isEnabled())

    def test_report(self):
        self.head()
        path = self.root / "report.txt"
        with patch.object(QFileDialog,"getSaveFileName",return_value=(str(path),"")), \
             patch.object(QMessageBox,"warning") as warn:
            self.w.save.click()
            self.assertIn("HU_NBT2",path.read_text(encoding="utf-8-sig"))
            self.w.save.click()
            warn.assert_called_once()
            self.load("SWE",self.swe)
            self.assertIsNone(self.w.exported)

    def test_hash_unknown(self):
        self.xml.write_text("other")
        self.assertIn("Kein Treffer",identify(self.xml))

    def test_record_per_family(self):
        for key in FAMILIES:
            with self.subTest(key=key):
                self.head(key)
                self.assertEqual(self.w.record["svt"]["headunit"]["base_variant"], key)
                self.assertIsNone(self.w.record["live_check"])
                self.assertFalse(self.w.record["compatibility_verified"])
                self.assertFalse(self.w.record["vehicle_assignment_verified"])
                self.assertFalse(any(x["vehicle_installable"] for x in self.w.record["svt"]["references"]))

    def test_json_snapshot(self):
        import hashlib, json
        self.head()
        self.w.hmi.setCurrentIndex(1)
        self.w.istep.setText("F020-16-03-504")
        self.w.software.setText("NBTevo_A00001B")
        path = self.root / "report.json"
        with patch.object(QFileDialog,"getSaveFileName", return_value=(str(path),"")):
            self.w.json_save.click()
        record = json.loads(path.read_text(encoding="utf8"))
        self.assertEqual(record["istep_manual"], "F020-16-03-504")
        self.assertEqual(record["svt"]["observed_software_user_input"],"NBTEVO_A00001B")
        self.assertEqual(record["sources"]["SVT"]["sha256"],hashlib.sha256(self.xml.read_bytes()).hexdigest())
        self.assertEqual(record["svt"]["references"][-1]["status"], "F31-HWEL NICHT IM IMPORT")
        self.assertEqual(record["svt"]["references"][2]["status"], "NICHT PASSEND")

    def test_changed_source_resets_observations(self):
        self.head()
        self.w.hmi.setCurrentIndex(2)
        self.w.istep.setText("F020-16-03-504")
        self.xml.write_bytes(self.xml.read_bytes()+b" ")
        self.w.check.click()
        self.assertEqual(self.w.hmi.currentIndex(),0)
        self.assertFalse(self.w.istep.text())

    def test_manual_format(self):
        self.head()
        self.w.istep.setText("F020-15-19-000")
        self.assertFalse(self.w.json_save.isEnabled())
        self.w.istep.clear()
        self.w.software.setText("ID6")
        self.assertFalse(self.w.save.isEnabled())
        self.w.software.clear()
        self.assertTrue(self.w.save.isEnabled())

    def test_no_inventory_guess(self):
        path = self.root / "tal.xml"
        path.write_text(tal(line(target(),base="HU_NBT2")))
        self.load("TAL",path)
        self.assertIsNone(self.w.record["tal"]["file_status"])
        self.load("SWE",self.swe)
        self.assertEqual(len(self.w.record["tal"]["missing_names"]),2)
        path.write_text("<wrong/>")
        self.w.check.click()
        self.assertIn("error",self.w.record["tal"])
        self.assertNotIn("missing_names",self.w.record["tal"])

    def test_swe_protected(self):
        self.head()
        self.load("SWE",self.swe)
        path = self.swe / "report.json"
        with patch.object(QFileDialog,"getSaveFileName",return_value=(str(path),"")), patch.object(QMessageBox,"warning") as warn:
            self.w.json_save.click()
            warn.assert_called_once()
        self.assertFalse(path.exists())

    def test_real_start(self):
        import subprocess, sys
        for args, marker in [(["doctor"],"6.8.3"),(["desktop","--smoke-test"],"GUI smoke: OK 7")]:
            proc = subprocess.run([sys.executable,"-m","kmtoolkit",*args],capture_output=True, timeout=30)
            self.assertEqual(proc.returncode,0,proc.stderr)
            self.assertIn(marker.encode(),proc.stdout)

    def test_log_to_json_and_refresh(self):
        import json, hashlib
        log = self.root/"synthetisch.log"
        log.write_bytes(b"line 1\n[SWFL-1234ABCD-001.002.003]")
        other = self.swe/"swfl"/"swfl_1234abcd.bin.001_002_004"
        other.write_bytes(b"test")
        self.load("Log",log)
        self.assertIsNone(self.w.record["swe_comparison"]["missing_names"])
        self.load("SWE",self.swe)
        self.assertIn("Log Z. 2",self.w.body.toPlainText())
        self.assertIn("kein Ersatz",self.w.body.toPlainText())
        path = self.root/"result.json"
        with patch.object(QFileDialog,"getSaveFileName",return_value=(str(path),"")):
            self.w.json_save.click()
        record = json.loads(path.read_text())
        self.assertEqual(record["sources"]["Log"]["sha256"],hashlib.sha256(log.read_bytes()).hexdigest())
        self.assertEqual(record["swe_comparison"]["counts"],{"FEHLT":2})
        self.assertEqual(other.read_bytes(),b"test")
        log.write_text("no ids")
        self.w.check.click()
        self.assertIsNone(self.w.record["swe_comparison"]["missing_names"])
        self.assertNotIn("1234abcd",self.w.body.toPlainText())
        self.w.reset.click()
        self.assertIsNone(self.w.record["swe_comparison"])

    def test_svt_swe_without_tal(self):
        self.head()
        self.load("SWE",self.swe)
        q = self.w.record["swe_comparison"]
        self.assertEqual(q["source_counts"],{"SVT":{"FEHLT":2}})
        self.assertEqual(self.w.record["tal"],None)
        self.assertNotIn("CAFD",str(q["files"]))

    def test_ibad_search_list_gui_exports(self):
        import json
        from test_ibad import LIST, DIGEST, NAME, ALT
        self.load("Log",LIST)
        self.assertEqual(self.w.record["swe_comparison"]["counts"],{"OFFEN":15})
        folder = self.swe/"ibad"
        folder.mkdir()
        (folder/ALT).write_bytes(b"x")
        self.load("SWE",self.swe)
        self.w.check.click()
        for suffix,button in [("json",self.w.json_save),("txt",self.w.save)]:
            out = self.root/("bericht."+suffix)
            with patch.object(QFileDialog,"getSaveFileName",return_value=(str(out),"")):
                button.click()
            text = out.read_text(encoding="utf-8-sig")
            self.assertIn(NAME,text)
            self.assertIn(ALT,text)
            self.assertIn(DIGEST,text)
            if suffix=="json":
                result = json.loads(text)
                self.assertFalse(result["compatibility_verified"])
                self.assertIsNone(result["live_check"])
                self.assertIsNone(result["tal"])
                self.assertEqual(set(result["swe_comparison"]["missing_names"]),set(LIST.read_text().splitlines()))
                self.assertEqual(len(result["swe_comparison"]["files"]),15)
            else:
                self.assertIn("Log Z. 2",text)
                self.assertIn("kein Ersatz",text)

    def test_cic_manual_fields_require_cic(self):
        self.head()
        self.w.nav.setCurrentRow(list(FAMILIES).index("HU_CIC"))
        self.assertNotIn("cic_reference", self.w.record)
        self.assertFalse(self.w.cic_variant.isVisible())
        self.head("HU_CIC")
        self.assertTrue(self.w.cic_variant.isVisible())
        self.assertIn("Offen", self.w.record["cic_reference"]["carplay"])
        self.w.cic_variant.setCurrentText("MID")
        self.w.cic_version.setCurrentText("C1A")
        for key in ("android_auto", "carplay"):
            self.assertIn("Ausgeschlossen", self.w.record["cic_reference"][key])
        self.head("HU_NBT2")
        self.assertNotIn("cic_reference", self.w.record)
        self.assertEqual(self.w.cic_variant.currentIndex(), 0)
        self.assertEqual(self.w.cic_version.currentIndex(), 0)

    def test_cic_independent_filters_and_exports(self):
        import json
        self.head("HU_CIC")
        self.w.cic_variant.setCurrentText("HIGH")
        for version in ("Andere", "C1A", "C16A"):
            self.w.cic_version.setCurrentText(version)
            result = self.w.record["cic_reference"]
            self.assertIn("Außerhalb" if version == "Andere" else "dokumentiert", result["android_auto"])
            self.assertIn("Offen", result["carplay"])
            self.assertFalse(result["compatibility_verified"])
        for kind, button in (("txt", self.w.save), ("json", self.w.json_save)):
            dest = self.root / ("cic." + kind)
            with patch.object(QFileDialog, "getSaveFileName", return_value=(str(dest), "")):
                button.click()
            data = dest.read_text(encoding="utf-8-sig")
            self.assertIn("C16A", data)
            self.assertIn("supported-hmimain-builds", data)
            if kind == "json":
                self.assertEqual(json.loads(data)["cic_reference"], result)

    def test_e92_local_lab_launcher(self):
        with patch("tempfile.mkdtemp", return_value=str(self.root)), \
             patch("kmtoolkit.desktop.QDesktopServices.openUrl", return_value=True) as launch:
            self.w.lab.click()
        url = launch.call_args.args[0]
        self.assertTrue(url.isLocalFile())
        self.assertEqual(url.fragment(), "e92")
        self.assertIn("km.e92-335d-m57-2007/1", Path(url.toLocalFile()).read_text(encoding="utf8"))

    def test_update_explicit_and_offline(self):
        with patch("kmtoolkit.releases.latest",side_effect=OSError()), patch.object(QMessageBox,"question",return_value=QMessageBox.No), patch.object(QMessageBox,"warning") as warning:
            self.w.update_check.click()
            warning.assert_not_called()
            with patch.object(QMessageBox,"question",return_value=QMessageBox.Yes):
                self.w.update_check.click()
                warning.assert_called_once()
                self.assertTrue(self.w.update_check.isEnabled())
