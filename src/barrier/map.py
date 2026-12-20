"""Build the self-contained Half Moon Bay survey viewer from the source rasters and fixes."""

import base64
import io
import json
import math
from pathlib import Path

import numpy as np
import rasterio
from PIL import Image
from pyproj.enums import TransformDirection
from shapely.geometry import LineString

from .bed import PROJECT, UTM, Bed, soundings, write_table
from .observations import historical_fixes, laser_fixes
from .register import mark_key
from .scene import ORIGIN, SATELLITE, SPEC
from .survey import MAIN, Mark, profiles, read_marks, reference_lines, surface_fixes

REPORT = Path("reports/site.html")
OFFSETS = Path("data/derived/offset-check.csv")
REACH = Path("data/illustrative-reach.json")
TEMPLATE = Path(__file__).with_name("map.html")


def _raster(pixels: np.ndarray, transform) -> dict:
    if transform.b or transform.d or transform.a <= 0 or transform.a != -transform.e:
        raise ValueError("Expected north-up square pixels")
    buffer = io.BytesIO()
    Image.fromarray(pixels).save(buffer, format="PNG")
    return {
        "png": base64.b64encode(buffer.getvalue()).decode("ascii"),
        "west": transform.c,
        "north": transform.f,
        "step": transform.a,
    }


def depth_raster(bed: Bed) -> dict:
    """Pack this raster's native tenths of a metre losslessly, with zero for NoData."""
    values = np.nan_to_num(-bed.z, nan=0.0) * 10
    if values.max() > 255 or not np.allclose(values, np.rint(values), atol=1e-5, rtol=0):
        raise ValueError("This grid cannot be encoded in whole decimetres as a single byte")
    return _raster(np.rint(values).astype(np.uint8), bed.transform)


def satellite_raster(path: Path = SATELLITE) -> dict:
    with rasterio.open(path) as rgb:
        if rgb.crs != UTM or rgb.count != 3 or rgb.dtypes != ("uint8",) * 3:
            raise ValueError(f"Expected 8-bit true colour in {UTM}")
        return _raster(np.moveaxis(rgb.read(), 0, -1), rgb.transform)


def _layer(name: str) -> str:
    return "main" if name == MAIN else "extension"


def _observation(kind: str, label: str, row: dict, bed: Bed) -> dict:
    x, y = row["easting_m"], row["northing_m"]
    lon, lat = PROJECT.transform(x, y, direction=TransformDirection.INVERSE)
    return {
        "kind": kind,
        "name": label,
        "x": round(x, 3),
        "y": round(y, 3),
        "lon": round(lon, 7),
        "lat": round(lat, 7),
        "depth": row["satellite_depth_m"] if "satellite_depth_m" in row else bed.depth(x, y),
    }


def offset_checks(source: dict, rig: dict) -> list[dict]:
    """Horizontal comparisons at the nearest route point. No depth or load calculation."""
    written = source["user_reported_layout"]
    sketch = source["owner_sketch"]
    geometry = source["illustrative_geometry"]
    eye_span = rig["eye_above_center_m"] + rig["eye_below_center_m"]
    rise = (geometry["freeboard_m"] + geometry["draft_m"] - eye_span) / 2
    if not abs(rise) < rig["length_m"] < math.inf:
        raise ValueError("A neutral bridle must reach the corresponding buoy attachment")
    reach = math.sqrt(rig["length_m"] ** 2 - rise**2)
    rope, chain = written["approximate_rope_length_m"], written["chain_length_m"]
    return [
        {"id": key, "rope": r, "chain": c, "eye": eye, "distance": r + c + eye}
        for key, r, c, eye in (
            ("original", rope, chain, 0),
            ("written", rope, chain, reach),
            ("sketch", sketch["rope_m"], sketch["chain_m"], reach),
        )
    ]


