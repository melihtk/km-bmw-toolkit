"""One-shot ENET reads on a confirmed, direct F22 cable. No diagnostic session."""
from dataclasses import dataclass, field
import ipaddress
import re
import socket
import sys
import time

# Only these destination / DID pairs can reach the wire. See docs/RC18.md.
IDENT = b"\x00\x00\x00\x00\x00\x11"
VIN = (0x10, 0xF190)
VCM = (0x10, 0x100B)
EQUIPMENT = (0x63, 0xD1FA)
ACTIVATION = (0x63, 0xD0A3)
MODES = (0x63, 0xD0A4)
WLAN = (EQUIPMENT, ACTIVATION, MODES)


@dataclass(frozen=True)
class Gateway:
    interface: tuple
    ip: str
    fin: str = field(repr=False)
    seen: float = field(default_factory=time.monotonic)


@dataclass(frozen=True)
class Reading:
    levels: tuple
    flags: tuple
    notes: tuple


def _check(card, cards, cancel):
    if cancel.is_set():
        raise ValueError("Prüfung abgebrochen.")
    if not card or card not in cards():
        raise ValueError("Direkte Ethernet-Verbindung fehlt oder wurde getrennt.")
    idx, local = card
    if not idx or not ipaddress.IPv4Address(local).is_link_local:
        raise ValueError("Nur direktes ENET mit Link-Local-Adresse.")


def _bind(sock, card):
    index, local = card
    sock.bind((local, 0))
    if sys.platform == "win32":
        sock.setsockopt(socket.IPPROTO_IP, getattr(socket, "IP_UNICAST_IF", 31),
                        index.to_bytes(4, "big"))
    elif sys.platform == "darwin":
        sock.setsockopt(socket.IPPROTO_IP, getattr(socket, "IP_BOUND_IF", 25), index)


def _gateway(data, peer, card, cards, validate):
    ip, port = peer
    address = ipaddress.IPv4Address(ip)
    if (port != 6811 or not address.is_link_local or address.packed[2] in (0, 255)
            or ip in {local for _, local in cards()} or len(data) < 56):
        raise ValueError("Keine eindeutige direkte Gateway-Antwort.")
    fin = data[39:56].decode("ascii", "replace")
    validate(data, fin)  # Existing strict BMW identification parser.
    return Gateway(card, ip, fin)


def discover(card, cards, cancel, validate, confirmed):
    if confirmed is not True:
        raise ValueError("Fahrzeug und Direktanschluss zuerst bestätigen.")
    _check(card, cards, cancel)
    found = None
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        _bind(sock, card)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.settimeout(.18)
        if cancel.is_set() or sock.sendto(IDENT, ("169.254.255.255", 6811)) != len(IDENT):
            raise OSError()
        deadline = time.monotonic() + 1.5
        count = 0
        while time.monotonic() < deadline and not cancel.is_set():
            try:
                raw, peer = sock.recvfrom(513)
            except TimeoutError:
                continue
            count += 1
            other = _gateway(raw, peer, card, cards, validate)
            if count > 6 or (found and (other.ip, other.fin) != (found.ip, found.fin)):
                raise ValueError("Mehrere Antworten. Nur ein Fahrzeug direkt anschließen.")
            found = other
    _check(card, cards, cancel)
    if not found:
        raise ValueError("Keine Gateway-Antwort. Kabel, Zündung und Adapter prüfen.")
    return found


def _receive(sock, size, deadline, cancel):
    buf = bytearray()
    while len(buf) < size:
        if cancel.is_set():
            raise ValueError("Abgebrochen.")
        if time.monotonic() >= deadline:
            raise TimeoutError()
        try:
            part = sock.recv(size - len(buf))
        except TimeoutError:
            continue
        if not part:
            raise ConnectionError()
        buf.extend(part)
    return bytes(buf)


class Unavailable(ValueError):
    """Negative read response. Never escalate privileges or change sessions."""


def _read(sock, pair, cancel):
    if pair not in (VIN, VCM, *WLAN) or cancel.is_set():
        raise ValueError("Abfrage nicht freigegeben.")
    ecu, did = pair
    identifier = did.to_bytes(2, "big")
    payload = bytes((0xF4, ecu, 0x22)) + identifier
    sock.sendall(b"\x00\x00\x00\x05\x00\x01" + payload)
    deadline = time.monotonic() + 2.0
    ack = False
    for _ in range(6):
        head = _receive(sock, 6, deadline, cancel)
        size = int.from_bytes(head[:4], "big")
        kind = int.from_bytes(head[4:], "big")
        if size > 128 or kind not in (1, 2):
            raise ValueError("Ungültiger ENET-Rahmen.")
        frame = _receive(sock, size, deadline, cancel)
        if kind == 2:
            if ack or not payload.startswith(frame):
                raise ValueError("Unpassende Gateway-Bestätigung.")
            ack = True
            continue
        if frame[:2] != bytes((ecu, 0xF4)):
            raise ValueError("Antwort eines anderen Steuergeräts.")
        data = frame[2:]
        if len(data) == 3 and data[:2] == b"\x7f\x22":
            if data[2] == 0x78:
                continue
            raise Unavailable("Leseanfrage abgelehnt (NRC %02X)." % data[2])
        if data[:3] != b"\x62" + identifier:
            raise ValueError("Unerwartete Antwortkennung.")
        return data[3:]
    raise TimeoutError()


