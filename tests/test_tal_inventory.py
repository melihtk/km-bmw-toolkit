from pathlib import Path
import json
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from xml.etree import ElementTree as ET

from kmtoolkit import tal_inventory as inv

ROOT = Path(__file__).resolve().parents[1]
NS = 'http://bmw.com/2005/psdz.data.tal'


def part(pc='SWFL', ident='1234ABCD', version=('001', '002', '003'), tag='sgmId'):
    fields = zip(('processClass', 'id', 'mainVersion', 'subVersion', 'patchVersion'), (pc, ident, *version))
    return f'<{tag}>' + ''.join(f'<{key}>{value}</{key}>' for key, value in fields) + f'</{tag}>'


def line(inner, line_id='line1', base='TEST_HU', addr='63'):
    return f'<talLine id="{line_id}" baseVariant="{base}" diagAddress="{addr}">{inner}</talLine>'


def tal(inner):
    return f'<?xml version="1.0"?><tal xmlns="{NS}">{inner}</tal>'


class TestTalInventory(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.tal = self.root / 'test.xml'
        self.swe = self.root / 'swe'
        self.swe.mkdir()
        self.swfl = self.swe / 'swfl'
        self.btld = self.swe / 'btld'
        self.cafd = self.swe / 'cafd'
        for folder in (self.swfl, self.btld, self.cafd):
            folder.mkdir()

    def set_tal(self, content):
        self.tal.write_text(tal(content), encoding='utf-8')

    def file(self, folder, name, data=b'not real firmware, synthetic'):
        f = folder / name
        f.write_bytes(data)
        return f

    def run_cli(self, *args, input=None):
        return subprocess.run([sys.executable, '-m', 'kmtoolkit.tal_inventory', *map(str,args)], cwd=ROOT, text=True, capture_output=True, input=input)

    def test_exact_names_distinct_types_and_reference_context(self):
        self.set_tal(line('<swDeploy><swDeployTA>' + part(tag='partIdentification') + '</swDeployTA>'
                          + part(tag='expectedSGBMIDs') + part('HWEL', 'ABCDEF00', tag='expectedSGBMIDs') + '</swDeploy>')
                     + line('<blFlash><blFlashTA>' + part('BTLD') + '</blFlashTA></blFlash>'
                            + '<cdDeploy><cdDeployTA>' + part('CAFD') + '</cdDeployTA></cdDeploy>', line_id='line2'))
        for folder, typ in ((self.swfl, 'swfl'), (self.btld, 'btld')):
            self.file(folder, f'{typ}_1234abcd.bin.001_002_003')
            self.file(folder, f'{typ}_1234abcd.xml.001_002_003')
        self.file(self.cafd, 'CAFD_1234ABCD.CAF.001_002_003')
        report = inv.inspect(self.tal, self.swe)
        self.assertTrue(report.complete)
        self.assertEqual(report.summary()['identifiers'], 3)
        self.assertEqual(report.summary()['references'], 4)
        self.assertEqual(report.summary()['tal_lines'], 2)
        self.assertEqual(report.summary()['file_status']['VORHANDEN'], 5)
        self.assertEqual(report.skipped_classes, {'HWEL': 1})
        self.assertFalse(report.summary()['compatibility_verified'])
        swfl = next(row for row in report.rows if row.identifier.process_class == 'SWFL')
        self.assertEqual({r.kind for r in swfl.references}, {'TRANSAKTIONSREFERENZ', 'ERWARTET'})

    def test_exact_version_wrong_version_and_missing_partner(self):
        self.set_tal(line('<swDeploy><swDeployTA>' + part() + '</swDeployTA></swDeploy>'))
        self.file(self.swfl, 'swfl_1234abcd.bin.001_002_003')
        self.file(self.swfl, 'swfl_1234abcd.xml.001_002_004')
        self.file(self.swfl, 'swfl_1234abcd.xml.001_002_003.old')
        self.file(self.btld, 'swfl_1234abcd.xml.001_002_003')
        nested = self.swfl / 'nested'
        nested.mkdir()
        self.file(nested, 'swfl_1234abcd.xml.001_002_003')
        report = inv.inspect(self.tal, self.swe)
        self.assertEqual(report.rows[0].status, 'FEHLT')
        self.assertEqual([f.status for f in report.rows[0].files], ['VORHANDEN', 'FEHLT'])
        self.assertEqual(report.rows[0].files[1].matches, ())
        result = self.run_cli(self.tal, self.swe, '--json')
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(json.loads(result.stdout)['summary']['file_status']['FEHLT'], 1)

    def test_duplicate_references_different_versions_stay_distinct(self):
        self.set_tal(line(part() + part()) + line(part(version=('001','002','004')), line_id='line2'))
        self.file(self.swfl, 'swfl_1234abcd.bin.001_002_003')
        self.file(self.swfl, 'swfl_1234abcd.xml.001_002_003')
        report = inv.inspect(self.tal, self.swe)
        self.assertEqual(len(report.rows), 2)
        self.assertEqual(report.summary()['references'], 3)
        self.assertEqual([r.status for r in report.rows], ['VORHANDEN', 'FEHLT'])

    def test_case_duplicate_is_ambiguous(self):
        self.set_tal(line(part('CAFD')))
        lower = self.file(self.cafd, 'cafd_1234abcd.caf.001_002_003')
        upper = self.file(self.cafd, 'CAFD_1234ABCD.CAF.001_002_003')
        if lower.samefile(upper):
            self.skipTest('Filesystem is case insensitive')
        row = inv.inspect(self.tal, self.swe).rows[0]
        self.assertEqual(row.status, 'MEHRDEUTIG')
        self.assertEqual(len(row.files[0].matches), 2)

    def test_empty_and_directory_not_valid(self):
        self.set_tal(line(part()))
        self.file(self.swfl, 'swfl_1234abcd.bin.001_002_003', b'')
        (self.swfl / 'swfl_1234abcd.xml.001_002_003').mkdir()
        row = inv.inspect(self.tal, self.swe).rows[0]
        self.assertEqual([f.status for f in row.files], ['MEHRDEUTIG', 'MEHRDEUTIG'])

    def test_links_are_not_followed(self):
        self.set_tal(line(part('CAFD')))
        outside = self.file(self.root, 'outside.caf')
        try:
            (self.cafd / 'cafd_1234abcd.caf.001_002_003').symlink_to(outside)
        except OSError:
            self.skipTest('Symlink unavailable')
        self.assertEqual(inv.inspect(self.tal, self.swe).rows[0].status, 'MEHRDEUTIG')
        (self.cafd / 'cafd_1234abcd.caf.001_002_003').unlink()
        self.cafd.rmdir()
        self.cafd.symlink_to(self.root, target_is_directory=True)
        self.assertEqual(inv.inspect(self.tal, self.swe).rows[0].status, 'MEHRDEUTIG')

    def test_missing_class_and_invalid_root(self):
        self.set_tal(line(part('CAFD')))
        self.cafd.rmdir()
        self.assertEqual(inv.inspect(self.tal, self.swe).rows[0].status, 'FEHLT')
        with self.assertRaisesRegex(ValueError, 'PSdZData/swe'):
            inv.inspect(self.tal, self.root)
        with self.assertRaises(ValueError):
            inv.inspect(self.tal, self.root / 'not-a-folder' / 'swe')

    def test_malformed_and_unrecognized_fail(self):
        cases = [('<tal><talLine>', ET.ParseError),
                 ('<svt>' + line(part()) + '</svt>', ValueError),
                 (tal(part()), ValueError),
                 (tal(line(part('HWEL'))), ValueError),
                 (tal(line(part() + part(version=('001', '002', '')))), ValueError),
                 (tal(line(part().replace('<patchVersion>003</patchVersion>', ''))), ValueError),
                 (tal(line(part(ident='1234'))), ValueError),
                 (tal(line(part().replace('<id>1234ABCD</id>', '<id>1234ABCD</id><id>FEDCBA98</id>'))), ValueError),
                 (tal(line(part() + '<sgmId processClass="CAFD" id="1234ABCD" />')), ValueError),
                 (tal(line(part() + '<sgmId>CAFD_1234ABCD</sgmId>')), ValueError),
                 ('<!DOCTYPE tal [<!ENTITY x "1234ABCD">]>' + tal(line(part())).split('?>', 1)[1], ValueError)]
        for content, exc in cases:
            with self.subTest(content=content[:100]):
                self.tal.write_text(content, encoding='utf-8')
                with self.assertRaises(exc):
                    inv.inspect(self.tal, self.swe)
        r = self.run_cli(self.tal, self.swe, '--json')
        self.assertEqual(r.returncode, 2)
        self.assertEqual(r.stdout, '')

    def test_utf16_and_numeric_fields_no_guessing(self):
        content = tal(line(part('CAFD', version=('1','2','3'))))
        self.tal.write_bytes(content.replace('<?xml version="1.0"?>', '<?xml version="1.0" encoding="UTF-16"?>').encode('utf-16'))
        self.file(self.cafd, 'cafd_1234abcd.caf.001_002_003')
        self.assertTrue(inv.inspect(self.tal, self.swe).complete)

    def test_explicit_report_and_no_change_to_inputs(self):
        self.set_tal(line(part('CAFD')))
        original = self.file(self.cafd, 'cafd_1234abcd.caf.001_002_003')
        before = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in (original, self.tal)}
        output = self.root / 'new.json'
        r = self.run_cli(self.tal, self.swe, '--json', '--report', output)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout), json.loads(output.read_text(encoding='utf-8')))
        stored = output.read_bytes()
        self.assertEqual(self.run_cli(self.tal, self.swe, '--report', output).returncode, 2)
        self.assertEqual(output.read_bytes(), stored)
        self.assertEqual(self.run_cli(self.tal, self.swe, '--report', self.tal).returncode, 2)
        self.assertEqual(self.run_cli(self.tal, self.swe, '--report', self.swe / 'new.txt').returncode, 2)
        self.assertFalse((self.swe / 'new.txt').exists())
        after = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in (original, self.tal)}
        self.assertEqual(before, after)


if __name__ == '__main__':
    unittest.main()
