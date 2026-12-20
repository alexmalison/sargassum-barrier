"""Shared inspection links are data. Blender input files and outputs stay local."""

import base64
import math
import zlib
from pathlib import Path
from urllib.parse import urlencode

import numpy as np
import pytest

from scripts import pose_view
from scripts import render_view as view


def test_share_link_coordinates_and_visibility():
    query = urlencode(
        dict(
            case="swan-d",
            camera="46.45,1.15,-14.546,50,0,-16.396",
            frame=89,
            aspect=0.8,
            water=2,
            leg="I1",
            solo=1,
            hide="hardware,upper,bed",
            output="/ignored.png",
            model="/ignored.blend",
        )
    )
    args = view.options(["https://example.invalid/view?" + query, "--width", "512"])
    assert args.eye == (46.45, 14.546, 1.15)
    assert args.target == (50, 16.396, 0)
    assert (args.width, args.height, args.frame) == (512, 640, 89)
    assert args.leg == "I1" and args.solo and args.water == 2
    assert args.hide == {"hardware", "upper", "bed"}
    assert view.layer("I1 • eye") in args.hide
    assert view.layer("I1 • lower ring") not in args.hide
    assert view.layer("I1 • bridle_upper") in args.hide
    assert view.layer("Upper float • seam") not in args.hide
    assert view.MODELS[args.case] == "irregular.blend"
    assert args.output == Path("build/inspection.png")


@pytest.mark.parametrize(
    "query",
    [
        "case=case1",
        "camera=1,2,3,1,2,3",
        "camera=1,2,3,nan,2,5",
        "camera=1,2,3,1,2,5&case=../../other.blend",
        "camera=1,2,3,1,2,5&hide=unknown",
    ],
)
def test_bad_share_link(query):
    with pytest.raises(ValueError):
        view.options(["?" + query])


def test_choose_saved_case_but_no_device_control_from_page():
    link = "?camera=4,1,-5,0,0,0&case=anchor-height_T8-below&cuda=1"
    args = view.options([link])
    assert not args.cuda
    assert args.case == "anchor-height_T8-below"
    assert view.options([link, "--cuda"]).cuda
    assert view.load_case(args.case)["frames"][0]["lines"][0]["id"] == "O1"


def test_only_read_exact_callback_and_single_payload(tmp_path, monkeypatch):
    monkeypatch.setattr(view, "CASES", tmp_path)
    data = zlib.compress(b'{"fps":24,"frames":[{}]}')
    path = tmp_path / "model.js"

    def callback(payload):
        return f'acceptBarrierCase("model","{base64.b64encode(payload).decode()}");'

    for text in (
        callback(data) + "alert(1);",
        callback(data).replace("model", "other"),
        callback(data + data),
        callback(data[:-1]),
        callback(b"not zlib"),
    ):
        path.write_text(text)
        with pytest.raises(ValueError):
            view.load_case("model")
    path.write_text(callback(data))
    (tmp_path / "alias.js").symlink_to(path)
    with pytest.raises(ValueError):
        view.case_path("alias")


@pytest.mark.parametrize("case", ["a-17", "shorter"])
def test_recorded_phase_across_reach(case):
    run = view.load_case(case)
    wave = run["wave"]
    t = run["frames"][81]["t_s"]
    xs, ys = np.array([0, 25, 100]), np.array([-19.0, 16.5])
    grid = pose_view.surface(wave, t, xs, ys)
    for i, y in enumerate(ys):
        for j, x in enumerate(xs):
            if "components" in wave:
                expected = sum(
                    a * math.cos(kx * (x - 50) + ky * y - omega * t + phase)
                    for a, kx, ky, omega, phase in wave["components"]
                )
            else:
                expected = wave["amplitude_m"] * math.cos(
                    wave["k_rad_m"] * y - wave["omega_rad_s"] * t
                )
            assert grid[i, j] == pytest.approx(expected, abs=1e-10)
