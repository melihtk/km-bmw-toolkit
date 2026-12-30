"""Tests for the offline KM DPF head-unit page builder (real journal, no invention)."""
import json
import pytest

from kmtoolkit import dpf_log, dpf_dashboard


def _log():
    e1 = dpf_log.observation({"soot_g": 12.3, "ash_g": 30.0}, "2026-01-01T10:00:00+00:00")
    e2 = dpf_log.observation({"soot_g": 18.7, "ash_g": 31.0, "egt_c": 220.0}, "2026-01-02T10:00:00+00:00")
    return dpf_log.dumps([e1, e2])


def test_empty_page_is_honest():
    for empty in (None, ""):
        p = dpf_dashboard.payload(empty)
        assert p["count"] == 0 and p["latest"] is None and p["observations"] == []
        assert p["present"] == [] and len(p["fields"]) == len(dpf_log.FIELDS)
        assert p["vehicle_connected"] is False


def test_payload_reflects_real_observations():
    p = dpf_dashboard.payload(_log())
    assert p["count"] == 2
    assert p["latest"]["values"]["egt_c"] == 220.0
    # present keeps FIELDS order and only fields actually read
    assert p["present"] == ["soot_g", "ash_g", "egt_c"]


def test_trends_only_when_two_or_more_points():
    p = dpf_dashboard.payload(_log())
    assert len(p["trends"]["soot_g"]) == 2 and len(p["trends"]["ash_g"]) == 2
    assert "egt_c" not in p["trends"]  # only one reading
    assert p["trends"]["soot_g"][0] == ("2026-01-01T10:00:00+00:00", 12.3)


def test_malformed_values_and_logs_are_rejected():
    with pytest.raises(ValueError):
        dpf_dashboard.payload('{"schema":"km.dpf.log/1","entries":[{"values":{"soot_g":9999}}]}')
    with pytest.raises(ValueError):
        dpf_dashboard.payload('{"schema":"wrong"}')


def test_export_writes_once_and_embeds_data(tmp_path):
    log = tmp_path / "log.json"
    log.write_text(_log(), encoding="utf-8")
    out = tmp_path / "dpf.html"
    dpf_dashboard.export(out, log)
    html = out.read_text(encoding="utf-8")
    assert "km.dpf.dashboard/1" in html and "%%KM_DATA%%" not in html
    assert "18,7" not in html  # raw number lives in JSON as 18.7, formatted only in the browser
    with pytest.raises(FileExistsError):
        dpf_dashboard.export(out, log)
    with pytest.raises(ValueError):
        dpf_dashboard.export(tmp_path / "x.txt", log)
