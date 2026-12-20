import csv
import json
from datetime import UTC, datetime, timedelta

import pytest

from barrier.weather import Barrier, Series, build

BARRIER = Barrier(35.0, 125.0, 670.0, 20.4027, -87.3042, 7)


def test_directions_relative_to_barrier() -> None:
    assert BARRIER.incidence(125) == 0
    assert BARRIER.incidence(305) == 180
    assert BARRIER.incidence(95) == -30
    assert BARRIER.components(0.5, 35) == pytest.approx((0.5, 0.0), abs=1e-4)
    # TOWARD the landward normal is fully shoreward.
    assert BARRIER.components(0.5, 305) == pytest.approx((0.0, 0.5), abs=1e-4)
    assert BARRIER.components(0.5, 125)[1] == pytest.approx(-0.5, abs=1e-4)


def test_nearest_respects_tolerance() -> None:
    t0 = datetime(2024, 6, 17, tzinfo=UTC)
    s = Series(
        "k",
        "k",
        "ndbc",
        "hs",
        "observed",
        "f.csv",
        "c",
        20,
        [t0 + timedelta(minutes=10), t0 + timedelta(minutes=40)],
        [1.0, 2.0],
    )
    assert s.nearest(t0) == (t0 + timedelta(minutes=10), 1.0)
    assert s.nearest(t0 + timedelta(minutes=30)) == (t0 + timedelta(minutes=40), 2.0)
    assert s.nearest(t0 - timedelta(minutes=11)) is None


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> tuple[dict, dict]:
    root = tmp_path_factory.mktemp("weather")
    payload = build(derived=root, report=root / "weather.html")
    with (root / "june2024-snapshots.csv").open(newline="") as stream:
        snaps = list(csv.DictReader(stream))
    return payload, {"snaps": snaps, "root": root}


def test_snapshots_keep_source_times_and_missing_inputs(built: tuple[dict, dict]) -> None:
    payload, out = built
    assert 30 < payload["barrier"]["bearing_deg"] < 40
    snaps = out["snaps"]
    ids = {r["snapshot"] for r in snaps}
    assert {"calm-a", "storm-c", "storm-e"} <= ids
    for r in snaps:
        if r["status"] != "present":
            continue
        offset = abs(int(r["offset_min"]))
        assert offset <= payload["series"][r["series"]]["tolerance_min"]
        source = datetime.strptime(r["source_time_utc"], "%Y-%m-%dT%H:%M:%SZ")
        target = datetime.strptime(r["time_utc"], "%Y-%m-%dT%H:%M:%SZ")
        assert abs((source - target).total_seconds()) / 60 == offset
    missing = {
        r["quantity"] for r in snaps if r["kind"] == "missing" and r["snapshot"] == "storm-c"
    }
    assert {"hs", "tp", "current", "water_level"} <= missing
    # The models carry mean period only. No peak period may appear for them.
    assert not [r for r in snaps if r["quantity"] == "tp" and r["kind"] == "model"]


def test_calm_metar_directions_dropped_and_report_offline(built: tuple[dict, dict]) -> None:
    payload, out = built
    with open("data/metocean/june2024_iem_metar_mmcz_mmun.csv", newline="") as stream:
        calm = {
            r["time_utc"]
            for r in csv.DictReader(stream)
            if r["station_id"] == "MMCZ" and r["wspd_m_s"] and float(r["wspd_m_s"]) == 0
        }
    t0 = datetime.strptime(payload["start"], "%Y-%m-%dT%H:%M:%SZ")
    times = {
        (t0 + timedelta(minutes=m)).strftime("%Y-%m-%dT%H:%M:%SZ")
        for m in payload["series"]["obs_mmcz_wdir_from_deg"]["t"]
    }
    assert calm and not calm & times
    html = (out["root"] / "weather.html").read_text()
    assert "http-equiv" not in html and "<script src" not in html and "<link" not in html
    assert (
        json.loads((out["root"] / "barrier-reference.json").read_text())["seaward_normal_deg"] > 90
    )
