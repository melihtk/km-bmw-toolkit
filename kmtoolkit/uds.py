"""Offline UDS (ISO 14229) read layer for the KM DPF monitor.

Only service 0x22 ReadDataByIdentifier is built and parsed here. That service
reads a value; it never writes to or reconfigures a control unit, so this stays
within the toolkit's read-only principle.

DPF data identifiers are vehicle- and DDE-specific and are NOT guessed in this
file. STANDARD_DIDS holds only identifiers defined by ISO 14229 itself. DPF
signals go into DPF_SIGNALS only after a real capture on the car confirms both
the identifier and how to decode it (see docs/KM-DPF-Capture.md). Until then the
DPF registry is intentionally empty — no invented values.
"""
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone

# ISO 14229 negative response codes (standardized). code -> plain German text.
NRC = {
    0x10: "Allgemeine Ablehnung",
    0x11: "Dienst nicht unterstützt",
    0x12: "Unterfunktion nicht unterstützt",
    0x13: "Falsche Länge oder Format der Anfrage",
    0x14: "Antwort zu lang",
    0x22: "Bedingungen nicht erfüllt (conditions not correct)",
    0x31: "Anfrage außerhalb des gültigen Bereichs (request out of range)",
    0x33: "Zugriff verweigert (security access denied)",
    0x35: "Ungültiger Schlüssel",
    0x78: "Antwort ausstehend (response pending)",
    0x7E: "Unterfunktion in aktiver Sitzung nicht unterstützt",
    0x7F: "Dienst in aktiver Sitzung nicht unterstützt",
}


@dataclass(frozen=True)
class Did:
    """A data identifier we know how to request and, for ascii kind, decode."""
    did: int
    label: str
    kind: str = "raw"          # "ascii" (text) or "raw" (hex bytes, no formula)
    note: str = ""


# Identification DIDs defined by ISO 14229-1 (safe: standardized, not guessed).
# A good first capture target to confirm the UDS path before touching unknowns.
STANDARD_DIDS = {
    0xF190: Did(0xF190, "Fahrgestellnummer (VIN)", "ascii", "ISO 14229 Standard-DID"),
    0xF18C: Did(0xF18C, "Steuergeräte-Seriennummer", "ascii", "ISO 14229 Standard-DID"),
    0xF191: Did(0xF191, "Hardware-Nummer (Hersteller)", "ascii", "ISO 14229 Standard-DID"),
    0xF194: Did(0xF194, "Lieferanten-Software-Nummer", "ascii", "ISO 14229 Standard-DID"),
    0xF195: Did(0xF195, "Lieferanten-Software-Version", "ascii", "ISO 14229 Standard-DID"),
}

# DPF signals, keyed by DID. EMPTY ON PURPOSE. Each validated entry is a
# DpfSignal added only after a capture on the real car confirms it. No guesses.
DPF_SIGNALS: "dict[int, DpfSignal]" = {}


@dataclass(frozen=True)
class DpfSignal:
    """A DPF value read via one DID, with a decode validated against the car.

    `offset`/`length` pick bytes out of the 0x22 response data. `factor`/`add`
    give value = raw*factor + add. `source` records where it was validated, so
    the registry stays honest (e.g. "mitgeschnitten F22 B47 EDC17C50, 2026-..").
    """
    did: int
    key: str
    label: str
    unit: str
    offset: int
    length: int
    factor: float = 1.0
    add: float = 0.0
    signed: bool = False
    source: str = ""

    def value(self, data):
        chunk = data[self.offset:self.offset + self.length]
        if len(chunk) != self.length:
            raise ValueError("Länge")
        raw = int.from_bytes(chunk, "big", signed=self.signed)
        return round(raw * self.factor + self.add, 2)


def request(did):
    """Build a ReadDataByIdentifier (service 0x22) request for a 16-bit DID."""
    if not isinstance(did, int) or isinstance(did, bool) or not 0 <= did <= 0xFFFF:
        raise ValueError("DID")
    return "22%04X" % did


