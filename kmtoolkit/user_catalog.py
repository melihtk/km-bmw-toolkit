"""Bounded local catalog files, no executable fields or remote lookups."""
import csv,io,json,re
from pathlib import Path
from PySide6.QtCore import QStandardPaths,QLockFile,QSaveFile,QIODevice
from .catalog import Unit
from .ecu_files import local

FIELDS="vehicle_class brand series model variant since until engine category supplier kind part source".split()
MAX=4*1024*1024

def location():
    return Path(QStandardPaths.writableLocation(QStandardPaths.GenericDataLocation))/"KM"/"BMW-Toolkit"/"inventory-v1.json"

def unique(pairs):
    if len(dict(pairs))!=len(pairs):raise ValueError("Doppeltes Feld.")
    return dict(pairs)

def validated(records):
    if not isinstance(records,list) or not 1<=len(records)<=3000:raise ValueError("1 bis 3000 Einträge erforderlich.")
    seen=set()
    out=[]
    for n,row in enumerate(records,1):
        if not isinstance(row,dict) or set(row)!=set(FIELDS):raise ValueError(f"Spalten in Eintrag {n} prüfen.")
        for k,v in row.items():
            if (not isinstance(v,str) or len(v)>(200 if k=="source" else 60) or not v.isprintable()
                or v.strip()!=v or (k!="until" and not v) or v.startswith(("=","+","@"))):
                raise ValueError(f"Eintrag {n} · Feld {k} prüfen.")
        for v in (row["since"],row["until"]):
            if v and not re.fullmatch(r"(?:19|20)[0-9]{2}-(?:0[1-9]|1[0-2])",v):raise ValueError(f"Eintrag {n} · JJJJ-MM erwartet.")
        if row["until"] and row["until"]<row["since"]:raise ValueError("Zeitraum vertauscht.")
        if row["category"] not in ("Motor","Getriebe","Komfort","Kombi","Infotainment","Sonstiges"):
            raise ValueError("Unbekannter Bereich.")
        if row["supplier"].casefold()=="bosch" and not re.fullmatch(r"[0-9]{10}",row["part"]):
            raise ValueError("Bosch-Teilenummer im Import als zehn Ziffern angeben.")
        key=tuple(row[k].casefold().replace(" ","") for k in FIELDS if k!="source")
        if key in seen:raise ValueError(f"Doppelter Eintrag {n}. Keine Änderung.")
        seen.add(key)
        out.append(Unit(**row,note="Eigene Angabe · ungeprüft"))
    return out

def read(path):
    p=local(path)
    if not p.is_file() or p.stat().st_size>MAX:raise ValueError("Lokale Datei bis 4 MiB wählen.")
    with p.open("rb") as stream:raw=stream.read(MAX+1)
    if len(raw)>MAX:raise ValueError("Datei zu groß.")
    try:
        text=raw.decode("utf-8-sig")
        if p.suffix.lower()==".csv":
            reader=csv.DictReader(io.StringIO(text),delimiter=";",strict=True)
            if reader.fieldnames!=FIELDS:raise ValueError("Spalten gemäß CSV-Vorlage verwenden.")
            rows=[]
            for row in reader:
                if len(rows)>=3000:raise ValueError("Maximal 3000 Einträge.")
                rows.append(row)
        elif p.suffix.lower()==".json":
            data=json.loads(text,object_pairs_hook=unique)
            if not isinstance(data,dict) or set(data)!={"schema","rows"} or data["schema"]!="km.catalog/1":
                raise ValueError("km.catalog/1 erwartet.")
            rows=data["rows"]
        else:raise ValueError("Nur JSON oder CSV.")
    except (UnicodeError,RecursionError,csv.Error,json.JSONDecodeError):
        raise ValueError("UTF-8 und Format prüfen.") from None
    return validated(rows)

def append(dest,rows):
    dest.parent.mkdir(parents=True,exist_ok=True)
    local(dest)
    lock=QLockFile(str(dest)+".lock")
    if not lock.tryLock(0):raise ValueError("Bestand in Verwendung.")
    try:
        old=read(dest) if dest.exists() else []
        records=[{k:getattr(r,k) for k in FIELDS} for r in old+rows]
        result=validated(records)
        raw=json.dumps(dict(schema="km.catalog/1",rows=records),ensure_ascii=False).encode()
        if len(raw)>MAX:raise ValueError("Bestand über 4 MiB.")
        out=QSaveFile(str(dest))
        out.setDirectWriteFallback(False)
        if not out.open(QIODevice.WriteOnly) or out.write(raw)!=len(raw) or not out.commit():
            raise OSError("Speichern fehlgeschlagen.")
        return result
    finally:lock.unlock()
