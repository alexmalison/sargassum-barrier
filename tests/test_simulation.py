import json
import math

import numpy as np
import pytest

from barrier.simulate import (
    DESTINATION,
    case_config,
    internal_forces,
    screen_drag,
    simulate,
    summary,
    wave_parameters,
)


def test_linear_wave_dispersion():
    wave = wave_parameters(2, 5, 8, 9.81)
    k = wave["k_rad_m"]
    assert math.tau / k == pytest.approx(34.9, abs=0.1)
    assert 9.81 * k * math.tanh(8 * k) == pytest.approx((math.tau / 5) ** 2)


def test_relative_drag_and_momentum_balance():
    u = np.array([-2.0, 0, 2.0])
    f = screen_drag(u, np.ones_like(u) * 5, 0.25, 1025)
    np.testing.assert_allclose(f, [-2562.5, 0.0, 2562.5])
    np.testing.assert_allclose(screen_drag(2 * u, np.ones_like(u) * 5, 0.25, 1025), 4 * f)
    fy, t = internal_forces(
        np.array([0.0, 1.0, 0.0]), u * 0, u * 0, u * 0, 5, case_config("case1")["net"]
    )
    assert fy.sum() == pytest.approx(0.0)
    assert fy[1] < 0 and fy[0] == fy[2] > 0 and np.min(t) > 0


def check_connections(frame, depth):
    assert len(frame["lines"]) == 6
    for line, i in zip(frame["lines"], [0, 25, 50, 75, 100, 50], strict=True):
        assert line["nodes"][0] == [i, 20 if line["id"] == "I1" else -20, -depth]
        x, y, z = frame["boom"][i]
        eye = line["nodes"][-1]
        assert eye[0] == x
        assert (eye[1] - y) * (1 if line["id"] == "I1" else -1) > 0
        assert line["buoy_center"] == pytest.approx([*eye[:2], eye[2] + 0.4])
        assert 0 <= line["immersed_fraction"] <= 1
        for part, height in [("bridle_upper", 0.5), ("bridle_lower", -1)]:
            assert line[part][0] == pytest.approx([x, y, z + height])
            fitting = [*eye[:2], eye[2] + (0.62 if part == "bridle_upper" else 0)]
            assert line[part][1] == pytest.approx(fitting)
            assert 0 <= line[part + "_N"] < math.inf
            if math.dist(*line[part]) < 1.248:
                assert line[part + "_N"] == 0
        assert line["contact_N"] >= 0
        assert 0 <= line["tension_N"] < math.inf and 0 <= line["anchor_N"] < math.inf
        assert np.isfinite(line["nodes"]).all()


def test_moordyn_coupling_moves_endpoints():
    result = simulate(case_config("case1"), warmup=1, duration=1)
    assert len(result["frames"]) == 25
    for f in result["frames"]:
        check_connections(f, result["depth_m"])
    assert result["frames"][0]["boom"] != result["frames"][-1]["boom"]
    assert summary(result)["sampled_peak_top_N"] > 0


def test_archived_replays_follow_the_surface_and_are_synchronized():
    for name in ("case1", "clean", "calm", "blocked", "shorter"):
        data = json.loads((DESTINATION / f"{name}.json").read_text())
        assert data["assumptions"] == case_config(name)
        assert len(data["frames"]) == 241
        wave = data["wave"]
        for i, f in enumerate(data["frames"]):
            assert f["t_s"] == pytest.approx(i / 24, abs=1e-6)
            check_connections(f, data["depth_m"])
            for _, y, z in f["boom"]:
                expected = wave["amplitude_m"] * math.cos(
                    wave["k_rad_m"] * y - wave["omega_rad_s"] * f["t_s"]
                )
                assert abs(z - expected) < 0.001
