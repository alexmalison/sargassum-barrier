import base64
import io
import json
import math
import re
from collections import Counter

import numpy as np
import pytest
import rasterio
from PIL import Image
from shapely.geometry import LineString, Point

from barrier.bed import Bed
from barrier.map import build, depth_raster
from barrier.scene import SATELLITE


@pytest.fixture(scope="module")
def bundle(tmp_path_factory: pytest.TempPathFactory) -> dict:
    path = tmp_path_factory.mktemp("charts") / "site.html"
    build(path)
    html = path.read_text()
    assert not re.search(r"<(?:script|img|iframe)\b[^>]+\bsrc\s*=", html)
    match = re.search(r'<script type="application/json" id="survey">\s*([^<]+)</script>', html)
    assert match
    return json.loads(match.group(1))


def unpack(raster: dict) -> np.ndarray:
    with Image.open(io.BytesIO(base64.b64decode(raster["png"]))) as image:
        return np.array(image)


def test_offline_rasters_preserve_native_grid_registration_and_no_data(bundle):
    bed = Bed()
    dem = bundle["depth"]
    assert (dem["west"], dem["north"], dem["step"]) == (
        bed.transform.c,
        bed.transform.f,
        bed.transform.a,
    )
    grid = unpack(dem)
    np.testing.assert_array_equal(grid == 0, np.isnan(bed.z))
    np.testing.assert_allclose(grid / 10, np.nan_to_num(-bed.z), atol=1e-6)
    for p in bundle["points"]:
        x = math.floor((p["x"] - dem["west"]) / dem["step"])
        y = math.floor((dem["north"] - p["y"]) / dem["step"])
        assert (grid[y, x] / 10 or None) == p["depth"]

    photo = bundle["satellite"]
    with rasterio.open(SATELLITE) as source:
        assert (photo["west"], photo["north"], photo["step"]) == (
            source.bounds.left,
            source.bounds.top,
            source.transform.a,
        )
        np.testing.assert_array_equal(unpack(photo), np.moveaxis(source.read(), 0, -1))


def test_encoder_refuses_to_round_a_finer_depth_grid():
    bed = Bed()
    bed.z[0, 0] = -8.05
    with pytest.raises(ValueError, match="whole decimetres"):
        depth_raster(bed)


def test_plan_offsets_and_profiles_use_each_south_first_reference(bundle):
    bed = Bed()
    fixes = [p for p in bundle["points"] if "line" in p]
    assert Counter(p["kind"] for p in fixes) == {"candidate": 58, "station": 8, "unclassified": 2}
    assert {p["name"] for p in fixes if p["name"].startswith("86")} == {"86F", "86.0"}
    limit = bundle["rope"] + bundle["chain"]
    assert sum(p["kind"] == "candidate" and p["offset"] > limit for p in fixes) == 31
    for key, feature in bundle["lines"].items():
        assert feature["xy"][0][1] < feature["xy"][-1][1]
        line = LineString(feature["xy"])
        for p in fixes:
            if p["line"] == key:
                xy = Point(p["x"], p["y"])
                assert p["offset"] == pytest.approx(line.distance(xy), abs=0.002)
                assert p["chain"] == pytest.approx(line.project(xy), abs=0.002)
                assert math.dist(p["foot"], (p["x"], p["y"])) == pytest.approx(
                    p["offset"], abs=0.002
                )
        rows = feature["profile"]
        assert rows[0][0] == 0 and rows[-1][0] == feature["length"]
        for m, depth, x, y in rows:
            assert depth == bed.depth(x, y)
            assert line.interpolate(m).distance(Point(x, y)) < 0.002


def test_auxiliary_paths_and_archive_are_not_new_alignment_fixes(bundle):
    assert len(bundle["aux"]) == 6
    line20 = next(p for p in bundle["aux"] if p["name"] == "Line 20")
    assert line20["length"] == pytest.approx(157.137, abs=0.001)
    assert math.dist(line20["xy"][0], line20["xy"][-1]) < 6
    observations = [p for p in bundle["points"] if "line" not in p]
    assert Counter(p["kind"] for p in observations) == {"history": 45, "echo": 233, "laser": 821}
    for p in observations:
        assert "offset" not in p
        if p["kind"] == "laser":
            assert p["confidence"] >= 0.8
        if p["kind"] != "history":
            assert p["z"] < 0
