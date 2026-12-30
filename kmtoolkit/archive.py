"""Small per-user snapshots. No external paths, firmware, or update trust state."""
from contextlib import contextmanager, closing
from datetime import datetime, timezone
from pathlib import Path
import tempfile
import hashlib
import json
import os
import re
import sqlite3
import stat
import uuid
from PySide6.QtCore import QLockFile
from . import user_catalog
from .reports import unique

CASES="cases-v1.json"
CATALOG="inventory-v1.json"
REFS="ecu-references-v1.sqlite3"
LIMITS={CASES:8<<20,CATALOG:4<<20,REFS:32<<20}
BUCKET="snapshots-v1"
NAME=r"[0-9]{8}-[0-9]{6}-[a-f0-9]{10}"


def root():
    return user_catalog.location().parent


def safe(p):
    p=Path(p)
    if not p.is_absolute() or ".." in p.parts or str(p).startswith(("//","\\\\")):
        raise ValueError("Nur lokale Pfade zulässig.")
    for item in (p,*p.parents):
        if item.is_symlink() or getattr(item,"is_junction",lambda:False)():
            raise ValueError("Verknüpfungen werden nicht verwendet.")
    return p


def bounded(path,limit):
    p=safe(path)
    if not p.is_file() or p.stat().st_size>limit:raise ValueError("Datei fehlt oder ist zu groß.")
    with p.open("rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):raise ValueError("Keine reguläre Datei.")
        data=stream.read(limit+1)
    if not data or len(data)>limit:raise ValueError("Leere oder übergroße Datei.")
    return data


def write(path,data):
    p=safe(path)
    with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as out:
        tmp=Path(out.name)
        try:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
        except Exception:
            out.close()
            tmp.unlink(missing_ok=True)
            raise
    try:os.replace(tmp,p)
    finally:tmp.unlink(missing_ok=True)


@contextmanager
def locked(base):
    safe(base).mkdir(parents=True,exist_ok=True)
    locks=[]
    try:
        for name in ("workshop.lock",CATALOG+".lock"):
            lock=QLockFile(str(safe(base/name)))
            if not lock.tryLock(0):raise ValueError("Daten werden verwendet. Andere KM-Fenster schließen.")
            locks.append(lock)
        yield
    finally:
        for lock in locks:lock.unlock()


def validate(folder,name,data):
    if name==CATALOG:user_catalog.read(folder/name)
    elif name==CASES:
        from .records import decode
        decode(data)
    elif name==REFS:
        if not data.startswith(b"SQLite format 3\x00"):raise ValueError("Ungültige Referenzdatenbank.")
        uri=(folder/name).as_uri()+"?mode=ro&immutable=1"
        with closing(sqlite3.connect(uri,uri=True,timeout=1)) as db:
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA query_only=ON")
            if (db.execute("PRAGMA user_version").fetchone()[0]!=1 or
                db.execute("PRAGMA quick_check(1)").fetchone()[0]!="ok" or
                db.execute("SELECT type,name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'").fetchall()!=[("table","refs")] or
                [x[1] for x in db.execute("PRAGMA table_info(refs)")]!=["sha","size","ecu","hw","sw","source","added"]):
                raise ValueError("Unbekannte oder beschädigte Referenzdatenbank.")


def capture(folder):
    safe(folder)
    def busy():
        return any(safe(folder/(REFS+suffix)).exists() for suffix in ("-journal","-wal","-shm"))
    if busy():raise ValueError("Referenzdatenbank zuerst schließen.")
    result={}
    for name,size in LIMITS.items():
        path=safe(folder/name)
        if path.exists():
            data=bounded(path,size)
            validate(folder,name,data)
            result[name]=data
    if busy():raise ValueError("Datenbank ist aktiv.")
    return result


def entries(files):
    return {k:dict(bytes=len(v),sha256=hashlib.sha256(v).hexdigest()) for k,v in files.items()}


def checked(folder):
    meta=json.loads(bounded(folder/"snapshot.json",4096),object_pairs_hook=unique)
    files=capture(folder)
    if (not files or meta!={"schema":"km.backup/1","files":entries(files)}
            or {p.name for p in folder.iterdir()}!=set(files)|{"snapshot.json"}):
        raise ValueError("Sicherungsinhalt oder Prüfsummen weichen ab.")
    return files


def snapshot(base,files):
    if not files:return None
    bucket=safe(base/BUCKET)
    bucket.mkdir(exist_ok=True)
    tag=datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-")+uuid.uuid4().hex[:10]
    with tempfile.TemporaryDirectory(dir=bucket) as temp:
        staging=Path(temp)/"data"
        staging.mkdir()
        for name,raw in files.items():write(staging/name,raw)
        write(staging/"snapshot.json",json.dumps(dict(schema="km.backup/1",files=entries(files))).encode())
        if checked(staging)!=files or capture(base)!=files:raise ValueError("Datei während Sicherung geändert.")
        staging.rename(bucket/tag)
    return tag


def backup(base=None):
    base=root() if base is None else base
    with locked(base):
        return snapshot(base,capture(base))


def available(base):
    folder=safe(base/BUCKET)
    if not folder.exists():return []
    return sorted([p.name for p in folder.iterdir() if re.fullmatch(NAME,p.name)],reverse=True)


def restore(base,tag):
    if not isinstance(tag,str) or not re.fullmatch(NAME,tag):raise ValueError("Unbekannte Sicherung.")
    with locked(base):
        desired=checked(safe(base/BUCKET/tag))
        prior=capture(base)
        history=snapshot(base,prior)
        changed=[]
        try:
            for name,data in desired.items():
                if prior.get(name)==data:continue
                if capture(base).get(name)!=prior.get(name):raise ValueError("Daten inzwischen geändert.")
                write(base/name,data)
                changed.append(name)
            if capture(base)!={**prior,**desired}:raise ValueError("Wiederherstellung unvollständig.")
        except Exception:
            for name in reversed(changed):
                p=base/name
                if bounded(p,LIMITS[name])!=desired[name]:
                    raise ValueError("Daten wurden parallel geändert. Vorherige Sicherung prüfen.")
                if name in prior:write(p,prior[name])
                else:p.unlink()
            raise
        return history


def backup_before_update():
    location=root()
    if not location.exists():return None
    return backup(location)
