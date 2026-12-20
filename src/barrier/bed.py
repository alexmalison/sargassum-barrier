"""Keep observations, satellite estimates and their vertical references separate."""

import csv
import math
from pathlib import Path

import numpy as np
import rasterio
from pyproj import Transformer

GRID = Path("data/site/arrecifesam-v4.tif")
ECHO = Path("data/site/echo-soundings-2013.csv")
UTM = "EPSG:32616"
PROJECT = Transformer.from_crs("EPSG:4326", UTM, always_xy=True)


class Bed:
    """Native pixels with positive-up heights. Unobserved cells are NaN."""

    def __init__(self, path: Path = GRID):
        with rasterio.open(path) as src:
            if src.crs != UTM or src.count != 1:
                raise ValueError(f"Expected one band in {UTM}")
            a = src.transform
            if a.b or a.d or a.a <= 0 or a.e >= 0 or src.nodata is None:
                raise ValueError("Expected a north-up raster with explicit NoData")
            self.transform = a
            self.z = src.read(1, masked=True).astype(float).filled(np.nan)
        if not np.isfinite(self.z).any() or np.nanmax(self.z) >= 0:
            raise ValueError("Expected valid submerged elevations in negative metres")

    def depth(self, x: float, y: float) -> float | None:
        a = self.transform
        col, row = math.floor((x - a.c) / a.a), math.floor((y - a.f) / a.e)
        rows, cols = self.z.shape
        if 0 <= col < cols and 0 <= row < rows and math.isfinite(self.z[row, col]):
            return round(-float(self.z[row, col]), 3)
        return None

    def window(
        self, bounds: tuple[float, float, float, float], origin: tuple[float, float]
    ) -> dict:
        """Pixel centres in local metres, rows from north to south."""
        west, south, east, north = bounds
        a = self.transform
        xs = a.c + (np.arange(self.z.shape[1]) + 0.5) * a.a
        ys = a.f + (np.arange(self.z.shape[0]) + 0.5) * a.e
        ci = (xs >= west) & (xs <= east)
        ri = (ys >= south) & (ys <= north)
        z = self.z[np.ix_(ri, ci)]
        if not np.isfinite(z).any():
            raise ValueError("No bathymetry inside the requested bounds")
        return {
            "x": (xs[ci] - origin[0]).tolist(),
            "y": (ys[ri] - origin[1]).tolist(),
            "z": np.where(np.isfinite(z), np.round(z, 3).astype(object), None).tolist(),
        }


def soundings(bed: Bed, path: Path = ECHO) -> list[dict]:
    rows = []
    with path.open(newline="") as stream:
        for row in csv.DictReader(stream):
            lon, lat, z = (float(row[k]) for k in ("X", "Y", "Z"))
            x, y = PROJECT.transform(lon, lat)
            if not (-87.4 < lon < -87.2 and 20.3 < lat < 20.5 and math.isfinite(z) and z < 0):
                raise ValueError(
                    f"Expected Akumal longitude, latitude and negative bed height in {path}"
                )
            d = bed.depth(x, y)
            rows.append(
                {
                    "longitude": lon,
                    "latitude": lat,
                    "easting_m": round(x, 3),
                    "northing_m": round(y, 3),
                    "sounding_z_m": z,
                    "satellite_depth_m": d,
                    "satellite_minus_sounding_z_m": None if d is None else round(-d - z, 5),
                }
            )
    return rows


def comparison(rows: list[dict]) -> dict:
    differences = [r["satellite_minus_sounding_z_m"] for r in rows]
    delta = np.array([d for d in differences if d is not None])
    return {
        "soundings": len(rows),
        "overlap": len(delta),
        "mean_z_difference_m": round(float(delta.mean()), 3) if delta.size else None,
        "mae_m": round(float(np.abs(delta).mean()), 3) if delta.size else None,
        "rmse_m": round(float(np.sqrt((delta**2).mean())), 3) if delta.size else None,
    }


def write_table(path: Path, rows: list[dict]) -> None:
    if not rows:
        raise ValueError(f"No rows to write to {path}")
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
