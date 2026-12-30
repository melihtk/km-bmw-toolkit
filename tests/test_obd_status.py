"""Tests for the offline KM OBD readiness decoder (service 01 PID 01)."""
import pytest

from kmtoolkit.obd_status import request, decode, report_lines


def test_request():
    assert request() == "0101"


def test_decode_diesel_partial_readiness():
    status = decode("41 01 00 0B 61 20")
    assert status["mil"] is False and status["dtc_count"] == 0
    assert status["ignition"] == "Diesel"
    assert status["total"] == 5 and status["ready"] == 4
    by_name = {m["name"]: m["ready"] for m in status["monitors"]}
    assert by_name["Abgassensor"] is False           # D bit5 incomplete
    assert by_name["Partikelfilter"] is True
    assert by_name["Zündaussetzer"] is True


def test_decode_petrol_mil_on_all_ready():
    status = decode("41 01 83 07 FF 00")
    assert status["mil"] is True and status["dtc_count"] == 3
    assert status["ignition"] == "Benzin"
    assert status["ready"] == status["total"] == 10
    assert any(m["name"] == "Verdunstungssystem" for m in status["monitors"])


def test_decode_rejects_bad_reply():
    for bad in ("41 01 00 0B", "41 00 00 0B 61 20", "42 01 00 0B 61 20", "nonsense"):
        with pytest.raises(ValueError):
            decode(bad)


def test_report_lines_warns_only_when_relevant():
    warned = report_lines(decode("41 01 83 07 FF 00"))
    assert any("vor AU" in line for line in warned)
    calm = report_lines(decode("41 01 00 0B 61 20"))
    assert not any("vor AU" in line for line in calm)
    assert calm[0].startswith("Motorkontrollleuchte")
