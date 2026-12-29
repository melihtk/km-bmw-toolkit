import io,json,os,tempfile,unittest,subprocess,shutil,hashlib
from unittest.mock import patch
from urllib.error import HTTPError
from pathlib import Path
from PySide6.QtWidgets import QApplication,QFileDialog,QMessageBox
from PySide6.QtCore import QSettings,QTimer
from PySide6.QtTest import QTest
from kmtoolkit import connections as c,user_catalog as uc,releases as r,update_ui as ui,diagnosis
from kmtoolkit.home import Home
from kmtoolkit.desktop import Manager
from kmtoolkit.catalog import REFERENCE

class RC10(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.db=self.root/"private.json"
        for obj,name,value in [(uc,"location",self.db),(ui,"settings",QSettings(str(self.root/"status.ini"),QSettings.IniFormat))]:
            p=patch.object(obj,name,return_value=value)
            p.start()
            self.addCleanup(p.stop)
        self.h=Home(Manager())
        self.h.resize(1220,810)
        self.h.show()
        self.addCleanup(self.h.close)
        self.info=dict(name="KM-BMW-Toolkit-2.4.0-win-x64-Setup.exe",version="2.4.0",size=4,
                       sha=hashlib.sha256(b"test").hexdigest(),notes="fixture")
        self.docs=Path(__file__).resolve().parents[1]/"docs"

    def wait(self,d):
        import time
        for _ in range(600):
            self.app.processEvents()
            time.sleep(.01)
            if not d.job:break
        self.assertFalse(d.job)

    def test_filter(self):
        self.h.source.setCurrentIndex(0)  # ECU catalogue
        self.h.search.setText("0281 019 963")
        self.assertEqual(self.h.rows[0].series,"F22")
        self.h.search.setText("220d xDrive")
        self.h.year.setCurrentText("2015")
        self.assertEqual({x.part for x in self.h.rows},{"0281032209","0281019963"})
        self.h.reset.click()
        self.h.search.setText("EDC17C50")
        self.assertGreaterEqual(len(self.h.rows),4)
        self.assertEqual(len({r.brand for r in REFERENCE}),4)
        self.assertEqual(len({r.part for r in REFERENCE if r.supplier=="Bosch"}),10)

    def test_persist(self):
        sample=self.docs/"KM-Beispiel.csv"
        self.assertEqual(uc.read(sample),uc.read(sample.with_suffix(".json")))
        with patch.object(QFileDialog,"getOpenFileName",return_value=(str(sample),"")),patch.object(QMessageBox,"question",return_value=QMessageBox.Yes):
            self.h.catalog_btn.click()
            self.assertEqual(self.h.source.currentIndex(),1)
            before=self.db.read_bytes()
            self.h.catalog_btn.click()
            self.assertIn("Doppelter",self.h.count.text())
            self.assertEqual(self.db.read_bytes(),before)
        other=Home(Manager())
        other.source.setCurrentIndex(1)
        self.assertEqual(other.rows[0].part,"0281019963")
        other.close()

    def test_errors(self):
        p=self.root/"bad.json"
        doc=json.loads((self.docs/"KM-Beispiel.json").read_text(encoding="utf-8"))
        for k,v in [("part",281019963),("part","wrong"),("since","2015-13"),("until","2009-09"),("source",""),("category","bad"),("brand","A\nB")]:
            obj=dict(doc,rows=[dict(doc["rows"][0],**{k:v})])
            p.write_text(json.dumps(obj))
            with self.assertRaises(ValueError):uc.read(p)
        for value in ('{"rows":[],"rows":[]}','x'*4194305):
            p.write_text(value)
            with self.assertRaises(ValueError):uc.read(p)
        self.assertFalse(self.db.exists())

    def test_select(self):
        d=c.Connections(self.h,"file")
        with patch.object(c,"inspect_local",return_value="COM98") as probe:
            for k in c.METHODS:
                d.choice.setCurrentIndex(d.choice.findData(k))
                self.assertEqual(d.go.isHidden(),k not in ("file","elm","external"))
                self.assertNotIn("COM98",d.result.toPlainText())
                if k=="elm":d.check.click()
            probe.assert_called_once_with("elm")
        d.reject()

    def test_reader_switch(self):
        seen=[]
        def choose():
            w=self.app.activeModalWidget()
            w.choice.setCurrentIndex(w.choice.findData("elm"))
            w.go.click()
        def close():
            d=self.app.activeModalWidget()
            if not isinstance(d,diagnosis.Reader):
                QTimer.singleShot(15,close)
                return
            seen.append((d.report,d.read.isEnabled(),self.h.updates.isEnabled(),ui.blocked(self.h)))
            d.reject()
        with patch.object(diagnosis,"ports",return_value=[]),patch.object(diagnosis,"snapshot") as fn:
            QTimer.singleShot(15,choose)
            QTimer.singleShot(40,close)
            self.h.connect_btn.click()
            fn.assert_not_called()
        self.assertEqual(seen,[(None,False,False,True)])
        self.assertTrue(self.h.updates.isEnabled())
        self.assertFalse(self.h.reading)
        self.assertFalse(self.h.raw)

    def test_gui_check(self):
        def close():
            d=self.app.activeModalWidget()
            if d.job:QTimer.singleShot(20,close)
            else:d.reject()
        with patch.object(r,"latest",side_effect=HTTPError(r.API,404,"no",None,None)):
            QTimer.singleShot(40,close)
            self.h.updates.click()
        self.assertIn("404",self.h.last_check.text())
        self.assertEqual(self.h.last_check.text(),ui.last())

    def test_gui_block(self):
        d=ui.Updates(self.h)
        self.h.reading=True
        with patch.object(r,"latest") as latest:
            d.check.click()
            latest.assert_not_called()
        self.h.reading=False
        for value,word in [(None,"Keine neuere"),(self.info,"2.4.0"),(OSError(),"nicht erreichbar")]:
            with patch.object(r,"latest",return_value=value,side_effect=value if isinstance(value,Exception) else None):
                d.check.click()
                self.wait(d)
                self.assertIn(word,d.status.text())
                self.assertTrue(d.install.isHidden())
        d.reject()

    def test_manifest_asset(self):
        name=self.info["name"]
        def asset(n):
            return dict(name=n,browser_download_url=r.ROOT+"/download/v2.4.0/"+n,state="uploaded",size=4,digest="sha256:"+self.info["sha"])
        data=dict(tag_name="v2.4.0",html_url=r.ROOT+"/tag/v2.4.0",draft=False,prerelease=False,published_at="2026",assets=[asset(name)])
        for count in range(3):
            with patch("urllib.request.build_opener") as op:
                response=io.BytesIO(json.dumps(data).encode())
                response.url=r.API
                op.return_value.open.return_value=response
                if count==1:self.assertEqual(r.latest()["version"],"2.4.0")
                else:
                    with self.assertRaises(ValueError):r.latest()
            data["assets"].append(asset(name+".p7m"))

    def test_gui_fixture(self):
        with patch.object(r,"TRUSTED_SIGNERS",{"TEST"}),patch.object(ui,"enabled",return_value=True),patch.dict(os.environ,LOCALAPPDATA=str(self.root)),patch.object(r,"latest",return_value=self.info),patch.object(r,"fetch_manifest"),patch("urllib.request.build_opener") as op,patch.object(r,"launch") as launch:
            for body,signer,ok in [(b"fake",True,False),(b"test",False,False),(b"test",True,True)]:
                d=ui.Updates(self.h)
                d.check.click()
                self.wait(d)
                self.assertFalse(d.install.isEnabled())
                op.return_value.open.return_value=io.BytesIO(body)
                with patch.object(r,"decode_signed",return_value=r.payload(self.info)),patch.object(r,"signature_ok",return_value=signer):
                    d.confirm.click()
                    d.install.click()
                    self.wait(d)
                    self.assertEqual(bool(d.path),ok)
                    launch.assert_not_called()
                    if ok:
                        d.confirm.click()
                        d.install.click()
                        self.wait(d)
                        launch.assert_called_once()
                d.reject()

    @unittest.skipUnless(os.name=="nt","Windows local inventory")
    def test_windows_local(self):
        for mode in ("elm","enet","icom","kcan","j2534"):
            self.assertIn("Keine Fahrzeugantwort",c.inspect_local(mode))

    @unittest.skipUnless(os.name!="nt" and shutil.which("openssl"),"OpenSSL Linux test only")
    def test_ephemeral_cms(self):
        def run(*args):
            return subprocess.run(["openssl",*args],cwd=self.root,check=True,capture_output=True).stdout
        for name in ("owner","other"):
            run("req","-x509","-newkey","rsa:2048","-nodes","-keyout",name+".key","-out",name+".crt","-days","1","-subj","/CN=KM Test "+name)
        (self.root/"manifest").write_bytes(r.payload(self.info))
        for name in ("owner","other"):
            run("cms","-sign","-binary","-nodetach","-in","manifest","-signer",name+".crt","-inkey",name+".key","-md","sha256","-outform","DER","-out",name+".p7m")
        def verified(path):
            try:return run("cms","-verify","-binary","-inform","DER","-in",str(path),"-CAfile","owner.crt","-no-CApath","-no-CAstore")
            except subprocess.CalledProcessError:raise ValueError("signature") from None
        with patch.object(r,"decode_signed",side_effect=verified):
            r.check_manifest(self.info,"owner.p7m")
            with self.assertRaises(ValueError):r.check_manifest(self.info,"other.p7m")
            p=self.root/"owner.p7m"
            p.write_bytes(p.read_bytes().replace(b"stable",b"broken"))
            with self.assertRaises(ValueError):r.check_manifest(self.info,p)
