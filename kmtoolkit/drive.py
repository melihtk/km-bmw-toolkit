"""KM Drive. Typed read-only projection of one measurement, never an ECU client."""
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
import json
import math
import re
from . import reports

MAX_AGE_MS = 2000
PAIR_MS = 500


class Origin(Enum):
    IMPORT = "Datei / Zuordnung ungeprüft"
    SAMPLE = "OBD-II / Port geschlossen"
    DEMO = "OFFLINE-DEMO / SYNTHETISCH"


@dataclass(frozen=True)
class Channel:
    key: str
    label: str
    unit: str
    low: float
    high: float
    proof: str


# Presentation bounds, never warning thresholds or calibration parameters.
CHANNELS = (
    Channel("oil", "Motoröl", "°C", -40, 215, "01 5C"),
    Channel("coolant", "Kühlmittel", "°C", -40, 215, "01 05"),
    Channel("boost", "Ladedruck rel.", "kPa", -255, 255, "01 0B − 01 33"),
    Channel("torque", "Drehmoment", "Nm", -81919, 85196, "01 62 × 01 63"),
    Channel("map", "Saugrohr abs.", "kPa", 0, 255, "01 0B"),
    Channel("ambient", "Umgebung", "kPa", 0, 255, "01 33"),
    Channel("rpm", "Drehzahl", "U/min", 0, 16383.75, "01 0C"),
    Channel("absolute", "Ladedruck abs.", "mbar", 0, 10000, "boost_actual"),
    Channel("dpf", "DPF-Differenz", "mbar", -2000, 5000, "dpf_pressure"),
    Channel("exhaust", "Abgastemperatur", "°C", -50, 1400, "exhaust_temperature"),
    Channel("soot", "Rußmasse", "g", 0, 5000, "soot"),
    Channel("ash", "Aschemasse", "g", 0, 10000, "ash"),
)
BY_KEY = {item.key:item for item in CHANNELS}
MAPPING = {"015C":"oil","0105":"coolant","010B":"map","0133":"ambient","010C":"rpm",
           "rpm":"rpm","boost_actual":"absolute","dpf_pressure":"dpf",
           "exhaust_temperature":"exhaust","soot":"soot","ash":"ash"}


@dataclass(frozen=True)
class Value:
    channel: Channel
    number: float | None
    note: str


@dataclass(frozen=True)
class Frame:
    origin: Origin
    stamp: str
    values: tuple[Value, ...]

    def get(self,key):
        return next(v for v in self.values if v.channel.key==key)


def require(ok):
    if not ok:raise ValueError("Zeit, Kennung, Einheit oder Messdaten ungültig.")


def number(v):
    return type(v) in (int,float) and -1e8<=v<=1e8 and math.isfinite(v)


def stamp(raw):
    value=reports.timestamp(raw)
    require(datetime.fromisoformat(value)<=datetime.now(timezone.utc))
    return value


def build(origin,at,items,notes=None):
    require(isinstance(origin,Origin))
    notes=notes or {}
    result=[]
    for c in CHANNELS:
        val=items.get(c.key)
        if val is not None:
            require(number(val) and c.low<=val<=c.high)
        result.append(Value(c,val,notes.get(c.key,c.proof)))
    return Frame(origin,stamp(at),tuple(result))


def project(report,direct=False):
    """Only normalized RC16 workshop reports. No joining across files or timestamps."""
    try:
        require(report["schema"]=="km.workshop/1" and report["at"])
        doc=reports.from_doc(report)
        items={}
        notes={"torque":"Zeitpaar 01 62 / 63 fehlt","boost":"Zeitpaar 01 0B / 33 fehlt"}
        for row in doc["values"]+doc["signals"]:
            code=row.get("pid") or row["key"]
            if code not in MAPPING:continue
            key=MAPPING[code]
            require(row["unit"]==BY_KEY[key].unit and key not in items)
            items[key]=row["value"]
            notes[key]=code if "pid" in row else "Bericht · "+code
        require(items)
        return build(Origin.SAMPLE if direct else Origin.IMPORT,doc["at"],items,notes)
    except (KeyError,TypeError,OverflowError,AttributeError,IndexError) as exc:
        raise ValueError("Keine zuordenbaren Messwerte.") from exc


