"""Read an explicitly selected SVT export and report the headunit evidence only.

No network, ECU access, installer, firmware copying, TAL edits or approvals.
"""
from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import re
from xml.etree import ElementTree as ET

MAX_XML_BYTES = 16 * 1024 * 1024
HUS = {"HU_NBT", "HU_NBT2", "HU_CIC", "HU_ENTRY", "HU_ENTRYNAV", "HU_ENTRYNAV2", "HU_MGU"}
KINDS = {"HWEL", "BTLD", "CAFD", "IBAD", "SWFL", "SWFK"}
FIELDS = {"processClass", "id", "mainVersion", "subVersion", "patchVersion"}

from . import limits

class NoDTD(limits.Bounded):
    def doctype(self, name, pubid, system):
        raise ValueError("DOCTYPE/DTD wird nicht verarbeitet.")


def local(tag):
    return tag.rsplit("}", 1)[-1]


def children(e, tag):
    return [child for child in e if local(child.tag) == tag]


def single(e, tag, required=True):
    matching = children(e, tag)
    if len(matching) > 1 or (not matching and required):
        raise ValueError(f"Unvollständiges oder mehrdeutiges Element: {tag}.")
    return matching[0] if matching else None


@dataclass(frozen=True)
class Headunit:
    base_variant: str
    diagnostic_addresses: tuple[str, ...]
    parts: tuple[str, ...]


def _parse_part(p):
    fields = {}
    for child in p:
        k = local(child.tag)
        if k in FIELDS:
            if k in fields or len(child):
                raise ValueError("Mehrdeutige SGBM-Felder in partIdentification.")
            fields[k] = (child.text or "").strip()
    if "processClass" not in fields:
        raise ValueError("Prozessklasse fehlt in partIdentification.")
    key = fields["processClass"].upper()
    if key not in KINDS:
        return None
    if not FIELDS <= fields.keys() or not re.fullmatch(r"[0-9a-fA-F]{8}", fields["id"]):
        raise ValueError("SGBM-ID unvollständig; acht Hex-Zeichen und Version erwartet.")
    versions = tuple(fields[k] for k in ("mainVersion", "subVersion", "patchVersion"))
    if not all(re.fullmatch(r"[0-9]{1,3}", v) for v in versions):
        raise ValueError("Ungültige SGBM-Version.")
    return "_".join((key, fields["id"].upper(), *(v.zfill(3) for v in versions)))


def inspect_svt(path: Path) -> Headunit:
    """Strictly read standard SVT direct ECU/standardSVK elements, not arbitrary XML."""
    p = Path(path)
    if not p.is_file():
        raise ValueError("Bitte eine vorhandene SVT-XML-Datei auswählen.")
    with p.open("rb") as source:
        raw = source.read(MAX_XML_BYTES + 1)
    return parse_svt_bytes(raw)


def parse_svt_bytes(raw: bytes) -> Headunit:
    if len(raw) > MAX_XML_BYTES:
        raise ValueError("SVT-XML größer als 16 MiB; nicht verarbeitet.")
    root = ET.fromstring(raw, parser=ET.XMLParser(target=NoDTD()))
    if local(root.tag) != "svt":
        raise ValueError("Keine unterstützte SVT-XML-Datei (Wurzelelement svt erwartet).")
    standard = single(root, "standardSVT")
    candidates = [e for e in children(standard, "ecu") if e.get("baseVariant", "").upper() in HUS]
    if len(candidates) != 1:
        raise ValueError(f"Genau eine bekannte Headunit erwartet; gefunden: {len(candidates)}. Keine Zuordnung geraten.")
    ecu = candidates[0]
    addresses = single(ecu, "diagnosticAddresses")
    offsets = tuple(a.get("physicalOffset", "").upper() for a in children(addresses, "diagnosticAddress"))
    if len(offsets)>64 or len(children(single(ecu,"standardSVK"),"partIdentification"))>limits.REFERENCES:
        raise ValueError("Zu viele SVT-Adressen oder Teile.")
    if not offsets or len(offsets) != len(set(offsets)) or not all(re.fullmatch(r"[0-9A-F]{1,4}", v) for v in offsets):
        raise ValueError("Diagnoseadresse unvollständig/mehrdeutig.")
    svk = single(ecu, "standardSVK")
    all_parts = tuple(filter(None, (_parse_part(x) for x in children(svk, "partIdentification"))))
    if not all_parts or len(all_parts) != len(set(all_parts)):
        raise ValueError("Keine eindeutigen unterstützten Headunit-SGBM-Angaben.")
    # Multiple versions for a single SGBMID are preserved; never silently pick higher version.
    parts = tuple(sorted(all_parts))
    if not any(x.startswith("HWEL_") for x in parts) or not any(x.startswith("BTLD_") for x in parts):
        raise ValueError("HWEL oder BTLD fehlt; kein belastbares Headunit-Inventar.")
    return Headunit(ecu.get("baseVariant").upper(), offsets, parts)