def decode_levels(raw):
    # Only the 46-byte layout with 3 complete 8-byte records has capture evidence.
    if len(raw) != 46:
        raise ValueError("VCM-Antwortformat unbekannt. I-Stufe offen.")
    values = []
    for pos in (0, 8, 16):
        block = raw[pos:pos + 8]
        y, m = block[4:6]
        patch = int.from_bytes(block[6:], "big")
        if block[:4] != b"F020" or not 1 <= m <= 12 or not 1 <= y <= 99 or patch > 999:
            raise ValueError("Unvollständige oder abweichende F020-Daten. I-Stufe offen.")
        values.append(f"F020-{y:02}-{m:02}-{patch:03}")
    return tuple(values)


def decode_wifi(pair, raw):
    required = {EQUIPMENT: 4, ACTIVATION: 1, MODES: 3}
    if pair not in required:
        raise ValueError("Unbekanntes WLAN-Format.")
    if len(raw) != required[pair]:
        raise ValueError(f"WLAN-Antwort mit {len(raw)} statt {required[pair]} Statusbytes. Deutung offen.")
    if any(b not in (0, 1, 255) for b in raw):
        pos = next(i for i, b in enumerate(raw) if b not in (0, 1, 255))
        raise ValueError(f"Unbekannter WLAN-Status an Position {pos + 1} von {len(raw)}. Deutung offen.")
    flags = tuple(None if b == 255 else bool(b) for b in raw)
    if pair == EQUIPMENT:
        total, *modes = flags
        if (total is False and True in modes) or (total is True and modes == [False]*3):
            raise ValueError("Widersprüchliche WLAN-Codierung.")
    return flags


def snapshot(gateway, cards, cancel, confirmed, evo):
    if confirmed is not True or not 0 <= time.monotonic() - gateway.seen <= 60:
        raise ValueError("Gateway neu suchen und FIN bestätigen.")
    card = gateway.interface
    _check(card, cards, cancel)
    ip = ipaddress.IPv4Address(gateway.ip)
    if (not ip.is_link_local or ip.packed[2] in (0, 255) or str(ip) in {x for _, x in cards()}
            or not re.fullmatch(r"[A-HJ-NPR-Z0-9]{13}[0-9]{4}", gateway.fin)):
        raise ValueError("Gateway-Zuordnung ungültig.")
    flags = [(None,)*4, (None,), (None,)*3]
    notes = []
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        _bind(sock, card)
        sock.settimeout(1.6)
        sock.connect((str(ip), 6801))
        sock.settimeout(.2)
        _check(card, cards, cancel)
        if _read(sock, VIN, cancel) != gateway.fin.encode("ascii"):
            raise ValueError("Abweichende FIN. Prüfung beendet.")
        if hasattr(cancel, "verified"):
            cancel.verified.set()
        _check(card, cards, cancel)
        levels = decode_levels(_read(sock, VCM, cancel))
        if evo is True:
            for i, pair in enumerate(WLAN):
                _check(card, cards, cancel)
                try:
                    data = _read(sock, pair, cancel)
                except Unavailable as e:
                    notes.append(f"{pair[1]:04X} · {e} Keine Aussage zur Ausstattung.")
                    continue
                except TimeoutError:
                    notes.append("Headunit-Zeitlimit. Weitere WLAN-Abfragen gestoppt.")
                    break
                try:
                    flags[i] = decode_wifi(pair, data)
                except ValueError as e:
                    notes.append(f"{pair[1]:04X} · {e}")
        else:
            notes.append("Nur Gateway gelesen. NBT Evo war nicht bestätigt.")
    _check(card, cards, cancel)
    return Reading(levels, tuple(flags), tuple(notes))


def describe(reading):
    coded, (active,), modes = reading.flags
    names = ("Access Point", "Wi-Fi Direct", "Station")
    def state(value):
        return "offen" if value is None else ("ein" if value else "aus")
    def rows(bits):
        return "    ·    ".join(f"{name} {state(v)}" for name, v in zip(names, bits))
    if True in modes and (active is False or coded[0] is False):
        status = "Widersprüchliche Angaben. WLAN-Status offen."
    elif True in modes:
        status = "Die Headunit meldet einen aktiven WLAN-Modus."
    elif active:
        status = "WLAN als aktiviert gemeldet. Kein aktiver Modus bestätigt."
    elif coded[0]:
        status = "WLAN codiert. Betrieb nicht bestätigt."
    else:
        status = "WLAN-Betrieb nicht nachgewiesen. Hardware bleibt offen."
    a, b, c = reading.levels
    return "\n".join([
        "I-Stufe · erster VCM-Eintrag    " + a,
        f"Weitere Einträge    {b}    /    {c}",
        "Erster Eintrag vermutlich aktuell. Einmal mit ISTA oder E-Sys abgleichen.",
        "", status,
        "Codierung " + state(coded[0]) + "    ·    Aktivierung " + state(active),
        "Ausstattung    " + rows(coded[1:]),
        "Betrieb            " + rows(modes),
        *reading.notes,
        "Antennenanschluss, Funkqualität und CarPlay-Freigabe bleiben ungeprüft."
    ])
