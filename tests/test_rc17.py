"""Isolated dashboard inputs. Never opens a port or an external process."""
from datetime import datetime, timezone
import json
from pathlib import Path
import statistics
from time import perf_counter_ns
import unittest
from unittest.mock import patch

from PySide6.QtWidgets import QApplication,QFileDialog
from PySide6.QtCore import QTimer
from kmtoolkit import drive as d, reports, diagnosis
from kmtoolkit.desktop import Manager
from kmtoolkit.home import Home
from kmtoolkit.workshop import Workshop
from kmtoolkit.drive_ui import Drive

FIXTURE=Path(__file__).parent/"fixtures"/"drive-offline.json"
TEXT=FIXTURE.read_text(encoding="utf-8")


def pressure(n):
    return reports.from_doc(dict(schema="km.diagnostics/1",source="fixture",
        measured_at=f"2026-01-02T00:00:0{n}Z",readings={"dpf_pressure":dict(unit="mbar",value=n)}))


class Signals(unittest.TestCase):
    def test_correct_conversion_and_provenance(self):
        f=d.capture(TEXT)
        self.assertEqual(f.origin,d.Origin.DEMO)
        for key,n in dict(oil=97,coolant=90,rpm=2200,boost=83,map=183,ambient=100,torque=280).items():
            self.assertEqual(f.get(key).number,n)
        for k in ("dpf","soot","ash","absolute"):
            self.assertIsNone(f.get(k).number)
        self.assertEqual(d.capture(TEXT.replace('"test"','"measurement"')).origin,d.Origin.IMPORT)

    def test_bad_inputs(self):
        for src in ("", "[]",TEXT[:-9],TEXT+"{}",TEXT.replace('"test"','"direct"'),
                    TEXT.replace('2026-01','2099-01'),TEXT.replace('00Z','00'),
                    TEXT.replace('41000830','41000000'),TEXT.replace('414000000011','414000000010'),
                    TEXT.replace("4162C3","4162C301"),TEXT.replace("41630190","416201"),
                    TEXT.replace("415C89","415CF"),TEXT.replace("410582","430582"),
                    TEXT.replace('"123"','"124"',1),TEXT.replace('"123"','"FFF"'),
                    TEXT.replace('"ms": 0','"ms": true'),TEXT.replace('"ms": 0','"ms": -1'),
                    TEXT.replace('"ms": 320','"ms": 12'),TEXT.replace('"ms": 320','"ms": 5001'),
                    TEXT.replace('"ms": 320','"ms": 300,"ms":320'),TEXT.replace('"ms": 320','"ms": NaN'),
                    "a"*16385):
            with self.subTest(prefix=src[:15]),self.assertRaises(ValueError):d.capture(src)

    def test_missing_pairs_and_latency(self):
        doc=json.loads(TEXT)
        doc["frames"][-1]["ms"]=788
        self.assertEqual(d.capture(json.dumps(doc)).get("torque").number,280)
        doc["frames"][-1]["ms"]=789
        self.assertIsNone(d.capture(json.dumps(doc)).get("torque").number)
        doc["frames"]=doc["frames"][:-3]
        self.assertIsNone(d.capture(json.dumps(doc)).get("boost").number)
        self.assertIsNone(d.capture(TEXT.replace("41630190","41630000")).get("torque").number)
        self.assertEqual(d.capture(TEXT.replace("410BB7","410B50")).get("boost").number,-20)
        self.assertEqual(d.capture(TEXT.replace("4162C3","41627D")).get("torque").number,0)

    def test_source_separation(self):
        packet=diagnosis.measurement({"identity":"ELM327 v2.2","caps":"410008100000",
                                    "0105":"41055A","010C":"410C0FA0"})
        f=d.project(reports.from_doc(packet),True)
        self.assertEqual(f.origin,d.Origin.SAMPLE)
        self.assertEqual(f.get("coolant").number,50)
        self.assertIsNone(f.get("oil").number)
        self.assertIsNone(f.get("torque").number)
        self.assertIsNone(f.get("boost").number)
        with self.assertRaises(ValueError):d.project(reports.parse("P0401"))
        direct=reports.from_doc(dict(schema="km.hu.signals/1",source="test",
            measured_at="2026-01-01T00:00:00Z",readings=dict(boost_actual=dict(value=1900,unit="mbar"),
            ambient=dict(value=1000,unit="mbar"),ash=dict(value=2,unit="g"))))
        frame=d.project(direct)
        self.assertEqual(frame.get("absolute").number,1900)
        self.assertEqual(frame.get("ash").number,2)
        self.assertIsNone(frame.get("boost").number)
        self.assertIsNone(frame.get("ambient").number)

    def test_dpf_and_units(self):
        self.assertEqual(d.project(pressure(0)).get("dpf").number,0)
        for unit,num in [("kPa",25),("mbar",True),("mbar",float("nan")),("mbar",-100000)]:
            r=pressure(2)
            r["signals"][0].update(unit=unit,value=num)
            with self.assertRaises(ValueError):d.project(r)
        empty=pressure(2)
        empty["at"]=None
        with self.assertRaises(ValueError):d.project(empty)

    def test_stale_and_clock_reset(self):
        flow=d.Freshness()
        self.assertFalse(flow.accept(d.capture(TEXT),100,100))
        self.assertFalse(flow.accept(d.project(pressure(1),True),100,100))
        def fresh():return d.build(d.Origin.SAMPLE,datetime.now(timezone.utc).isoformat(),{"oil":0})
        self.assertTrue(flow.accept(fresh(),100,101))
        self.assertEqual(flow.inspect(150).get("oil").number,0)
        self.assertIsNone(flow.inspect(2100))
        self.assertIsNone(flow.inspect(101))
        for rx,now in ((100,200),(50,200),(300,299),(300,2300)):
            self.assertFalse(flow.accept(fresh(),rx,now))
            self.assertIsNone(flow.inspect(now))
        self.assertTrue(flow.accept(fresh(),4000,4001))
        flow.clear()
        self.assertIsNone(flow.inspect(4002))

    def test_parse_budget(self):
        durations=[]
        for i in range(525):
            start=perf_counter_ns()
            f=d.capture(TEXT)
            dur=(perf_counter_ns()-start)/1e6
            if i>=25:durations.append(dur)
        self.assertEqual(f.get("torque").number,280)
        p95=sorted(durations)[474]
        print(f"Drive parse 500 · median {statistics.median(durations):.3f} ms · P95 {p95:.3f} ms",flush=True)
        self.assertLess(p95,20)


