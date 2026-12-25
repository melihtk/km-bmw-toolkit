from pathlib import Path
import json
import shutil
import struct
import subprocess
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from kmtoolkit import headunits as hu, id4, layout


class TestProfiles(unittest.TestCase):
    def test_explicit_profiles(self):
        self.assertEqual(len(hu.SYSTEMS), len(hu.BY_ID))
        self.assertEqual(len(hu.BY_ID), 17)
        for ambiguous in ("CIC", "ID4", "NBT EVO", "HU_NBT2", ""):
            self.assertIsNone(hu.detect(ambiguous))
        self.assertEqual(hu.detect("HU_NBT2 ID4"), "evo4")
        self.assertEqual(hu.detect("HU_NBT"), "nbt")

    def test_frames(self):
        self.assertEqual(len(hu.demo().frames), 121)
        self.assertNotEqual(hu.view("evo4", 0), hu.view("evo4", 0, 120))
        for page, frame in ((-1, 0), (3, 0), (1, -1), (2, 121)):
            with self.assertRaises(ValueError):
                hu.view("evo4", page, frame)

    def test_exports(self):
        with TemporaryDirectory() as tmp:
            for profile in hu.SYSTEMS:
                path = Path(tmp) / (profile.key + ".zip")
                hu.export(profile.key, path)
                before = path.read_bytes()
                with self.assertRaises(FileExistsError):
                    hu.export(profile.key, path)
                self.assertEqual(path.read_bytes(), before)
                with ZipFile(path) as z:
                    self.assertIsNone(z.testzip())
                    data = json.loads(z.read("km-preview.json"))
                    self.assertTrue(data["synthetic"])
                    self.assertFalse(data["vehicle_installable"])
                    self.assertEqual(data["system"], profile.key)
                    self.assertEqual([len(p["fields"]) for p in data["pages"]], [6, 6, 6])
                    self.assertEqual("target.json" in z.namelist(), bool(profile.build))
                    if not profile.build:
                        self.assertEqual(set(z.namelist()), {"km-preview.json", "HINWEISE.txt"})

    @unittest.skipUnless(shutil.which("node"), "Node.js optional")
    def test_lists(self):
        for key in ("mgu7", "mgu8"):
            with TemporaryDirectory() as tmp:
                path = Path(tmp) / "model.zip"
                hu.export(key, path)
                with ZipFile(path) as z:
                    z.extractall(tmp)
                subprocess.run(["node", "check.js"], cwd=tmp, check=True, timeout=15)


class TestMenu(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "id4"
        layout.build(self.path)

    def test_controls(self):
        menu = id4.inspect(self.path)
        self.assertEqual(menu.tabs, ("Motor", "Reise", "Signale", "Sport"))
        self.assertEqual(menu.actions, (21, 22, 23, 24))
        demo = list(id4.replay(menu, "open right press right press right press back right".split()))
        self.assertIn("Ansicht Motor", demo[1])
        for pos, tab in enumerate(menu.tabs):
            self.assertIn("Ansicht " + tab, demo[2*pos])
        self.assertIn("Ohne Fokus", demo[-1])
        self.assertIn("Ohne Fokus", list(id4.replay(menu, ["open", "lose", "press"]))[-1])

    def test_layout_sizes(self):
        with ZipFile(self.path / "KMInstrumente_ALL_Images.zip") as z:
            self.assertIsNone(z.testzip())
            for index, width in enumerate((1024, 690)):
                data = z.read(f"{55000 + index}.png")
                self.assertEqual(struct.unpack(">II", data[16:24]), (width, 374))
        with self.assertRaises(FileExistsError):
            layout.build(self.path)

    def test_missing_titles(self):
        with ZipFile(self.path / "KMInstrumente_ALL_Texts.zip", "w") as z:
            z.writestr("de.txt", b"1=KM Instrumente\n")
        with self.assertRaisesRegex(ValueError, "Titel"):
            id4.inspect(self.path)

    def test_mismatched_actions(self):
        path = self.path / "KMInstrumente.xml"
        path.write_bytes(path.read_bytes().replace(b'action="21"', b'action="22"'))
        with self.assertRaisesRegex(ValueError, "Aktionen"):
            id4.inspect(self.path)
