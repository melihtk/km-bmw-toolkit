"""KM's local display model. Hardware profiles never grant installation permissions."""
from dataclasses import dataclass
from pathlib import Path
import json
import re
import zipfile

from . import instruments

SDK_REV = "31935a93d7effbf64eeba9137365cddc5d7aaf60"
SDK_URL = "https://github.com/NBTFoundry/sdk/tree/" + SDK_REV

@dataclass(frozen=True)
class Reference:
    title: str
    url: str
    scope: str

@dataclass(frozen=True)
class System:
    key: str
    name: str
    family: str
    kind: str
    note: str
    refs: tuple[str, ...] = ()
    build: str = ""

REFS = {
    "foundry": Reference("NBTFoundry SDK", SDK_URL,
        "C++11 für NBT und EVO ID6. Getrennte Builds für x86 und ARM. SDK unter MPL 2.0."),
    "nbt": Reference("myNBT", "https://github.com/Kammelleon/myNBT-iD4-Apps",
        "Instrumente und Apps für klassisches NBT. GPL und nichtkommerzielle Teile getrennt prüfen."),
    "cic": Reference("CIC Plugin Framework", "https://github.com/josemalm32/cic-plugin-framework",
        "CIC HIGH mit eigenen Menüseiten. PolyForm Noncommercial. Nur Referenz."),
    "cicmmi": Reference("CIC MMI", "https://github.com/wdijahah/bmw-cic-mmi",
        "Projektspezifische Medienintegration. Lizenzen unterscheiden sich je Komponente."),
    "evo4": Reference("NBTFoundry Kompatibilität", "https://nbtfoundry.github.io/compatibility.html",
        "Klassisches NBT mit ID4 und NBT EVO mit ID4 sind zwei verschiedene Ziele."),
    "wayglass": Reference("Wayglass", "https://wayglass.info/compatibility",
        "Die Unterstützung hängt vom konkreten Softwarestand ab."),
    "deck": Reference("iDriveDeck", "https://github.com/inotbarnacle/iDriveDeck",
        "Instrumente für EntryNav2 und EVO ID6. Version 0.8.0 wurde wegen Neustarts zurückgezogen."),
    "calgon": Reference("Custom ID6 Apps", "https://github.com/CalgonDD/Custom-ID6-Apps",
        "Externer ID6-Katalog. Aktuelle Lizenz beschränkt Weitergabe und gewerbliche Nutzung."),
    "mgu": Reference("MGU Store", "https://github.com/robertnisipeanu/mgu-store",
        "Eigener App-Katalog für iDrive 7 und 8. Funktionen einzelner Apps sind versionsabhängig."),
    "mgu_apps": Reference("iDrive Apps", "https://github.com/robertnisipeanu/idrive-apps",
        "Beispiele für MGU. Eigene Entwicklungsumgebung und Geräteprüfung erforderlich."),
    "aai": Reference("AAIdrive", "https://github.com/BimmerGestalt/AAIdrive",
        "Android-Projekt für BMW Connected Apps. Vergleich für Fernbedienung und Datenmodelle, kein iPhone-Paket."),
}

OPEN="Noch offen"
STUDY="Referenz"
PROTOTYPE="KM-Quellcode"
LAB="QNX-Labor"
SYSTEMS = (
    System("ccc","CCC","Frühe Systeme",OPEN,
        "Für CCC fehlt eine bestätigte KM-Anbindung. Ein Android-Nachrüstdisplay ist ein eigenes System."),
    System("mask","M-ASK","Frühe Systeme",OPEN,"Kein bestätigter App-Zugang für diese Plattform."),
    System("champ","CHAMP / CHAMP2","Frühe Systeme",OPEN,"Hardware zuerst eindeutig bestimmen. Kein bestätigter KM-Port."),
    System("cic","CIC HIGH","CIC",STUDY,"SH4 benötigt ein eigenes Programm. Keine KM-Installation.",("cic","cicmmi")),
    System("cic_mid","CIC Business / MID","CIC",OPEN,"CIC HIGH und Business getrennt behandeln. Keine bestätigte App-Schnittstelle."),
    System("entry","Entry","Business",OPEN,"Keine Freigabe über ein EntryNav2-Projekt ableiten."),
    System("entrynav","EntryNav","Business",OPEN,"Erste EntryNav-Generation. Eigenständiges Ziel ohne KM-Port."),
    System("entrynav2","EntryNav2","Business",STUDY,"iDriveDeck dokumentiert eigene EntryNav2-Menüs. Ein KM-Adapter fehlt noch.",("deck",)),
    System("nbt","NBT Classic  ·  ID4","NBT",PROTOTYPE,"Eigene KM-Menülogik für den SDK-Entwicklungsstand. NBTFoundry nennt NBT eine Beta.",("foundry","nbt","aai"),"x86"),
    System("evo4","NBT EVO  ·  ID4","NBT EVO",LAB,"Das KM-Testprogramm lädt das Modul im QNX-Labor. Der Start über das BMW-Menü ist offen.",("evo4","wayglass")),
    System("evo5","NBT EVO  ·  ID5","NBT EVO",OPEN,"Ein ID6-Profil allein bestätigt keine ID5-Kompatibilität. Firmware und Menü getrennt prüfen."),
    System("evo6","NBT EVO  ·  ID6","NBT EVO",PROTOTYPE,"Eigenes KM-Menü für das NBTFoundry SDK. Der konkrete Softwarestand muss separat geprüft werden.",("foundry","calgon","deck"),"ARMv7"),
    System("mgu7","MGU  ·  iDrive 7","MGU",PROTOTYPE,"KM-Listenmodul für ID7 mit simulierter Bedienung. Die BMW-Oberfläche und die Registrierung fehlen.",("mgu","mgu_apps"),"JS · ID7"),
    System("mgu8","MGU  ·  iDrive 8","MGU",PROTOTYPE,"KM-Listenmodul für ID8 mit simulierter Bedienung. Ohne BMW-Oberfläche. Keine Freigabe für OS 8.5.",("mgu","mgu_apps"),"JS · ID8"),
    System("os85","BMW OS 8.5","Neue Systeme",OPEN,"Ein Angebot für iDrive 8 bestätigt keine Kompatibilität mit 8.5."),
    System("os9","BMW OS 9","Neue Systeme",OPEN,"Eigene Plattform. Kein passendes KM-Paket bestätigt."),
    System("osx","BMW OS X","Neue Systeme",OPEN,"Eigene Plattform. Keine KM-Anbindung geprüft."),
)
BY_ID={s.key:s for s in SYSTEMS}
TITLES=("Motor","Temperaturen","Kraftstoff & Luft")
def detect(text):
    """Only explicit names or unambiguous software families. A year is insufficient."""
    v=re.sub(r"[\s_.·/–-]+","",text.upper())
    if not v:return None
    known={re.sub(r"[\s_.·/–-]+","",s.name.upper()):s.key for s in SYSTEMS}
    known.update({s.key.upper():s.key for s in SYSTEMS if s.key not in ("cic","osx","os85")})
    known.update({"CICHIGH":"cic","HUCICHIGH":"cic",
                  "HUNBT":"nbt","NBTCLASSIC":"nbt","HUENTRYNAV2":"entrynav2","HUENTRYNAV":"entrynav",
                  "ID7":"mgu7","ID8":"mgu8","ID85":"os85","ID9":"os9","OS85":"os85","OSX":"osx",
                  "NBTID4":"nbt","CHAMP2":"champ","NBT2ID4":"evo4","HUNBT2ID4":"evo4"})
    if re.fullmatch(r"NBT[A-Z]\d{5}[A-Z]",v):return "nbt"
    return known.get(v)

