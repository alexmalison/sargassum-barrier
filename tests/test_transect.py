import csv
import json
import math
import shutil

import numpy as np
import pytest
from rasterio.transform import from_origin

from barrier import transect as tr
from barrier.bed import Bed

needs_swan = pytest.mark.skipif(shutil.which("swan") is None, reason="swan is not on PATH")


@pytest.fixture(scope="module")
def case() -> dict:
    return json.loads(tr.CASE.read_text())


@pytest.fixture(scope="module")
def samples(case) -> list[dict]:
    return tr.transect(Bed(), case)[0]


def test_transect_is_contiguous_and_stops_at_missing_bed(case, samples):
    bed = Bed()
    _, coverage = tr.transect(bed, case)
    assert [s["x_m"] for s in samples] == [4.0 * i for i in range(len(samples))]
    assert all(s["depth_m"] == bed.depth(s["easting_m"], s["northing_m"]) for s in samples)
    middle = next(s for s in samples if s["seaward_offset_m"] == 0)
    assert middle["depth_m"] == case["reach"]["sampled_depths_m"][2]

    # One step beyond either end has no bed.
    for end, sign in ((samples[0], 1), (samples[-1], -1)):
        bearing = math.radians(case["reach"]["seaward_grid_bearing_deg"])
        x = end["easting_m"] + sign * 4 * math.sin(bearing)
        y = end["northing_m"] + sign * 4 * math.cos(bearing)
        assert bed.depth(x, y) is None
    assert coverage["adequate"] and coverage["seaward_run_m"] == samples[0]["seaward_offset_m"]


def test_short_coverage_is_reported_not_filled(case):
    bed = Bed.__new__(Bed)
    ox, oy = case["reach"]["origin_utm16n_m"]
    bed.transform = from_origin(ox - 200, oy + 200, 4, 4)
    bed.z = np.full((100, 100), np.nan)
    bed.z[30:70, 30:70] = -5.0
    with pytest.raises(tr.CoverageError) as error:
        tr.transect(bed, case)
    coverage = error.value.coverage
    assert not coverage["adequate"] and 0 < coverage["seaward_run_m"] < tr.MIN_SEAWARD_M
    assert coverage["seaward_limit"] == "NoData inside the raster"


def test_dispersion_and_group_speed():
    k = tr.wavenumber(5, 8)
    assert tr.G * k * math.tanh(8 * k) == pytest.approx((math.tau / 5) ** 2)
    assert tr.group_speed(10, 4000) == pytest.approx(tr.G * 10 / (2 * math.tau), rel=1e-3)
    assert tr.group_speed(60, 2) == pytest.approx(math.sqrt(tr.G * 2), rel=2e-2)


@needs_swan
def test_flat_bed_conserves_the_boundary_state(samples):
    depths = [samples[0]["depth_m"]] * len(samples)
    rows = tr.run_swan(tr.deck("b", "flat", len(samples), 4.0), depths, 4.0)
    assert rows[0]["hs_m"] == pytest.approx(tr.STATES["b"]["hs_m"], rel=0.01)
    for row in rows:
        assert row["hs_m"] == pytest.approx(rows[0]["hs_m"], rel=0.005)
        assert row["dir_deg"] == pytest.approx(0, abs=0.1)
        assert row["dspr_deg"] == pytest.approx(tr.SPREADING_DEG, abs=1)


@needs_swan
def test_swan_failure_is_detected(samples):
    depths = [s["depth_m"] for s in samples]
    broken = tr.deck("b", "bed", len(samples), 4.0).replace("COMPUTE", "COMPUTE NONSENSE")
    with pytest.raises(RuntimeError, match="did not end normally"):
        tr.run_swan(broken, depths, 4.0)
    with pytest.raises(RuntimeError, match="samples from SWAN"):
        tr.run_swan(tr.deck("b", "bed", len(samples) - 1, 4.0), depths, 4.0)


@needs_swan
def test_variable_bed_and_committed_outputs(tmp_path):
    result = tr.build(tmp_path)
    rows = {(r["state"], r["run"]): r for r in result["summary"]}
    for state in tr.STATES:
        flat, shoal, bed, rough = (rows[state, run] for run in tr.RUNS)
        assert flat["barrier_over_boundary"] == pytest.approx(1, abs=0.005)
        # Lossless SWAN follows linear shoaling of the peak, less the spectral width.
        assert shoal["barrier_over_boundary"] == pytest.approx(
            shoal["linear_peak_shoaling"], rel=0.05
        )
        assert shoal["barrier_over_boundary"] != pytest.approx(1, abs=0.01)
        assert rough["swan_hs_at_barrier_m"] < bed["swan_hs_at_barrier_m"]
        assert bed["swan_hs_at_barrier_m"] < shoal["swan_hs_at_barrier_m"]
        # The shallow landward end breaks.
        assert bed["min_hs_ratio"] < 0.5 and bed["first_1pct_breaking_seaward_offset_m"] < 0

    for name in ("summary.csv", "transect.csv", "coverage.json"):
        assert (tmp_path / name).read_text() == (tr.DESTINATION / name).read_text()
    for path in sorted((tmp_path / "swan").iterdir()):
        assert path.read_text() == (tr.DESTINATION / "swan" / path.name).read_text()
    with (tr.DESTINATION / "profiles.csv").open() as stream:
        committed = list(csv.DictReader(stream))
    with (tmp_path / "profiles.csv").open() as stream:
        fresh = list(csv.DictReader(stream))
    assert len(fresh) == len(committed) == 2 * len(tr.STATES) * result["coverage"]["samples"]
    for a, b in zip(fresh, committed, strict=True):
        assert float(a["hs_m"]) == pytest.approx(float(b["hs_m"]), abs=1e-3)
