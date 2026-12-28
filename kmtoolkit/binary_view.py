"""Bounded local inspection. No controller-specific decoding."""
from pathlib import Path
import hashlib
import os
import re
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from .ecu_files import local, stamp, MAX_SIZE

CHUNK = 65536
PAGE = 256
RANGES = 128
HITS = 64


def pattern(text, mode):
    if mode == "ASCII":
        if not text.isascii() or not text.isprintable():
            raise ValueError("Nur druckbare ASCII-Zeichen eingeben.")
        needle = text.encode("ascii")
    elif mode == "Hex":
        try:
            needle = bytes.fromhex(text)
        except ValueError:
            raise ValueError("Hex-Suche erfordert vollständige Bytepaare.") from None
    else:
        raise ValueError("Suchmodus unbekannt.")
    if not 1 <= len(needle) <= 64:
        raise ValueError("Suchmuster muss 1 bis 64 Bytes lang sein.")
    return needle


def checked(path, measured):
    path = local(path)
    info = path.stat()
    if not path.is_file() or not 0 < info.st_size <= MAX_SIZE or info.st_size != measured["bytes"]:
        raise ValueError("Dateigröße geändert. Erneut prüfen.")
    return info


def inspect_page(path, measured, offset=0, needle=None):
    before = checked(path, measured)
    if not 0 <= offset < before.st_size:
        raise ValueError("Offset außerhalb der Datei.")
    if needle is not None and not 0 < len(needle) <= 64:
        raise ValueError("Suchmuster ungültig.")
    hits, carry, pos = [], b"", 0
    sha = hashlib.sha256()
    with path.open("rb") as f:
        f.seek(offset)
        page = f.read(PAGE)
        f.seek(0)
        while pos < before.st_size:
            block = f.read(min(CHUNK, before.st_size-pos))
            if not block:
                raise ValueError("Datei verkürzt.")
            sha.update(block)
            if needle and len(hits) <= HITS:
                buf = carry + block
                start = 0
                while len(hits) <= HITS:
                    hit = buf.find(needle, start)
                    if hit < 0:
                        break
                    hits.append(pos-len(carry)+hit)
                    start = hit+1
                carry = buf[-(len(needle)-1):] if len(needle)>1 else b""
            pos += len(block)
        if (sha.hexdigest() != measured["sha256"] or stamp(path.stat()) != stamp(before)
                or stamp(os.fstat(f.fileno())) != stamp(before)):
            raise ValueError("Datei geändert. Erneut prüfen.")
    lines=[]
    for i in range(0,len(page),16):
        part=page[i:i+16]
        text="".join(chr(c) if 32<=c<127 else "." for c in part)
        lines.append(f"{offset+i:08X}  {part.hex(' ').upper():47}  {text}")
    return "\n".join(lines), hits[:HITS], len(hits)>HITS


def changes(paths, measured):
    a,b = paths["original"],paths["comparison"]
    sa,sb = checked(a,measured["original"]),checked(b,measured["comparison"])
    common=min(sa.st_size,sb.st_size)
    sha_a,sha_b=hashlib.sha256(),hashlib.sha256()
    pos=count=0
    regions=[]
    truncated=False
    with a.open("rb") as left,b.open("rb") as right:
        while pos<common:
            n=min(CHUNK,common-pos)
            x,y=left.read(n),right.read(n)
            if len(x)!=n or len(y)!=n:
                raise ValueError("Unerwartetes Dateiende.")
            sha_a.update(x)
            sha_b.update(y)
            if x!=y:
                delta=(int.from_bytes(x,"little") ^ int.from_bytes(y,"little")).to_bytes(n,"little")
                count+=n-delta.count(0)
                if not truncated:
                    for match in re.finditer(rb"[^\x00]+",delta):
                        start,end=pos+match.start(),pos+match.end()
                        if regions and regions[-1]["end_exclusive"]==start:
                            regions[-1]["end_exclusive"]=end
                        elif len(regions)<RANGES:
                            regions.append(dict(start=start,end_exclusive=end))
                        else:
                            truncated=True
                            break
            pos+=n
        for stream,size,sha in [(left,sa.st_size,sha_a),(right,sb.st_size,sha_b)]:
            remaining=size-common
            while remaining:
                data=stream.read(min(CHUNK,remaining))
                if not data:
                    raise ValueError("Unerwartetes Dateiende.")
                sha.update(data)
                remaining-=len(data)
    for key,path,info,h in [("original",a,sa,sha_a),("comparison",b,sb,sha_b)]:
        if stamp(path.stat())!=stamp(info) or h.hexdigest()!=measured[key]["sha256"]:
            raise ValueError("Datei während des Vergleichs geändert.")
    tail=None
    if sa.st_size!=sb.st_size:
        tail=dict(start=common,end_exclusive=max(sa.st_size,sb.st_size),
                  only_in="original" if sa.st_size>sb.st_size else "comparison")
    return dict(method="fixed_offsets",common_bytes=common,changed_in_common=count,
                equal_bytes=common-count,unpaired_bytes=abs(sa.st_size-sb.st_size),
                different_bytes=count+abs(sa.st_size-sb.st_size),tail=tail,
                ranges=regions,ranges_truncated=truncated)


def catalog(path):
    path=local(path)
    if not path.exists():
        with path.open("xb"):
            pass
    if path.stat().st_size>32*1024*1024:
        raise ValueError("Lokaler Katalog zu groß.")
    with closing(sqlite3.connect(path,timeout=2)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        version=db.execute("PRAGMA user_version").fetchone()[0]
        if version==0:
            if db.execute("SELECT count(*) FROM sqlite_master").fetchone()[0]:
                raise ValueError("Unbekannte Datenbank.")
            db.execute("CREATE TABLE refs(sha TEXT PRIMARY KEY, size INTEGER, ecu TEXT, hw TEXT, sw TEXT, source TEXT, added TEXT)")
            db.execute("PRAGMA user_version=1")
            db.commit()
        elif version!=1:
            raise ValueError("Unbekannte Datenbankversion.")
    return path


def register(dbpath, measured, manual, source):
    fields=[manual[k].strip() for k in ("ECU","HW","SW")]+[source.strip()]
    if any(not s or not s.isprintable() or len(s)>120 for s in fields):
        raise ValueError("ECU, HW, SW und Nachweisquelle vollständig eingeben.")
    with closing(sqlite3.connect(catalog(dbpath),timeout=2)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        try:
            db.execute("INSERT INTO refs VALUES(?,?,?,?,?,?,?)",
                       (measured["sha256"],measured["bytes"],*fields,
                        datetime.now(timezone.utc).isoformat(timespec="seconds")))
            db.commit()
        except sqlite3.IntegrityError:
            raise ValueError("Hash bereits erfasst. Kein Eintrag überschrieben.") from None


def lookup(dbpath, measured, manual):
    if not dbpath or not dbpath.exists():
        return None
    with closing(sqlite3.connect(catalog(dbpath),timeout=2)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        row=db.execute("SELECT ecu,hw,sw,source,added FROM refs WHERE sha=? AND size=?",
                       (measured["sha256"],measured["bytes"])).fetchone()
    if not row:
        return None
    result=dict(zip(("ECU","HW","SW","source","added_utc"),row))
    supplied=[k for k in ("ECU","HW","SW") if manual.get(k)]
    conflict=any(result[k]!=manual[k] for k in supplied)
    result["manual_match"]=False if conflict else True if len(supplied)==3 else None
    result["provenance"]="user_reference_unverified"
    return result

