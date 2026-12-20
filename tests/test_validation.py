import csv
import json
import math

import pytest

from barrier.simulate import DESTINATION
from barrier.validation import OUTPUT, RUNS, metrics, parameters, power_comparison


def read_sweep():
    with (OUTPUT / "sweep.csv").open() as file:
        return {row["case"]: row for row in csv.DictReader(file)}


def test_archived_baseline_has_balanced_reactions_and_consistent_power():
    baseline = json.loads((DESTINATION / "case1.json").read_text())
    actual = metrics(baseline)
    sweep = read_sweep()
    assert set(sweep) == set(RUNS)
    assert sweep["case1"] == {k: str(v) for k, v in actual.items()}
    assert abs(actual["mean_residual_N"]) < 0.001 * abs(actual["mean_drag_N"])
    assert actual["peak_down_at_station_N"] > 0
    assert baseline["reach"]["seaward_grid_bearing_deg"] == pytest.approx(
        (baseline["reach"]["grid_bearing_deg"] + 90) % 360
    )
    power = power_comparison(baseline)
    assert json.loads((OUTPUT / "wave-power.json").read_text()) == power
    assert power["regular_flux_kW_m"] == pytest.approx(23.45, abs=0.01)
    assert power["reported_flux_kW_m"] == 5
    for f in baseline["frames"]:
        for leg in f["lines"]:
            assert math.hypot(
                leg["anchor_horizontal_N"], leg["anchor_vertical_N"]
            ) == pytest.approx(leg["anchor_N"], abs=0.15)


def test_archived_limits_and_numerical_sensitivity():
    sweep = read_sweep()
    key = "sampled_peak_top_N"
    assert float(sweep["still_water"][key]) < 10
    cfg = parameters("current_only")
    area = 4 * cfg["spacing_m"] * cfg["draft_m"]
    f = cfg["blocked_fraction"]
    cd = (1 - f) * cfg["net"]["clean_cd"] + f * cfg["net"]["blocked_cd"]
    drag = 0.5 * cfg["seawater_kg_m3"] * area * cd * cfg["current_mps"] ** 2
    assert float(sweep["current_only"]["mean_drag_N"]) == pytest.approx(drag, rel=0.001)
    for field in (key, "sampled_peak_net_axial_N"):
        baseline = float(sweep["case1"][field])
        for case, tol in [
            ("fine_0.5m", 0.02),
            ("half_time_steps", 0.002),
            ("longer_settling", 0.002),
        ]:
            assert float(sweep[case][field]) == pytest.approx(baseline, rel=tol)
