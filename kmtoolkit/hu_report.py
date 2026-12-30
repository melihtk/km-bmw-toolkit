"""Offline KM head-unit pages for a saved Car Info or stored-fault report.

Companion to hu_report.html. It turns a KM report the Reader already produces —
a Car Info snapshot (service 01) or a stored-DTC read (service 03) — into a
self-contained, offline head-unit page in the KM design. It invents nothing:
Car Info values are re-checked against the known sensor set, and fault codes are
explained only from the local KM database (dtc_reference), which stays honest
about codes it does not know. Read-only, no vehicle connection.
"""
from pathlib import Path
from datetime import datetime, timezone
import json

from . import car_info, dtc_reference


def _carinfo(report):
    by_cmd = {car_info.request(pid): sensor for pid, sensor in car_info.SENSORS.items()}
    sensors, values = [], {}
    for item in report.get("sensors", []):
        if not isinstance(item, dict):
            continue
        cmd = item.get("pid")
        sensor = by_cmd.get(cmd)
        if sensor is None:
            continue
        raw = item.get("value")
        value = raw if isinstance(raw, (int, float)) and not isinstance(raw, bool) else None
        sensors.append(dict(pid=cmd, key=sensor.key, label=sensor.title,
                            unit=sensor.unit, value=value, precision=sensor.precision))
        if value is not None:
            values[sensor.key] = value
    return dict(kind="carinfo", title="Live-Messwerte",
                measured_utc=report.get("measured_utc"),
                source=report.get("source", "OBD-II Mode 01"),
                sensors=sensors,
                consumption=car_info.consumption(values.get("fuel_rate"), values.get("speed")))


def _faults(report):
    items = []
    for code in report.get("values", []):
        try:
            d = dtc_reference.explain(code)
            items.append(dict(valid=True, code=d["code"], system=d["system"], scope=d["scope"],
                              title=d["title"], causes=d["causes"], checks=d["checks"], known=d["known"]))
        except ValueError:
            items.append(dict(valid=False, code=str(code)))
    return dict(kind="fault", title=report.get("label", "Gespeicherte OBD-Fehler"),
                measured_utc=report.get("measured_utc"),
                source=report.get("source", "OBD-II CAN"),
                adapter=report.get("adapter_response", ""),
                items=items, count=len(items))


def view(report):
    """Build the head-unit view from a parsed KM report dict. Raises ValueError on
    a report that is neither a Car Info snapshot nor a stored-fault read."""
    if not isinstance(report, dict):
        raise ValueError("Kein KM-Report")
    schema = report.get("schema")
    if schema == "km.carinfo.snapshot/1":
        data = _carinfo(report)
    elif schema == "km.obd.read/1" and report.get("request") == "03":
        data = _faults(report)
    else:
        raise ValueError("Nicht unterstützter Report (nur Car Info oder Mode-03-Fehler)")
    data.update(schema="km.hu.report/1", vehicle_connected=False,
                generated_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    return data


def payload(report_json):
    return view(json.loads(report_json))


def _write(destination, data):
    destination = Path(destination)
    if destination.suffix.lower() != ".html":
        raise ValueError("Bitte einen neuen Dateinamen mit .html wählen.")
    body = json.dumps(data, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")
    template = (Path(__file__).parent / "assets" / "hu_report.html").read_text(encoding="utf-8")
    with destination.open("x", encoding="utf-8", newline="\n") as target:
        target.write(template.replace("%%KM_DATA%%", body))


def export(destination, report_path):
    """Write a KM head-unit page from a saved KM report JSON file."""
    _write(destination, payload(Path(report_path).read_text(encoding="utf-8")))


def export_from_report(destination, report):
    """Write a KM head-unit page straight from an in-memory KM report (the Reader's
    current measurement), re-validated the same way."""
    _write(destination, view(report))
