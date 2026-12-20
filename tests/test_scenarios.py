import csv
import json
import sys
from pathlib import Path

import numpy as np
import pytest

from barrier import scenarios

HEADER = "name,wave_height_m,wave_period_s,current_mps,wind_mps,blocked_fraction\n"


@pytest.mark.parametrize(
    ("bad", "error"),
    [
        ("Again,1,5,0,0", "6 cells"),
        ("again,1,5,0,0,0", "duplicate"),
        ("=1+2,1,5,0,0,0", "printable name"),
        ("  @cmd,1,5,0,0,0", "printable name"),
        ("Bad,-1,5,0,0,0", "wave_height_m"),
        ("Bad,1,0,0,0,0", "wave_period_s"),
        ("Bad,1,5,NaN,0,0", "current_mps"),
        ("Bad,1,5,0,1e400,0", "wind_mps"),
        ("Bad,1,5,0,0,20", "blocked_fraction"),
    ],
)
def test_invalid_later_row_fails_before_output(tmp_path, monkeypatch, bad, error):
    source = tmp_path / "cases.csv"
    source.write_text(HEADER + "Again,1,5,0,0,0\n" + bad)
    monkeypatch.setattr(scenarios, "OUTPUT", tmp_path / "output")
    with pytest.raises(ValueError, match=f"line 3: .*{error}"):
        scenarios.run(source)
    assert not scenarios.OUTPUT.exists()


def test_no_empty_or_ambiguous_columns(tmp_path):
    path = tmp_path / "cases.csv"
    path.write_text(HEADER)
    with pytest.raises(ValueError, match="at least one"):
        scenarios.read_cases(path)
    path.write_text(HEADER.replace("wave_period_s", "wave_height_m") + "Waves,1,5,1,5,0")
    with pytest.raises(ValueError, match="columns"):
        scenarios.read_cases(path)


def test_saved_peak_can_fall_between_replay_frames(tmp_path: Path, monkeypatch):
    def simulate(cfg, *, top_trace, duration, substeps):
        assert top_trace.shape == (duration * 240 + 1, 6)
        assert substeps == 10
        top_trace.fill(0)
        top_trace[10, 2] = 125
        top_trace[11, 5] = 175.36
        return {
            "case": cfg["case"],
            "depth_m": 7,
            "numerics": {"warmup_s": 80},
            "frames": [
                {
                    "lines": [
                        {
                            "id": "O3",
                            "tension_N": 125,
                            "anchor_N": 120,
                            "bridle_upper_N": 98,
                            "bridle_lower_N": 66,
                            "contact_N": 0,
                        }
                    ],
                    "t_s": 0.041667,
                    "max_net_axial_N": 150,
                    "max_surge_m": 1,
                }
            ],
        }

    monkeypatch.setattr(scenarios, "simulate", simulate)
    case = scenarios.read_cases(Path("data/examples/weather-cases.csv"))[0]
    row = scenarios._run_one(case, tmp_path / "case-001.json")
    assert row["peak_top_240hz_line"] == "I1"
    assert row["peak_top_240hz_N"] == 175.36
    assert row["peak_top_240hz_time_s"] == 11 / 240
    assert row["peak_top_24hz_line"] == "O3"
    assert row["peak_top_24hz_N"] == 125


def test_signed_inputs_fresh_output_and_opaque_filenames(tmp_path, monkeypatch):
    source = tmp_path / "private.csv"
    source.write_text(HEADER + '"Brisa, oeste/../../x",0,5,-0.2,-4,0.75\n', encoding="utf-8-sig")
    simulate = scenarios.simulate

    def short_run(cfg, **kwargs):
        return simulate(cfg, warmup=1, **kwargs)

    monkeypatch.setattr(scenarios, "OUTPUT", tmp_path / "runs")
    monkeypatch.setattr(scenarios, "simulate", short_run)
    with pytest.raises(ValueError, match="duration"):
        scenarios.run(source, duration=0)
    folder = scenarios.run(source, duration=1)
    monkeypatch.setattr(sys, "argv", ["scenarios", str(source), "--duration", "2", "--jobs", "1"])
    scenarios.main()
    [other] = set(scenarios.OUTPUT.iterdir()) - {folder}
    assert json.loads((other / "cases/case-001.json").read_text())["frames"][-1]["t_s"] == 2
    assert folder != other
    assert (folder / "replay.html").is_file()
    with (folder / "summary.csv").open(newline="") as stream:
        [row] = csv.DictReader(stream)
    result = json.loads((folder / "cases/case-001.json").read_text())
    assert row["name"] == result["title"] == "Brisa, oeste/../../x"
    assert result["current_mps"] == -0.2
    assert result["wind_mps"] == -4
    assert result["blocked_fraction"] == 0.75
    trace = np.array(result["top_trace"]["tension_N"])
    assert trace.shape == (241, 6)
    assert float(row["peak_top_240hz_N"]) == trace.max()
    snapshots = [[line["tension_N"] for line in f["lines"]] for f in result["frames"]]
    np.testing.assert_allclose(trace[::10], snapshots, rtol=0, atol=0.051)
