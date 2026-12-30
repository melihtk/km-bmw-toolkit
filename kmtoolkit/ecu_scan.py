"""Read-only BMW F-series inventory over a confirmed direct ENET cable.

The gateway supplies the list of configured controllers. Addresses are never guessed.
Only three request shapes can reach the wire, see _allowed() and docs/RC19.md.
"""
from datetime import datetime, timezone
import ipaddress
import json
import re
import socket
import time

from . import f22

LIST = bytes.fromhex("223f07")      # VCM list of configured controllers, gateway only
SVK = bytes.fromhex("22f101")       # Current software and hardware identifiers
FAULTS = bytes.fromhex("1902ff")    # ISO 14229 report DTC by status mask
GATEWAY = 0x10
TESTER = 0xF4
MAX_FRAME = 4096
MAX_ECUS = 80
BUDGET = 240.0
SCHEMA = "km.ecu.scan/1"
LIMIT = 4 << 20

# Customary F-series assignment. A label, never an identification.
NAMES = {0x10: "Gateway", 0x12: "Motorsteuerung (DME/DDE)", 0x13: "Motorsteuerung 2",
         0x18: "Getriebesteuerung (EGS)", 0x29: "Fahrdynamik (DSC)", 0x30: "Lenkung (EPS)",
         0x40: "Karosserie (FEM/CAS)", 0x56: "Dachfunktionszentrum (FZD)",
         0x60: "Kombiinstrument", 0x63: "Headunit", 0x72: "Karosserie hinten (REM/FRM)",
         0x78: "Klimaautomatik (IHKA)"}
CLASSES = {1: "HWEL", 2: "HWAP", 3: "HWFR", 4: "GWTB", 5: "CAFD", 6: "BTLD", 7: "FLSL",
           8: "SWFL", 9: "SWFF", 10: "SWPF", 11: "ONPS", 12: "IBAD", 13: "SWFK",
           15: "FAFP", 16: "FCFA", 26: "TLRT", 27: "TPRG", 28: "BLUP", 29: "FLUP",
           160: "ENTD", 161: "NAVD", 162: "FCFN", 192: "SWUP", 193: "SWIP"}
UNIT = re.compile(r"(?:[A-Z]{4}|X[0-9A-F]{2})_[0-9A-F]{8}_[0-9]{3}_[0-9]{3}_[0-9]{3}")


class Refused(Exception):
    """Negative response. Reported as open, never answered with a session change."""
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def name(address):
    return NAMES.get(address, "Zuordnung offen")


def _allowed(ecu, request):
    return (ecu == GATEWAY and request == LIST) or (0 <= ecu < 0xDF and request in (SVK, FAULTS))


def _frame(sock, deadline, cancel):
    """A timeout is only recoverable between frames. Inside one the stream is lost."""
    first = f22._receive(sock, 1, deadline, cancel)
    try:
        head = first + f22._receive(sock, 5, time.monotonic() + 2, cancel)
        size, kind = int.from_bytes(head[:4], "big"), int.from_bytes(head[4:], "big")
        if size > MAX_FRAME or kind not in (1, 2, 0x11, 0x12):
            raise ValueError("Ungültiger ENET-Rahmen. Suche beendet.")
        return kind, f22._receive(sock, size, time.monotonic() + 3, cancel)
    except TimeoutError:
        raise ConnectionError("Rahmen unvollständig") from None


def ask(sock, ecu, request, cancel, late, wait=2.5):
    if not _allowed(ecu, request) or cancel.is_set():
        raise ValueError("Abfrage nicht freigegeben.")
    payload = bytes((TESTER, ecu)) + request
    sock.sendall(len(payload).to_bytes(4, "big") + b"\x00\x01" + payload)
    expected = bytes((request[0] + 0x40,)) + (request[1:3] if request[0] == 0x22 else request[1:2])
    deadline = time.monotonic() + wait
    for _ in range(40):
        kind, frame = _frame(sock, deadline, cancel)
        if kind == 0x12:
            sock.sendall(bytes.fromhex("00000002001300f4"))
            continue
        if kind in (2, 0x11):
            continue
        if len(frame) < 3 or frame[1] != TESTER:
            raise ValueError("Antwort nicht an diesen Tester. Suche beendet.")
        source, data = frame[0], frame[2:]
        if source == ecu and data.startswith(expected):
            return data[len(expected):]
        if source == ecu and len(data) == 3 and data[0] == 0x7F and data[1] == request[0]:
            if data[2] == 0x78:
                deadline = min(deadline + wait, time.monotonic() + wait)
                continue
            raise Refused(data[2])
        if source not in late:
            raise ValueError("Unerwartete Antwort. Läuft ein zweites Diagnoseprogramm?")
    raise TimeoutError()


