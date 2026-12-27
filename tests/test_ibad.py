"""The generated test list is a parser regression fixture only."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest

from kmtoolkit import swe_evidence as swe, tal_inventory as inv, headunit_evidence as ev
from test_tal_inventory import part, line, tal
from test_headunit_evidence import part as component, ecu, svt

LIST = Path(__file__).parent / "fixtures" / "demo.txt"
DIGEST = "d5642101ed45d5e398c20ef66c9f3cf9085070198e96a536e91962ebada595eb"
NAME = "ibad_fa000001.bin.001_003_001"
ALT = "ibad_fa000001.bin.001_003_002"


class IbadTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)/"swe"
        self.folder = self.root/"IBAD"
        self.folder.mkdir(parents=True)
        self.raw = LIST.read_bytes()

    def assess(self, raw=None):
        return swe.compare(None,None,self.raw if raw is None else raw,self.root,{})

    def test_exact_list_and_lines(self):
        self.assertEqual(len(self.raw),465)
        self.assertEqual(sha256(self.raw).hexdigest(), DIGEST)
        hits, notes, _ = swe.parse_log(self.raw)
        self.assertFalse(notes)
        self.assertEqual(Counter(i.process_class for i,_,_ in hits),{"BTLD":1,"IBAD":4,"SWFL":10})
        self.assertEqual({i.version for i,_,_ in hits},{"001_003_001"})
        self.assertEqual(len(set(i for i,_,_ in hits)),15)
        self.assertEqual([n for _,ns,_ in hits for n in ns],self.raw.decode().splitlines())
        self.assertEqual([o["line"] for _,_,o in hits],list(range(1,16)))

    def test_no_swe_no_missing_claim(self):
        data = swe.compare(None,None,self.raw,None,{})
        self.assertEqual(data["counts"],{"OFFEN":15})
        self.assertIsNone(data["missing_names"])

    def test_explicit_path_exact_alternative_and_wrong_class(self):
        (self.folder/ALT).write_bytes(b"test")
        (self.folder/NAME.replace(".bin.",".xml.")).write_bytes(b"test")
        (self.root/"swfl").mkdir()
        (self.root/"swfl"/NAME).write_bytes(b"test")
        row = self.assess(NAME.encode())["files"][0]
        self.assertEqual(row["status"],"FEHLT")
        self.assertEqual(row["other_versions"],["IBAD/"+ALT])
        (self.folder/NAME.upper()).write_bytes(b"test")
        data = self.assess()
        self.assertEqual(data["counts"],{"VORHANDEN":1,"FEHLT":14})
        row = next(r for r in data["files"] if r["filename"]==NAME)
        self.assertEqual(row["matches"],("IBAD/"+NAME.upper(),))
        self.assertEqual(row["origins"][0]["line"],2)
        self.assertIn("Log Z. 2",swe.format_report(data))

    def test_list_full_synthetic_inventory(self):
        for name in self.raw.decode().splitlines():
            folder = self.folder if name.startswith("ibad") else self.root/name[:4]
            folder.mkdir(exist_ok=True)
            (folder/name).write_bytes(b"x")
        data = self.assess()
        self.assertEqual(data["counts"],{"VORHANDEN":15})
        self.assertEqual(data["missing_names"],[])

    def test_tal_svt_and_bare_identifier(self):
        parsed = inv.parse_tal_bytes(tal(line(part("IBAD","FA000001",("001","003","001")))).encode())
        payload = component("HWEL","FA000011")+component("BTLD","FA000022")+component("IBAD","FA000001",(1,3,1))
        hu = ev.parse_svt_bytes(svt(ecu("HU_NBT2",payload)).encode())
        self.assertIn("IBAD_FA000001_001_003_001",hu.parts)
        report = inv.inspect_parsed(parsed,self.root)
        self.assertEqual(set(f.filename for f in report.rows[0].files),{NAME,NAME.replace(".bin.",".xml.")})
        self.assertEqual(report.json_data()["results"][0]["name"],"IBAD_FA000001_001_003_001")
        result = swe.compare(hu,parsed,b"IBAD-FA000001-001.003.001",self.root,{})
        self.assertEqual(len([r for r in result["files"] if r["id"].startswith("IBAD")]),2)
        row = next(r for r in result["files"] if r["filename"]==NAME)
        self.assertEqual({o["source"] for o in row["origins"]},{"TAL","Log","SVT"})

    def test_invalid_and_empty(self):
        for token in ("ibad_fa000001.bin.001_003","ibad_fa000001.caf.001_003_001",NAME+".bak",
                      "ibad_fa00000g.bin.001_003_001",NAME+"_002"):
            data = self.assess(token.encode())
            self.assertTrue(data["notes"])
            self.assertFalse(data["files"])
        (self.folder/NAME).touch()
        self.assertEqual(self.assess(NAME.encode())["counts"],{"MEHRDEUTIG":1})

    def test_nonregular_and_nested(self):
        (self.folder/"sub").mkdir()
        (self.folder/"sub"/NAME).write_bytes(b"x")
        self.assertEqual(self.assess(NAME.encode())["counts"],{"FEHLT":1})
        (self.folder/NAME).mkdir()
        self.assertEqual(self.assess(NAME.encode())["counts"],{"MEHRDEUTIG":1})
