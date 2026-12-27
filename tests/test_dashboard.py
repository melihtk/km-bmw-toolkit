from pathlib import Path
from tempfile import TemporaryDirectory
import json
import re
import subprocess
import shutil
import sys
import unittest

from kmtoolkit import dashboard, headunits as hu


class TestDashboard(unittest.TestCase):
    def test_all_profiles_and_gates(self):
        for profile in hu.SYSTEMS:
            data = dashboard.payload(profile.key)
            self.assertEqual(data["initial"], profile.key)
            self.assertEqual(data["source"], "synthetic")
            self.assertFalse(data["vehicle_connected"])
            self.assertFalse(data["vehicle_installable"])
            self.assertEqual(len(data["profiles"]), 17)
            self.assertEqual(len(data["frames"]), 121)
            self.assertEqual([len(x) for x in data["pages"].values()], [6, 6, 6, 6])
            for item in data["profiles"]:
                self.assertFalse(item["live_telemetry"])
                self.assertFalse(item["vehicle_installable"])
                self.assertTrue(item["preview_available"])
                self.assertTrue(item["next"])
            for frame in data["frames"]:
                self.assertAlmostEqual(frame["values"]["power_demo"], frame["values"]["torque_demo"] * frame["values"]["rpm"] / 9549 * 1.3596216173)

    def test_reject_ambiguous_profile(self):
        with self.assertRaises(ValueError):
            dashboard.payload("ID4")

    def test_readiness_means_evidence_not_approval(self):
        evo4 = dashboard.readiness(hu.BY_ID["evo4"])
        self.assertIn("Originalmenü", evo4["next"])
        self.assertIn("QNX", evo4["adapter"])
        self.assertEqual(dashboard.readiness(hu.BY_ID["evo5"])["adapter"], "Kein KM-Adapter bestätigt")

    @unittest.skipUnless(shutil.which("node"), "Node.js optional")
    def test_dom_contract(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "dashboard.html"
            dashboard.export("evo4", path)
            subprocess.run(["node", str(Path(__file__).with_name("dashboard_dom.js")), str(path)], check=True, timeout=15)

    def test_cli_and_preserve_file(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "dashboard.html"
            result = subprocess.run([sys.executable, "-B", "-m", "kmtoolkit", "dashboard", "evo4", str(path)], capture_output=True, check=True, text=True)
            self.assertIn("Nur Simulation", result.stdout)
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("%%KM_DATA%%", text)
            self.assertIn("connect-src 'none'", text)
            data = json.loads(re.search(r'<script type="application/json" id="kmData">(.*?)</script>', text).group(1))
            self.assertEqual(data["initial"], "evo4")
            self.assertIn("Keine Ersatzwerte oder Schätzungen", text)
            with self.assertRaises(FileExistsError):
                dashboard.export("evo6", path)
            self.assertEqual(path.read_text(encoding="utf-8"), text)
            with self.assertRaises(ValueError):
                dashboard.export("evo4", Path(temp) / "bad.zip")


if __name__ == "__main__":
    unittest.main()

class VehicleProfileTest(unittest.TestCase):
    def test_no_claims_or_mapping_guess(self):
        profile = dashboard.payload("evo4")["vehicles"]["e92"]
        signals = profile["sensors"]
        self.assertEqual(len(signals),17)
        for signal in signals.values():
            self.assertIsNone(signal["source"])
            self.assertFalse(signal["tested"] or signal["available"])
            self.assertTrue(signal["unit"])
        self.assertEqual(signals["rpm"]["candidate"],"OBD-II · 01 0C")
        self.assertIn("BMW",signals["dpf"]["candidate"])
        self.assertNotEqual(signals["air"]["unit"], signals["air_mass"]["unit"])
