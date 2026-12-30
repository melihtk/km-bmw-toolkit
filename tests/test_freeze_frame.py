"""Tests for the offline KM freeze-frame (SAE J1979 service 02) decoder."""
import pytest

from kmtoolkit.freeze_frame import (
    request, decode, requests, snapshot, report_lines, frozen_dtc, FREEZE_PIDS,
)


def test_request_builds_service_02_with_frame():
    assert request(0x0C) == "020C00"
    assert request(0x0C, 1) == "020C01"
    assert request(0x02) == "020200"


def test_request_rejects_bad_pid_and_frame():
    with pytest.raises(ValueError):
        request(0x99)
    for bad in (True, -1, 256, 1.0):
        with pytest.raises(ValueError):
            request(0x0C, bad)


def test_decode_sensor_reuses_mode01_formula():
    assert decode(0x0C, "42 0C 00 1A F8")["value"] == 1726   # rpm
    assert decode(0x05, "42 05 00 5A")["value"] == 50         # coolant 90-40
    assert decode(0x0C, "42 0C 00 1A F8")["key"] == "rpm"


def test_decode_triggering_dtc():
    r = decode(0x02, "42 02 00 01 70")
    assert r["key"] == "frozen_dtc" and r["value"] == "P0170"
    assert decode(0x02, "42 02 00 00 00")["value"] is None  # empty frame


def test_decode_rejects_wrong_header_frame_and_length():
    with pytest.raises(ValueError):
        decode(0x0C, "41 0C 00 1A F8")   # Mode 01 header, not 42
    with pytest.raises(ValueError):
        decode(0x0C, "42 0C 01 1A F8")   # wrong frame echo
    with pytest.raises(ValueError):
        decode(0x0C, "42 0C 00 1A")      # truncated
    with pytest.raises(ValueError):
        decode(0x0C, "42 0D 00 1A F8")   # wrong PID echo


def test_requests_well_formed():
    reqs = requests()
    assert reqs[0] == "020200"
    assert all(r.startswith("02") and len(r) == 6 for r in reqs)
    assert len(reqs) == len(FREEZE_PIDS)


def test_snapshot_decodes_and_tolerates_bad():
    replies = {
        "020200": "42 02 00 01 70",   # DTC P0170
        "020C00": "42 0C 00 1A F8",   # rpm 1726
        "020500": "ZZ not hex",       # malformed -> None, row kept
    }
    rep = snapshot(replies)
    rows = {r["key"]: r["value"] for r in rep["rows"]}
    assert rows["frozen_dtc"] == "P0170"
    assert rows["rpm"] == 1726
    assert rows["coolant"] is None
    assert len(rep["rows"]) == 3


def test_snapshot_empty_is_honest_not_error():
    rep = snapshot({})
    assert rep["rows"] == []
    assert "Kein Freeze-Frame" in report_lines(rep)[0]


def test_snapshot_rejects_non_dict():
    with pytest.raises(ValueError):
        snapshot(["020200"])


def test_frozen_dtc_extracts_triggering_code():
    rep = snapshot({"020200": "42 02 00 01 70", "020C00": "42 0C 00 1A F8"})
    assert frozen_dtc(rep) == "P0170"


def test_frozen_dtc_none_when_absent_or_empty():
    assert frozen_dtc(snapshot({"020C00": "42 0C 00 1A F8"})) is None  # no DTC row
    assert frozen_dtc(snapshot({"020200": "42 02 00 00 00"})) is None  # empty frame
    assert frozen_dtc({"rows": []}) is None


def test_report_lines_format():
    rep = snapshot({"020200": "42 02 00 01 70", "020C00": "42 0C 00 1A F8"})
    lines = report_lines(rep)
    assert "Auslösender Fehlercode · P0170 · OBD-II 02 02" in lines
    assert "Drehzahl · 1726 U/min · OBD-II 02 0C" in lines
