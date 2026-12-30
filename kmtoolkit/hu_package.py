"""Offline review only. No HU transport, file extraction or install API."""
import base64
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import stat
import struct
import subprocess
import zipfile
from datetime import datetime
from .case_file import unique,text
from .ecu_files import local

HEADS={"":"Headunit auswählen","NBT":"HU_NBT · Classic / NEXT","EVO4":"HU_NBT2 · Evo ID4",
       "EVO56":"HU_NBT2 · Evo ID5/6","CIC":"CIC","ENTRY":"EntryNav2"}
MODULES={"carplay":"Apple CarPlay","fuel":"Einspritzung","boost":"Ladedruck & Luft","dpf":"Partikelfilter"}
SIGNALS={
"carplay":[],
"fuel":[("injection","Einspritzmenge","mg/Hub"),("consumption","Verbrauch","l/h"),
        ("rail_target","Raildruck Soll","bar"),("rail_actual","Raildruck Ist","bar"),
        ("fuel_temp","Kraftstofftemperatur","°C")]+[("correction"+str(i),"Korrektur Zylinder "+str(i),"mg/Hub") for i in range(1,7)],
"boost":[("boost_target","Ladedruck Soll absolut","mbar"),("boost_actual","Ladedruck Ist absolut","mbar"),
         ("air_mass","Luftmasse","g/s"),("intake_temp","Ansaugluft","°C"),("charge_temp","Ladeluft","°C"),
         ("ambient","Umgebungsdruck","mbar"),("rpm","Drehzahl","U/min")],
"dpf":[("soot","Rußmasse","g"),("ash","Aschemasse","g"),("dpf_pressure","Differenzdruck","mbar"),
       ("exhaust_temperature","Abgastemperatur","°C"),("since_regen","Seit Regeneration","km"),
       ("interval","Regenerationsintervall","km"),("regeneration","Regenerationsstatus","status")]}
UNITS={key:unit for group in SIGNALS.values() for key,_,unit in group}
PINS=frozenset()
FIRMWARE={"NBTevo_D15252I","NBTevo_E15351B","NBTevo_E15413A","NBTevo_E15501A","NBTevo_E16202A","NBTevo_E16382A","NBTevo_E17235A"}

def evidence(hu,fw,module):
    if not hu:return "Familie und vollständigen Softwarestand am Gerät ablesen."
    if fw and not re.fullmatch(r"[a-zA-Z0-9_.-]{3,64}",fw):return "Ungültige Firmwarekennung."
    if fw.lower().startswith("nbtevo_") and hu not in ("EVO4","EVO56"):
        return "Widerspruch · Evo-Kennung passt nicht zur Auswahl."
    fw=next((v for v in FIRMWARE if v.casefold()==fw.casefold()),fw)
    if fw in FIRMWARE and hu!="EVO4":return "Widerspruch · dokumentierter ID4-Softwarestand."
    if hu=="EVO4" and module=="carplay" and fw in FIRMWARE:
        note="USB-Berichte für F31 und F23, gemischte Ergebnisse im F30. F22 B140 / 2 GB ungeprüft." if fw=="NBTevo_E16382A" else "Fahrzeugvariante ungeprüft."
        return "Cars Done · Firmware gelistet. "+note+" Kein BMW-ID6-Upgrade. Keine KM-Freigabe."
    if hu=="NBT":return "myNBT betrifft Classic / NEXT. Kein eigener geprüfter Firmware- und App-Nachweis."
    if hu=="CIC":return "CIC erfordert ein eigenes Paket. Keine NBT-Apps zuordnen."
    if hu in ("EVO56","ENTRY"):return "iDriveDeck als Referenz für eigene Varianten. Keine KM-Freigabe für diese Kombination."
    return "Für diese Kombination liegt kein bestätigter Installationsnachweis vor."

def bounded(path,limit):
    p=local(Path(path))
    if not p.is_file():raise ValueError("Reguläre lokale Datei erforderlich.")
    with p.open("rb") as f:data=f.read(limit+1)
    if not 0<len(data)<=limit:raise ValueError("Datei leer oder größer als das Prüflimit.")
    return data

