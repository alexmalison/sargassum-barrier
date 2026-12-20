"""Write a dependency-free interchange file for Blender's embedded Python."""

import json
from dataclasses import asdict
from pathlib import Path

import numpy as np
import rasterio
from PIL import Image
from shapely.geometry import LineString

from .bed import UTM, Bed, comparison, soundings
from .observations import historical_fixes, laser_fixes
from .survey import MAIN, Mark, reference_lines, surface_fixes

ORIGIN = (468200, 2256100)
BOUNDS = (467450, 2255320, 469150, 2256960)
SATELLITE = Path("data/site/sentinel-2-2026-11-21.tif")
SPEC = Path("data/barrier-inputs.json")


def local(x: float, y: float) -> tuple[float, float]:
    return round(x - ORIGIN[0], 4), round(y - ORIGIN[1], 4)


def prepare(marks: list[Mark], bed: Bed, directory: Path) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    specs = json.loads(SPEC.read_text())
    lines = reference_lines(marks)
    alignments = []
    for layer, line in lines.items():
        points = [local(x, y) for x, y in line.coords]
        alignments.append(
            {
                "layer": layer,
                "name": "Main" if layer == MAIN else "Extension",
                "length_m": line.length,
                "xy": points,
            }
        )

    aux = [
        {
            "name": m.label,
            "layer": m.layer,
            "xy": [local(*p) for p in m.xy],
            "length_m": LineString(m.xy).length,
        }
        for m in marks
        if not m.is_point and m.label not in ("Main Barrier", "")
    ]
    fixes = [
        {**asdict(p), "xy": local(p.easting_m, p.northing_m)} for p in surface_fixes(marks, bed)
    ]
    observations = soundings(bed)
    with rasterio.open(SATELLITE) as rgb:
        if rgb.crs != UTM or rgb.count != 3:
            raise ValueError("Expected projected Sentinel-2 true colour")
        west, south, east, north = rgb.bounds
        extent = [local(west, south), local(east, north)]
        Image.fromarray(np.moveaxis(rgb.read(), 0, -1)).save(directory / "sentinel.png")
    payload = {
        "origin_m": ORIGIN,
        "crs": UTM,
        "terrain": bed.window(BOUNDS, ORIGIN),
        "satellite_extent": extent,
        "anchors": fixes,
        "alignments": alignments,
        "auxiliary": aux,
        "comparison": comparison(observations),
        "soundings": [{**r, "xy": local(r["easting_m"], r["northing_m"])} for r in observations],
        "historical": [
            {**r, "xy": local(r["easting_m"], r["northing_m"])} for r in historical_fixes(bed)
        ],
        "laser": [{**r, "xy": local(r["easting_m"], r["northing_m"])} for r in laser_fixes()],
        "sketch": specs["illustrative_geometry"],
        "reported": specs["user_reported_layout"],
        "case": specs["user_entered_case"],
    }
    path = directory / "site.json"
    path.write_text(json.dumps(payload, allow_nan=False, separators=(",", ":")))
    return path
