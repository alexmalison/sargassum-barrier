import base64
import json

import numpy as np
import pytest

from barrier.clearance import payload
from barrier.freeboard import OUTPUT, brackets
from barrier.heave import area_coefficients, reference, submerged_length, support, vertical_coupling
from barrier.loads import read_csv
from barrier.simulate import case_config, simulate


def test_hydrostatics_and_wet_areas_on_each_side_of_the_waterline():
    cfg = case_config("case1")
    cfg["heave"] = h = reference()
    rho, g = cfg["seawater_kg_m3"], cfg["g_m_s2"]
    offset = np.array([-1.5, -0.1, 0, 0.5, 1.0])
    buoyant = support(offset, offset * 0, cfg)
    assert buoyant[0] == pytest.approx(-g * h["mass_kg_m"])
    assert buoyant[2] == 0
    assert (
        buoyant[3]
        == buoyant[4]
        == pytest.approx(g * (rho * h["float_volume_m3_m"] - h["mass_kg_m"]))
    )
    wet, dry = area_coefficients(offset, cfg)
    np.testing.assert_allclose(
        wet, [0, 0.8 * 0.25 + 0.1 * 1.1, 0.42, 1.3 * 0.25 + 0.2 * 1.1, 1.3 * 0.25 + 0.2 * 1.1]
    )
    np.testing.assert_allclose(dry, [1.5 * 0.25, 0.6 * 0.25, 0.5 * 0.25, 0, 0])
    h["float_volume_m3_m"] = 0.001
    with pytest.raises(ValueError, match="support"):
        simulate(cfg, warmup=0, duration=1)


def test_vertical_chord_forces_are_equal_and_opposite():
    z = np.array([0.0, 1.0, 0.0])
    lift = vertical_coupling(np.full(2, 5.0), 3.0, 0 * z, z)
    np.testing.assert_allclose(lift, [5 / np.sqrt(10), -10 / np.sqrt(10), 5 / np.sqrt(10)])
    assert lift.sum() == pytest.approx(0.0)


def test_submerged_length_interpolates_crossings_and_counts_only_wet_segments():
    values = np.array([[1.0, -1.0, 1.0, -3.0, -3.0], [0, 0, 0, 0, 0], [-1, 0, 1, 2, 3]])
    np.testing.assert_allclose(submerged_length(values, 2), [5.5, 0, 2])
    rows = [
        {"path": "reverse", "current_mps": -u, "min_freeboard_m": b}
        for u, b in [(1, -0.1), (0, 0.3), (0.75, 0.1), (1.5, 0.05)]
    ]
    assert brackets(rows) == [(rows[2], rows[0])]


def test_heave_trajectory_reproduces_the_measured_clearance_at_each_snapshot():
    cfg = case_config("case1")
    cfg["heave"] = reference()
    clear = np.full((241, 101), np.nan)
    result = simulate(cfg, duration=1, warmup=1, freeboard_trace=clear)
    for n, f in enumerate(result["frames"]):
        post = np.array(f["boom"])[:, 2]
        np.testing.assert_allclose(
            post + 0.5 - np.array(f["incident_z_m"]), clear[n * 10], atol=0.00056
        )
        assert f["min_freeboard_m"] == pytest.approx(clear[n * 10].min(), abs=0.000006)
        assert f["submerged_length_m"] == pytest.approx(
            submerged_length(clear[n * 10], 1.0), abs=0.00006
        )


def test_archived_heave_case_exposes_the_same_trace_in_the_3d_replay():
    replay = json.loads((OUTPUT / "case1.json").read_text())
    assert replay["assumptions"]["heave"] == reference()
    with np.load(OUTPUT / "case1.npz", allow_pickle=False) as data:
        hz = int(data["fps"])
        assert hz == 240
        assert len(data["freeboard_m"]) == 10 * hz + 1
        np.testing.assert_allclose(
            data["freeboard_m"][::10].min(axis=1),
            [f["min_freeboard_m"] for f in replay["frames"]],
            atol=0.000006,
        )
        np.testing.assert_allclose(
            data["top_N"][::10],
            [[leg["tension_N"] for leg in f["lines"]] for f in replay["frames"]],
            atol=0.052,
            rtol=0,
        )


def test_viewer_encodes_every_position_and_sample_and_reports_only_tested_intervals():
    view = payload()
    signed = np.frombuffer(base64.b64decode(view["data"]), dtype="<i2")
    profiles = signed.reshape(-1, view["width"]) / 10000
    with np.load(OUTPUT / "case1.npz", allow_pickle=False) as data:
        np.testing.assert_allclose(profiles, data["freeboard_m"], rtol=0, atol=0.000051)
        np.testing.assert_allclose(
            view["wet"], submerged_length(data["freeboard_m"], view["dx"]), atol=0.00053
        )
        assert view["index"] == data["freeboard_m"].min(axis=1).argmin()
        peak = np.hypot(data["anchor_horizontal_N"], data["anchor_vertical_N"]).max(axis=1)
        np.testing.assert_allclose(peak, view["anchor"], rtol=0, atol=0.006)
    bounds = read_csv(OUTPUT / "brackets.csv")
    assert set(view["paths"]) == {r["path"] for r in bounds}
    for pair in bounds:
        path = view["paths"][pair["path"]]
        lo, hi = [float(pair[k]) for k in ("clear_current_mps", "wet_current_mps")]
        assert path["bracket"] == [lo, hi]
        speeds, levels, *_ = np.array(path["samples"]).T
        j = list(speeds).index(hi)
        assert j >= 1 and speeds[j - 1] == lo
        assert min(levels[:j]) > 0 >= levels[j]
