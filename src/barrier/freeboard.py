"""Screen for temporary loss of freeboard under a deliberately uncertain heave model."""

import argparse
import csv
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from .bed import write_table
from .heave import reference, submerged_length
from .history import ForceHistory
from .simulate import FPS, case_config, simulate

OUTPUT = Path("data/derived/freeboard")
PATHS = {
    "no_waves": {"height_m": 0.0, "wind_mps": 0.0},
    "one_metre": {"height_m": 1.0},
    "two_metres": {"height_m": 2.0},
    "sketch_two_metres": {"height_m": 2.0, "rope_m": 30.0},
    "heavy_blockage": {"height_m": 1.0, "blocked_fraction": 0.6},
    "reverse": {"height_m": 0.0, "wind_mps": 0.0},
}
DURATION = 10


def rows() -> list[dict]:
    scenarios = []
    for name, params in PATHS.items():
        for current in (
            [0, 0.25, 0.5, 0.75, 1.0, 1.25]
            if name == "reverse"
            else [0, 0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0]
        ):
            scenarios.append(
                {"path": name, "current_mps": -current if name == "reverse" else current, **params}
            )
    return [
        {"path": "case1"},
        {"path": "fine_time", "substeps": 20, "max_line_step": 0.00013},
        {"path": "longer_settle", "warmup": 120},
        {"path": "fine_mesh", "substeps": 20, "intervals": 200},
        {"path": "light_weather", "case": "calm"},
        {"path": "low_volume", "float_volume_m3_m": 0.015},
        {"path": "high_volume", "float_volume_m3_m": 0.030},
        {"path": "low_damping", "damping_Ns_m2": 60.0},
        {"path": "high_damping", "damping_Ns_m2": 240.0},
        {"path": "low_inertia", "inertia_kg_m": 15.0},
        {"path": "high_inertia", "inertia_kg_m": 60.0},
        {"path": "clean_mesh", "case": "clean"},
        {"path": "sketch_30m", "rope_m": 30.0},
        {"path": "short_bridle", "length_m": 1.1},
        {"path": "long_bridle", "length_m": 1.55},
        {"path": "short_stem", "eye_below_center_m": 0.25},
        {"path": "long_stem", "eye_below_center_m": 0.55},
        *scenarios,
    ]


def run(spec: dict) -> dict:
    name = spec["path"]
    cfg = case_config(spec.get("case", "case1"))
    cfg.update(heave=reference())
    for key in ("height_m", "current_mps", "wind_mps", "blocked_fraction", "rope_m"):
        if key in spec:
            cfg[key] = spec[key]
    for key in ("float_volume_m3_m", "damping_Ns_m2", "inertia_kg_m"):
        if key in spec:
            cfg["heave"][key] = spec[key]
    for key in ("length_m", "eye_below_center_m"):
        if key in spec:
            cfg["bridle"][key] = spec[key]
    cfg.update(case="heave-" + name, title="Case 1 · Free heave" if name == "case1" else name)
    substeps = spec.get("substeps", 10)
    intervals = spec.get("intervals", 100)
    warmup = spec.get("warmup", 80)
    hz = FPS * substeps
    dx = 4 * cfg["spacing_m"] / intervals
    history = ForceHistory(DURATION, hz)
    freeboard = np.full((DURATION * hz + 1, intervals + 1), np.nan)
    result = simulate(
        cfg,
        history=history,
        substeps=substeps,
        intervals=intervals,
        warmup=warmup,
        max_line_step=spec.get("max_line_step", 0.00026),
        freeboard_trace=freeboard,
        save_frames=name == "case1",
        duration=DURATION,
    )
    if not np.isfinite(freeboard).all():
        raise ArithmeticError("Incomplete freeboard history")
    lengths = submerged_length(freeboard, dx)
    i, j = np.unravel_index(freeboard.argmin(), freeboard.shape)
    peaks = history.peaks()
    row = {
        "path": name,
        **{
            k: cfg[k]
            for k in (
                "height_m",
                "period_s",
                "wind_mps",
                "current_mps",
                "blocked_fraction",
                "rope_m",
            )
        },
        **{k: v for k, v in cfg["heave"].items() if k != "description"},
        "bridle_m": cfg["bridle"]["length_m"],
        "eye_below_center_m": cfg["bridle"]["eye_below_center_m"],
        "eye_above_center_m": cfg["bridle"]["eye_above_center_m"],
        "dx_m": dx,
        "coupling_hz": hz,
        "warmup_s": warmup,
        "min_freeboard_m": round(float(freeboard[i, j]), 6),
        "minimum_x_m": float(j * dx),
        "minimum_time_s": round(float(i / hz), 6),
        "submerged_length_max_m": round(float(lengths.max()), 4),
        "any_submerged_fraction": round(float(np.mean(lengths[:-1] > 0)), 6),
        "submerged_length_mean_m": round(float(lengths[:-1].mean()), 4),
        **peaks,
    }
    if name == "case1":
        (OUTPUT / "case1.json").write_text(
            json.dumps(result, separators=(",", ":"), allow_nan=False) + "\n"
        )
        np.savez_compressed(
            OUTPUT / "case1.npz", freeboard_m=freeboard.astype("f4"), **history.sample(hz)
        )
    print(name, cfg["current_mps"], row["min_freeboard_m"], row["anchor_N"], flush=True)
    return row


def brackets(records: list[dict]) -> list[tuple[dict, dict]]:
    """First observed transition when ordered by increasing current magnitude."""
    pairs = []
    for name in PATHS:
        path = sorted(
            [r for r in records if r["path"] == name], key=lambda r: abs(float(r["current_mps"]))
        )
        for a, b in zip(path, path[1:]):
            if float(a["min_freeboard_m"]) > 0 >= float(b["min_freeboard_m"]):
                pairs.append((a, b))
                break
    return pairs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--refinements", type=int, default=3)
    parser.add_argument(
        "--resume", action="store_true", help="Reuse rows only with unchanged inputs"
    )
    args = parser.parse_args()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    samples = OUTPUT / "sweep.csv"
    if args.jobs < 1 or args.refinements < 0:
        raise ValueError("Use positive jobs and nonnegative refinements")
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        if args.resume:
            with samples.open() as f:
                data = list(csv.DictReader(f))
        else:
            data = list(pool.map(run, rows()))
            write_table(samples, data)
        for _ in range(args.refinements):
            extra = []
            for a, b in brackets(data):
                u = (float(a["current_mps"]) + float(b["current_mps"])) / 2
                extra.append({"path": a["path"], "current_mps": u, **PATHS[a["path"]]})
            data.extend(pool.map(run, extra))
            write_table(samples, data)
    bounds = [
        {
            "path": a["path"],
            "clear_current_mps": a["current_mps"],
            "clear_freeboard_m": a["min_freeboard_m"],
            "wet_current_mps": b["current_mps"],
            "wet_freeboard_m": b["min_freeboard_m"],
            "anchor_peak_N": b["anchor_N"],
            "axial_peak_N": b["axial_N"],
        }
        for a, b in brackets(data)
    ]
    if bounds:
        write_table(OUTPUT / "brackets.csv", bounds)
    else:
        (OUTPUT / "brackets.csv").unlink(missing_ok=True)


if __name__ == "__main__":
    main()