RELEASE = "https://github.com/kdrcoding/bmw-headunit-carplay/releases/tag/v1.2.5"
V125 = {
    "name": "NBT CarPlay v1.2.5",
    "scope": "NBT EVO ID4 wird erkannt, aber nicht unterstützt. ID5/6 nur für bereits funktionierendes CarPlay. Keine Aktivierung und kein ID6-Upgrade.",
    "tested": "Release-Dateien per SHA-256 verglichen. Kein Fahrzeugtest.",
    "license": "Installer GPL-3.0, einzelne Pakete PolyForm Noncommercial. Nur externe Referenz.",
    "sources": [RELEASE, "https://github.com/kdrcoding/bmw-headunit-carplay/blob/v1.2.5/README.md"],
    "sha256": {
        "Release ZIP": "dc17a95567b92468b515914c3dfbc26a748ad5c9e230e74283405f3019779d19",
        "NBT-CarPlay.exe": "b0697351dbad19a807de1588f1168ed929fca4bd2fc04c4ac3920c363bd5685a",
        "car-link.exe": "a9742f914d5f581986bad70e25f3731f064599d6e6b580b820795bd54234b546",
        "Release Source ZIP": "95076bd7573008269556bbd0b5b10232052593949458d93c5773c9e6592fd4ea",
    },
}


def release_status(variant: str, hmi: str) -> str:
    if variant == "HU_NBT2":
        return {"": "HMI-VERSION FEHLT", "ID4": "NICHT PASSEND"}.get(
            hmi, "NUR BEI BESTEHENDEM CARPLAY · FUNKTION OFFEN")
    if variant in {"HU_ENTRY", "HU_ENTRYNAV"}:
        return "NICHT PASSEND"
    return "KONKRETE KOMPATIBILITÄT OFFEN"


REFERENCES = (
    {"name": "CalgonDD Custom ID6 Apps v2.1.2", "scope": "Nur bereits vorhandenes NBT EVO ID6; nicht ID4/ID5-Upgrade.",
     "tested": "Autor nennt F22 M240i NBTevo_V20153I und F22 M235i NBTevo_N18092I. Tyres und Drive nur teilweise, xDrive/DPF nicht getestet.",
     "license": "PolyForm Strict mit Privatnutzungs-/Privatänderungserlaubnis. Kein Verkauf, keine bezahlte Installation, keine Weitergabe, keine Umbenennung. Ältere MIT-Veröffentlichungen separat prüfen.",
     "sources": ["https://github.com/CalgonDD/Custom-ID6-Apps/releases/tag/v2.1.2", "https://github.com/CalgonDD/Custom-ID6-Apps/blob/v2.1.2/README.md", "https://github.com/CalgonDD/Custom-ID6-Apps/blob/v2.1.2/LICENSE"]},
    {"name": "EntryNav2-CarPlay v0.4.3", "scope": "HU_ENTRYNAV2 (EntryEvo) ausschließlich, nicht HU_NBT2 oder HU_ENTRYNAV.",
     "tested": "USB-Referenzfahrzeug laut Projekt getestet; kabellos, Lautsprecher und Dongles teilweise experimentell. Kein ID4→ID6.",
     "license": "GPL-3.0-or-later mit nichtkommerziellen BMW-Plattformanteilen. Gesamtes Projekt nicht zur kommerziellen Nutzung.",
     "sources": ["https://github.com/oguzkarcan/EntryNav2-CarPlay", "https://github.com/oguzkarcan/EntryNav2-CarPlay/releases/tag/v0.4.3"]},
    {"name": "RAFAL Demo", "scope": "F/G-Werbeaussage; konkrete Plattform und Versionskompatibilität nicht belegt.", "tested": "Kein unabhängig bestätigter F22-ID4-Nachweis.", "license": "Keine bestätigte Nutzungs-/Integrationslizenz.", "sources": ["https://www.instagram.com/reel/DhS3t0Jo2xZ/"]},
    {"name": "MiDrive Cameras Beta", "scope": "Keine Freigabe zur Nutzung von Radarwarnfunktionen während der Fahrt in Deutschland.", "tested": "Anbieter-Beta, keine F22-ID4-Zuordnung bestätigt.", "license": "Keine Integrationslizenz geprüft; Funktion wird nicht integriert.", "sources": ["https://www.instagram.com/reel/DhQ976EIYL9/", "https://www.gesetze-im-internet.de/stvo_2013/__23.html"]},
)


