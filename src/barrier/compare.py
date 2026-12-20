"""Compare a local bathymetric survey with the native Akumal grid without changing the bed."""

import argparse
import csv
import json
import tempfile
from itertools import batched
from pathlib import Path

import numpy as np
import rasterio
from pyproj import CRS, Transformer
from pyproj.exceptions import ProjError

from .bed import GRID, UTM, Bed

METRES = {"m": 1.0, "ft": 0.3048, "us-ft": 1200 / 3937}
OUTPUT = Path("build/compare")


def _points(path: Path, columns: list[str] | None):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        if path.suffix.lower() == ".csv":
            reader = csv.reader(stream, skipinitialspace=True)
            names = next(reader, [])
            fields = columns or ["X", "Y", "Z"]
            if len(set(fields)) != 3 or any(names.count(c) != 1 for c in fields):
                raise ValueError("Expected three distinct CSV fields. Check --columns X Y Z")
            i, j, k = (names.index(c) for c in fields)
            for row in reader:
                if not row:
                    continue
                if len(row) != len(names):
                    raise ValueError(f"Wrong number of CSV fields on line {reader.line_num}")
                yield row[i], row[j], row[k].strip() or "nan"
        else:
            for n, line in enumerate(stream, 1):
                text = line.partition("#")[0].strip()
                if text:
                    xyz = text.replace(",", " ").split()
                    if len(xyz) != 3:
                        raise ValueError(f"Expected X Y Z on line {n}")
                    yield xyz


def _batches(path: Path, crs: str | None, columns: list[str] | None, nodata: float | None):
    ext = path.suffix.lower()
    if columns and ext != ".csv":
        raise ValueError("--columns applies only to CSV files")
    if ext in {".xyz", ".csv"}:
        if not crs:
            raise ValueError("Point tables require --crs. X is longitude or easting")
        source = CRS.from_user_input(crs)
        for rows in batched(_points(path, columns), 65536):
            x, y, z = np.asarray(rows, dtype=float).T
            if nodata is not None:
                z[z == nodata] = np.nan
            yield source, x, y, z
        return
    if ext not in {".tif", ".tiff"}:
        raise ValueError("Expected .csv, .xyz, .tif or .tiff")
    with rasterio.open(path) as src:
        if src.driver != "GTiff" or src.count != 1 or src.transform.is_identity:
            raise ValueError("Expected a georeferenced single-band GeoTIFF")
        if not src.crs and not crs:
            raise ValueError("Missing GeoTIFF horizontal CRS. Specify --crs")
        source = CRS.from_user_input(src.crs or crs)
        if crs and not source.to_2d().equals(
            CRS.from_user_input(crs).to_2d(), ignore_axis_order=True
        ):
            raise ValueError("--crs conflicts with the GeoTIFF horizontal CRS")
        for _, window in src.block_windows(1):
            z = src.read(1, window=window, masked=True).astype(float).filled(np.nan)
            for marker in (src.nodata, nodata):
                if marker is not None:
                    z[z == marker] = np.nan
            row, col = np.indices(z.shape)
            x, y = src.window_transform(window) * (col + 0.5, row + 0.5)
            yield source, x, y, z * src.scales[0] + src.offsets[0]


