"""Reproduce the strongest interval of each long run and save its full 3D motion."""

import argparse
import json
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from .irregular import CLIP, OUTPUT, SEEDS, rebase, setup
from .loads import read_csv
from .longrun import DESTINATION, HZ, SUBSTEPS
from .mooring import IDS
from .simulate import FPS, simulate
from .transect import STATES

PEAKS = Path("data/derived/peaks")


def window(peak_s: float, duration_s: int) -> range:
    if not 0 <= peak_s <= duration_s or duration_s < CLIP:
        raise ValueError("Invalid peak time or recording length")
    start = min(max(0, round((peak_s - CLIP / 2) * FPS)), (duration_s - CLIP) * FPS)
    return range(start, start + CLIP * FPS + 1)


def record(task: tuple[dict, int]) -> Path:
    info, seed = task
    state = info["state"]
    name = f"{state}-{seed}"
    row = read_csv(DESTINATION / f"{name}.csv")[0]
    peak_s = float(row["time_s"])
    duration = int(row["end_s"])
    frames = window(peak_s, duration)
    end = math.ceil(frames[-1] / FPS)
    cfg, wave = setup(info, seed)
    trace = np.full((end * HZ + 1, len(IDS)), np.nan)
    result = simulate(
        cfg,
        duration=end,
        directional_wave=wave,
        top_trace=trace,
        capture_frames=frames,
        substeps=SUBSTEPS,
    )
    peak = trace[round(peak_s * HZ), IDS.index(row["line"])]
    if abs(peak - float(row["peak_240hz_N"])) > 0.02:
        raise ValueError(f"{name}: reproduced peak does not match long run")
    with np.load(DESTINATION / f"{name}.npz", allow_pickle=False) as data:
        if tuple(data["line_ids"]) != IDS or int(data["fps"]) != FPS:
            raise ValueError("Long-run time base or line order differs")
        np.testing.assert_allclose(
            trace[::SUBSTEPS], data["top_N"][: end * FPS + 1], atol=0.012, rtol=0, equal_nan=False
        )
    clip = rebase(result, frames.start, duration)
    clip.update(
        title=f"Sea {state.upper()} · {seed} · 30 min peak",
        seed=seed,
        peak_240hz_N=float(row["peak_240hz_N"]),
        peak_240hz_line=row["line"],
        peak_240hz_time_s=peak_s,
    )
    path = PEAKS / f"{name}.json"
    path.write_text(json.dumps(clip, allow_nan=False, separators=(",", ":")) + "\n")
    print(f"Verified {path} · {peak:.2f} N at {peak_s:.4f} s", flush=True)
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--states", nargs="+", choices=STATES, default=list(STATES))
    args = parser.parse_args()
    PEAKS.mkdir(exist_ok=True, parents=True)
    info = {
        r["state"]: {**r, "midpoint_m": float(r["midpoint_m"]), "depth_m": float(r["depth_m"])}
        for r in read_csv(OUTPUT / "spectra.csv")
    }
    tasks = [(info[state], seed) for state in dict.fromkeys(args.states) for seed in SEEDS]
    tasks.sort(
        key=lambda pair: (
            -float(read_csv(DESTINATION / f"{pair[0]['state']}-{pair[1]}.csv")[0]["time_s"])
        )
    )
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        list(pool.map(record, tasks))


if __name__ == "__main__":
    main()