def report(hu: Headunit, observed_hmi: str = "", observed_software: str = "") -> dict:
    """Classify platform family only; an imported file does not establish a live device or compatibility."""
    hmi = observed_hmi.strip().upper()
    software = observed_software.strip().upper()
    if hmi and hmi not in {"ID4", "ID5", "ID6"}:
        raise ValueError("Nur die tatsächlich beobachtete ID4/ID5/ID6-Angabe eintragen, sonst weglassen.")
    if software and not re.fullmatch(r"NBTEVO_[A-Z][0-9]{5}[A-Z]", software):
        raise ValueError("Nichts aus fremden Versionsnamen ableiten. NBTevo-Version wie angezeigt oder leer.")
    if (hmi or software) and hu.base_variant != "HU_NBT2":
        raise ValueError("NBT-EVO-HMI/Softwareangaben passen nicht zur ausgelesenen Headunit-Familie.")
    decisions = []
    for i, ref in enumerate(REFERENCES):
        if i == 0:
            if hu.base_variant != "HU_NBT2" or hmi in {"ID4", "ID5"}:
                status = "NICHT PASSEND"
            elif hmi == "ID6":
                status = "PLATTFORM PASST; KONKRETE FREIGABE OFFEN"
            else:
                status = "HMI-VERSION FEHLT"
        elif i == 1:
            status = "PLATTFORM PASST; KONKRETE FREIGABE OFFEN" if hu.base_variant == "HU_ENTRYNAV2" else "NICHT PASSEND"
        else:
            status = "KEIN NACHWEIS / NICHT INTEGRIERT"
        decisions.append({**ref, "status": status, "commercial_integration_allowed": False, "vehicle_installable": False})
    decisions.insert(2, {**V125, "status": release_status(hu.base_variant, hmi),
                         "commercial_integration_allowed": False, "vehicle_installable": False})
    if hu.base_variant == "HU_NBT2":
        decisions.append({
            "name": "BMW ConnectedDrive · Apple CarPlay Vorbereitung",
            "scope": "BMW nennt Produktion ab Juli 2016 und weitere Ausstattungsbedingungen.",
            "tested": "Keine VIN-Abfrage.",
            "license": "Verfügbarkeit und Berechtigung nur fahrzeugbezogen bei BMW prüfen.",
            "sources": ["https://www.bmw.de/de/shop/ls/dp/Base_CarPlay_de"],
            "status": "FAHRZEUGBERECHTIGUNG OFFEN", "vehicle_installable": False,
            "commercial_integration_allowed": False})
        case = "HWEL_000022E3_001_002_003"
        decisions.append({
            "name": "F31 325d · experimenteller Einzelbericht",
            "scope": case + " · keine Freigabe für andere Geräte.",
            "tested": "Ein F31 von 2016.",
            "license": "Nur Quellenvergleich, keine Fremdsoftware übernommen.",
            "sources": ["https://github.com/Eigirdas/bmw-nbt-evo-id4-to-id6"],
            "status": ("HWEL IM IMPORT · KOMPATIBILITÄT OFFEN" if case in hu.parts
                       else "F31-HWEL NICHT IM IMPORT"),
            "vehicle_installable": False, "commercial_integration_allowed": False})
    data = {"schema": "km.headunit-evidence/1", "source": "local_svt_import_unverified_origin", "headunit": asdict(hu),
            "observed_hmi_user_input": hmi or None, "observed_software_user_input": software or None,
            "vehicle_connected": False, "vehicle_installable": False, "compatibility_verified": False,
            "references": decisions, "next": "SVT-Ist vom eigenen Gerät, HMI/Software am physischen Bildschirm und den dokumentierten zulässigen Weg abgleichen. Bereits vorhandene Custom-TAL nur separat mit TAL-Inventarprüfung abgleichen. Kein Flash."}
    return data


def format_report(data):
    hu = data["headunit"]
    out = ["KM BMW TOOLKIT | Headunit-Evidenz, offline", "Dateiimport, Ursprung nicht verifiziert. Keine Installation oder Kompatibilitätsfreigabe.",
           f"Headunit: {hu['base_variant']} | Diagnoseadresse(n): {', '.join(hu['diagnostic_addresses'])}",
           f"HMI-Angabe (manuell): {data['observed_hmi_user_input'] or 'offen'} | iDrive-Software (manuell): {data['observed_software_user_input'] or 'offen'}", ""]
    out.extend(f"  {p}" for p in hu["parts"])
    for row in data["references"]:
        out += ["", f"{row['name']} — {row['status']}", f"  {row['scope']}", f"  {row['tested']}", f"  {row['license']}"]
        out.extend(f"  {source}" for source in row["sources"])
    out += ["", data["next"]]
    return "\n".join(out)


def main(argv=None):
    p = argparse.ArgumentParser(description="Lokalen SVT-Export auswerten, kein Fahrzeugzugriff.")
    p.add_argument("svt", type=Path, help="Autorisierten bereits vorhandenen SVT-Ist-Export auswählen")
    p.add_argument("--hmi", default="", help="Manuell am Bildschirm bestätigtes ID4/5/6 (optional)")
    p.add_argument("--software", default="", help="Manuell bestätigte NBTevo_* Version (optional)")
    p.add_argument("--json", action="store_true", help="JSON in stdout")
    p.add_argument("--report", type=Path, help="Neuen lokalen Bericht speichern; nie überschreiben")
    args = p.parse_args(argv)
    try:
        result = report(inspect_svt(args.svt), args.hmi, args.software)
        output = json.dumps(result, ensure_ascii=True, indent=2) if args.json else format_report(result)
        if args.report:
            if args.report.resolve() == args.svt.resolve():
                raise ValueError("Eingabe darf nicht überschrieben werden.")
            with args.report.open("x", encoding="utf-8") as out:
                out.write(output + "\n")
        print(output)
    except (OSError, ValueError, ET.ParseError) as error:
        p.error(str(error))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
