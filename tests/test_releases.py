import unittest,hashlib,tempfile
from pathlib import Path
from kmtoolkit import releases as r

class ReleaseTests(unittest.TestCase):
    def setUp(self):
        n="KM-BMW-Toolkit-2.4.0-win-x64-Setup.exe"
        self.asset=dict(name=n,state="uploaded",size=4,digest="sha256:"+hashlib.sha256(b"test").hexdigest(),
                        browser_download_url=r.ROOT+"/download/v2.4.0/"+n)
        self.data=dict(tag_name="v2.4.0",published_at="2026-01-01",draft=False,prerelease=False,
                       html_url=r.ROOT+"/tag/v2.4.0",assets=[self.asset])
    def test_local_fixture(self):
        with tempfile.TemporaryDirectory() as td:
            info=r.candidate(self.data)
            p=Path(td)/info["name"]
            p.write_bytes(b"test")
            self.assertTrue(r.verify(p,info))
            p.write_bytes(b"fake")
            self.assertFalse(r.verify(p,info))
    def test_policy(self):
        for change in [dict(draft=True),dict(prerelease=True),dict(html_url="https://example.org"),
                       dict(assets=[]),dict(assets=[self.asset]*2),dict(assets=[dict(self.asset,digest=None)]),
                       dict(assets=[dict(self.asset,browser_download_url="https://example.org")])]:
            with self.assertRaises(ValueError):
                r.candidate(dict(self.data,**change))
    def test_no_downgrade(self):
        self.assertIsNone(r.candidate(dict(self.data,tag_name="v2.1.0",html_url=r.ROOT+"/tag/v2.1.0")))
    def test_staging(self):
        from unittest.mock import patch
        import io
        info=r.candidate(self.data)
        with tempfile.TemporaryDirectory() as td, patch("urllib.request.build_opener") as op:
            base=Path(td)
            with patch.object(r,"TRUSTED_SIGNERS",frozenset()):
                with self.assertRaises(ValueError):
                    r.stage(info,base,lambda *_:None)
                op.assert_not_called()
            with patch.object(r,"TRUSTED_SIGNERS",{"fixture"}), patch.object(r,"fetch_manifest"), patch.object(r,"decode_signed",return_value=r.payload(info)):
                for data,signed in [(b"fake",True),(b"test",False),(b"too big",True),(b"t",True)]:
                    op.return_value.open.return_value=io.BytesIO(data)
                    with patch.object(r,"signature_ok",return_value=signed),self.assertRaises(ValueError):
                        r.stage(info,base,lambda *_:None)
                    self.assertFalse(list(base.iterdir()))
                op.return_value.open.return_value=io.BytesIO(b"test")
                with patch.object(r,"signature_ok",return_value=True):
                    self.assertTrue(r.verify(r.stage(info,base,lambda *_:None),info))
    def test_redirect_blocked(self):
        with self.assertRaises(ValueError):
            r.AssetRedirect().redirect_request(None,None,302,None,None,"https://github.com.example.org/fake")

    def test_binding(self):
        from unittest.mock import patch
        info=r.candidate(self.data)
        for data in [r.payload(info).replace(b"stable",b"beta"),r.payload(dict(info,size=3)),
                     r.payload(dict(info,version="2.5.0")),r.payload(dict(info,sha="0"*64)),b""]:
            with patch.object(r,"decode_signed",return_value=data),self.assertRaises(ValueError):
                r.check_manifest(info,None)

    def test_persistent_floor(self):
        with tempfile.TemporaryDirectory() as td:
            base=Path(td)
            r.remember(base,"2.10.0")
            with self.assertRaises(ValueError):
                r.remember(Path(td),"2.9.0")
            self.assertEqual((base/"stable.version").read_text(),"2.10.0")
            (base/"stable.version").write_text("broken")
            with self.assertRaises(ValueError):
                r.check_floor(base,"2.11.0")

    def test_unsigned_cms(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as td,patch.object(r,"TRUSTED_SIGNERS",{"fixture"}):
            p=Path(td)/"invalid.p7m"
            p.write_bytes(b"unsigned")
            with self.assertRaises(ValueError):
                r.decode_signed(p)

    @unittest.skipUnless(r.os.name=="nt","Windows file locking")
    def test_launch_guard(self):
        from unittest.mock import patch
        info=r.candidate(self.data)
        with tempfile.TemporaryDirectory() as td, patch.dict(r.os.environ,LOCALAPPDATA=str(Path(td).resolve())), patch.object(r,"TRUSTED_SIGNERS",{"fixture"}), patch.object(r,"decode_signed",return_value=r.payload(info)), patch("kmtoolkit.archive.root",return_value=Path(td)/"test-profile"), patch.object(r.subprocess,"Popen") as start:
            base=Path(td).resolve()/"KM-Updates"
            path=base/"isolated"/info["name"]
            path.parent.mkdir(parents=True)
            path.write_bytes(b"fake")
            with self.assertRaises(ValueError):
                r.launch(path,info)
            path.write_bytes(b"test")
            with patch.object(r,"signature_ok",return_value=False),self.assertRaises(ValueError):
                r.launch(path,info)
            start.assert_not_called()
            def locked(p):
                with self.assertRaises(PermissionError):
                    p.write_bytes(b"fake")
                return True
            with patch.object(r,"signature_ok",return_value=True),patch("kmtoolkit.archive.backup_before_update",side_effect=OSError()),self.assertRaises(OSError):
                r.launch(path,info)
            start.assert_not_called()
            self.assertFalse((base/"stable.version").exists())
            self.assertFalse((base/"install.lock").exists())
            with patch.object(r,"signature_ok",side_effect=locked):
                r.launch(path,info)
            start.assert_called_once()
            self.assertEqual((base/"stable.version").read_text(),"2.4.0")
            self.assertFalse((base/"install.lock").exists())
