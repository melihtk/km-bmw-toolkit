"""Offline KM DPF head-unit page: render the manual DPF journal as an HTML view.

This is the head-unit-facing companion to dpf_log. It never invents a value: the
page shows only observations a person read off the car's own display and saved in
the KM DPF journal, each with its timestamp and source. It is explicitly a
read-only view with no vehicle connection, kept separate from the synthetic
instrument dashboard so real readings are never shown under a "simulation" label.
"""
from pathlib import Path
from datetime import datetime, timezone
import json

from . import dpf_log


def payload(log_text=None):
    """Build the view data from a KM DPF-log JSON string (or nothing for an
    honest empty page). Every observation is re-validated through dpf_log, so a
    malformed value cannot reach the page."""
    entries = dpf_log.loads(log_text) if log_text else []
    observations = []
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("Ungültige Beobachtung im Log")
        observations.append(dpf_log.observation(
            entry.get("values", {}), entry.get("measured_utc"),
            entry.get("source", "Head-Unit-Anzeige"), entry.get("note", "")))
    present = [key for key in dpf_log.FIELDS
               if any(key in obs["values"] for obs in observations)]
    trends = {key: dpf_log.trend(observations, key) for key in present
              if len(dpf_log.trend(observations, key)) >= 2}
    return {
        "schema": "km.dpf.dashboard/1",
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": "Head-Unit-Anzeige · von Hand abgelesen",
        "vehicle_connected": False,
        "fields": [{"key": key, "label": label, "unit": unit, "min": lo, "max": hi}
                   for key, (label, unit, lo, hi) in dpf_log.FIELDS.items()],
        "present": present,
        "observations": observations,
        "latest": observations[-1] if observations else None,
        "trends": trends,
        "count": len(observations),
    }


def export(destination, log_path=None):
    """Write a new self-contained KM DPF head-unit page. Never overwrites a file;
    needs a .html name. With no log it writes an honest empty page."""
    destination = Path(destination)
    if destination.suffix.lower() != ".html":
        raise ValueError("Bitte einen neuen Dateinamen mit .html wählen.")
    log_text = Path(log_path).read_text(encoding="utf-8") if log_path is not None else None
    data = json.dumps(payload(log_text), ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")
    template = (Path(__file__).parent / "assets" / "dpf_dashboard.html").read_text(encoding="utf-8")
    page = template.replace("%%KM_DATA%%", data)
    with destination.open("x", encoding="utf-8", newline="\n") as target:
        target.write(page)
