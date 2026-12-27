from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from kmtoolkit.swe_evidence import compare, parse_log, format_report
from kmtoolkit.tal_inventory import parse_tal_bytes
from kmtoolkit.headunit_evidence import Headunit
from test_tal_inventory import part, line, tal

BASE = "swfl_1234abcd.bin.001_002_"
ID = b"SWFL-1234ABCD-001.002.003"


class TestSWE(unittest.TestCase):
    def setUp(self):
        t = TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.swe = Path(t.name)/"swe"
        self.folder = self.swe/"swfl"
        self.folder.mkdir(parents=True)

    def read(self, raw=ID):
        return compare(None,None,raw,self.swe,{})

    def test_sources_and_dedup(self):
        hu = Headunit("HU_NBT2",("63",),("SWFL_1234ABCD_001_002_003",))
        parsed = parse_tal_bytes(tal(line(part(),base="HU_NBT2")).encode())
        result = compare(hu,parsed,ID+b"\n"+ID,self.swe,{})
        self.assertEqual(result["counts"],{"FEHLT":2})
        self.assertEqual(set(result["source_counts"]),{"Log","SVT","TAL"})
        origins = result["files"][0]["origins"]
        self.assertEqual([r["line"] for r in origins if r["source"]=="Log"],[1,2])
        self.assertEqual(origins[0]["tal_line"],"line1")
        self.assertIn("Log Z. 2",format_report(result))

    def test_alternative_never_substituted(self):
        for name in [BASE+"004",BASE+"005.bak",BASE.replace("abcd","abcf")+"004"]:
            (self.folder/name).write_bytes(b"x")
        (self.folder/(BASE+"006")).touch()
        data = self.read()
        self.assertEqual(data["counts"],{"FEHLT":2})
        self.assertEqual(data["files"][0]["other_versions"],["swfl/"+BASE+"004"])
        self.assertEqual(data["files"][1]["other_versions"],[])
        self.assertTrue(any("leer" in n for n in data["notes"]))

    def test_explicit_filename_only(self):
        filename = BASE+"003"
        (self.folder/filename.upper()).write_bytes(b"x")
        data = self.read(("missing yesterday: "+filename).encode())
        self.assertEqual(data["counts"],{"VORHANDEN":1})
        self.assertEqual(data["missing_names"],[])
        self.assertEqual(data["files"][0]["matches"],("swfl/"+filename.upper(),))

    def test_unusable_entry(self):
        path = self.folder/(BASE+"003")
        path.touch()
        self.assertEqual(self.read()["counts"],{"MEHRDEUTIG":1,"FEHLT":1})
        self.assertEqual(path.stat().st_size,0)

    def test_unsupported_and_truncated(self):
        for raw in [ID+b".004",b"SWFL_1234ABCD_001_002",b"HWEL_FA000011_001_001_006",
                    b"SWFL_1234ABCD.caf.001_002_003", b"no ids",b"\0junk"]:
            with self.subTest(raw=raw):
                out = self.read(raw)
                self.assertTrue(out["notes"])
                self.assertIsNone(out["missing_names"])
                self.assertFalse(out["files"])

    def test_encodings(self):
        for encoding in ["utf-16","cp1252","utf-8-sig","utf-8"]:
            data = self.read("Prüfung\nCAFD_FA000033_006_025_106.".encode(encoding))
            self.assertEqual(data["encoding"],encoding)
            self.assertEqual(data["missing_names"],["cafd_fa000033.caf.006_025_106"])

    def test_unverified_root(self):
        for root in [None,self.folder]:
            data = compare(None,None,ID,root,{})
            self.assertEqual(data["counts"],{"OFFEN":2})
            self.assertIsNone(data["missing_names"])

    def test_separate_versions(self):
        (self.folder/(BASE+"003")).write_bytes(b"x")
        data = self.read(ID+b" SWFL_1234ABCD-001_002_004")
        self.assertEqual(data["counts"],{"VORHANDEN":1,"FEHLT":3})
        self.assertNotIn(BASE+"003",data["missing_names"])
        self.assertIn(BASE+"004",data["missing_names"])

    def test_partial_log(self):
        out = self.read(ID+b"\nBTLD_FA000022_001")
        self.assertEqual(out["counts"],{"FEHLT":2})
        self.assertIn("Log Z. 2",out["notes"][0])

    def test_link_excluded(self):
        path = self.folder/(BASE+"004")
        path.write_bytes(b"x")
        try:
            (self.folder/(BASE+"003")).symlink_to(path)
        except OSError:
            self.skipTest("Symlinks not enabled")
        self.assertEqual(self.read()["counts"],{"MEHRDEUTIG":1,"FEHLT":1})
