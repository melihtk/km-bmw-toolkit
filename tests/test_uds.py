"""Tests for the offline UDS read layer (service 0x22) and the DPF scaffold."""
import pytest

from kmtoolkit.uds import (
    request, response, text, dpf_report, report_lines,
    DpfSignal, DPF_SIGNALS, STANDARD_DIDS,
)


def test_request_builds_service_22():
    assert request(0xF190) == "22F190"
    assert request(0x1C) == "22001C"


def test_request_rejects_bad_did():
    for bad in (True, 1.5, -1, 0x10000, "F190", None):
        with pytest.raises(ValueError):
            request(bad)


def test_positive_response_returns_data():
    vin = "WBA2E51080V123456"
    body = bytes([0x62, 0xF1, 0x90]) + vin.encode("ascii")
    r = response(0xF190, body.hex().upper())
    assert r["ok"] and r["nrc"] is None
    assert bytes.fromhex(r["data"]).decode("ascii") == vin
    assert text(r) == vin


def test_response_strips_command_echo():
    body = bytes([0x62, 0xF1, 0x90]) + b"ABCDEFGHJKLMNP123"
    r = response(0xF190, "22F190\r\n" + body.hex().upper())
    assert r["ok"] and text(r) == "ABCDEFGHJKLMNP123"


def test_negative_response_maps_nrc():
    r = response(0xF190, "7F2231")
    assert r["ok"] is False
    assert r["nrc"] == 0x31 and "Bereich" in r["nrc_text"]
    assert text(r) is None


def test_negative_response_unknown_nrc_is_honest():
    r = response(0xF190, "7F2299")
    assert r["ok"] is False and r["nrc"] == 0x99
    assert "Unbekannt" in r["nrc_text"]


def test_wrong_did_echo_rejected():
    with pytest.raises(ValueError):
        response(0xF190, bytes([0x62, 0xF1, 0x91, 0x00]).hex())


def test_wrong_service_byte_rejected():
    with pytest.raises(ValueError):
        response(0xF190, bytes([0x50, 0xF1, 0x90, 0x00]).hex())


def test_malformed_reply_rejected():
    for bad in ("XYZ", "", "62F1", "62 F1 9"):
        with pytest.raises(ValueError):
            response(0xF190, bad)


def test_dpf_signal_decodes_with_validated_formula():
    soot = DpfSignal(0x1234, "soot", "Rußmasse", "g", offset=0, length=2, factor=0.01)
    assert soot.value(bytes([0x12, 0x34])) == pytest.approx(46.6)
    temp = DpfSignal(0x5678, "egt", "Abgastemperatur", "°C", offset=1, length=2,
                     factor=0.1, add=-40, signed=True)
    assert temp.value(bytes([0x00, 0x03, 0xE8])) == pytest.approx(60.0)


def test_dpf_registry_is_empty_no_guesses():
    # Guard: no invented BMW/DDE DPF identifiers may be committed.
    assert DPF_SIGNALS == {}


def test_standard_dids_are_identification_range():
    # Only ISO 14229 identification DIDs (0xF180-0xF1FF) belong here.
    assert STANDARD_DIDS and all(0xF180 <= d <= 0xF1FF for d in STANDARD_DIDS)


def test_dpf_report_empty_registry_is_honest():
    rep = dpf_report({})
    assert rep["validated_signals"] == 0 and rep["signals"] == []
    lines = report_lines(rep)
    assert any("Keine erfundenen Werte." in line for line in lines)


def test_dpf_report_rejects_non_dict():
    with pytest.raises(ValueError):
        dpf_report(["010C"])


def test_report_lines_format_values_and_unreadable():
    rep = {"signals": [
        {"did": 0x1234, "key": "soot", "label": "Rußmasse", "unit": "g", "value": 12.5},
        {"did": 0x5678, "key": "egt", "label": "Abgastemperatur", "unit": "°C", "value": None},
    ]}
    lines = report_lines(rep)
    assert lines[0] == "Rußmasse · 12.5 g · DID 1234"
    assert "nicht lesbar" in lines[1] and "5678" in lines[1]
