"""Local native reports, strict parsing and explicit redacted export."""
import math
import json
import re
from datetime import datetime
from .readings import PIDS, GUIDE, decode_frames, valid_value
from .hu_package import SIGNALS
from .diagnosis import inventory

CHANNELS={k:(title,u) for group in SIGNALS.values() for k,title,u in group}
CATEGORIES={"dpf_faults":"DPF","egr_faults":"AGR","scr_faults":"SCR"}
LIMIT=262144


def check(valid):
    if not valid:
        raise ValueError("Format, Einheit oder Zuordnung prüfen.")


def unique(items):
    result=dict(items)
    check(len(result)==len(items))
    return result


def timestamp(raw):
    check(isinstance(raw,str) and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|[+-]\d\d:\d\d)",raw))
    return datetime.fromisoformat(raw.replace("Z","+00:00")).isoformat()


def fault(code,unit="Unbekannt",status="Offen",detail=""):
    check(re.fullmatch(r"[PBCU][0-3][0-9A-F]{3}",code) and code!="P0000")
    check(re.fullmatch(r"VAG [0-9A-F]{2}|DPF|AGR|SCR|OBD-II|Unbekannt",unit))
    check(re.fullmatch("Offen|Gespeichert|Import|Not Present|Present|Intermittent|Nicht vorhanden|Vorhanden|Sporadisch",status,re.I|re.ASCII))
    check(re.fullmatch("(?:[0-9A-F]{2})?",detail))
    return dict(code=code,unit=unit,status=status,detail=detail)


def blank(origin):
    return dict(schema="km.workshop/1",origin=origin,vehicle_verified=False,at=None,
                modules=[],faults_read=False,codes=[],signals=[],values=[],curves=[])


def curves(lines):
    check(2<=len(lines)<=1000)
    pts=[]
    for row in lines:
        cells=row.split(";")
        check(len(cells)==3 and all(re.fullmatch(r"[0-9]{1,5}(?:[.,][0-9]{1,3})?",n.strip()) for n in cells))
        rpm,a,b=[float(n.replace(",",".")) for n in cells]
        check(rpm.is_integer() and (pts[-1]["rpm"] if pts else 0)<rpm<=30000 and max(a,b)<=30000)
        pts.append(dict(rpm=int(rpm),vorher_nm=a,nachher_nm=b,
                        vorher_kw=round(a*rpm*math.pi/30000,2),nachher_kw=round(b*rpm*math.pi/30000,2)))
    return pts


def values(rows,masks=None):
    seen=set()
    out=[]
    check(isinstance(rows,list) and 1<=len(rows)<=len(PIDS))
    if masks is not None:
        check(isinstance(masks,dict) and "0100" in masks and set(masks)<={"0100","0120","0140"})
        check(all(re.fullmatch("[0-9A-F]{8}",x) for x in masks.values()))
        for key,prev in (("0120","0100"),("0140","0120")):
            if key in masks:check(prev in masks and int(masks[prev],16)&1)
    for row in rows:
        key=row["pid"]
        check(re.fullmatch("01[0-9A-F]{2}",key) and key not in seen)
        seen.add(key)
        p=int(key[2:],16)
        title,unit,*_=PIDS[p]
        check(unit==row["unit"])
        if masks is not None:
            mask=int(masks[f"01{(p-1)&~31:02X}"],16)
            check(row["supported"] is bool(mask & (1 << (31-(p-1)%32))))
            if not row["supported"]:
                check(row["value"] is None)
                continue
        check(valid_value(p,row["value"]))
        out.append(dict(pid=key,label=title,unit=unit,value=row["value"]))
    check(out)
    return out


def from_doc(d):
    schema=d["schema"]
    r=blank("KM · lokaler Import")
    if schema in ("km.obd.snapshot/1","km.obd.snapshot/2","km.obd.read/1"):
        r["at"]=timestamp(d["measured_utc"])
        if schema=="km.obd.read/1":
            check(d["source"]=="OBD-II CAN" and d["request"]=="03" and isinstance(d["values"],list)
                  and len(d["values"])<=31 and len(set(d["values"]))==len(d["values"]))
            r["codes"]=[fault(x,"OBD-II","Gespeichert") for x in d["values"]]
            r["faults_read"]=True
        else:
            check(d["source"]=="OBD-II Mode 01")
            masks={"0100":d["support_0100"]} if schema.endswith("/1") else d["support"]
            check(masks is not None)
            r["values"]=values(d["sensors"],masks)
    elif schema=="km.inventory/1":
        inventory(json.dumps(d,ensure_ascii=False))
        seen=set()
        r["inventory"]=[]
        for item in d["units"]:
            address=item["address"].upper().removeprefix("0X").lstrip("0") or "0"
            check(address not in seen)
            seen.add(address)
            r["inventory"].append([item[k] for k in ("address","ecu","hardware","software")])
    elif schema in ("km.diagnostics/1","km.hu.signals/1"):
        check(isinstance(d["source"],str) and d["source"].strip() and isinstance(d["readings"],dict))
        r["at"]=timestamp(d["measured_at"])
        for key,entry in d["readings"].items():
            if schema=="km.diagnostics/1" and key in CATEGORIES:
                check(entry["unit"]=="codes" and isinstance(entry["value"],list) and len(entry["value"])<=64)
                r["codes"].extend(fault(x,CATEGORIES[key],"Import") for x in entry["value"])
            else:
                check(schema!="km.diagnostics/1" or key in ("dpf_pressure","regeneration","exhaust_temperature"))
                r["signals"].append(signal(key,entry))
    elif schema=="km.workshop/1":
        check(d["vehicle_verified"] is False)
        if d["at"] is not None:r["at"]=timestamp(d["at"])
        check(all(isinstance(d[k],list) for k in ("codes","modules","curves","values","signals")))
        check(len(d["codes"])<=256 and len(d["signals"])<=len(CHANNELS) and len(d["modules"])<=256)
        r["codes"]=[fault(x["code"],x["unit"],x["status"],x.get("detail","")) for x in d["codes"]]
        for m in d["modules"]:
            check(re.fullmatch("VAG [A-F0-9]{2}",m) and m not in r["modules"])
            r["modules"].append(m)
        if d["curves"]:r["curves"]=curves([";".join(str(x[k]) for k in ("rpm","vorher_nm","nachher_nm")) for x in d["curves"]])
        if d["values"]:r["values"]=values(d["values"])
        for x in d["signals"]:
            check(x["key"]!="regeneration" and all(x["key"]!=z["key"] for z in r["signals"]))
            r["signals"].append(signal(x["key"],x))
        r["faults_read"]=d["faults_read"] is True
        check(sum(map(bool,[r["values"],r["curves"],r["modules"] or r["signals"] or r["codes"] or r["faults_read"]]))==1)
    else:
        raise ValueError("Unbekanntes Format")
    check(any(r[k] for k in ("values","signals","codes","curves","faults_read","modules","inventory") if k in r))
    return r