class Dashboard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        self.w=Workshop()
        self.addCleanup(self.w.close)

    def test_native_route_offline(self):
        seen=[]
        h=Home(Manager())
        self.addCleanup(h.close)
        h.show()
        def check():
            dlg=self.app.activeModalWidget()
            try:
                if isinstance(dlg,Workshop):
                    QTimer.singleShot(80,check)
                    dlg.drive.click()
                elif isinstance(dlg,Drive):
                    seen.append((dlg.frame,dlg.dial.reading.number,dlg.rows.button(0).quantity))
                    with patch.object(QFileDialog,"getOpenFileName",return_value=(str(FIXTURE.resolve()),"")):
                        dlg.load.click()
                    dlg.tabs.button(1).click()
                    seen.append((dlg.dial.reading.number,"OFFLINE-DEMO" in dlg.origin.text()))
                    dlg.tabs.button(2).click()
                    seen.append((dlg.dial.reading.number,dlg.rows.button(0).quantity))
                    dlg.ingest("{}")
                    seen.append((dlg.frame,dlg.dial.reading.number))
            finally:
                if dlg:dlg.reject()
        with patch.object(diagnosis,"snapshot") as transport:
            QTimer.singleShot(80,check)
            h.workshop.click()
            transport.assert_not_called()
        self.assertEqual(seen,[(None,None,"Nicht verfügbar"),(83,True),(None,"Nicht verfügbar"),(None,None)])

    def test_history_does_not_merge(self):
        self.w.display(pressure(1))
        self.w.append(pressure(2))
        dlg=Drive(self.w)
        self.addCleanup(dlg.close)
        self.assertEqual(dlg.active,2)
        self.assertEqual(dlg.dial.reading.number,2)
        dlg.slider.setValue(0)
        self.assertEqual(dlg.dial.reading.number,1)
        self.assertIsNone(dlg.frame.get("torque").number)
        self.assertEqual(dlg.frame.origin,d.Origin.IMPORT)

    def test_render_budget(self):
        dlg=Drive(self.w)
        self.addCleanup(dlg.close)
        dlg.resize(880,540)
        dlg.show()
        dlg.ingest(TEXT)
        self.app.processEvents()
        durations=[]
        for i in range(36):
            start=perf_counter_ns()
            dlg.tabs.button(i%3).click()
            dlg.rows.button(i%4).click()
            pix=dlg.grab()
            self.assertFalse(pix.isNull())
            if i>=6:durations.append((perf_counter_ns()-start)/1e6)
        p95=sorted(durations)[28]
        print(f"Drive render 30 · median {statistics.median(durations):.3f} ms · P95 {p95:.3f} ms",flush=True)
        self.assertLess(p95,250)
