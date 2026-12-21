import math

import numpy as np
import pytest

from barrier.bridle import Bridles, immersed_fraction
from barrier.history import ForceHistory
from barrier.mooring import IDS, initial_eyes
from barrier.simulate import case_config, simulate


def test_float_caps_monotonic_and_symmetric():
    height = 0.16
    values = immersed_fraction(np.linspace(-2 * height, 2 * height, 9), height)
    np.testing.assert_allclose(values, [0, 0, 0, 0.25, 0.5, 0.75, 1, 1, 1])
    x = np.linspace(-height, height, 137)
    assert np.all(np.diff(immersed_fraction(x, height)) >= 0)
    np.testing.assert_allclose(immersed_fraction(x, height) + immersed_fraction(-x, height), 1)


def test_shared_eye_tension_only_ties_and_opposing_loads_cancel():
    cfg = case_config("case1")
    rig = Bridles(cfg, 25)
    zeros = np.zeros(101)
    # Both 2 m branches meet at one eye level with the middle of the 1.5 m post.
    rise = 1.5 / 2
    np.testing.assert_allclose(rig.post_relative_to_eye, [0.5, -1.0])
    np.testing.assert_allclose(rig.eye[:, 2], -1 + rise)
    np.testing.assert_allclose(np.abs(rig.eye[:, 1]), math.sqrt(2.0**2 - rise**2))
    np.testing.assert_allclose(rig.react(zeros, zeros, zeros, zeros), 0, atol=1e-8)
    rig.eye[:, 1] *= 1.05
    offset = abs(rig.eye[0, 1])
    reactions = rig.react(zeros, zeros, zeros, zeros)
    length = math.hypot(offset, rise)
    tension = cfg["bridle"]["ea_N"] * (length / 2.0 - 1)
    np.testing.assert_allclose(rig.tension, tension)
    np.testing.assert_allclose(reactions[2], 0, atol=1e-8)
    np.testing.assert_allclose(reactions[:, 2], 0, atol=1e-8)
    assert reactions[0, 1] == pytest.approx(-2 * tension * offset / length)
    assert np.sum(rig.force, axis=0) == pytest.approx(reactions.sum(axis=0))
    rig.eye[:, 1] /= 1.05
    rig.eye[:, 1] *= 0.97
    rig.velocity[:, 1] = 1.0
    rig.react(zeros, zeros, zeros, zeros)
    assert not rig.tension.any() and not rig.contact.any()
    rig.eye[2, 2] -= 0.35
    rig.react(zeros, zeros, zeros, zeros)
    assert rig.tension[2, 0] > 0 and rig.tension[2, 1] == 0


def test_contact_repels_post_and_unloaded_buoy_and_never_pulls():
    rig = Bridles(case_config("case1"), 25)
    zeros = np.zeros(101)
    rig.eye[0, 1] = -0.4
    r = rig.react(zeros, zeros, zeros, zeros)
    assert r[0, 1] > 0 and r[0, 1] == pytest.approx(rig.contact[0])
    new_eye = rig.advance(np.zeros_like(rig.eye), zeros[:6], zeros[:6], zeros[:6], 1 / 240)
    assert new_eye[0, 1] < rig.eye[0, 1]
    rig.velocity[0, 1] = -4
    assert rig.react(zeros, zeros, zeros, zeros)[0, 1] == 0


def test_too_short_arms_or_incompatible_history_are_rejected():
    cfg = case_config("case1")
    for length in [0.4, 0.60, float("nan")]:
        cfg["bridle"]["length_m"] = length
        with pytest.raises(ValueError, match="Bridle"):
            initial_eyes(cfg)
    cfg = case_config("case1")
    cfg["bridle"]["eye_below_center_m"] = cfg["bridle"]["float_height_m"]
    with pytest.raises(ValueError, match="stacked floats"):
        initial_eyes(cfg)
    with pytest.raises(ValueError, match="time base"):
        simulate(case_config("case1"), duration=1, history=ForceHistory(2, 240))


def test_component_peaks_and_frame_samples_come_from_same_step():
    h = ForceHistory(2, 240)
    with pytest.raises(ValueError, match="incomplete"):
        h.peaks()
    result = simulate(case_config("case1"), warmup=2, duration=2, history=h)
    a = h.sample(24)
    for key, field in [
        ("upper_N", "bridle_upper_N"),
        ("lower_N", "bridle_lower_N"),
        ("top_N", "tension_N"),
        ("anchor_horizontal_N", "anchor_horizontal_N"),
        ("anchor_vertical_N", "anchor_vertical_N"),
        ("contact_N", "contact_N"),
    ]:
        np.testing.assert_allclose(
            a[key],
            [[leg[field] for leg in f["lines"]] for f in result["frames"]],
            atol=0.06,
            rtol=0,
        )
    peak = h.peaks(slice(240, None))
    n = round(peak["anchor_s"] * h.hz)
    j = IDS.index(peak["anchor_line"])
    assert n >= 240
    assert math.hypot(*h.anchor[n, j]) == pytest.approx(peak["anchor_N"], abs=0.006)
    assert peak["axial_N"] == pytest.approx(h.axial[240:].max(), abs=0.006)
    assert h.peaks()["upper_N"] >= max(a["upper_N"].flat) - 0.01
    no_replay = ForceHistory(2, 240)
    run = simulate(case_config("case1"), warmup=2, duration=2, history=no_replay, save_frames=False)
    assert not run["frames"]
    np.testing.assert_array_equal(h.rope, no_replay.rope)
    assert h.peaks() == no_replay.peaks()