def demo():
    """Include the optional channels in this standalone simulation only."""
    frames = []
    for frame in instruments.demo().frames:
        v = dict(frame.values)
        load = v["rpm"] / 2500
        v.update(exhaust=185 + 110*load, dpf=2 + 11*load,
                 air_mass=280 + 260*load, air_target=290 + 260*load)
        frames.append(instruments.Frame(frame.seconds, v))
    return instruments.Recording("KM Testdaten", tuple(frames))

def view(system, index, frame=0, recording=None):
    """All profiles use the instrument module's channel names, units and missing-value handling."""
    if system not in BY_ID or not 0<=index<len(TITLES):raise ValueError("Unbekannte Ansicht")
    record=recording if recording is not None else demo()
    if not 0<=frame<len(record.frames):raise ValueError("Ungültige Messposition")
    rows = instruments.text_rows(record,TITLES[index],frame)
    return [(label.removesuffix(" · CSV"), value) for label,value in rows]

def workspace(key):
    s=BY_ID[key]
    return {"schema":"km.preview/1","system":key,"display_name":s.name,"stage":s.kind,
            "platform":s.build or None,"synthetic":True,"vehicle_installable":False,
            "pages":[{"title":name,"fields":view(key,i)} for i,name in enumerate(TITLES)],
            "references":[REFS[r].url for r in s.refs]}

def header(system):
    if system not in ("nbt","evo6"):raise ValueError("Kein C++-Ziel")
    def quoted(v):return json.dumps(v,ensure_ascii=False)
    lines=['// Generated from KM synthetic instrument data. UTF-8.','#pragma once',
           'static const KMPage pages[] = {']
    for i,name in enumerate(TITLES):
        lines.append('    {'+quoted(name)+', {')
        for label,value in view(system,i):
            lines.append('        {'+quoted(label)+','+quoted(value)+'},')
        lines.append('    }},')
    return '\n'.join(lines+['};',''])

def export(key,destination):
    """Developer sources only. Existing files are never replaced."""
    profile=BY_ID[key]
    files={"km-preview.json":json.dumps(workspace(key),indent=2,ensure_ascii=False)+"\n",
           "HINWEISE.txt":f"KM Instrumente  /  {profile.name}\n{profile.note}\n"
              "Nur Beispiele. Kein Fahrzeuginstaller. Keine Fahrzeugdaten. Nicht auf eine Headunit kopieren.\n"}
    if key in ("nbt","evo6"):
        src=Path(__file__).parent/"assets"/"km_foundry"
        files.update({n:(src/n).read_text(encoding="utf-8") for n in ("app.cpp","model.hpp","check.cpp","README.md")})
        files["pages.hpp"]=header(key)
        files["target.json"]=json.dumps({"arch":profile.build,"sdk":SDK_REV,"system":key},indent=2)
    elif key in ("mgu7","mgu8"):
        src=Path(__file__).parent/"assets"/"km_mgu"
        files.update({n:(src/n).read_text(encoding="utf-8") for n in ("lists.js","check.js","README.md")})
        files["target.json"]=json.dumps({"hmi":"ID"+key[-1],"system":key,"id":"km_instruments",
            "entry_registered":False,"bindings":["KMSections","KMReadings","ST_KMReadings"]},indent=2)
    with zipfile.ZipFile(destination,"x",compression=zipfile.ZIP_DEFLATED) as z:
        for name,body in files.items():z.writestr(name,body.encode("utf-8"))
