from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess
import sys
import unittest
from kmtoolkit.headunit_evidence import inspect_svt, report


def part(kind, ident, version=(1, 0, 0)):
    a,b,c=version
    return f'<partIdentification><processClass>{kind}</processClass><id>{ident}</id><mainVersion>{a}</mainVersion><subVersion>{b}</subVersion><patchVersion>{c}</patchVersion></partIdentification>'


def ecu(kind, payload):
    return f'<ecu baseVariant="{kind}"><diagnosticAddresses><diagnosticAddress physicalOffset="63"/></diagnosticAddresses><standardSVK>{payload}</standardSVK></ecu>'


def svt(ecus):
    return f'<svt xmlns="http://bmw.com/2005/psdz.data.svt"><header createdBy="synthetic-test"/><standardSVT>{ecus}</standardSVT></svt>'


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'svt.xml'
        self.parts=part('HWEL','FA000011',(1,1,6))+part('BTLD','FA000022',(1,56,1))+part('CAFD','FA000033',(6,25,106))
    def write(self, text):
        self.path.write_text(text,encoding='utf-8');return inspect_svt(self.path)
    def test_synthetic_and_hmi(self):
        hu=self.write(svt(ecu('HU_NBT2',self.parts)))
        data=report(hu,'ID4','NBTEvo_A00001B')
        self.assertEqual(data['references'][0]['status'],'NICHT PASSEND')
        self.assertEqual(data['references'][1]['status'],'NICHT PASSEND')
        self.assertFalse(data['vehicle_installable'])
    def test_no_inference_from_evo(self):
        hu=self.write(svt(ecu('HU_NBT2',self.parts)))
        self.assertEqual(report(hu)['references'][0]['status'],'HMI-VERSION FEHLT')
        self.assertFalse(report(hu,'ID6')['references'][0]['vehicle_installable'])
    def test_entrynav2_separate(self):
        hu=self.write(svt(ecu('HU_ENTRYNAV2', self.parts)))
        data=report(hu)
        self.assertIn('PLATTFORM PASST',data['references'][1]['status'])
        self.assertFalse(data['references'][1]['commercial_integration_allowed'])
        with self.assertRaises(ValueError):report(hu,'ID6')
    def test_old_entrynav_is_not_entrynav2(self):
        hu=self.write(svt(ecu('HU_ENTRYNAV', self.parts)))
        self.assertEqual(report(hu)['references'][1]['status'],'NICHT PASSEND')
    def test_multiple_or_missing_hu_fail(self):
        for content in [ecu('HU_NBT2',self.parts)+ecu('HU_ENTRYNAV2',self.parts),ecu('DME',self.parts)]:
            with self.assertRaises(ValueError):self.write(svt(content))
    def test_wrong_version_preserved(self):
        hu=self.write(svt(ecu('HU_NBT2',self.parts.replace('<subVersion>56</subVersion>','<subVersion>57</subVersion>'))))
        self.assertIn("BTLD_FA000022_001_057_001",hu.parts)
    def test_non_hu_identifier_not_imported(self):
        hu=self.write(svt(ecu('DME',part('HWEL','11111111')+part('BTLD','22222222'))+ecu('HU_NBT2',self.parts)))
        self.assertEqual(len(hu.parts),3)
    def test_malformed_and_dtd(self):
        for bad in ['<tal/>','<!DOCTYPE x><svt/>',svt(ecu('HU_NBT2',self.parts.replace('<id>FA000011</id>','<id>BAD</id>'))),svt(ecu('HU_NBT2',self.parts+part('HWEL','FA000011',(1,1,6))))]:
            with self.assertRaises(ValueError):self.write(bad)
    def test_cli_no_overwrite(self):
        self.write(svt(ecu('HU_NBT2',self.parts)))
        old=self.path.read_bytes();out=self.path.parent/'new.json'
        cmd=[sys.executable,'-m','kmtoolkit.headunit_evidence',str(self.path),'--hmi','ID4','--json','--report',str(out)]
        result=subprocess.run(cmd,capture_output=True,check=True,text=True)
        self.assertEqual(json.loads(result.stdout), json.loads(out.read_text()))
        self.assertEqual(self.path.read_bytes(),old)
        self.assertNotEqual(subprocess.run(cmd,capture_output=True).returncode,0)
        self.assertEqual(self.path.read_bytes(),old)

if __name__=='__main__':unittest.main()
