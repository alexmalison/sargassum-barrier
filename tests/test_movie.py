from xml.etree import ElementTree

import numpy as np
import pytest

from barrier.longrun import DESTINATION
from barrier.mooring import IDS
from barrier.movie import BODY, COUNT, INTRO, RIG, Film, clock
from barrier.simulate import FPS
from barrier.spectrum import kinematics


@pytest.fixture(scope="module")
def film():
    return Film.read()


def test_rig_playback_and_archive_share_one_uninterrupted_time_base(film):
    detail, sim = film.detail, film.sim
    assert sim["excerpt_start_s"] - detail["excerpt_start_s"] == RIG / FPS
    assert {**detail["frames"][-1], "t_s": 0} == sim["frames"][0]
    start = round(detail["excerpt_start_s"] * FPS)
    frames = detail["frames"][:-1] + sim["frames"][:-1]
    with np.load(DESTINATION / "d-17.npz", allow_pickle=False) as data:
        for key, field in [
            ("upper_N", "bridle_upper_N"),
            ("lower_N", "bridle_lower_N"),
            ("top_N", "tension_N"),
        ]:
            expected = data[key][start : start + RIG + BODY]
            actual = [[leg[field] for leg in frame["lines"]] for frame in frames]
            np.testing.assert_allclose(expected, actual, rtol=0, atol=0.055)
        np.testing.assert_allclose(
            film.traces[:, 0],
            data["top_N"][start + RIG : start + RIG + BODY, IDS.index("O3")],
            rtol=0,
            atol=0.055,
        )


def test_inset_surface_and_shot_transition_labels_come_from_the_solver(film):
    surface = kinematics(film.sim["wave"], np.full_like(film.section_y, 50), film.sim["depth_m"], 1)
    for frame in (0, BODY // 2, BODY - 1):
        eta, _ = surface(film.section_y, frame / FPS)
        np.testing.assert_allclose(film.sea[frame], eta, atol=1e-10)

    def labels(index):
        svg = ElementTree.fromstring(film.overlay(index, [{"frame": 1, "px_per_m": 2}]))
        return {element.text for element in svg.iter() if element.tag.endswith("}text")}

    assert "Mapped route" in labels(0)
    assert clock(film.detail["excerpt_start_s"]) in labels(INTRO)
    assert clock(film.sim["excerpt_start_s"] - 1 / FPS) in labels(INTRO + RIG - 1)
    for i in [0, BODY // 2, BODY - 1]:
        text = labels(INTRO + RIG + i)
        assert clock(film.sim["excerpt_start_s"] + i / FPS) in text
        assert f"{film.traces[i, 0] / 1000:.2f}" in text
    for record in film.run[:2]:
        assert f"{float(record['peak_240hz_N']) / 1000:.2f} kN" in labels(COUNT - 1)
