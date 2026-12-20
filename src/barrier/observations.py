"""Optional survey layers with distinct dates and vertical references."""

import csv
import math
from pathlib import Path

from .bed import PROJECT, Bed

LASER = Path("data/site/icesat2-atl24-v2.csv")
HISTORICAL = Path("data/history/anchors-2023-07.csv")


def laser_fixes(path: Path = LASER, minimum_confidence: float = 0.8) -> list[dict]:
    """Screen on classification confidence only. Heights are relative to that pass's sea surface."""
    result = []
    with path.open(newline="") as stream:
        for row, r in enumerate(csv.DictReader(stream), 2):
            confidence = float(r["confidence"])
            if r["class_ph"] != "40" or not minimum_confidence <= confidence <= 1:
                continue
            lon, lat = float(r["lon_ph"]), float(r["lat_ph"])
            z = float(r["ortho_h"]) - float(r["surface_h"])
            if not (-87.4 < lon < -87.2 and 20.3 < lat < 20.5 and math.isfinite(z) and z < 0):
                raise ValueError("Unexpected ATL24 coordinates or relative height")
            x, y = PROJECT.transform(lon, lat)
            result.append(
                {
                    "source_row": row,
                    "pass_date": r["pass_date"],
                    "confidence": confidence,
                    "easting_m": x,
                    "northing_m": y,
                    "z_m": round(z, 5),
                }
            )
    return result


def historical_fixes(bed: Bed, path: Path = HISTORICAL) -> list[dict]:
    result = []
    with path.open(newline="") as stream:
        for r in csv.DictReader(stream):
            lon, lat = float(r["wgs84_lon"]), float(r["wgs84_lat"])
            if not (-87.4 < lon < -87.2 and 20.3 < lat < 20.5):
                raise ValueError("Expected Akumal coordinates in historical register")
            x, y = PROJECT.transform(lon, lat)
            result.append(
                {
                    "anchor_id": r["anchor_id"],
                    "role": r["role"],
                    "easting_m": round(x, 3),
                    "northing_m": round(y, 3),
                    "satellite_depth_m": bed.depth(x, y),
                }
            )
    return result
