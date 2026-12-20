import csv
import json
import math
from pathlib import Path

import numpy as np
import pytest

from barrier.irregular import CLIP, DURATION, OUTPUT, SEEDS, spectra
from barrier.simulate import FPS, case_config, simulate, summary, wave_parameters
from barrier.spectrum import kinematics, load_spectrum, realize
from barrier.transect import STATES


def read_table(path: Path):
    with path.open() as stream:
        return list(csv.DictReader(stream))


def test_swan_spectral_variance_and_location(tmp_path):
    runs = spectra(tmp_path)
    for k, info in runs.items():
        path = tmp_path / "swan" / f"{k}.spc"
        a = realize(path, info["midpoint_m"], info["depth_m"], SEEDS[0])
        b = realize(path, info["midpoint_m"], info["depth_m"], SEEDS[1])
        av, bv = np.array(a["components"]), np.array(b["components"])
        np.testing.assert_array_equal(av[:, 0], bv[:, 0])
        assert not np.allclose(av[:, 4], bv[:, 4])
        assert 4 * math.sqrt(np.sum(av[:, 0] ** 2) * 0.5) == pytest.approx(
            info["swan_hs_m"], rel=0.005
        )
        assert (av[:, 2] > 0).all()
        assert np.any(av[:, 1] > 0) and np.any(av[:, 1] < 0)
        with pytest.raises(ValueError, match="location"):
            load_spectrum(path, 0)


def test_directional_limit_matches_regular_mooring_solution():
    cfg = case_config("case1")
    wave = wave_parameters(2, 5, 7.1, 9.81)
    single = {"components": [[1, 0, wave["k_rad_m"], wave["omega_rad_s"], 0]]}
    regular = simulate(cfg, warmup=1, duration=1)
    directional = simulate(cfg, warmup=1, duration=1, directional_wave=single)
    for a, b in zip(regular["frames"], directional["frames"], strict=True):
        np.testing.assert_allclose(a["boom"], b["boom"], atol=0.001)
        assert a["screen_force_N"] == pytest.approx(b["screen_force_N"], abs=0.1)
        assert a["top_reaction_y_N"] == pytest.approx(b["top_reaction_y_N"], abs=0.1)


def test_rebased_motion_agrees_with_absolute_wave_phase_and_archived_loads():
    clip = json.loads((OUTPUT / "replay.json").read_text())
    full = realize(OUTPUT / "swan" / "d.spc", 356, clip["depth_m"], clip["seed"])
    start = round(clip["excerpt_start_s"] * FPS)
    frames = clip["frames"]
    assert len(frames) == CLIP * FPS + 1
    x = np.asarray(frames[0]["boom"])[:, 0]
    absolute = kinematics(full, x, clip["depth_m"], 1)
    local = kinematics(clip["wave"], x, clip["depth_m"], 1)
    rows = read_table(OUTPUT / "loads" / f"d-{clip['seed']}.csv")
    for i, frame in enumerate(frames):
        assert abs(float(rows[start + i]["t_s"]) - (start + i) / FPS) < 1e-6
        for leg in frame["lines"]:
            assert leg["tension_N"] == float(rows[start + i][leg["id"] + "_top_N"])
        if i % 12 == 0:
            _, y, z = np.asarray(frame["boom"]).T
            eta, u = absolute(y, (start + i) / FPS)
            np.testing.assert_allclose(local(y, i / FPS), (eta, u), atol=1e-10)
            np.testing.assert_allclose(eta, z, atol=0.001)
    peak = max(
        float(r[name + "_top_N"]) for r in rows for name in ("O1", "O2", "O3", "O4", "O5", "I1")
    )
    assert summary(clip)["sampled_peak_top_N"] == peak


def test_full_histories_have_no_missing_samples_or_mismatched_extremes():
    records = read_table(OUTPUT / "summary.csv")
    assert len(records) == len(STATES) * len(SEEDS)
    for run in records:
        key = run["case"].removeprefix("swan-")
        rows = read_table(OUTPUT / "loads" / f"{key}-{run['seed']}.csv")
        assert len(rows) == DURATION * FPS + 1
        assert all(abs(float(row["t_s"]) - n / FPS) < 1e-6 for n, row in enumerate(rows))
        for component in ("top", "anchor", "upper", "lower", "contact"):
            fields = [name for name in rows[0] if name.endswith(f"_{component}_N")]
            assert len(fields) == 6
            peak = max(float(r[k]) for r in rows for k in fields)
            assert peak == float(run["sampled_peak_" + component + "_N"])
