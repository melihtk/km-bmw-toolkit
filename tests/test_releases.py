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
            with patch.object(r,"TRUSTED_SIGNERS",{"fixture"}):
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