def capture(text):
    """One short, single-source, recorded Mode 01 group with support pages."""
    require(type(text) is str and 0<len(text)<=16384)
    try:
        d=json.loads(text,object_pairs_hook=reports.unique)
        require(isinstance(d,dict) and set(d)=={"schema","purpose","at","frames"})
        require(d["schema"]=="km.drive.obd/1" and d["purpose"] in ("measurement","test"))
        rows=d["frames"]
        require(isinstance(rows,list) and 2<=len(rows)<=11)
        masks={}
        raw={}
        source=None
        last=-1
        for row in rows:
            require(isinstance(row,dict) and set(row)=={"ecu","ms","reply"})
            ecu=row["ecu"]
            require(re.fullmatch(r"[0-9A-F]{3}|[0-9A-F]{8}",ecu))
            require(int(ecu,16)<(2048 if len(ecu)==3 else 1<<29))
            if source is None:source=ecu
            require(source==ecu)
            ms=row["ms"]
            require(type(ms) is int and last<=ms<=5000 and ms>=0)
            last=ms
            require(re.fullmatch(r"41(?:[0-9A-F]{2}){2,5}",row["reply"]))
            data=bytes.fromhex(row["reply"])
            pid=data[1]
            require(pid not in raw and pid not in masks)
            value=int.from_bytes(data[2:],"big")
            if pid in (0,32,64,96):
                require(len(data)==6 and (not pid or masks.get(pid-32,0)&1))
                masks[pid]=value
            else:
                require(pid in (5,11,12,51,92,98,99))
                require(len(data)==(4 if pid in (12,99) else 3))
                require(masks.get((pid-1)&~31,0)&(1<<(31-(pid-1)%32)))
                raw[pid]=(value,ms)
        require(raw)
        items={}
        notes={}
        for pid,key,scale,offset in ((92,"oil",1,-40),(5,"coolant",1,-40),
                (11,"map",1,0),(51,"ambient",1,0),(12,"rpm",4,0)):
            if pid in raw:items[key]=raw[pid][0]/scale+offset
        for key,p,q in (("boost",11,51),("torque",98,99)):
            if p not in raw or q not in raw:
                notes[key]="PID-Paar fehlt"
                continue
            delay=abs(raw[p][1]-raw[q][1])
            if delay>PAIR_MS:
                notes[key]="Zeitabstand > 500 ms"
                continue
            x,y=raw[p][0],raw[q][0]
            if y==0:
                notes[key]="Referenz fehlt"
                continue
            items[key]=x-y if key=="boost" else (x-125)*y/100
            notes[key]=f"Berechnet · Δt {delay} ms"
        return build(Origin.DEMO if d["purpose"]=="test" else Origin.IMPORT,d["at"],items,notes)
    except (TypeError,KeyError,AttributeError,IndexError,RecursionError,OverflowError) as exc:
        raise ValueError("Keine eindeutige Einzelquelle.") from exc


class Freshness:
    """Monotonic host boundary. Stored reports always remain historical."""
    def __init__(self):
        self.clear()

    def clear(self):
        self._frame=None
        self._last=None
        self._expires=None

    def accept(self,frame,received_ms,now_ms):
        prior=self._last
        self._frame=None
        valid=(isinstance(frame,Frame) and frame.origin is Origin.SAMPLE
               and type(received_ms) is int and type(now_ms) is int
               and 0<=received_ms<=now_ms and now_ms-received_ms<MAX_AGE_MS
               and (prior is None or received_ms>prior))
        if valid:
            age=(datetime.now(timezone.utc)-datetime.fromisoformat(frame.stamp)).total_seconds()*1000
            valid=0<=age<MAX_AGE_MS
        if valid:
            self._frame=frame
            self._last=received_ms
            self._expires=min(received_ms+MAX_AGE_MS,now_ms+MAX_AGE_MS-age)
        return valid

    def inspect(self,now_ms):
        if (self._frame is None or type(now_ms) is not int or
                not self._last<=now_ms<self._expires):
            self._frame=None
        return self._frame
