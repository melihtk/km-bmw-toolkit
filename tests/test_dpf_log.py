"""Tests for the offline KM DPF observation log (manual head-unit readings)."""
import pytest

from kmtoolkit.dpf_log import (
    observation, observation_lines, trend, dumps, loads, FIELDS,
)


def test_observation_builds_clean_record():
    obs = observation({"soot_g": 18, "ash_g": 42.5}, measured_utc="2026-12-30T22:00:00+00:00")
    assert obs["schema"] == "km.dpf.observation/1"
    assert obs["source"] == "Head-Unit-Anzeige" and obs["vehicle_identified"] is False
    assert obs["values"] == {"soot_g": 18.0, "ash_g": 42.5}


def test_observation_requires_at_least_one_value():
    for bad in ({}, [], None):
        with pytest.raises(ValueError):
            observation(bad)


def test_observation_rejects_unknown_field():
    with pytest.raises(ValueError):
        observation({"turbo_boost": 1.2})


def test_observation_rejects_non_number_and_bool():
    with pytest.raises(ValueError):
        observation({"soot_g": "viel"})
    with pytest.raises(ValueError):
        observation({"soot_g": True})


def test_observation_rejects_out_of_range():
    with pytest.raises(ValueError):
        observation({"soot_g": 999})
    with pytest.raises(ValueError):
        observation({"egt_c": -100})


def test_observation_lines_format():
    obs = observation({"soot_g": 18, "regen_count": 340}, measured_utc="2026-12-30T22:00:00+00:00",
                      note="nach Autobahnfahrt")
    lines = observation_lines(obs)
    assert lines[0].startswith("DPF-Beobachtung · 2026-12-30T22:00:00+00:00 · Head-Unit-Anzeige")
    assert "Rußmasse (berechnet) · 18 g" in lines
    assert "Anzahl Regenerationen · 340" in lines  # no unit
    assert lines[-1] == "Notiz · nach Autobahnfahrt"


def test_trend_filters_and_orders():
    e1 = observation({"soot_g": 10}, measured_utc="2026-12-01T08:00:00+00:00")
    e2 = observation({"ash_g": 40}, measured_utc="2026-12-10T08:00:00+00:00")
    e3 = observation({"soot_g": 22}, measured_utc="2026-12-20T08:00:00+00:00")
    assert trend([e1, e2, e3], "soot_g") == [
        ("2026-12-01T08:00:00+00:00", 10.0),
        ("2026-12-20T08:00:00+00:00", 22.0),
    ]
    with pytest.raises(ValueError):
        trend([e1], "unknown")


def test_dumps_loads_round_trip():
    entries = [observation({"soot_g": 12}, measured_utc="2026-12-30T22:00:00+00:00")]
    restored = loads(dumps(entries))
    assert restored == entries


def test_loads_rejects_foreign_document():
    for bad in ('{"schema":"other","entries":[]}', '{"entries":[]}', '[]', '{"schema":"km.dpf.log/1"}'):
        with pytest.raises(ValueError):
            loads(bad)


def test_fields_well_formed():
    for key, spec in FIELDS.items():
        label, unit, lo, hi = spec
        assert label and isinstance(unit, str) and lo < hi