def signal(key,row):
    title,unit=CHANNELS[key]
    v=row["value"]
    check(row["unit"]==unit)
    if unit=="status":
        check(isinstance(v,str) and v.isprintable() and v.strip() and len(v)<=50)
    else:
        check(type(v) in (float,int) and abs(v)<=1e9 and (key!="rpm" or 0<=v<=16383.75))
    return dict(key=key,label=title,unit=unit,value=v)


def parse(text,method="auto"):
    check(isinstance(text,str) and 0<len(text.encode("utf-8"))<=LIMIT and "\0" not in text)
    text=text.strip().removeprefix("\ufeff")
    if text.startswith("{"):
        return from_doc(json.loads(text,object_pairs_hook=unique))
    lines=[x.strip() for x in text.splitlines() if x.strip()]
    check(0<len(lines)<=5000 and all(len(x)<=1000 for x in lines))
    if lines[0].lower()=="rpm;vorher_nm;nachher_nm":
        r=blank("Prüfstand · CSV-Import")
        r["curves"]=curves(lines[1:])
        return r
    if re.match(r"^41\s*00",lines[0]):
        r=blank("OBD-II · Textimport")
        r["values"]=values(decode_frames(lines)[0])
        return r
    op=method=="opcom" or (method=="auto" and re.search(r"\bOP[- ]?COM\b|Total number of fault codes\s*:",text,re.I))
    vag=method=="vag" or (method=="auto" and not op and re.search(r"^(Adresse|Address)\s+[0-9a-f]{2}:",text,re.I|re.M))
    r=blank(("OP-COM" if op else "VCDS" if vag else "Carly" if method=="carly" else "Fehlercodes")+" · Textauszug")
    unit="Unbekannt"
    expected=last=None
    for line in lines:
        count=op and re.match(r"Total number of fault codes\s*:\s*([0-9]{1,3})$",line,re.I)
        if count:
            check(expected is None or expected==len(r["codes"]))
            expected=len(r["codes"])+int(count[1])
            last=None
            continue
        section=vag and re.match(r"(?:Adresse|Address)\s+([0-9A-F]{2}):",line,re.I)
        if section:
            unit="VAG "+section[1].upper()
            if unit not in r["modules"]:r["modules"].append(unit)
            continue
        code=re.match(r"([PBCU][0-3][0-9A-F]{3})(?:[-:]([0-9A-F]{2}))?(?=$|\s|:|,|;)",line.upper())
        if code:
            check(len(r["codes"])<256)
            last=fault(code[1],unit,detail=code[2] or "")
            r["codes"].append(last)
        if op and last:
            detail=re.search(r"\(([0-9a-f]{2})\)\s*-\s*(Not Present|Present|Intermittent|Nicht vorhanden|Vorhanden|Sporadisch)$",line,re.I|re.ASCII)
            if detail:
                last.update(detail=detail[1].upper(),status=detail[2])
                last=None
            elif not code:last=None
    check((expected is None or expected==len(r["codes"])) and (r["codes"] or r["modules"]))
    return r


def redacted(report):
    """No free text, local paths, VIN, units of inventory, serials or model."""
    result={k:v for k,v in report.items() if k!="inventory"}
    result["signals"]=[x for x in report["signals"] if x["unit"]!="status"]
    data=from_doc(result)
    data["origin"]=report["origin"]
    return data


def table(r):
    for code in r["codes"]:
        title,tip=GUIDE.get(code["code"],("Herstellerzuordnung offen","Steuergerät und Softwarestand im Herstellerprüfplan abgleichen."))
        yield (code["code"]+("-"+code["detail"] if code["detail"] else ""),code["unit"],code["status"],title+" · "+tip)
    if not r["codes"] and r["faults_read"]:
        yield ("03","OBD-II","0 Codes","Nur diese Einzelantwort. Keine Aussage zu weiteren Steuergeräten.")
    for m in r["modules"]:
        if not any(x["unit"]==m for x in r["codes"]):
            yield (m,"VCDS","Offen","Keine standardisierte Fehlerzeile erkannt.")
    for x in r["values"]+r["signals"]:
        yield (x.get("pid","Bericht"),x["label"],str(x["value"]),x["unit"])
    for row in r.get("inventory",[]):
        yield tuple(row)
    for pt in r["curves"]:
        yield (str(pt["rpm"])+" U/min","Vorher / nachher",
               f'{pt["vorher_nm"]:g} / {pt["nachher_nm"]:g} Nm',
               f'{pt["vorher_kw"]:g} / {pt["nachher_kw"]:g} kW')