def sha(raw):return hashlib.sha256(raw).hexdigest()

def cms(proof,manifest):
    if os.name!="nt":return False
    command=r"""$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Security
$m=New-Object System.Security.Cryptography.Pkcs.SignedCms
$m.Decode([Convert]::FromBase64String([Console]::In.ReadToEnd()))
if ($m.Detached -or $m.SignerInfos.Count -ne 1) {exit 2}
$s=$m.SignerInfos[0]
if ($s.DigestAlgorithm.Value -ne '2.16.840.1.101.3.4.2.1') {exit 3}
$m.CheckSignature($true)
$sha=[Security.Cryptography.SHA256]::Create()
[BitConverter]::ToString($sha.ComputeHash($s.Certificate.RawData)).Replace('-','').ToLowerInvariant()
[BitConverter]::ToString($sha.ComputeHash($m.ContentInfo.Content)).Replace('-','').ToLowerInvariant()"""
    result=subprocess.run([str(Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"),
        "-NoProfile","-NonInteractive","-Command",command],input=base64.b64encode(proof),
        capture_output=True,timeout=5,creationflags=subprocess.CREATE_NO_WINDOW)
    lines=result.stdout.decode("ascii").splitlines()
    if result.returncode or len(lines)!=2 or lines[1]!=sha(manifest):raise ValueError("CMS-Signatur ungültig.")
    return lines[0] in PINS

LIMITS={"manifest.json":16384,"payload.bin":4194304,"rollback.txt":16384,"evidence.txt":16384,"manifest.p7m":65536}

def unpack(raw):
    if len(raw)<22 or raw[:4]!=b"PK\x03\x04" or raw[-22:-18]!=b"PK\x05\x06":
        raise ValueError("Kein KM-ZIP.")
    disk,start,n,count,size,offset,comment=struct.unpack("<4H2IH",raw[-18:])
    if disk or start or n!=count or count not in (4,5) or size>4096 or offset+size!=len(raw)-22 or comment:
        raise ValueError("ZIP-Verzeichnis unzulässig.")
    if raw[-42:-38]==b"PK\x06\x07":raise ValueError("ZIP64 nicht zulässig.")
    files={}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if len(z.infolist())!=count:raise ValueError("Anzahl ungültig.")
        cursor=0
        for f in sorted(z.infolist(),key=lambda x:x.header_offset):
            k=f.orig_filename
            if (k not in LIMITS or k in files or f.header_offset!=cursor or f.extra or f.flag_bits
                or f.compress_type!=zipfile.ZIP_STORED or f.compress_size!=f.file_size
                or not 0<f.file_size<=LIMITS[k] or f.external_attr&0x410
                or stat.S_IFMT(f.external_attr>>16) not in (0,stat.S_IFREG)):
                raise ValueError("ZIP-Eintrag unzulässig. Nur flache, reguläre, unkomprimierte KM-Dateien.")
            if raw[cursor+6:cursor+10]!=bytes(4) or raw[cursor+28:cursor+30]!=bytes(2):
                raise ValueError("Lokaler ZIP-Kopf ungültig.")
            cursor+=30+len(k)+f.file_size
            files[k]=z.read(f)
        if cursor!=offset or set(LIMITS)-set(files)-{"manifest.p7m"}:raise ValueError("Paket unvollständig.")
    return files

def review(path,hu,fw,module,backup=None):
    raw=bounded(path,5*1024*1024)
    files=unpack(raw)
    manifest=files.pop("manifest.json")
    proof=files.pop("manifest.p7m",None)
    d=json.loads(manifest.decode(),object_pairs_hook=unique)
    keys={"schema","module","version","family","firmware","author","source","rights","license","hashes","backup_sha256"}
    if type(d)!=dict or set(d)!=keys or d["schema"]!="km.hu/1":raise ValueError("Manifest-Schema ungültig.")
    for k in keys-{"hashes"}:text(d[k])
    if (not re.fullmatch(r"\d{1,4}\.\d{1,4}\.\d{1,4}",d["version"],re.ASCII)
        or not re.fullmatch("[0-9a-f]{64}",d["backup_sha256"])
        or d["rights"] not in ("private","redistributable","unknown")):
        raise ValueError("Version, Backup-Hash oder Rechteangabe ungültig.")
    if (not hu or (d["family"],d["firmware"],d["module"])!=(hu,fw,module)
            or not re.fullmatch("[a-zA-Z0-9_.-]{3,64}",fw) or evidence(hu,fw,module).startswith("Widerspruch")):
        raise ValueError("Familie, Modul oder Firmware stimmt nicht exakt mit der Auswahl überein.")
    if d["hashes"]!={k:sha(v) for k,v in files.items()}:raise ValueError("Dateiliste oder SHA-256 abweichend.")
    for k in ("evidence.txt","rollback.txt"):
        if not files[k].decode().strip():raise ValueError("Nachweis oder Rückweg leer.")
    signed="fehlt"
    if proof:signed="Pin stimmt" if cms(proof,manifest) else "kein bestätigter KM-Signierer"
    status="nicht geprüft"
    if backup:
        if sha(bounded(backup,32*1024*1024))!=d["backup_sha256"]:raise ValueError("Backup-Hash abweichend.")
        status="SHA-256 stimmt mit Manifest überein"
    return "\n".join([f"KM-Paket {d['version']} · Zielangaben und Dateihashes stimmen · Installation gesperrt",
        "Angaben des Anbieters (ungeprüft) · "+d["author"]+" · "+d["source"],
        d["license"]+" · "+d["rights"]+" · CMS: "+signed,
        "Backup: "+status+" · Nachweis und Rückweg vorhanden, Inhalt nicht abgenommen.",
        "ZIP SHA-256 "+sha(raw)])

def measurements(path):
    d=json.loads(bounded(path,65536).decode("utf-8-sig"),object_pairs_hook=unique)
    if type(d)!=dict:raise ValueError("Bericht ungültig.")
    if d.get("schema")=="km.obd.snapshot/1":
        if d.get("source")!="OBD-II Mode 01" or not re.fullmatch("[0-9A-F]{8}",d["support_0100"]) or not int(d["support_0100"],16)&(1<<20):
            raise ValueError("Drehzahl nicht unterstützt.")
        item,=[s for s in d["sensors"] if s["pid"]=="010C"]
        if item["supported"] is not True:raise ValueError("Kein Drehzahlwert.")
        rows={"rpm":{"value":item["value"],"unit":item["unit"]}}
        stamp=d["measured_utc"]
        source="KM OBD-II · 01 0C"
    elif d.get("schema") in ("km.diagnostics/1","km.hu.signals/1"):
        rows=d["readings"]
        stamp=d["measured_at"]
        source=text(d["source"])
    else:raise ValueError("Unbekanntes Messformat.")
    if not datetime.fromisoformat(text(stamp)).tzinfo or not isinstance(rows,dict) or not rows:
        raise ValueError("Zeit mit Zeitzone und Messwerte erforderlich.")
    result={}
    for k,row in rows.items():
        if k not in UNITS:
            if d["schema"]=="km.diagnostics/1" and k in ("dpf_faults","scr_faults","egr_faults"):continue
            raise ValueError("Unbekannter Kanal.")
        if row["unit"]!=UNITS[k]:raise ValueError("Abweichende Einheit.")
        value=row["value"]
        if k=="regeneration":value=text(value)
        elif (type(value) not in (int,float) or not math.isfinite(value) or abs(value)>1e9
              or (k=="rpm" and not 0<=value<=16383.75)):raise ValueError("Messwert ungültig.")
        result[k]=str(value)
    if not result:raise ValueError("Keine unterstützten Messwerte.")
    return result,source+" · "+stamp
