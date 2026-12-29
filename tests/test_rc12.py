import json,unittest,zipfile,tempfile,stat,os,subprocess
from pathlib import Path
from unittest.mock import patch
from PySide6.QtWidgets import QApplication,QFileDialog
from PySide6.QtCore import QTimer
from kmtoolkit import hu_package as p
from kmtoolkit.hu_apps import Apps
from kmtoolkit.home import Home
from kmtoolkit.desktop import Manager

class RC12(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.path=self.root/"pkg.zip"
        self.back=self.root/"backup"
        self.back.write_bytes(b"original-test-only")
        self.log=self.root/"signals.json"
        self.files={"payload.bin":b"inert test fixture","evidence.txt":b"fixture","rollback.txt":b"fixture"}
        self.d=dict(schema="km.hu/1",module="carplay",version="1.2.0",family="EVO4",firmware="NBTevo_E16382A",
            source="local fixture",author="Test",rights="private",license="Test only",
            hashes={k:p.sha(v) for k,v in self.files.items()},backup_sha256=p.sha(self.back.read_bytes()))
        self.args=(self.path,"EVO4","NBTevo_E16382A","carplay")
        self.rows=dict(schema="km.hu.signals/1",source="test",measured_at="2020-01-01T00:00:00Z",readings={"soot":{"unit":"g","value":0}})

    def write(self,compression=zipfile.ZIP_STORED):
        with zipfile.ZipFile(self.path,"w",compression) as z:
            z.writestr("manifest.json",json.dumps(self.d))
            for k,v in self.files.items():z.writestr(k,v)

    def test_review(self):
        self.write()
        result=p.review(*self.args,self.back)
        self.assertIn("gesperrt",result)
        self.assertIn("CMS: fehlt",result)
        self.assertIn("Backup: SHA-256 stimmt",result)
        self.assertEqual(len(list(self.root.iterdir())),2)

    def test_conflict(self):
        self.write()
        for hu in ("CIC","NBT","EVO56","ENTRY"):
            with self.assertRaises(ValueError):p.review(self.path,hu,self.args[2],"carplay")
        for fw in ("","NBTevo_E16382B"):
            with self.assertRaises(ValueError):p.review(self.path,"EVO4",fw,"carplay")
        self.assertIn("F31",p.evidence(*self.args[1:]))
        self.assertNotIn("F31",p.evidence("EVO4",self.args[2],"fuel"))

    def test_tamper(self):
        self.write()
        self.back.write_bytes(b"changed")
        with self.assertRaises(ValueError):p.review(*self.args,self.back)
        self.files["payload.bin"]=b"changed"
        self.write()
        with self.assertRaises(ValueError):p.review(*self.args)

    def test_malicious_names(self):
        for name in ("../payload.bin","C:\\boot","/tmp/x","folder/f","PAYLOAD.BIN"):
            self.files[name]=self.files.pop("payload.bin")
            self.write()
            with self.assertRaises(ValueError):p.review(*self.args)
            self.files["payload.bin"]=self.files.pop(name)
        self.assertFalse((self.root.parent/"payload.bin").exists())

    def test_links(self):
        f=zipfile.ZipInfo("payload.bin")
        f.external_attr=(stat.S_IFLNK|0o777)<<16
        self.files[f]=self.files.pop("payload.bin")
        self.write()
        with self.assertRaises(ValueError):p.review(*self.args)

    def test_zip_limits(self):
        self.write(zipfile.ZIP_DEFLATED)
        with self.assertRaises(ValueError):p.review(*self.args)
        self.files["rollback.txt"]=b"a"*16385
        self.write()
        with self.assertRaises(ValueError):p.review(*self.args)
        self.path.write_bytes(b"x"*5242881)
        with self.assertRaises(ValueError):p.review(*self.args)

    def test_duplicate(self):
        self.write()
        with zipfile.ZipFile(self.path,"a") as z:
            self.assertWarns(UserWarning,z.writestr,"payload.bin",b"fixture")
        with self.assertRaises(ValueError):p.review(*self.args)

    def test_manifest(self):
        for k in ("author","source","version","rights","backup_sha256","license"):
            old=self.d[k]
            self.d[k]=""
            self.write()
            with self.assertRaises(ValueError):p.review(*self.args)
            self.d[k]=old

    @unittest.skipUnless(os.name=="nt","Windows CMS")
    def test_cms(self):
        code=r"""$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Security
$rsa=[Security.Cryptography.RSACng]::new(2048)

$r=[Security.Cryptography.X509Certificates.CertificateRequest]::new('CN=KM Offline Fixture',$rsa,[Security.Cryptography.HashAlgorithmName]::SHA256,[Security.Cryptography.RSASignaturePadding]::Pkcs1)
$cert=$r.CreateSelfSigned([DateTimeOffset]::Now.AddMinutes(-1),[DateTimeOffset]::Now.AddMinutes(5))
$s=[Security.Cryptography.Pkcs.CmsSigner]::new($cert)
$s.IncludeOption=[Security.Cryptography.X509Certificates.X509IncludeOption]::EndCertOnly
$s.DigestAlgorithm=[Security.Cryptography.Oid]::new('2.16.840.1.101.3.4.2.1')
$m=[Security.Cryptography.Pkcs.SignedCms]::new([Security.Cryptography.Pkcs.ContentInfo]::new([Text.Encoding]::ASCII.GetBytes('fixture')))
$m.ComputeSignature($s,$true)
[Convert]::ToBase64String($m.Encode())
[BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash($cert.RawData)).Replace('-','').ToLowerInvariant()
$cert.Dispose()
$rsa.Dispose()"""
        import base64
        data,pin=subprocess.check_output([str(Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"),"-NoProfile","-NonInteractive","-Command",code],timeout=20,creationflags=subprocess.CREATE_NO_WINDOW).splitlines()
        blob=base64.b64decode(data)
        self.assertFalse(p.cms(blob,b"fixture"))
        with patch.object(p,"PINS",{pin.decode()}):
            self.assertTrue(p.cms(blob,b"fixture"))
            with self.assertRaises(ValueError):p.cms(blob,b"modified")
            with self.assertRaises(ValueError):p.cms(b"bad",b"fixture")
        self.assertFalse(p.PINS)

    def test_report(self):
        self.log.write_text(json.dumps(self.rows))
        self.assertEqual(p.measurements(self.log)[0],{"soot":"0"})
        self.rows["readings"]["soot"]["unit"]="kg"
        self.log.write_text(json.dumps(self.rows))
        with self.assertRaises(ValueError):p.measurements(self.log)

    def test_obd(self):
        doc=dict(schema="km.obd.snapshot/1",source="OBD-II Mode 01",support_0100="00100000",
                 measured_utc=self.rows["measured_at"],sensors=[dict(pid="010C",supported=True,value=0,unit="U/min")])
        self.log.write_text(json.dumps(doc))
        self.assertEqual(p.measurements(self.log)[0],{"rpm":"0"})
        doc["sensors"]*=2
        self.log.write_text(json.dumps(doc))
        with self.assertRaises(ValueError):p.measurements(self.log)

    def test_ui(self):
        self.write()
        h=Home(Manager())
        seen=[]
        def use():
            d=self.app.activeModalWidget()
            d.hu.setCurrentIndex(d.hu.findData("EVO4"))
            d.fw.setText("NBTevo_E16382A")
            with patch.object(QFileDialog,"getOpenFileName",return_value=(str(self.path),"")):
                d.check.click()
            seen.append("gesperrt" in d.output.toPlainText() and "1.2.0" in d.output.toPlainText())
            d.module.setCurrentIndex(d.module.findData("dpf"))
            self.log.write_text(json.dumps(self.rows))
            with patch.object(QFileDialog,"getOpenFileName",return_value=(str(self.log),"")):
                d.read.click()
            seen.append(d.table.item(0,2).text()=="0")
            d.fw.clear()
            seen.append(d.table.item(0,2).text()=="Nicht verfügbar")
            d.reject()
        QTimer.singleShot(0,use)
        h.apps_btn.click()
        h.close()
        self.assertEqual(seen,[True]*3)
