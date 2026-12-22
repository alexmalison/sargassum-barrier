import base64
import json
import math
import re
import shutil
import zlib
from pathlib import Path

import pytest

from barrier import crossings, freeboard, limits, screening
from barrier.loads import read_csv


def test_report_matches_current_search_and_excludes_repeated_numerics(tmp_path):
    rebuilt = screening.render(tmp_path / "limits.html")
    assert rebuilt.read_bytes() == screening.REPORT.read_bytes()
    data = screening.payload()
    assert data["current"]
    rows = read_csv(limits.OUTPUT / "evaluations.csv")
    settings = {
        tuple(p[k] for k in limits.INPUTS)
        for path in data["paths"].values()
        for p in path["points"]
    }
    assert settings == {tuple(float(r[k]) for k in limits.INPUTS) for r in rows if r["paths"]}
    assert len(settings) == 82
    assert {r["name"] for r in data["wet"]} == set(freeboard.PATHS)
    assert len(data["runs"]) == 12
    assert sorted(r["name"] for r in data["runs"]) == data["longclips"]
    assert all(r["first"] > 0 >= r["last"] for r in data["wet"])
    hit = {
        name: p
        for name, path in data["paths"].items()
        if (
            p := next(
                (r for r in path["points"] if r["loads"]["anchor"][0] >= data["levels"]["anchor"]),
                None,
            )
        )
    }
    assert len(hit) == 8
    assert len(data["checks"]) == len(hit) * 2 * 3
    assert {r["path"] for r in data["checks"]} == set(hit)
    assert all(not r["changed_side"] for r in data["checks"])
    closest = min(data["checks"], key=lambda r: abs(r["margin_N"]))
    assert (closest["path"], closest["variant"], closest["endpoint"]) == (
        "blockage",
        "half_steps",
        "lower",
    )
    assert closest["margin_N"] == -12.29 and closest["delta_N"] == 3.65
    assert {name for name, p in hit.items() if p["breaking"]} == {"height_T5"}
    assert hit["height_T5"]["breaking_height_m"] == pytest.approx(4.16, abs=0.01)
    assert hit["height_T8"]["ursell"] > 25
    assert {r["paths"].split("=")[0] for r in data["minimal"]} == set(hit)
    assert {
        r["name"] for r in data["runs"] if r["loads"]["anchor"][0] >= data["levels"]["anchor"]
    } == {"b-43", "c-17", "c-29", "c-43"}


def test_all_alternative_levels_have_matching_signed_intervals(tmp_path):
    data = screening.payload()
    assert len(data["scan"]) == 100
    for r in data["scan"]:
        pts = data["paths"][r["path"]]["points"]
        first = next(
            (i for i, p in enumerate(pts) if p["loads"][r["reference"]][0] >= float(r["level_N"])),
            len(pts),
        )
        assert (float(r["lower"]) if r["lower"] else None) == (
            pts[first - 1]["x"] if first else None
        )
        assert (float(r["upper"]) if r["upper"] else None) == (
            pts[first]["x"] if first < len(pts) else None
        )

    folder = tmp_path / "limits"
    shutil.copytree(limits.OUTPUT, folder)
    scan = folder / "levels.csv"
    rows = read_csv(scan)
    rows[-1]["upper"] = "123"
    limits.write_csv(scan, rows)
    with pytest.raises(ValueError, match="crossing disagrees"):
        screening.payload(folder)
    limits.write_csv(scan, rows[:-1])
    with pytest.raises(ValueError, match="Missing alternative"):
        screening.payload(folder)


def test_rejects_stale_or_missing_numerical_comparisons(tmp_path):
    folder = tmp_path / "limits"
    shutil.copytree(limits.OUTPUT, folder)
    source = folder / "numerics.csv"
    rows = read_csv(source)
    limits.write_csv(source, rows[:-1])
    with pytest.raises(ValueError, match="Missing numerical checks"):
        screening.payload(folder)
    rows[2]["peak_N"] = rows[3]["peak_N"]
    limits.write_csv(source, rows)
    with pytest.raises(ValueError, match="disagrees with archived run"):
        screening.payload(folder)


def test_cannot_substitute_noncoincident_maxima_for_anchor_components():
    row = read_csv(limits.OUTPUT / "evaluations.csv")[0]
    assert math.isclose(screening.forces(row)["anchor"][0], float(row["anchor_N"]))
    row["vertical_at_anchor_peak_N"] = "0"
    with pytest.raises(ValueError, match="simultaneous"):
        screening.forces(row)


def test_every_archived_pair_opens_with_correct_sign_reference_and_wave_flag():
    expected = {p.slug: p for p in crossings.pairs()}
    assert set(screening.payload()["clips"]) == set(expected)
    for slug, pair in expected.items():
        page = (Path(crossings.OUTPUT) / f"{slug}.html").read_text()
        match = re.search(
            r'<script id="samples" type="application/octet-stream">([^<]+)</script>', page
        )
        assert match
        cases = json.loads(zlib.decompress(base64.b64decode(match[1])))
        assert [c["case"] for c in cases] == ["above", "below"]
        for record, point in zip(cases, (pair.above, pair.below), strict=True):
            event = record["crossing"]
            assert event["reference"] == pair.reference and event["metric"] == pair.metric
            assert event["setting"] == point["setting"]
            assert record["current_mps"] == point["inputs"]["current_mps"]
            assert event["wave_flags"] == limits.wave_flags(
                record["assumptions"]["height_m"],
                record["assumptions"]["period_s"],
                record["depth_m"],
            )
            crossings.verify(pair, record["case"] == "above", event["value"])