def compare(
    path: Path,
    *,
    units: str,
    positive: str,
    datum: str,
    crs: str | None = None,
    columns: list[str] | None = None,
    nodata: float | None = None,
) -> tuple[dict, np.ndarray, np.ndarray, Bed]:
    if not datum.strip() or positive not in {"up", "down"} or units not in METRES:
        raise ValueError("Specify the vertical datum, sign convention and Z units")
    bed = Bed()
    a = bed.transform
    counts = np.zeros(bed.z.shape, dtype=np.int64)
    total = np.zeros_like(bed.z)
    factor = METRES[units] * (-1 if positive == "up" else 1)
    n = missing = dry = 0
    transform = None
    for source, x, y, z in _batches(path, crs, columns, nodata):
        if transform is None:
            if not (source.is_geographic or source.is_projected):
                raise ValueError("Expected a geographic or projected horizontal CRS")
            transform = Transformer.from_crs(source.to_2d(), UTM, always_xy=True)
        n += z.size
        valid = np.isfinite(z)
        missing += int((~valid).sum())
        wet = valid & (z * factor > 0)
        dry += int((valid & ~wet).sum())
        if not wet.any():
            continue
        x, y = x[wet], y[wet]
        if not (np.isfinite(x).all() and np.isfinite(y).all()):
            raise ValueError("Missing or nonfinite horizontal coordinates")
        if source.is_geographic and (np.any(abs(x) > 180) or np.any(abs(y) > 90)):
            raise ValueError("Check longitude, latitude order and --crs")
        east, north = transform.transform(x, y, errcheck=True)
        col = (east - a.c) / a.a
        row = (north - a.f) / a.e
        inside = (col >= 0) & (col < counts.shape[1]) & (row >= 0) & (row < counts.shape[0])
        index = (row[inside].astype(int), col[inside].astype(int))
        np.add.at(counts, index, 1)
        np.add.at(total, index, z[wet][inside] * factor)
    if n == missing:
        raise ValueError("No valid survey Z values. Check the file and NoData mask")
    if n == missing + dry:
        raise ValueError("No submerged samples. Check --positive and --nodata")
    if not counts.any():
        raise ValueError("Outside the Akumal grid. Check X/Y order, horizontal CRS and UTM zone")

    measured = counts > 0
    means = np.full_like(bed.z, np.nan)
    means[measured] = np.round(total[measured] / counts[measured], 5)
    paired = measured & np.isfinite(bed.z)
    delta = means[paired] + np.round(bed.z[paired], 3)
    summary = {
        "source": path.name,
        "source_crs": source.to_2d().to_string(),
        "csv_columns": (columns or ["X", "Y", "Z"]) if path.suffix.lower() == ".csv" else None,
        "extra_nodata": nodata if nodata is not None and np.isfinite(nodata) else None,
        "z_units": units,
        "positive": positive,
        "vertical_reference": datum,
        "baseline": GRID.name,
        "baseline_vertical_reference": "unspecified",
        "output_crs": UTM,
        "method": "Mean survey depth per 4 m cell minus satellite depth. Positive is deeper. "
        "Equal weight per paired cell. No vertical datum conversion.",
        "input_samples": n,
        "source_nodata": missing,
        "non_submerged": dry,
        "outside_grid": n - missing - dry - int(counts.sum()),
        "baseline_nodata": int(counts[measured & ~paired].sum()),
        "overlap_samples": int(counts[paired].sum()),
        "overlap_cells": int(paired.sum()),
        "baseline_valid_cells": int(np.isfinite(bed.z).sum()),
        "overlap_percent_of_submerged_samples": round(
            100 * int(counts[paired].sum()) / (n - missing - dry), 2
        ),
        "mean_difference_m": round(float(delta.mean()), 5) if delta.size else None,
        "median_difference_m": round(float(np.median(delta)), 5) if delta.size else None,
        "mae_m": round(float(np.abs(delta).mean()), 5) if delta.size else None,
        "rmse_m": round(float(np.sqrt(np.mean(delta**2))), 5) if delta.size else None,
    }
    return summary, counts, means, bed


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--crs", help="Horizontal CRS, required unless embedded in GeoTIFF")
    parser.add_argument("--units", choices=METRES, required=True, help="Vertical units only")
    parser.add_argument(
        "--positive", choices=("up", "down"), required=True, help="Positive Z direction"
    )
    parser.add_argument(
        "--datum", required=True, help="Survey vertical reference, recorded without conversion"
    )
    parser.add_argument(
        "--columns", nargs=3, metavar=("X", "Y", "Z"), help="CSV column names in X Y Z order"
    )
    parser.add_argument(
        "--nodata", type=float, help="Additional raw Z value to mask before scaling"
    )
    args = parser.parse_args(argv)
    try:
        summary, counts, means, bed = compare(**vars(args))
    except (ValueError, OSError, csv.Error, ProjError, rasterio.errors.RasterioError) as exc:
        parser.error(str(exc))
    OUTPUT.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix=args.path.stem + "-", dir=OUTPUT))
    with (folder / "cells.csv").open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(
            [
                "easting_m",
                "northing_m",
                "sample_count",
                "survey_mean_depth_m",
                "satellite_depth_m",
                "survey_minus_satellite_depth_m",
            ]
        )
        for row, col in zip(*counts.nonzero(), strict=True):
            x, y = bed.transform * (col + 0.5, row + 0.5)
            d = means[row, col]
            baseline = bed.depth(x, y)
            writer.writerow(
                [
                    x,
                    y,
                    counts[row, col],
                    round(float(d), 5),
                    baseline,
                    None if baseline is None else round(float(d) - baseline, 5),
                ]
            )
    report = json.dumps(summary, indent=2, allow_nan=False)
    (folder / "summary.json").write_text(report + "\n")
    print(report)
    print(f"Local comparison in {folder}")


if __name__ == "__main__":
    main()
