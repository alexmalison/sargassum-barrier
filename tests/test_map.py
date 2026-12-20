import base64
import csv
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
from barrier.map import OFFSETS, build, depth_raster, offset_checks
from barrier.register import TEMPLATE
from barrier.scene import SATELLITE, SPEC


@pytest.fixture(scope="module")
def bundle(tmp_path_factory: pytest.TempPathFactory) -> dict:
    path = tmp_path_factory.mktemp("charts") / "site.html"
    table = path.with_suffix(".csv")
    build(path, offset_table=table)
    assert table.read_bytes() == OFFSETS.read_bytes()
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


def test_offset_comparisons_are_horizontal_and_preserve_the_original_register(bundle):
    checks = bundle["checks"]
    assert [c["id"] for c in checks] == ["original", "written", "sketch"]
    assert [c["rope"] for c in checks] == [25, 25, 30]
    assert [c["chain"] for c in checks] == [10, 10, 10]
    assert bundle["eye_span"] == pytest.approx(0.62)
    reach = math.sqrt(1.25**2 - ((1.5 - 0.62) / 2) ** 2)
    assert [c["eye"] for c in checks] == pytest.approx([0, reach, reach])
    assert [c["distance"] for c in checks] == pytest.approx([35, 35 + reach, 40 + reach])
    candidates = [p for p in bundle["points"] if p["kind"] == "candidate"]
    assert all(("over" in p) == (p["kind"] == "candidate") for p in bundle["points"])
    assert [sum(p["over"][i] for p in candidates) for i in range(3)] == [31, 26, 14]
    with TEMPLATE.open(newline="") as stream:
        legacy = {r["mark_key"]: r for r in csv.DictReader(stream) if r["candidate_over_length"]}
    with OFFSETS.open(newline="") as stream:
        table = list(csv.DictReader(stream))
    by_id = {r["mark_key"]: r for r in table}
    assert len(by_id) == len(table) == len(legacy) == 58
    for p in candidates:
        key = f"HMB202604-{p['line']}-{p['name']}"
        row = by_id[key]
        assert row["over_original"] == legacy[key]["candidate_over_length"]
        assert (
            float(row["horizontal_offset_m"])
            == float(legacy[key]["horizontal_offset_m"])
            == p["offset"]
        )
        assert float(row["assumed_neutral_eye_reach_m"]) == pytest.approx(reach)
        for c, flag in zip(checks, p["over"], strict=True):
            assert flag == (p["offset"] > c["rope"] + c["chain"] + c["eye"])
            assert float(row[c["id"] + "_comparison_m"]) == c["distance"]
            assert row["over_" + c["id"]] == ("yes" if flag else "no")
    borderline = next(p for p in candidates if p["name"] == "84F")
    assert borderline["offset"] == 35.997
    assert borderline["over"] == [True, False, False]


def test_equal_branches_add_the_neutral_projection_only_once():
    source = json.loads(SPEC.read_text())
    rig = {"length_m": math.hypot(0.44, 1.4), "eye_above_center_m": 0.22, "eye_below_center_m": 0.4}
    checks = offset_checks(source, rig)
    assert [c["distance"] for c in checks] == pytest.approx([35, 36.4, 41.4])
    with pytest.raises(ValueError, match="must reach"):
        offset_checks(source, {**rig, "length_m": 0.40})
