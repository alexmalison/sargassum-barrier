"""Reject malformed mooring attachments before starting a Blender build."""

import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "custom_waterline", Path(__file__).resolve().parents[1] / "scripts/custom_waterline.py"
)
assert spec and spec.loader
waterline = importlib.util.module_from_spec(spec)
spec.loader.exec_module(waterline)


@pytest.fixture
def replay():
    return {
        "assumptions": {"bridle": {"eye_below_center_m": 0.4, "eye_above_center_m": 0.22}},
        "frames": [
            {
                "lines": [
                    {
                        "id": "O3",
                        "buoy_center": [50, 3, 1],
                        "nodes": [[50, -17, -7], [50, 3, 0.6]],
                        "bridle_upper": [[50, 4, 1.5], [50, 3, 1.22]],
                        "bridle_lower": [[50, 4, 0], [50, 3, 0.6]],
                    }
                ]
            }
        ],
    }


def test_separate_eyes_and_legacy_no_buoy(replay):
    waterline.validate_connections(replay)
    del replay["assumptions"]["bridle"]
    with pytest.raises(ValueError, match="lacks bridle assumptions"):
        waterline.validate_connections(replay)
    line = replay["frames"][0]["lines"][0]
    for key in ("buoy_center", "bridle_upper", "bridle_lower"):
        del line[key]
    waterline.validate_connections(replay)


@pytest.mark.parametrize(
    ("path", "wrong_height"), [("bridle_upper", 0.6), ("bridle_lower", 1.22), ("nodes", 1.22)]
)
def test_wrong_eye_rejected(replay, path, wrong_height):
    replay["frames"][0]["lines"][0][path][-1][2] = wrong_height
    with pytest.raises(ValueError, match="misses its buoy fitting"):
        waterline.validate_connections(replay)


def test_single_eye_spec_rejected(replay):
    del replay["assumptions"]["bridle"]["eye_above_center_m"]
    with pytest.raises(ValueError, match="distinct upper and lower eyes"):
        waterline.validate_connections(replay)
