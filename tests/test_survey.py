import csv
import json
import math
from collections import Counter
from pathlib import Path

import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

from barrier.bed import PROJECT, Bed, comparison, soundings
from barrier.observations import historical_fixes, laser_fixes
from barrier.scene import ORIGIN, prepare
from barrier.survey import (
    EXTENSION,
    MAIN,
    SOURCE,
    export,
    profiles,
    read_marks,
    reference_lines,
    surface_fixes,
)


def test_surface_positions_and_raw_altitudes():
    bed = Bed()
    marks = read_marks()
    fixes = surface_fixes(marks, bed)
    assert Counter(p.role for p in fixes) == {"candidate": 58, "station": 8, "unclassified": 2}
    assert all(p.satellite_depth_m is not None for p in fixes)
    assert sum(p.role == "candidate" and p.offset_m > 35 for p in fixes) == 31
    by_label = {p.label: p for p in fixes}
    unusual = by_label["33"]
    assert unusual.kml_altitude_raw == 215.71 and unusual.satellite_depth_m == 9.5
    assert (unusual.easting_m, unusual.northing_m) == (468482.534, 2256375.751)
    assert math.dist(
        *[(by_label[s].easting_m, by_label[s].northing_m) for s in ("86.0", "86F")]
    ) == pytest.approx(1.91, abs=0.01)


def test_reversed_coordinate_rejected(tmp_path):
    text = SOURCE.read_text()
    first = read_marks()[0]
    lon, lat = first.coords[0]
    new = text.replace(f"{lon},{lat}", f"{lat},{lon}")
    assert text != new
    path = tmp_path / "bad.kml"
    path.write_text(new)
    with pytest.raises(ValueError, match="Outside Akumal"):
        read_marks(path)


def test_depth_convention_gaps_and_grid_orientation(tmp_path):
    path = tmp_path / "test.tif"
    meta = dict(
        driver="GTiff",
        width=3,
        height=2,
        count=1,
        crs="EPSG:32616",
        transform=from_origin(100, 200, 4, 4),
        nodata=0,
        dtype="float32",
    )
    with rasterio.open(path, "w", **meta) as dst:
        dst.write(np.array([[-1, 0, -3], [-4, -5, -6]], dtype=np.float32), 1)
    bed = Bed(path)
    assert bed.depth(100, 200) == 1
    assert bed.depth(106, 198) is None
    assert bed.depth(99.999, 198) is None
    assert bed.depth(112, 198) is None
    assert bed.depth(106, 194) == 5
    assert bed.window((100, 192, 112, 200), (100, 200)) == {
        "x": [2, 6, 10],
        "y": [-2, -6],
        "z": [[-1, None, -3], [-4, -5, -6]],
    }
    with rasterio.open(path, "r+") as dst:
        dst.write(np.ones((2, 3), dtype=np.float32), 1)
    with pytest.raises(ValueError, match="negative"):
        Bed(path)


def test_reference_line_and_profile_endpoints():
    marks = read_marks()
    lines = reference_lines(marks)
    sections = profiles(marks, Bed())
    assert lines[MAIN].length == pytest.approx(671.661, abs=0.001)
    assert lines[EXTENSION].length == pytest.approx(197.58, abs=0.001)
    for layer, path in lines.items():
        rows = [r for r in sections if r["layer"] == layer]
        assert rows[0]["chainage_m"] == 0
        assert rows[-1]["chainage_m"] == round(path.length, 3)
        assert rows[0]["northing_m"] < rows[-1]["northing_m"]
        assert all(r["satellite_depth_m"] is not None for r in rows)
    assert math.dist(lines[MAIN].coords[-1], lines[EXTENSION].coords[0]) < 0.01


def test_sources_are_preserved_in_scene_and_gis(tmp_path):
    marks, bed = read_marks(), Bed()
    payload = json.loads(prepare(marks, bed, tmp_path).read_text())
    assert (
        payload["comparison"]
        == comparison(soundings(bed))
        == {
            "soundings": 233,
            "overlap": 177,
            "mean_z_difference_m": -0.531,
            "mae_m": 1.166,
            "rmse_m": 1.484,
        }
    )
    assert len(payload["laser"]) == len(laser_fixes()) == 821
    assert all(p["confidence"] >= 0.8 and p["z_m"] < 0 for p in payload["laser"])
    assert len(payload["historical"]) == len(historical_fixes(bed)) == 45
    assert len(payload["auxiliary"]) == 6
    export(marks, bed, tmp_path)
    fc = json.loads((tmp_path / "hmb-surface.geojson").read_text())
    pts = [f for f in fc["features"] if f["geometry"]["type"] == "Point"]
    assert len(fc["features"]) == 76 and len(pts) == 68
    for marker, feature in zip(payload["anchors"], pts, strict=True):
        x, y = PROJECT.transform(*feature["geometry"]["coordinates"])
        assert marker["xy"] == pytest.approx([x - ORIGIN[0], y - ORIGIN[1]], abs=0.001)
    for file in Path("data/derived").glob("*.csv"):
        if (tmp_path / file.name).exists():
            assert file.read_bytes() == (tmp_path / file.name).read_bytes()


def test_laser_coverage_preserves_source_rows_and_pass_dates(tmp_path):
    export(read_marks(), Bed(), tmp_path)
    with (tmp_path / "laser-comparison.csv").open() as f:
        table = list(csv.DictReader(f))
    assert [int(r["source_row"]) for r in table] == list(range(2, 1287))
    displayed = [r for r in table if r["displayed"] == "True"]
    near = [
        r for r in displayed if min(float(r["main_offset_m"]), float(r["extension_offset_m"])) <= 50
    ]
    assert len(displayed) == 821 and len(near) == 21
    assert {r["pass_date"] for r in near} == {"2018-11-10"}
    for r in table:
        if r["satellite_depth_m"]:
            delta = -float(r["satellite_depth_m"]) - float(r["laser_z_relative_to_surface_m"])
            assert float(r["satellite_minus_laser_z_m"]) == pytest.approx(delta)
        else:
            assert not r["satellite_minus_laser_z_m"]
