import csv
import json
import math

import pytest

from barrier.limits import (
    CONFIG,
    INPUTS,
    NUMERICS,
    OUTPUT,
    crossing,
    key,
    minimal_set,
    path_inputs,
    wave_flags,
)


def test_crossing_reports_first_bracket_and_later_dips():
    found = crossing([(1, 10), (2, 30), (3, 20), (4, 40)], 25)
    assert found["status"] == "bracketed"
    assert (found["lower"], found["upper"]) == (1, 2)
    assert found["nonmonotone_steps"] == "2>3"
    assert found["level_changes"] == 3
    assert crossing([(1, 30), (2, 40)], 25)["status"] == "reached at first point"
    missed = crossing([(1, 10), (2, 20)], 25)
    assert missed["status"] == "not reached"
    assert missed["max_ratio"] == pytest.approx(0.8)


def test_combined_path_scales_height_current_wind_and_period():
    cfg = json.loads(CONFIG.read_text())
    point = path_inputs(cfg["base"], cfg["paths"]["combined"], 1.44)
    assert point["height_m"] == pytest.approx(2.88)
    assert point["current_mps"] == pytest.approx(2.16)
    assert point["wind_mps"] == pytest.approx(21.6)
    assert point["period_s"] == pytest.approx(6.0)
    reverse = path_inputs(cfg["base"], cfg["paths"]["reverse_current"], -1.0)
    assert (reverse["height_m"], reverse["wind_mps"], reverse["current_mps"]) == (0, 0, -1)


def test_minimal_set_keeps_only_mildest_crossings_of_a_kind():
    def row(height, current, level=100.0):
        return dict(
            status="ok",
            height_m=height,
            period_s=5.0,
            current_mps=current,
            wind_mps=15.0,
            blocked_fraction=0.2,
            anchor_N=level,
        )

    rows = [row(3, 1.5), row(4, 1.5), row(2, 2.0), row(2, -1.0), row(1, 1.0, level=10)]
    found = minimal_set(rows, "anchor_N", 50)
    assert {(r["height_m"], r["current_mps"]) for r in found} == {(3, 1.5), (2, 2.0), (2, -1.0)}


def test_wave_flags_mark_steep_and_shallow_waves():
    assert not wave_flags(2.0, 5.0, 7.1)["beyond_breaking"]
    assert wave_flags(5.6, 8.0, 7.1)["beyond_breaking"]
    # Finite-depth Miche limit is lower than the deep-water steepness 1/7.
    flags = wave_flags(4.5, 5.0, 7.1)
    assert flags["steepness"] < 0.142 and flags["beyond_breaking"]
    assert flags["breaking_height_m"] == pytest.approx(4.16, abs=0.01)
    assert wave_flags(2.2, 3.0, 7.1)["steepness"] > 0.142


def test_archived_brackets_match_evaluations():
    if not (OUTPUT / "brackets.csv").exists():
        pytest.skip("No archived search")
    with (OUTPUT / "evaluations.csv").open() as stream:
        rows = {
            key(r, r): r
            for r in csv.DictReader(stream)
            if r["status"] == "ok" and float(r["warmup"]) == NUMERICS["warmup"]
        }
    cfg = json.loads(CONFIG.read_text())
    with (OUTPUT / "brackets.csv").open() as stream:
        for b in csv.DictReader(stream):
            if b["status"] != "bracketed":
                continue
            level = float(b["level_N"])
            path = cfg["paths"][b["path"]]
            for side, below in (("lower", True), ("upper", False)):
                inputs = path_inputs(cfg["base"], path, float(b[side]))
                peak = float(rows[key(inputs, NUMERICS)][b["metric"]])
                assert (peak < level) is below
                assert math.isclose(peak, float(b[f"{side}_peak_N"]))
            assert all(b[f"upper_{k}"] for k in INPUTS)