def offset_rows(data: dict) -> list[dict]:
    """Join to the field sheet by immutable mark key. Exclude historical and non-candidate points."""
    rows = []
    for p in data["points"]:
        if p["kind"] != "candidate":
            continue
        row = {
            "mark_key": mark_key(p["line"], p["name"]),
            "horizontal_offset_m": p["offset"],
            "assumed_neutral_eye_reach_m": data["checks"][1]["eye"],
        }
        for choice, over in zip(data["checks"], p["over"], strict=True):
            key = choice["id"]
            row[f"{key}_comparison_m"] = choice["distance"]
            row[f"over_{key}"] = "yes" if over else "no"
        rows.append(row)
    return rows


def survey_data(marks: list[Mark], bed: Bed) -> dict:
    """Keep snapshot, archived positions, echo soundings and laser returns distinct."""
    source = json.loads(SPEC.read_text())
    reported = source["user_reported_layout"]
    rig = json.loads(REACH.read_text())["bridle"]
    checks = offset_checks(source, rig)
    lines = reference_lines(marks)
    waypoints = []
    for point in surface_fixes(marks, bed):
        foot = lines[point.layer].interpolate(point.chainage_m)
        waypoint: dict = {
            "kind": point.role,
            "name": point.label,
            "line": _layer(point.layer),
            "x": point.easting_m,
            "y": point.northing_m,
            "lon": point.longitude,
            "lat": point.latitude,
            "date": point.date_recorded,
            "depth": point.satellite_depth_m,
            "chain": point.chainage_m,
            "offset": point.offset_m,
            "foot": (round(foot.x, 3), round(foot.y, 3)),
        }
        if point.role == "candidate":
            waypoint["over"] = [point.offset_m > check["distance"] for check in checks]
        waypoints.append(waypoint)
    archive = [_observation("history", r["anchor_id"], r, bed) for r in historical_fixes(bed)]
    echo = [
        {**_observation("echo", str(i), r, bed), "z": r["sounding_z_m"]}
        for i, r in enumerate(soundings(bed), 1)
    ]
    laser = [
        {
            **_observation("laser", str(i), r, bed),
            "z": r["z_m"],
            "date": r["pass_date"],
            "confidence": r["confidence"],
        }
        for i, r in enumerate(laser_fixes(), 1)
    ]
    samples = profiles(marks, bed)
    return {
        "crs": UTM,
        "origin": ORIGIN,
        "rope": reported["approximate_rope_length_m"],
        "chain": reported["chain_length_m"],
        "scenario": reported["length_m"],
        "checks": checks,
        "branch": rig["length_m"],
        "eye_span": rig["eye_above_center_m"] + rig["eye_below_center_m"],
        "points": [*waypoints, *archive, *echo, *laser],
        "lines": {
            _layer(name): {
                "xy": list(line.coords),
                "length": round(line.length, 3),
                "profile": [
                    [r["chainage_m"], r["satellite_depth_m"], r["easting_m"], r["northing_m"]]
                    for r in samples
                    if r["layer"] == name
                ],
            }
            for name, line in lines.items()
        },
        "aux": [
            {
                "name": m.label,
                "line": _layer(m.layer),
                "xy": m.xy,
                "length": round(LineString(m.xy).length, 3),
            }
            for m in marks
            if not m.is_point and m.label not in ("Main Barrier", "")
        ],
    }


def build(destination: Path = REPORT, *, offset_table: Path | None = None) -> None:
    bed = Bed()
    data = survey_data(read_marks(), bed)
    data.update(depth=depth_raster(bed), satellite=satellite_raster())
    payload = json.dumps(data, allow_nan=False, separators=(",", ":")).replace("<", r"\u003c")
    html = TEMPLATE.read_text().replace("__SURVEY_DATA__", payload)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(html)
    if offset_table is not None:
        offset_table.parent.mkdir(parents=True, exist_ok=True)
        write_table(offset_table, offset_rows(data))


if __name__ == "__main__":
    build(offset_table=OFFSETS)
    print(REPORT, OFFSETS)
