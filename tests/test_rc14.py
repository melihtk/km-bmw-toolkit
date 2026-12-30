"""Use only local source and fixtures. Do not start a browser or touch a vehicle."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import unittest
from unittest.mock import patch

from PySide6.QtWidgets import QApplication
from kmtoolkit import vehicles, workshop, hu_package
from kmtoolkit.home import Home
from kmtoolkit.desktop import Manager
from kmtoolkit.releases import VERSION


class Workshop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_artifact(self):
        raw = workshop.path().read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), workshop.DASHBOARD_HASH)
        text = raw.decode("utf-8")
        self.assertIn(VERSION, text)
        self.assertIn("connect-src 'none'", text)
        self.assertNotIn("<script src", text)
        self.assertIn("Copyright (c) 2026 lifeofcapo", text)
        index = json.loads(text.split("const vehicles=", 1)[1].split(";\n", 1)[0])
        supplied = {(brand, model, series, str(first), str(last or ""))
                    for brand, group in index.items() for model, series, first, last in group}
        self.assertEqual(supplied, {(m.brand, m.model, m.series, m.since, m.until) for m in vehicles.MODELS})

    def test_open_via_home(self):
        h = Home(Manager())
        self.addCleanup(h.close)
        h.show()
        self.app.processEvents()
        with patch.object(workshop.QDesktopServices, "openUrl", return_value=True) as start:
            h.workshop.click()
            start.assert_called_once()
            opened = start.call_args.args[0]
            self.assertTrue(opened.isLocalFile())
            self.assertEqual(Path(opened.toLocalFile()), workshop.path())
            self.assertIn("extern", h.method_label.text())
            h.reading = True
            h.workshop.click()
            start.assert_called_once()
            self.assertIn("abschließen", h.method_label.text())

    def test_public_index_only(self):
        item = next(v for v in vehicles.MODELS if v.model == "Scirocco")
        with patch.object(workshop.QDesktopServices, "openUrl", return_value=True) as start:
            self.assertTrue(workshop.launch(item))
            self.assertEqual(start.call_args.args[0].fragment(), "km-" + str(vehicles.MODELS.index(item)))
            self.assertTrue(workshop.launch(vehicles.manual("Make", "Private")))
            self.assertFalse(start.call_args.args[0].hasFragment())

    def test_adapter_routes(self):
        from kmtoolkit.connections import Connections
        dlg=Connections(None,"elm")
        self.addCleanup(dlg.close)
        self.assertIn("vLinker",dlg.choice.currentText())
        self.assertFalse(dlg.go.isHidden())
        for key in ("opcom", "vag", "carly", "ble"):
            dlg.choice.setCurrentIndex(dlg.choice.findData(key))
            self.assertFalse(dlg.report.isHidden())
            self.assertTrue(dlg.check.isHidden())
            self.assertTrue(dlg.go.isHidden())
            self.assertTrue(dlg.bmw.isHidden())
        for key in ("enet", "kcan"):
            dlg.choice.setCurrentIndex(dlg.choice.findData(key))
            self.assertTrue(dlg.report.isHidden())
            self.assertTrue(dlg.go.isHidden())
            self.assertFalse(dlg.bmw.isHidden())

    def test_wrong_digest(self):
        with patch.object(workshop, "DASHBOARD_HASH", "0"*64), patch.object(workshop.QDesktopServices, "openUrl") as start:
            self.assertFalse(workshop.launch())
            start.assert_not_called()

    def test_missing_file(self):
        with patch.object(workshop, "path", return_value=workshop.path().with_suffix(".absent")):
            self.assertFalse(workshop.launch())

    def test_no_browser(self):
        with patch.object(workshop.QDesktopServices, "openUrl", return_value=False) as start:
            self.assertFalse(workshop.launch())
            start.assert_called_once()

    def test_review_boundaries(self):
        for fw in ("NBTevo_E15501A", "NBTevo_E17235A", "nbtevo_e16382a"):
            for fam in ("NBT", "EVO56", "ENTRY", "CIC"):
                self.assertIn("Widerspruch", hu_package.evidence(fam, fw, "carplay"))
            result = hu_package.evidence("EVO4", fw, "carplay")
            self.assertIn("Keine KM-Freigabe", result)
            self.assertNotIn("Cars Done", hu_package.evidence("EVO4", fw, "dpf"))
        self.assertIn("F22 B140 / 2 GB ungeprüft", hu_package.evidence("EVO4", "NBTevo_E16382A", "carplay"))
        self.assertNotIn("gelistet", hu_package.evidence("EVO4", "NBTevo_UNKNOWN", "carplay"))

    @unittest.skipUnless(shutil.which("node"), "Requires Node.js 20+")
    def test_dashboard_node(self):
        test = Path(__file__).with_name("dashboard_rc14.js")
        subprocess.run(["node", str(test), str(workshop.path())], check=True, timeout=25)