def _bytes(reply, echo):
    """Extract the response bytes from an adapter reply, tolerating the echo.

    Accepts a flat hex dump or several lines; strips a leading command echo.
    No 7-byte cap: a 0x22 response is an assembled UDS payload, not a raw frame.
    """
    if not isinstance(reply, str) or not reply.isascii() or len(reply) > 2048:
        raise ValueError("Format")
    rows = re.split(r"[\r\n]+", reply.upper().strip())
    if rows and rows[0].replace(" ", "") == echo:
        rows.pop(0)
    joined = "".join(rows).replace(" ", "")
    if not joined or not re.fullmatch(r"(?:[0-9A-F]{2})+", joined):
        raise ValueError("Hex")
    return bytes.fromhex(joined)


def response(did, reply):
    """Parse a service 0x22 response for `did`.

    Positive (62 DIDhi DIDlo data...) -> ok True with data as upper hex.
    Negative (7F 22 nrc) -> ok False with the NRC code and its text.
    Anything else (wrong service byte, wrong DID echo, non-hex) -> ValueError.
    """
    if not isinstance(did, int) or isinstance(did, bool) or not 0 <= did <= 0xFFFF:
        raise ValueError("DID")
    data = _bytes(reply, request(did))
    if len(data) >= 3 and data[0] == 0x7F and data[1] == 0x22:
        code = data[2]
        return dict(schema="km.uds.read/1", did=did, ok=False,
                    nrc=code, nrc_text=NRC.get(code, "Unbekannter Fehlercode"), data=None)
    if len(data) < 3 or data[0] != 0x62 or data[1] != (did >> 8) or data[2] != (did & 0xFF):
        raise ValueError("Response")
    return dict(schema="km.uds.read/1", did=did, ok=True, nrc=None, nrc_text=None,
                data=data[3:].hex().upper())


def text(resp):
    """Decode an ascii-kind response to printable text, or None if not ok/empty."""
    if not isinstance(resp, dict) or not resp.get("ok") or not resp.get("data"):
        return None
    try:
        value = bytes.fromhex(resp["data"]).rstrip(b"\x00 ").decode("ascii")
    except (ValueError, UnicodeDecodeError):
        return None
    value = value.strip()
    return value if value and value.isprintable() else None


def dpf_report(replies, measured_utc=None):
    """Build a DPF report from {request_str: raw_reply} using DPF_SIGNALS only.

    With an empty registry this returns a report with no signals and a clear
    note, never invented numbers. Each validated signal that is present and
    decodes is reported; a malformed or negative reply gives value None.
    """
    if not isinstance(replies, dict):
        raise ValueError("Antworten")
    out = []
    for did, sig in DPF_SIGNALS.items():
        reply = replies.get(request(did))
        value = None
        if reply is not None:
            try:
                resp = response(did, reply)
                value = sig.value(bytes.fromhex(resp["data"])) if resp["ok"] else None
            except (ValueError, KeyError, TypeError):
                value = None
        out.append(dict(did=did, key=sig.key, label=sig.label, unit=sig.unit, value=value))
    return dict(schema="km.dpf.report/1",
                measured_utc=measured_utc or datetime.now(timezone.utc).isoformat(timespec="seconds"),
                source="UDS Service 0x22", vehicle_identified=False,
                validated_signals=len(DPF_SIGNALS), signals=out)


def report_lines(report):
    """Human-readable lines for a DPF report; honest when the registry is empty."""
    if not report.get("signals"):
        return ["Noch keine validierten DPF-Kennungen hinterlegt.",
                "DIDs erst am Fahrzeug mitschneiden und prüfen (siehe docs/KM-DPF-Capture.md).",
                "Keine erfundenen Werte."]
    lines = []
    for s in report["signals"]:
        if s["value"] is None:
            lines.append("%s · nicht lesbar · DID %04X" % (s["label"], s["did"]))
        else:
            lines.append("%s · %g %s · DID %04X" % (s["label"], s["value"], s["unit"], s["did"]))
    return lines