def decode_list(raw):
    count = int.from_bytes(raw[:2], "big")
    ecus = raw[2:]
    if len(raw) < 3 or count != len(ecus) or count > MAX_ECUS or len(set(ecus)) != count:
        raise ValueError("Steuergeräteliste des Gateways nicht eindeutig lesbar.")
    if GATEWAY not in ecus:
        raise ValueError("Steuergeräteliste ohne Gateway. Suche beendet.")
    return tuple(a for a in ecus if a < 0xDF)


def decode_svk(raw):
    """Header length differs between controllers. Entries are the last 8 * count bytes."""
    count = int.from_bytes(raw[2:4], "big") if len(raw) >= 4 else 0
    if not 1 <= count <= 128 or len(raw) < 7 + 8 * count or len(raw) - 8 * count > 64:
        raise ValueError("Softwareliste in unbekanntem Format.")
    body = raw[len(raw) - 8 * count:]
    units = []
    for i in range(0, len(body), 8):
        row = body[i:i + 8]
        if row in (bytes(8), b"\xff" * 8):
            continue
        kind = CLASSES.get(row[0], f"X{row[0]:02X}")
        units.append(f"{kind}_{row[1:5].hex().upper()}_{row[5]:03}_{row[6]:03}_{row[7]:03}")
    if not units or sum(u[0] == "X" for u in units) > len(units) // 2:
        raise ValueError("Softwareliste in unbekanntem Format.")
    return tuple(sorted(set(units)))


def state(status):
    if status & 0x01:
        return "aktuell"
    if status & 0x08:
        return "gespeichert"
    if status & 0x04:
        return "ausstehend"
    return None


def decode_faults(raw):
    """Entries without failed, pending or confirmed bit are untested codes, not faults."""
    if not raw or not raw[0] & 0x0D or (len(raw) - 1) % 4:
        raise ValueError("Fehlerspeicher in unbekanntem Format.")
    rows, idle, seen = {}, 0, set()
    for i in range(1, len(raw), 4):
        code, status = raw[i:i + 3].hex().upper(), raw[i + 3]
        if status & ~raw[0] or code in seen:
            raise ValueError("Fehlerstatus oder Code nicht eindeutig.")
        seen.add(code)
        if state(status):
            rows[code] = {"code": code, "status": f"{status:02X}", "state": state(status)}
        else:
            idle += 1
    return [rows[k] for k in sorted(rows)], idle


def _read(sock, ecu, cancel, late, row):
    for key, request, decode in (("units", SVK, decode_svk), ("faults", FAULTS, decode_faults)):
        if row[key] is not None:
            continue
        try:
            raw = ask(sock, ecu, request, cancel, late)
        except Refused as e:
            note = f"{'Software' if key == 'units' else 'Fehlerspeicher'} abgelehnt (NRC {e.code:02X})"
            if note not in row["notes"]:
                row["notes"].append(note)
            row["answered"] = True
            continue
        row["answered"] = True
        try:
            value = decode(raw)
        except ValueError as e:
            if str(e) not in row["notes"]:
                row["notes"].append(str(e))
            continue
        if key == "faults":
            row["faults"], row["untested"] = value
            if (raw[0] & 0x0D) != 0x0D:
                row["notes"].append("Statusmaske eingeschränkt. Fehlervergleich offen.")
        else:
            row["units"] = list(value)


