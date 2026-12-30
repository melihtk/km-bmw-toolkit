"""Temporary OpenSSL CMS interoperability. Never install a certificate or run a package."""
import hashlib
import io
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from kmtoolkit import releases as r


class Updates(unittest.TestCase):
    def test_prevent_untrusted_download(self):
        with patch.object(r.urllib.request,"build_opener") as net:
            self.assertFalse(r.TRUSTED_SIGNERS)
            with self.assertRaises(ValueError):r.stage({},None,None)
            net.assert_not_called()

    def test_failed_launch_with_and_without_previous_version(self):
        with tempfile.TemporaryDirectory() as td,patch.object(r.subprocess,"Popen",side_effect=OSError()):
            root=Path(td).resolve()
            floor=root/"stable.version"
            for previous in (None,"2.4.0"):
                if previous:r.remember(root,previous)
                with self.assertRaises(OSError):r.launch_with_floor(root,root/"not-a-program","2.5.0")
                self.assertEqual(floor.read_text() if floor.exists() else None,previous)

    def test_two_manifest_signers_and_failure_paths(self):
        openssl=shutil.which("openssl")
        if not openssl and os.name=="nt":
            path=Path(os.environ["ProgramFiles"])/"Git/usr/bin/openssl.exe"
            if path.exists():openssl=str(path)
        if not openssl:
            if os.environ.get("GITHUB_ACTIONS"):self.fail("CI requires OpenSSL")
            self.skipTest("local OpenSSL unavailable")
        with tempfile.TemporaryDirectory() as td:
            root=Path(td).resolve()
            base=root/"cache"
            def ssl(*args,body=None):
                return subprocess.run([openssl,*args],input=body,capture_output=True,timeout=25,cwd=root,check=True).stdout
            for key in ("first","next"):
                ssl("req","-newkey","rsa:2048","-nodes","-x509","-sha256","-days","1",
                    "-subj","/CN=KM isolated test "+key,"-keyout",key+".key","-out",key+".crt")
            def sign(body,key):
                return ssl("cms","-sign","-binary","-nodetach","-nosmimecap","-md","sha256",
                           "-outform","DER","-signer",key+".crt","-inkey",key+".key",body=body)
            def decode(path):
                try:
                    return ssl("cms","-verify","-binary","-inform","DER","-no-CApath","-no-CAstore",
                               "-CAfile",trusted+".crt","-in",str(path))
                except subprocess.CalledProcessError:
                    raise ValueError("unapproved test identity") from None
            def metadata(version,data):
                return dict(version=version,sha=hashlib.sha256(data).hexdigest(),
                    name=f"KM-BMW-Toolkit-{version}-win-x64-Setup.exe",size=len(data))
            def run(info,proof,content,exe_ok=True):
                # Only the CMS verifier uses the temporary CA. Authenticode is a test double.
                with patch.object(r,"TRUSTED_SIGNERS",{"isolated"}),patch.object(r,"decode_signed",side_effect=decode),\
                     patch.object(r,"signature_ok",return_value=exe_ok),patch.object(r.urllib.request,"build_opener") as client:
                    client.return_value.open.side_effect=[io.BytesIO(proof),io.BytesIO(content)]
                    return r.stage(info,base,lambda *_:None)

            a,b=b"test bytes A",b"test bytes B"
            old,new=metadata("2.4.0",a),metadata("2.5.0",b)
            trusted="first"
            first=sign(r.payload(old),trusted)
            previous=run(old,first,a)
            r.remember(base,old["version"])
            trusted="next"
            valid=sign(r.payload(new),trusted)
            for proof,content,ok in (
                    (sign(r.payload(new),"first"),b,True),
                    (sign(r.payload(new).replace(b"stable",b"beta"),trusted),b,True),
                    (sign(r.payload(old),trusted),b,True),
                    (valid[:20],b,True),(valid,a,True),(valid,b[:-1],True),(valid,b,False)):
                before=set(base.iterdir())
                with self.assertRaises(ValueError):run(new,proof,content,ok)
                self.assertEqual(set(base.iterdir()),before)
                self.assertEqual(previous.read_bytes(),a)
                self.assertEqual((base/"stable.version").read_text(),"2.4.0")
            self.assertEqual(run(new,valid,b).read_bytes(),b)
            r.remember(base,new["version"])
            with self.assertRaisesRegex(ValueError,"Rückstufung"):run(old,first,a)
            self.assertEqual(previous.read_bytes(),a)
            self.assertFalse(r.TRUSTED_SIGNERS)
