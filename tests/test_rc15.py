"""Isolated software tests. No physical adapter or external connection."""
from datetime import datetime
import json
import subprocess
import threading
import time
import unittest
from unittest.mock import patch
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from kmtoolkit import adapters, diagnosis as d, reports as r, readings as m
from kmtoolkit.workshop import Workshop, pdf
from kmtoolkit.connections import Connections, METHODS
from kmtoolkit.desktop import Manager
from kmtoolkit.home import Home

PACKET={"0100":"41 00 08 10 00 01","0120":"412020000001","0140":"414040000000",
        "0105":"41055A","010C":"410C0FA0","0123":"41230064","0142":"4142300C"}
ELM="ELM327 v2.2"


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def test_usb_identity_no_serial(self):
        for name in (r"USB\VID_0403&PID_6001\private",r"FTDIBUS\VID_0403+PID_6001+private\0000"):
            self.assertEqual(adapters.usb_id(name),"0403:6001")
        self.assertIsNone(adapters.usb_id("USB VID_1"))
        names=adapters.describe(["COM5"],{"COM5":"0403:6001","COM6":"other"})
        self.assertEqual(names,["COM5   ·   USB 0403:6001"])
        self.assertNotIn("ELM",str(names))

    def test_profiles(self):
        self.assertEqual(set(METHODS),set(adapters.PROFILES))
        with patch.object(adapters,"devices",return_value={}),patch.object(d,"snapshot") as hw:
            dlg=Connections(None,"file")
            for key,profile in adapters.PROFILES.items():
                dlg.choice.setCurrentIndex(dlg.choice.findData(key))
                self.assertEqual(not dlg.report.isHidden(),profile.transport=="codes")
                self.assertEqual(not dlg.go.isHidden(),profile.transport in ("local","serial"))
                self.assertEqual(not dlg.bmw.isHidden(),key in ("enet","file","kcan"))
            dlg.reject()
            hw.assert_not_called()

    def test_extended(self):
        snap=m.expanded(PACKET,ELM)
        row=r.parse(json.dumps(snap))
        self.assertEqual({e["pid"]:e["value"] for e in row["values"]},
                         {"0105":50,"010C":1000,"0123":1000,"0142":12.3})
        self.assertFalse(row["vehicle_verified"])
        self.assertNotIn(ELM,json.dumps(row))
        self.assertEqual(len(m.PIDS),15)

    def test_missing_and_conflicting(self):
        for key in PACKET:
            with self.assertRaises(ValueError):m.expanded({k:v for k,v in PACKET.items() if k!=key},ELM)
        for text in ("41 0C","410C0FA0\r410C0FA1","410D32","NO DATA","7E8 04 41 0C 0F A0"):
            with self.assertRaises(ValueError):m.expanded({**PACKET,"010C":text},ELM)
        with self.assertRaises(ValueError):m.expanded({**PACKET,"0100":"410008100000"},ELM)
        with self.assertRaises(ValueError):m.expanded({"0100":"410000000000"},ELM)

    def test_imports(self):
        report=r.parse("Adresse 01: Engine\nP0401\nAddress 02: Transmission\nP0101")
        self.assertEqual([x["unit"] for x in report["codes"]],["VAG 01","VAG 02"])
        op=r.parse("OP-COM\nTotal number of fault codes: 1\nP0401 (01) - Not Present")
        self.assertEqual(op["codes"][0]["status"],"Not Present")
        self.assertEqual(r.parse("P0128","carly")["codes"][0]["code"],"P0128")
        self.assertEqual(r.parse("410000100000\n410C0FA0")["values"][0]["value"],1000)
        for raw in ("Total number of fault codes: 2\nP0401","P0000","001122","410000000000\n410C0FA0",
                    "410000100000\n410C0FA0\n410C0FA1",'{"schema":1,"schema":2}',"X"*(r.LIMIT+1)):
            with self.assertRaises(ValueError):r.parse(raw)

    def test_pdf_redacted(self):
        doc={"source":"private metadata","schema":"km.diagnostics/1","measured_at":"2026-01-02T00:00:00Z",
             "readings":{"dpf_pressure":{"value":15,"unit":"mbar"},
                         "regeneration":{"value":"private status","unit":"status"},
                         "egr_faults":{"value":["P0401"],"unit":"codes"}}}
        clean=r.redacted(r.from_doc(doc))
        self.assertNotIn("private",json.dumps(clean))
        self.assertTrue(pdf(clean).startswith(b"%PDF-"))
        self.assertEqual(r.parse(json.dumps(clean))["signals"][0]["value"],15)
        doc["readings"]["dpf_pressure"]["unit"]="bar"
        with self.assertRaises(ValueError):r.from_doc(doc)

    def test_curves(self):
        value=r.parse("rpm;vorher_nm;nachher_nm\n1000;200;205\n2000;250;255")
        self.assertEqual(value["curves"][0]["vorher_kw"],20.94)
        self.assertEqual(r.redacted(value)["curves"],value["curves"])
        with self.assertRaises(ValueError):r.parse("rpm;vorher_nm;nachher_nm\n1000;220;200\n999;260;210")

    def test_native_entry(self):
        h=Home(Manager())
        h.show()
        h.search.setText("VW Scirocco")
        h.table.selectRow(0)
        self.addCleanup(h.close)
        seen=[]
        def inspect():
            w=self.app.activeModalWidget()
            if isinstance(w,Workshop):
                try:
                    w.input.setPlainText("P0401")
                    w.analyse.click()
                    seen.append(("Scirocco" in w.context,w.pdf.isEnabled(),"AGR" in w.detail.text()))
                    w.input.setPlainText("invalid")
                    seen.append((w.grid.rowCount(),w.pdf.isEnabled()))
                finally:w.reject()
        original=Workshop.exec
        def enter(w):
            QTimer.singleShot(60,inspect)
            QTimer.singleShot(2000,w.reject)
            return original(w)
        with patch.object(Workshop,"exec",enter),patch.object(d,"snapshot") as hw:
            h.workshop.click()
            hw.assert_not_called()
        self.assertEqual(seen,[(True,True,True),(0,False)])
        self.assertFalse(h.reading)

    def test_compare(self):
        w=Workshop()
        self.addCleanup(w.close)
        snap=m.expanded(PACKET,ELM)
        w.process(json.dumps({**snap,"measured_utc":"2026-01-02T10:00:00Z"}))
        newer=r.from_doc({**snap,"measured_utc":"2026-01-02T10:01:00Z"})
        w.append(newer)
        self.assertEqual(w.plot.points[-1][0],60)
        with self.assertRaises(ValueError):w.append(newer)
        w.reset()
        self.assertFalse(w.history or w.current)

    def test_cable_timeout_cancel(self):
        with patch.object(d,"ports",return_value=["COM99"]):
            w=d.Reader(None)
        self.addCleanup(w.close)
        w.port.setCurrentIndex(1)
        w.rate.setCurrentIndex(1)
        w.service.setCurrentIndex(w.service.findData("extended"))
        def read():
            if not w.approved:
                w.confirm.setChecked(True)
                with patch.object(d,"snapshot",return_value=ELM):w.probe.click()
            w.confirm.setChecked(True)
            w.read.click()
        for error in (OSError("cable"),subprocess.TimeoutExpired("test",1),d.ReadFailure("port")):
            with patch.object(d,"snapshot",return_value=m.expanded(PACKET,ELM)):read()
            self.assertTrue(w.save.isEnabled())
            with patch.object(d,"snapshot",side_effect=error):read()
            self.assertFalse(w.report or w.save.isEnabled() or w.history)
        def delayed(*_):
            time.sleep(.15)
            return m.expanded(PACKET,ELM)
        w.confirm.setChecked(True)
        with patch.object(d,"snapshot",return_value=ELM):w.probe.click()
        with patch.object(d,"snapshot",side_effect=delayed):
            QTimer.singleShot(20,w.cancel.click)
            read()
        self.assertIn("Abgebrochen",w.view.toPlainText())
        self.assertFalse(w.history or w.report)
        self.assertTrue(w.refresh.isEnabled())

    def test_can_only(self):
        with patch.object(d,"ports",return_value=["COM99"]),patch.object(adapters,"invoke",
                return_value=json.dumps(dict(PACKET,identity=ELM)).encode()) as run:
            self.assertEqual(d.snapshot("COM99","38400",False,"extended",True,ELM)["schema"],"km.obd.snapshot/2")
            self.assertEqual(run.call_args.args[1]["KM_CAN_REQUIRED"],"1")
            with self.assertRaises(d.ReadFailure):d.snapshot("COM99","38400",False,"04")
            run.assert_called_once()

    def test_cancel_before_port(self):
        stop=threading.Event()
        stop.set()
        with patch.object(subprocess,"Popen") as start,self.assertRaises(adapters.Cancelled):
            adapters.cancellable(stop,adapters.invoke,"",{})
        start.assert_not_called()

    @unittest.skipUnless(d.os.name=="nt","Windows PowerShell only")
    def test_powershell_transport_with_isolated_payload(self):
        # Exercise the exact query selection and mask logic, with no I/O primitives.
        part=d.READ.split(" $stage='vehicle'",1)[1].split("} finally",1)[0]
        self.assertNotIn("$p.",part)
        script="""
$ErrorActionPreference='Stop'
$id='ELM327 v2.2'
function Read-Reply([string]$q) {
 $allowed=@{'0100'='410008100001';'0120'='412020000001';'0140'='414040000000';
 '0105'='41055A';'010C'='410C0FA0';'0123'='41230064';'0142'='4142300C';'ATDPN'='A6'}
 if(!$allowed.ContainsKey($q)){throw 'Unexpected request'}
 return $allowed[$q]
}
""" +part
        decoded=json.loads(adapters.invoke(script,dict(d.os.environ,KM_SERVICE="extended",KM_CAN_REQUIRED="1")))
        self.assertEqual(len(m.expanded(decoded,ELM)["sensors"]),4)

    def test_offline_start_without_browser(self):
        with patch.object(d,"snapshot") as hw,patch.object(adapters,"devices") as usb:
            w=Workshop()
            self.assertFalse(w.pdf.isEnabled() or w.json.isEnabled() or w.current)
            w.close()
            hw.assert_not_called()
            usb.assert_not_called()

    def test_two_samples_and_reset(self):
        with patch.object(d,"ports",return_value=["COM99"]):
            w=d.Reader(None)
        self.addCleanup(w.close)
        for seconds in ("00","02"):
            w.sample(dict(m.expanded(PACKET,ELM),measured_utc="2026-01-02T00:00:"+seconds+"Z"))
        self.assertEqual(len(w.plot.points),2)
        w.port.setCurrentIndex(1)
        self.assertFalse(w.history or w.plot.points)

    def test_local_inventory_not_exported(self):
        row={"series":"Fixture","address":"01","ecu":"fixture","hardware":"HW","software":"SW","source":"test"}
        inv={"schema":"km.inventory/1","series":"Fixture","units":[row]}
        self.assertEqual(len(r.from_doc(inv)["inventory"]),1)
        with self.assertRaises(ValueError):r.redacted(r.from_doc(inv))
        inv["units"].append(dict(row,address="0x1"))
        with self.assertRaises(ValueError):r.from_doc(inv)

    @unittest.skipUnless(d.os.name=="nt","Windows shell link test")
    def test_shortcut_target_before_move(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from windows import setup
        with TemporaryDirectory(prefix="KM test ä ") as temp:
            root=Path(temp)
            target=root/"App with spaces"/"KM-BMW-Toolkit.exe"
            target.parent.mkdir()
            target.write_bytes(b"fixture")
            alt=root/"other.exe"
            alt.write_bytes(b"fixture")
            setup.shortcut(root,target)
            link,checksum=setup.verified_link(root,target)
            self.assertEqual(setup.digest(link),checksum)
            with self.assertRaises(ValueError):setup.verified_link(root,alt)
            self.assertTrue(link.exists())

    def test_build_publish_preserves_previous(self):
        from unittest.mock import Mock
        from windows import build
        source=Mock()
        dest=Mock()
        dest.exists.return_value=False
        dest.is_symlink.return_value=False
        locked=PermissionError("transient test lock")
        locked.winerror=32
        source.rename.side_effect=[locked,None]
        with patch.object(build.time,"sleep") as pause:
            build.publish_directory(source,dest)
            pause.assert_called_once()
        dest.exists.return_value=True
        with self.assertRaises(FileExistsError):build.publish_directory(source,dest)
        self.assertEqual(source.rename.call_count,2)
