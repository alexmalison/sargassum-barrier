import csv
import json
import re
import shutil

import pytest

from barrier.waves import IRREGULAR, TRANSECT, build, payload


def test_offline_chart_keeps_signed_offsets_profiles_and_irregular_peaks(tmp_path):
    report = build(tmp_path / "waves.html").read_text()
    assert not re.search(r"<(?:script|img|iframe)\b[^>]+\bsrc\s*=", report)
    embedded = re.search(r'<script id="wave-data" type="application/json">([^<]+)</script>', report)
    assert embedded
    data = json.loads(embedded.group(1))
    assert data["offset"] == list(range(356, -573, -4))
    mid = data["barrier"]
    assert data["offset"][mid] == 0
    assert [data["depth"][i] for i in (0, mid, -1)] == [16.0, 7.1, 0.7]
    with (TRANSECT / "profiles.csv").open() as stream:
        for row in csv.DictReader(stream):
            i = int(float(row["x_m"]) / data["step"])
            series = data["states"][row["state"]][row["run"]]
            assert (series["hs"][i], series["qb"][i]) == (float(row["hs_m"]), float(row["qb"]))
    d = data["states"]["d"]
    assert d["forcing"] == [2, 5]
    assert d["bed"]["hs"][0] == 2.003
    assert d["bed"]["hs"][mid] == 1.892
    assert d["rough"]["hs"][mid] == 1.87
    assert data["offset"][d["bed"]["first"]] == -352
    assert data["offset"][d["rough"]["first"]] == -360
    with (IRREGULAR / "summary.csv").open() as stream:
        for row in csv.DictReader(stream):
            state = data["states"][row["case"].removeprefix("swan-")]
            (peak,) = [p for p in state["peaks"] if p["seed"] == int(row["seed"])]
            assert peak["newtons"] == float(row["sampled_peak_top_N"])
            assert peak["line"] == row["line"]
            assert peak["time"] == float(row["time_s"])


def test_absent_mooring_histories_leave_spectra_without_loads(tmp_path):
    shutil.copy(IRREGULAR / "spectra.csv", tmp_path)
    states = payload(irregular=tmp_path)["states"]
    assert len(states) == 4
    assert all(not s["peaks"] and s["integrated"] > 0 for s in states.values())


@pytest.mark.parametrize(
    ("filename", "column", "value", "message"),
    [
        ("profiles.csv", "seaward_offset_m", "352", "Misaligned"),
        ("summary.csv", "swan_hs_at_barrier_m", "99", "Inconsistent"),
        ("spectra.csv", "midpoint_m", "0", "Midpoint spectrum"),
    ],
)
def test_refuses_stale_profiles_and_spectra(tmp_path, filename, column, value, message):
    for name in ("transect.csv", "summary.csv", "profiles.csv", "coverage.json"):
        shutil.copy(TRANSECT / name, tmp_path)
    shutil.copy(IRREGULAR / "spectra.csv", tmp_path)
    path = tmp_path / filename
    with path.open() as stream:
        rows = list(csv.DictReader(stream))
    row = next(r for r in rows if r.get("run", "bed") == "bed")
    row[column] = value
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (tmp_path / "irregular").mkdir()
    shutil.move(tmp_path / "spectra.csv", tmp_path / "irregular" / "spectra.csv")
    with pytest.raises(ValueError, match=message):
        payload(tmp_path, tmp_path / "irregular")


def test_partial_phase_ensemble_cannot_pass_for_three_runs(tmp_path):
    shutil.copy(IRREGULAR / "spectra.csv", tmp_path)
    rows = (IRREGULAR / "summary.csv").read_text().splitlines()
    (tmp_path / "summary.csv").write_text("\n".join(rows[:-1]))
    with pytest.raises(ValueError, match="mooring seeds"):
        payload(irregular=tmp_path)
