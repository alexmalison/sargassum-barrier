import base64
import math
import zlib

import numpy as np
import pytest

from barrier import extension
from barrier.route import ALONG_CD_AREA, course
from barrier.simulate import case_config


@pytest.fixture(scope="module")
def cfg():
    return case_config("case1")


@pytest.fixture(scope="module")
def path(cfg):
    return course(cfg, tension="optimized")


def test_mapped_anchors_take_their_own_joints(path):
    anchors = extension.mapped_anchors(path)
    joints = {
        side: [a["node"] for a in anchors if a["side"] == side] for side in ("offshore", "inshore")
    }
    assert sorted(joints["offshore"]) == list(range(25, 201, 25))
    assert sorted(joints["inshore"]) == [25, 100, 175, 200]


def test_shoreward_limit_is_where_the_net_grounds(cfg, path):
    least = extension.least_angle(path, cfg["draft_m"])
    work, straight = extension.hinge(path)

    def depth(deg):
        tip = work[-1] + extension.LENGTH * extension.unit(straight - math.radians(deg))
        return extension.depths(path, tip)[0]

    assert least == -58
    assert depth(least) <= cfg["draft_m"] < depth(least + 1)
    solved = extension.angles(least)
    assert solved[0] == least and solved[-1] == 20 and {-25, 0} <= set(solved)
    assert max(np.diff(solved)) == 5


@pytest.mark.parametrize("angle", [-58, -25, 0, 20])
def test_anchors_turn_with_the_extension(cfg, angle):
    model = extension.assemble(cfg, "optimized", angle)
    along = extension.unit(model["straight"] - math.radians(angle))
    normal = np.array([-along[1], along[0]])
    hinge = model["posts"][extension.SHARED]
    assert np.allclose(model["posts"][-1] - hinge, extension.LENGTH * along)
    legs = [leg for leg in model["legs"] if leg["part"] == "extension"]
    assert len(legs) == 12
    for leg in legs:
        across = (leg["anchor"] - hinge) @ normal
        assert (across > 0) == (leg["side"] == "inshore")
        assert leg["depth_m"] >= extension.SHALLOWEST_ANCHOR_M
        assert leg["rope_m"] > 0
    if angle > -45:
        mapped = {a["id"]: a for a in extension.mapped_anchors(model["path"])}
        for leg in legs:
            rel = leg["anchor"] - hinge
            assert np.allclose(
                [rel @ along, rel @ normal], [mapped[leg["id"]][k] for k in ("s", "off")]
            )


def test_still_water_forces_balance_and_survive_packing(cfg):
    calm: dict = {**cfg, "height_m": 0.0}
    result = extension.simulate(calm, "optimized", 0, warmup=40, duration=1)
    frame, legs = result["frames"][-1], result["model"]["legs"]
    place = np.array(frame["boom"])[:, :2]
    # The extension alone, cut at the hinge, must carry its own drag to its anchors.
    span = np.diff(place, axis=0)
    along = span / np.linalg.norm(span, axis=1)[:, None]
    facing = (along[extension.SHARED + 1 :][:-1] + along[extension.SHARED + 2 :]) / 2
    facing = np.vstack([along[extension.SHARED + 1], facing, along[-1]])
    normal = np.column_stack((-facing[:, 1], facing[:, 0]))
    share = calm["blocked_fraction"]
    net = calm["net"]
    wet = calm["draft_m"] * ((1 - share) * net["clean_cd"] + share * net["blocked_cd"])
    air = calm["freeboard_m"] * net["air_cd"] * calm["air_kg_m3"] * calm["wind_mps"] ** 2
    push = calm["seawater_kg_m3"] * calm["current_mps"] ** 2
    width = np.ones(len(facing))
    width[-1] = 0.5
    load = 0.5 * (width * normal[:, 1] ** 2 * (push * wet + air)) @ normal
    slide = push * ALONG_CD_AREA * width * facing[:, 1] ** 2 * np.sign(facing[:, 1])
    load += 0.5 * slide @ facing
    for line, leg in zip(frame["lines"], legs, strict=True):
        if leg["part"] == "extension":
            for key in ("bridle_upper", "bridle_lower"):
                post, eye = map(np.array, line[key])
                load += (line[key + "_N"] * (eye - post) / np.linalg.norm(eye - post))[:2]
    load -= result["axial"][extension.SHARED] * along[extension.SHARED]
    assert np.abs(load).max() < 1500  # of about 120 kN of drag

    data = extension.channels(result)
    row = {
        "job": ("optimized", 0, 0),
        "data": data,
        "straight": 0.0,
        "hinge": [0, 0],
        "amplitude": [],
        "legs": [],
    }
    text = extension.pack([row, row])["turned"][0]["samples"]
    raw = np.frombuffer(zlib.decompress(base64.b64decode(text)), np.uint8).reshape(2, -1)
    change = raw.T.copy().view("<i2").reshape(data.shape)
    assert (np.cumsum(change, axis=1) == data).all()
