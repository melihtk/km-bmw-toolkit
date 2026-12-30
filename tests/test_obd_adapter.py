"""Tests for the gentle ELM327 auto-detect decision logic."""
from kmtoolkit.obd_adapter import identify, scan_order, first_adapter, report_line, BAUD_PRIORITY


def test_identify_accepts_valid_signatures():
    assert identify("ELM327 v1.5") == "ELM327 v1.5"
    assert identify("ATI ELM327 v2.1") == "ELM327 v2.1"
    assert identify("  ELM327 v1.4b\r\n") == "ELM327 v1.4b"


def test_identify_rejects_non_adapters():
    for bad in ("", None, "NO DATA", "ELM329 v1.0", "OK", "?"):
        assert identify(bad) is None


def test_scan_order_tries_common_baud_first_across_ports():
    order = scan_order(["COM3", "COM4"])
    assert order[0] == ("COM3", "38400") and order[1] == ("COM4", "38400")
    assert len(order) == 2 * len(BAUD_PRIORITY)


def test_first_adapter_picks_the_answering_port():
    replies = {("COM4", "38400"): "ELM327 v1.5"}
    found = first_adapter(["COM3", "COM4"], lambda p, b: replies.get((p, b)))
    assert found == ("COM4", "38400", "ELM327 v1.5")


def test_first_adapter_falls_through_bauds_then_gives_up():
    only_slow = {("COM3", "9600"): "ELM327 v1.4"}
    assert first_adapter(["COM3"], lambda p, b: only_slow.get((p, b))) == ("COM3", "9600", "ELM327 v1.4")
    assert first_adapter(["COM3", "COM4"], lambda p, b: None) is None


def test_report_line_is_honest_both_ways():
    assert "automatisch gewählt" in report_line(("COM4", "38400", "ELM327 v1.5"))
    assert "Kein ELM327" in report_line(None)
