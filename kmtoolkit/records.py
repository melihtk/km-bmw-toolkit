"""User-selected anonymous vehicle cases and reference comparisons."""
from datetime import datetime, timezone
import json
import re
from . import archive
from .reports import redacted,from_doc,unique,timestamp
from .vehicles import MODELS,Vehicle

SOURCES=("Import","OBD-II · Einzelmessung","ISTA","VCDS","Anderer Referenztester")
CARS={" · ".join((v.brand,v.model,v.series,v.period)) for v in MODELS}|{""}


def vehicle(item):
    if isinstance(item,Vehicle) and not item.manual and item in MODELS:
        return " · ".join((item.brand,item.model,item.series,item.period))
    return ""


def validate(data):
    if set(data)!={"schema","cases"} or data["schema"]!="km.cases/1":raise ValueError()
    items=data["cases"]
    if not isinstance(items,dict) or len(items)>150:raise ValueError()
    for number,case in items.items():
        if (not re.fullmatch("[0-9]{3,10}",number) or set(case)!={"car","measurements"}
            or case["car"] not in CARS or not isinstance(case["measurements"],list)
            or not 1<=len(case["measurements"])<=100):raise ValueError()
        for row in case["measurements"]:
            if set(row)!={"source","saved","report"} or row["source"] not in SOURCES:raise ValueError()
            timestamp(row["saved"])
            clean=from_doc(row["report"])
            if clean!=row["report"] or clean["curves"]:raise ValueError()
    return data


def decode(raw):
    return validate(json.loads(raw,object_pairs_hook=unique))


def read(base):
    path=archive.safe(base/archive.CASES)
    if not path.exists():return {"schema":"km.cases/1","cases":{}}
    return decode(archive.bounded(path,archive.LIMITS[archive.CASES]))


def append(base,number,car,measurements,source):
    if (not re.fullmatch("[0-9]{3,10}",number) or not measurements or
        source not in SOURCES or car not in CARS):raise ValueError("Aktennummer oder Quelle prüfen.")
    with archive.locked(base):
        data=read(base)
        case=data["cases"].setdefault(number,dict(car=car,measurements=[]))
        if case["car"]!=car:raise ValueError("Fahrzeugauswahl weicht von der vorhandenen Akte ab.")
        rows=case["measurements"]
        for doc in measurements:
            report=from_doc(redacted(doc))
            if report["curves"]:raise ValueError("Prüfstandskurven separat exportieren.")
            if any(row["report"]==report and row["source"]==source for row in rows):
                raise ValueError("Diese Messung ist bereits gespeichert.")
            rows.append(dict(saved=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                             report=report,source=source))
        raw=json.dumps(validate(data),ensure_ascii=False,allow_nan=False).encode()
        if len(raw)>archive.LIMITS[archive.CASES]:raise ValueError("Akte zu groß.")
        archive.write(base/archive.CASES,raw)
    return case


def channels(report):
    return {(x.get("pid") or x["key"],x["label"],x["unit"]):x["value"]
            for x in report["values"]+report["signals"] if x["unit"]!="status"}


def differences(a,b):
    first,second=channels(a),channels(b)
    rows=[]
    for k in sorted(first.keys()|second.keys()):
        x,y=first.get(k),second.get(k)
        delta=f"{y-x:+.5g}" if x is not None and y is not None else "offen"
        rows.append((k[1]+" ("+k[2]+")",str(x) if x is not None else "—",str(y) if y is not None else "—",delta))
    def codes(doc):
        return {x["code"]+("-"+x["detail"] if x.get("detail") else "")+" · "+x["unit"] for x in doc["codes"]}
    for code in sorted(codes(a)|codes(b)):
        def status(doc):
            if code in codes(doc):return "enthalten"
            return "fehlt im Auszug" if doc["codes"] or doc["faults_read"] else "offen"
        rows.append((code,status(a),status(b),"beide" if code in codes(a)&codes(b) else "prüfen"))
    if a["faults_read"] and b["faults_read"] and not codes(a)|codes(b):
        rows.append(("OBD-II 03","0 Codes","0 Codes","Einzelantworten"))
    return rows
