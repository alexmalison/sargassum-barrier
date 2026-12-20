"""Check sensitivity to record length and sample cadence with 30-minute realizations."""

import argparse
import csv
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from .bed import write_table
from .history import ForceHistory
from .irregular import DURATION, OUTPUT, SEEDS, setup
from .mooring import IDS
from .simulate import FPS, simulate

DESTINATION = Path("data/derived/longrun")
MULTIPLE = 10
SUBSTEPS = 10
HZ = SUBSTEPS * FPS


def fixed_point(wave: dict, count: int) -> np.ndarray:
    """Surface at the undisturbed midpoint, sampled throughout the run."""
    a, _, _, omega, phase = np.asarray(wave["components"]).T
    return np.concatenate(
        [
            np.cos(phase - np.arange(n, min(n + 1024, count))[:, None] / FPS * omega) @ a
            for n in range(0, count, 1024)
        ]
    )


def wave_statistics(eta: np.ndarray) -> dict:
    crossings = np.flatnonzero((eta[:-1] < 0) & (eta[1:] >= 0)) + 1
    heights = [np.ptp(eta[i:j]) for i, j in zip(crossings, crossings[1:])]
    return {
        "four_sigma_m": round(float(4 * np.std(eta)), 4),
        "upcrossing_waves": len(heights),
        "max_upcrossing_height_m": round(float(max(heights)), 4) if heights else None,
        "max_crest_m": round(float(np.max(eta)), 4),
        "min_trough_m": round(float(np.min(eta)), 4),
    }


def statistics(trace: np.ndarray, eta: np.ndarray, offset_s: int) -> dict:
    n, line = np.unravel_index(np.argmax(trace), trace.shape)
    return {
        "start_s": offset_s,
        "end_s": offset_s + (len(trace) - 1) // HZ,
        "line": IDS[line],
        "time_s": round(offset_s + int(n) / HZ, 6),
        "peak_240hz_N": round(float(trace[n, line]), 2),
        "peak_24hz_N": round(float(np.max(trace[::SUBSTEPS])), 2),
        **wave_statistics(eta[:-1]),
    }


def run(task: tuple[dict, int]) -> dict:
    info, seed = task
    cfg, wave = setup(info, seed)
    duration = DURATION * MULTIPLE
    history = ForceHistory(duration, HZ)
    trace = history.rope
    simulate(
        cfg,
        directional_wave=wave,
        duration=duration,
        history=history,
        save_frames=False,
        substeps=SUBSTEPS,
    )
    if not np.isfinite(trace).all():
        raise ValueError("Nonfinite tension")
    eta = fixed_point(wave, duration * FPS + 1)
    records = []
    components = []
    for t in range(0, duration, DURATION):
        measurements = statistics(
            trace[t * HZ : (t + DURATION) * HZ + 1], eta[t * FPS : (t + DURATION) * FPS + 1], t
        )
        records.append(measurements)
        components.append(history.peaks(slice(t * HZ, (t + DURATION) * HZ + 1)))
    base = {"state": info["state"], "seed": seed, "spectral_hs_m": float(info["integrated_hs_m"])}
    row = {**base, **statistics(trace, eta, 0)}
    path = DESTINATION / f"{info['state']}-{seed}"
    np.savez_compressed(
        path.with_suffix(".npz"),
        eta_m=eta.astype("f4"),
        **history.sample(FPS),
    )
    write_table(
        path.with_suffix(".components.csv"),
        [
            {**base, "start_s": r["start_s"], "end_s": r["end_s"], **c}
            for r, c in zip([row, *records], [history.peaks(), *components], strict=True)
        ],
    )
    write_table(path.with_suffix(".csv"), [row, *[{**base, **r} for r in records]])
    print("Completed", row, flush=True)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Keep completed cases after an interrupted run with identical inputs",
    )
    args = parser.parse_args()
    DESTINATION.mkdir(parents=True, exist_ok=True)
    with (OUTPUT / "spectra.csv").open() as f:
        states = {
            r["state"]: {**r, "midpoint_m": float(r["midpoint_m"]), "depth_m": float(r["depth_m"])}
            for r in csv.DictReader(f)
        }
    tasks = [(states[s], seed) for s in ("d", "a", "b", "c") for seed in SEEDS]
    pending = []
    for info, seed in tasks:
        path = DESTINATION / f"{info['state']}-{seed}"
        if not (
            args.resume
            and path.with_suffix(".csv").is_file()
            and path.with_suffix(".npz").is_file()
            and path.with_suffix(".components.csv").is_file()
        ):
            pending.append((info, seed))
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        list(pool.map(run, pending))
    rows = []
    for info, seed in tasks:
        with (DESTINATION / f"{info['state']}-{seed}.csv").open() as f:
            rows.append(next(csv.DictReader(f)))
    write_table(DESTINATION / "summary.csv", rows)


if __name__ == "__main__":
    main()