def scan(gateway, cards, cancel, confirmed, progress=lambda done, total, text: None):
    if confirmed is not True or not 0 <= time.monotonic() - gateway.seen <= 60:
        raise ValueError("Gateway neu suchen und FIN bestätigen.")
    card = gateway.interface
    f22._check(card, cards, cancel)
    ip = ipaddress.IPv4Address(gateway.ip)
    if (not ip.is_link_local or ip.packed[2] in (0, 255) or str(ip) in {x for _, x in cards()}
            or not re.fullmatch(r"[A-HJ-NPR-Z0-9]{13}[0-9]{4}", gateway.fin)):
        raise ValueError("Gateway-Zuordnung ungültig.")
    limit = time.monotonic() + BUDGET
    late, rows, complete = set(), {}, True
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        f22._bind(sock, card)
        sock.settimeout(1.6)
        sock.connect((str(ip), 6801))
        sock.settimeout(.2)
        if f22._read(sock, f22.VIN, cancel) != gateway.fin.encode("ascii"):
            raise ValueError("Abweichende FIN. Prüfung beendet.")
        if hasattr(cancel, "verified"):
            cancel.verified.set()
        try:
            listing = ask(sock, GATEWAY, LIST, cancel, late)
            ecus = decode_list(listing)
        except Refused as e:
            raise ValueError(f"Gateway liefert keine Steuergeräteliste (NRC {e.code:02X}).") from None
        for ecu in ecus:
            rows[ecu] = dict(address=f"{ecu:02X}", name=name(ecu), answered=False,
                             units=None, faults=None, untested=0, notes=[])
        omitted = len(listing) - 2 - len(ecus)
        if omitted:
            rows[GATEWAY]["notes"].append(f"{omitted} reservierte Einträge nicht abgefragt.")
        queue = list(ecus)
        for attempt in (1, 2):      # Sleeping controllers get exactly one second chance.
            silent = []
            for i, ecu in enumerate(queue):
                if time.monotonic() > limit:
                    complete = False
                    silent += queue[i:]
                    break
                f22._check(card, cards, cancel)
                progress(i, len(queue), f"{'Wiederholung · ' if attempt == 2 else ''}{ecu:02X} · {name(ecu)}")
                try:
                    _read(sock, ecu, cancel, late, rows[ecu])
                except TimeoutError:
                    late.add(ecu)
                    silent.append(ecu)
            queue = silent
    f22._check(card, cards, cancel)
    for ecu in queue:
        rows[ecu]["notes"].append("Zeitlimit. Unvollständig." if rows[ecu]["answered"]
                                  else "Keine Antwort." if ecu in late else "Nicht abgefragt.")
    complete = complete and all(r["units"] is not None and r["faults"] is not None and not r["notes"]
                                for r in rows.values())
    return dict(schema=SCHEMA, measured_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                source="BMW ENET · nur Lesedienste 22 und 19", complete=complete, ecus=list(rows.values()))


def validate(doc):
    top = {"schema", "measured_utc", "source", "complete", "ecus"}
    keys = {"address", "name", "answered", "units", "faults", "untested", "notes"}
    def text(value, size=160):
        return isinstance(value, str) and len(value) <= size and value.isprintable()
    try:
        ok = (isinstance(doc, dict) and set(doc) == top and doc["schema"] == SCHEMA
              and type(doc["complete"]) is bool and text(doc["source"])
              and datetime.fromisoformat(doc["measured_utc"]).tzinfo is not None
              and isinstance(doc["ecus"], list) and 1 <= len(doc["ecus"]) <= MAX_ECUS)
        for row in doc["ecus"] if ok else ():
            ok = ok and (set(row) == keys and re.fullmatch("[0-9A-F]{2}", row["address"])
                and text(row["name"]) and type(row["answered"]) is bool
                and type(row["untested"]) is int and 0 <= row["untested"] <= 1024
                and isinstance(row["notes"], list) and len(row["notes"]) <= 8 and all(map(text, row["notes"]))
                and (row["units"] is None or (isinstance(row["units"], list) and 1 <= len(row["units"]) <= 128 and all(UNIT.fullmatch(u) for u in row["units"])))
                and (row["faults"] is None or (isinstance(row["faults"], list) and len(row["faults"]) <= 1024 and all(
                    set(f) == {"code", "status", "state"} and re.fullmatch("[0-9A-F]{6}", f["code"])
                    and re.fullmatch("[0-9A-F]{2}", f["status"]) and f["state"] in ("aktuell", "gespeichert", "ausstehend")
                    and state(int(f["status"], 16)) == f["state"]
                    for f in row["faults"]))))
            if ok:
                ok = (int(row["address"],16) < 0xDF and
                      (row["answered"] or (row["units"] is None and row["faults"] is None)) and
                      (row["faults"] is not None or not row["untested"]) and
                      len({f["code"] for f in row["faults"] or []}) == len(row["faults"] or []))
        ok = ok and len({r["address"] for r in doc["ecus"]}) == len(doc["ecus"])
    except (KeyError, TypeError, ValueError, AttributeError):
        ok = False
    if not ok:
        raise ValueError("Keine gültige KM-Steuergeräteliste.")
    return doc


