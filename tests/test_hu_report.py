"""Tests for the offline KM head-unit report pages (Car Info and stored faults)."""
import json
import pytest

from kmtoolkit import car_info, hu_report


def _carinfo_report():
    replies = {"0105": "41 05 5A", "010C": "41 0C 1A F8", "010D": "41 0D 50", "015E": "41 5E 03 20"}
    return car_info.snapshot(replies, "2026-12-20T10:00:00+00:00")


def _fault_report(values):
    return {"schema": "km.obd.read/1", "request": "03", "values": values,
            "label": "Gespeicherte OBD-Fehler", "measured_utc": "2026-12-20T10:00:00+00:00",
            "adapter_response": "ELM327 v1.5", "source": "OBD-II CAN"}


def test_carinfo_view_keeps_known_sensors_and_derives_consumption():
    v = hu_report.view(_carinfo_report())
    assert v["kind"] == "carinfo" and v["schema"] == "km.hu.report/1"
    by_key = {s["key"]: s for s in v["sensors"]}
    assert by_key["coolant"]["value"] == 50 and by_key["coolant"]["unit"] == "°C"
    assert by_key["rpm"]["value"] == 1726
    assert v["consumption"] == 50.0  # 40 L/h at 80 km/h


def test_fault_view_explains_known_and_stays_honest():
    v = hu_report.view(_fault_report(["P2002", "P30FF", "ZZZZ"]))
    assert v["kind"] == "fault" and v["count"] == 3
    assert v["items"][0]["code"] == "P2002" and v["items"][0]["valid"] is True
    assert v["items"][1]["valid"] is True and v["items"][1]["known"] is False  # valid format, no KM entry
    assert v["items"][2]["valid"] is False  # not a real code


def test_unsupported_reports_are_rejected():
    for report in ({"schema": "km.carinfo.read/1"},
                   {"schema": "km.obd.read/1", "request": "0902"},
                   {"schema": "nope"}, "not a dict"):
        with pytest.raises(ValueError):
            hu_report.view(report)
    with pytest.raises(ValueError):
        hu_report.payload('{"schema":"x"}')


def test_export_writes_once_for_both_kinds(tmp_path):
    out = tmp_path / "carinfo.html"
    hu_report.export_from_report(out, _carinfo_report())
    html = out.read_text(encoding="utf-8")
    assert "km.hu.report/1" in html and "%%KM_DATA%%" not in html and '"kind": "carinfo"' in html
    with pytest.raises(FileExistsError):
        hu_report.export_from_report(out, _carinfo_report())
    with pytest.raises(ValueError):
        hu_report.export_from_report(tmp_path / "x.txt", _carinfo_report())


def test_export_reads_a_saved_report_file(tmp_path):
    src = tmp_path / "fault.json"
    src.write_text(json.dumps(_fault_report(["P0401"])), encoding="utf-8")
    out = tmp_path / "fault.html"
    hu_report.export(out, src)
    assert '"kind": "fault"' in out.read_text(encoding="utf-8")
