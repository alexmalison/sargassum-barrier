import csv
import json
from pathlib import Path

import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

from barrier.bed import ECHO, GRID, UTM, Bed
from barrier.compare import compare, main


def test_echo_cli_matches_historical_discrepancies_and_preserves_gaps(tmp_path, monkeypatch):
    (tmp_path / "data").symlink_to(Path("data").resolve())
    monkeypatch.chdir(tmp_path)
    args = [
        str(ECHO),
        "--crs",
        "EPSG:4326",
        "--units",
        "m",
        "--positive",
        "up",
        "--datum",
        "regional mean sea level",
    ]
    main(args)
    (folder,) = Path("build/compare").iterdir()
    summary = json.loads((folder / "summary.json").read_text())
    assert summary["input_samples"] == 233
    assert summary["overlap_samples"] == summary["overlap_cells"] == 177
    assert summary["baseline_nodata"] == 56
    assert summary["mean_difference_m"] == pytest.approx(-0.531, abs=0.0005)
    assert summary["mae_m"] == pytest.approx(1.166, abs=0.0005)
    assert summary["rmse_m"] == pytest.approx(1.484, abs=0.0005)
    assert summary["vertical_reference"] == "regional mean sea level"
    with (folder / "cells.csv").open() as stream:
        cells = list(csv.DictReader(stream))
    assert len(cells) == 233
    assert sum(not c["survey_minus_satellite_depth_m"] for c in cells) == 56
    for c in cells:
        if c["satellite_depth_m"]:
            assert float(c["survey_minus_satellite_depth_m"]) == pytest.approx(
                float(c["survey_mean_depth_m"]) - float(c["satellite_depth_m"])
            )


def test_projected_xyz_weights_repeated_samples_by_cell(tmp_path):
    path = tmp_path / "survey.xyz"
    path.write_text(
        "# Feet below local water surface\n"
        "468199 2256098 10\n468201,2256098,30\n468204 2256098 15\n"
        "468200 2256098 9999\n468200 2256098 nan\n468200 2256098 0\n"
        "489200 2256098 20\n"
    )
    stats, counts, means, bed = compare(
        path, crs=UTM, units="ft", positive="down", datum="water surface", nodata=9999
    )
    assert stats["overlap_samples"] == 3 and stats["overlap_cells"] == 2
    assert (
        stats["outside_grid"] == 1 and stats["source_nodata"] == 2 and stats["non_submerged"] == 1
    )
    assert stats["mean_difference_m"] == pytest.approx((20 + 15) * 0.3048 / 2 - 5.3)
    assert stats["mae_m"] == pytest.approx(((20 * 0.3048 - 5.3) + (5.3 - 15 * 0.3048)) / 2)
    col, row = map(int, ~bed.transform * (468200, 2256098))
    assert counts[row, col] == 2 and means[row, col] == pytest.approx(6.096)
    assert np.isnan(means[counts == 0]).all()


def test_csv_reordered_fields_no_baseline_value(tmp_path):
    path = tmp_path / "custom.csv"
    path.write_text("north,depth,east,note\n2257658,4,466920,near shore\n2257658,,466920,gap\n")
    stats, *_ = compare(
        path, crs=UTM, columns=["east", "north", "depth"], units="m", positive="down", datum="MSL"
    )
    assert stats["overlap_cells"] == 0 and stats["baseline_nodata"] == 1
    assert stats["source_nodata"] == 1
    assert stats["mae_m"] is None and stats["mean_difference_m"] is None


def test_geotiff_smoke_test_reproduces_all_native_cells():
    stats, *_ = compare(GRID, units="m", positive="up", datum="unspecified")
    bed = Bed()
    assert stats["source_nodata"] == np.isnan(bed.z).sum()
    assert stats["overlap_samples"] == stats["overlap_cells"] == np.isfinite(bed.z).sum()
    assert stats["mean_difference_m"] == stats["rmse_m"] == 0


@pytest.mark.parametrize("crs", ["EPSG:4326", None])
def test_raster_pixel_centres_masks_scale_and_horizontal_crs(tmp_path, crs):
    path = tmp_path / "depth.tif"
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=2,
        width=2,
        count=1,
        dtype="int16",
        crs=crs,
        transform=from_origin(-87.303971, 20.403911, 0.000001, 0.000001),
        nodata=-9999,
    ) as dst:
        dst.scales = (0.1,)
        dst.offsets = (1.0,)
        dst.write(np.array([[50, 70], [-9999, 9999]], dtype="int16"), 1)

    def compare_raster(horizontal=None):
        return compare(path, crs=horizontal, units="m", positive="down", datum="local", nodata=9999)

    if crs is None:
        with pytest.raises(ValueError, match="Missing GeoTIFF"):
            compare_raster()
    else:
        with pytest.raises(ValueError, match="conflicts"):
            compare_raster(UTM)
    stats, counts, means, _ = compare_raster("EPSG:4326")
    assert stats["source_nodata"] == 2 and stats["overlap_samples"] == 2
    assert list(means[counts > 0]) == [7.0]


@pytest.mark.parametrize(
    ("row", "crs", "message"),
    [
        ("-87.3 20.4 -4", None, "require --crs"),
        ("20.4 -87.3 -4", "EPSG:4326", "Outside the Akumal"),
        ("2256098 468200 -4", UTM, "Outside the Akumal"),
        ("468200 2256098 -4", "EPSG:4326", "longitude, latitude"),
        ("468200 2256098 4", UTM, "No submerged"),
        ("468200 2256098 nan", UTM, "No valid survey"),
    ],
)
def test_rejects_invalid_conventions_or_region(tmp_path, row, crs, message):
    path = tmp_path / "bad.xyz"
    path.write_text(row + "\n")
    with pytest.raises(ValueError, match=message):
        compare(path, crs=crs, units="m", positive="up", datum="local")


@pytest.mark.parametrize("option", ["--positive", "--units", "--datum"])
def test_vertical_details_cannot_be_omitted(option, capsys):
    args = [str(GRID), "--positive", "up", "--units", "m", "--datum", "unknown"]
    i = args.index(option)
    del args[i : i + 2]
    with pytest.raises(SystemExit) as exc:
        main(args)
    assert exc.value.code == 2 and option in capsys.readouterr().err
