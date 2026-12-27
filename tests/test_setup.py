from pathlib import Path
from tempfile import TemporaryDirectory
import unittest,zipfile
from windows.setup import VERSION,digest,prepare


class SetupTest(unittest.TestCase):
    def test_stage_and_rollback(self):
        with TemporaryDirectory() as td:
            root=Path(td)
            prior=root/"older"
            prior.write_text("intact")
            payload=root/"test.zip"
            with zipfile.ZipFile(payload,"w") as z:
                z.writestr("KM-BMW-Toolkit.exe",b"fixture")
            with self.assertRaises(ValueError):
                prepare(root,payload,"bad",lambda _:None)
            def fail(_):
                raise RuntimeError("probe")
            with self.assertRaises(RuntimeError):
                prepare(root,payload,digest(payload),fail)
            self.assertFalse((root/VERSION).exists())
            self.assertEqual(prior.read_text(),"intact")
            path=prepare(root,payload,digest(payload),lambda _:None)
            self.assertEqual(path.read_bytes(),b"fixture")
            with self.assertRaises(FileExistsError):
                prepare(root,payload,digest(payload),lambda _:None)
    def test_bad_path(self):
        with TemporaryDirectory() as td:
            root=Path(td)
            payload=root/"test.zip"
            with zipfile.ZipFile(payload,"w") as z:
                z.writestr("../escaped","bad")
            with self.assertRaises(ValueError):
                prepare(root,payload,digest(payload),lambda _:None)
