"""Build the self-contained Half Moon Bay survey viewer from the source rasters and fixes."""

import base64
import io
import json
from pathlib import Path

import numpy as np
import rasterio
from PIL import Image
from pyproj.enums import TransformDirection
from shapely.geometry import LineString

from .bed import PROJECT, UTM, Bed, soundings
from .observations import historical_fixes, laser_fixes
from .scene import ORIGIN, SATELLITE, SPEC
from .survey import MAIN, Mark, profiles, read_marks, reference_lines, surface_fixes

REPORT = Path("reports/site.html")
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


def survey_data(marks: list[Mark], bed: Bed) -> dict:
    """Keep snapshot, archived positions, echo soundings and laser returns distinct."""
    reported = json.loads(SPEC.read_text())["user_reported_layout"]
    lines = reference_lines(marks)
    waypoints = []
    for point in surface_fixes(marks, bed):
        foot = lines[point.layer].interpolate(point.chainage_m)
        waypoints.append(
            {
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
        )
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


def build(destination: Path = REPORT) -> None:
    bed = Bed()
    data = survey_data(read_marks(), bed)
    data.update(depth=depth_raster(bed), satellite=satellite_raster())
    payload = json.dumps(data, allow_nan=False, separators=(",", ":")).replace("<", r"\u003c")
    html = TEMPLATE.read_text().replace("__SURVEY_DATA__", payload)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(html)


if __name__ == "__main__":
    build()
    print(REPORT)
