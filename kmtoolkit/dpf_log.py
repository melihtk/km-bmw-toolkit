"""Offline KM DPF observation log: values read off the head unit, by hand.

These are manual observations from the car's own display (Car Info, the DPF
gauge, a retrofit app), not live UDS reads. Each entry is timestamped and
labelled with its source so the log stays honest: it never invents a value, and
it never claims a reading came from the ECU when a person typed it from the
dashboard. Live UDS decoding lives in uds.py and is kept separate on purpose.
"""
import json
from dataclasses import dataclass
from datetime import datetime, timezone

# field key -> (label, unit, sane min, sane max). The range only rejects
# impossible values; it never fabricates or "corrects" a reading.
FIELDS = {
    "soot_g":         ("Rußmasse (berechnet)", "g", 0.0, 100.0),
    "soot_meas_g":    ("Rußmasse (gemessen)", "g", 0.0, 100.0),
    "ash_g":          ("Aschemasse", "g", 0.0, 200.0),
    "diffpress_hpa":  ("Differenzdruck", "hPa", 0.0, 1000.0),
    "egt_c":          ("Abgastemperatur", "°C", -40.0, 1000.0),
    "km_since_regen": ("Strecke seit Regeneration", "km", 0.0, 100000.0),
    "regen_count":    ("Anzahl Regenerationen", "", 0.0, 100000.0),
    "oil_dilution":   ("Ölverdünnung", "%", 0.0, 100.0),
}


def observation(values, measured_utc=None, source="Head-Unit-Anzeige", note=""):
    """Build one validated DPF observation from {field_key: number}.

    Only known fields are accepted; an unknown key raises. Each value must be a
    real number inside its sane range. At least one field is required. Nothing
    is invented: fields the person did not read are simply absent.
    """
    if not isinstance(values, dict) or not values:
        raise ValueError("Keine Werte")
    clean = {}
    for key, raw in values.items():
        if key not in FIELDS:
            raise ValueError("Unbekanntes Feld: %s" % key)
        if isinstance(raw, bool) or not isinstance(raw, (int, float)):
            raise ValueError("Zahl erwartet: %s" % key)
        label, unit, lo, hi = FIELDS[key]
        if not lo <= float(raw) <= hi:
            raise ValueError("Wert außerhalb plausiblem Bereich: %s" % key)
        clean[key] = round(float(raw), 2)
    stamp = measured_utc or datetime.now(timezone.utc).isoformat(timespec="seconds")
    return dict(schema="km.dpf.observation/1", measured_utc=stamp,
                source=str(source)[:80], note=str(note)[:200],
                vehicle_identified=False, values=clean)


def observation_lines(obs):
    """Human-readable lines for one observation."""
    lines = ["DPF-Beobachtung · %s · %s" % (obs["measured_utc"], obs["source"])]
    for key, val in obs["values"].items():
        label, unit, _, _ = FIELDS[key]
        lines.append("%s · %g %s" % (label, val, unit) if unit else "%s · %g" % (label, val))
    if obs.get("note"):
        lines.append("Notiz · " + obs["note"])
    return lines


def trend(entries, key):
    """(measured_utc, value) pairs for one field across observations, in order."""
    if key not in FIELDS:
        raise ValueError("Unbekanntes Feld")
    return [(e["measured_utc"], e["values"][key])
            for e in entries if isinstance(e, dict) and key in e.get("values", {})]


def dumps(entries):
    """Serialize a list of observations to a KM DPF-log JSON string."""
    if not isinstance(entries, list):
        raise ValueError("Liste erwartet")
    return json.dumps({"schema": "km.dpf.log/1", "entries": entries},
                      ensure_ascii=False, indent=2)


def loads(text):
    """Parse a KM DPF-log JSON string back to its list of observations."""
    doc = json.loads(text)
    if (not isinstance(doc, dict) or doc.get("schema") != "km.dpf.log/1"
            or not isinstance(doc.get("entries"), list)):
        raise ValueError("Kein KM-DPF-Log")
    return doc["entries"]