def dumps(doc):
    return json.dumps(validate(doc), ensure_ascii=False, indent=2, allow_nan=False).encode("utf-8")


def loads(raw):
    from .reports import unique
    if not raw or len(raw) > LIMIT:
        raise ValueError("Datei leer oder zu groß.")
    try:
        doc = json.loads(raw, object_pairs_hook=unique)
        # Older RC19 exports named the pending bit "sporadisch".
        if isinstance(doc, dict) and isinstance(doc.get("ecus"), list):
            for row in doc["ecus"]:
                if not isinstance(row, dict) or not isinstance(row.get("faults"), list):
                    continue
                for item in row["faults"]:
                    if (isinstance(item, dict) and item.get("state") == "sporadisch"
                            and isinstance(item.get("status"), str) and re.fullmatch("[0-9A-F]{2}",item["status"])
                            and state(int(item["status"],16)) == "ausstehend"):
                        item["state"] = "ausstehend"
        doc = validate(doc)
        if any(r["units"] is None or r["faults"] is None or r["notes"] for r in doc["ecus"]):
            doc["complete"] = False
        return doc
    except (UnicodeError, RecursionError, json.JSONDecodeError):
        raise ValueError("Keine gültige KM-Steuergeräteliste.") from None


def differences(old, new):
    """Missing answers are never reported as removed software or cleared faults."""
    a, b = ({r["address"]: r for r in validate(d)["ecus"]} for d in (old, new))
    rows = []
    for key in sorted(a.keys() | b.keys()):
        title = f"{key} · {(b.get(key) or a[key])['name']}"
        if key not in a or key not in b:
            rows.append(f"{title}: {'neu in' if key not in a else 'fehlt in'} der Gateway-Liste")
            continue
        for field, label in (("units", "Software"), ("faults", "Fehler")):
            x, y = a[key][field], b[key][field]
            restricted = field == "faults" and any(n.startswith("Statusmaske") for r in (a[key], b[key]) for n in r["notes"])
            if x is None or y is None or restricted:
                rows.append(f"{title}: {label} nicht vergleichbar, Daten offen")
                continue
            if field == "faults":
                x, y = ({f["code"]: f["status"] for f in v} for v in (x, y))
                for code in sorted(x.keys() & y.keys()):
                    if x[code] != y[code]:
                        rows.append(f"{title}: Fehler {code} Status {x[code]} → {y[code]}")
            rows += [f"{title}: {label} − {v}" for v in sorted(set(x) - set(y))]
            rows += [f"{title}: {label} + {v}" for v in sorted(set(y) - set(x))]
    return rows


def describe(doc):
    ecus = doc["ecus"]
    active = sum(len(r["faults"] or ()) for r in ecus)
    unread = sum(r["faults"] is None for r in ecus)
    out = [f"{len(ecus)} Steuergeräte laut Gateway    ·    {sum(r['answered'] for r in ecus)} haben geantwortet",
           f"{active} Fehlereinträge" + (f"    ·    Fehlerspeicher bei {unread} Steuergeräten offen" if unread else "")]
    if not doc["complete"]:
        out.append("Teilergebnis · offene oder unvollständige Angaben beachten.")
    out.append(f"{sum(r['units'] is not None for r in ecus)} Softwarelisten und {len(ecus)-unread} Fehlerspeicher auswertbar.")
    for r in ecus:
        out += ["", f"{r['address']}    {r['name']}    ·    Adresshinweis"]
        for f in r["faults"] or ():
            out.append(f"      Fehler {f['code']}    {f['state']}    (Status {f['status']})")
        if r["faults"] == []:
            out.append("      Keine aktiven, bestätigten oder ausstehenden Codes in der Antwort" + (f" · {r['untested']} weitere Statuseinträge" if r["untested"] else ""))
        out += ["      " + u for u in r["units"] or ()]
        out += ["      Offen: " + n for n in r["notes"]]
    out += ["", "Namen sind die übliche Zuordnung der F-Reihen, keine Identifikation. Fehlertexte bitte in ISTA nachschlagen."]
    return "\n".join(out)
