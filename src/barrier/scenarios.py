"""Compare local regular-wave cases on the illustrative 100 m barrier reach."""

import argparse
import csv
import json
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager, nullcontext
from datetime import datetime
from itertools import repeat
from pathlib import Path
from tempfile import mkdtemp

import numpy as np

from .bed import write_table
from .mooring import IDS
from .replay import render
from .simulate import DURATION, FPS, case_config, simulate, summary

OUTPUT = Path("build/scenarios")
COLUMNS = ("name", "wave_height_m", "wave_period_s", "current_mps", "wind_mps", "blocked_fraction")
SUBSTEPS = 10
HZ = FPS * SUBSTEPS
DEFAULT_JOBS = min(4, os.cpu_count() or 1)


def read_cases(path: Path) -> list[dict]:
    """Read the entire file before starting any simulations."""
    cases = []
    names = set()
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        header = [s.strip() for s in next(reader, [])]
        if sorted(header) != sorted(COLUMNS):
            raise ValueError("Expected exactly these columns: " + ",".join(COLUMNS))
        for cells in reader:
            if not cells:
                continue
            where = f"CSV line {reader.line_num}"
            if len(cells) != len(header):
                raise ValueError(f"{where}: expected {len(header)} cells")
            row = dict(zip(header, (s.strip() for s in cells), strict=True))
            name = row["name"]
            if not name or not name[0].isalnum() or not name.isprintable():
                raise ValueError(f"{where}: use a printable name starting with a letter or digit")
            if name.casefold() in names:
                raise ValueError(f"{where}: duplicate scenario name")
            names.add(name.casefold())
            values = {}
            for key in COLUMNS[1:]:
                try:
                    value = float(row[key])
                except ValueError:
                    raise ValueError(f"{where}: expected a number in {key}") from None
                if not math.isfinite(value):
                    raise ValueError(f"{where}: {key} must be finite")
                values[key] = value
            if values["wave_height_m"] < 0:
                raise ValueError(f"{where}: wave_height_m must be nonnegative")
            if values["wave_period_s"] <= 0:
                raise ValueError(f"{where}: wave_period_s must be positive")
            if not 0 <= values["blocked_fraction"] <= 1:
                raise ValueError(f"{where}: blocked_fraction must be between 0 and 1")
            cases.append({"name": name, **values})
    if not cases:
        raise ValueError("Add at least one scenario below the header")
    return cases


@contextmanager
def _solver_log(path: Path):
    # MoorDyn writes initialization diagnostics directly to the native stdout descriptor.
    sys.stdout.flush()
    with path.open("x") as log:
        saved = os.dup(1)
        try:
            os.dup2(log.fileno(), 1)
            yield
        finally:
            os.dup2(saved, 1)
            os.close(saved)


def _run_one(case: dict, target: Path, duration: int = DURATION) -> dict:
    cfg = case_config("case1")
    cfg.update(
        case=target.stem,
        title=case["name"],
        height_m=case["wave_height_m"],
        period_s=case["wave_period_s"],
        current_mps=case["current_mps"],
        wind_mps=case["wind_mps"],
        blocked_fraction=case["blocked_fraction"],
    )
    trace = np.full((duration * HZ + 1, len(IDS)), np.nan)
    with _solver_log(target.with_suffix(".log")), np.errstate(over="raise", invalid="raise"):
        result = simulate(cfg, duration=duration, substeps=SUBSTEPS, top_trace=trace)
    if not np.isfinite(trace).all() or np.any(trace < 0):
        raise ArithmeticError("Invalid or incomplete tension history")
    step, index = np.unravel_index(np.argmax(trace), trace.shape)
    sampled = summary(result)
    result["top_trace"] = {"hz": HZ, "line_ids": IDS, "tension_N": trace.tolist()}
    target.write_text(json.dumps(result, allow_nan=False, separators=(",", ":")) + "\n")
    return {
        "case": result["case"],
        **case,
        "depth_m": result["depth_m"],
        "warmup_s": result["numerics"]["warmup_s"],
        "record_s": duration,
        "peak_top_240hz_N": float(trace[step, index]),
        "peak_top_240hz_line": IDS[index],
        "peak_top_240hz_time_s": int(step) / HZ,
        "peak_top_24hz_N": sampled["sampled_peak_top_N"],
        "peak_top_24hz_line": sampled["line"],
        "peak_top_24hz_time_s": sampled["time_s"],
        "peak_anchor_24hz_N": sampled["sampled_peak_anchor_N"],
        "peak_upper_bridle_24hz_N": sampled["sampled_peak_upper_N"],
        "peak_lower_bridle_24hz_N": sampled["sampled_peak_lower_N"],
        "peak_net_axial_24hz_N": sampled["sampled_peak_net_axial_N"],
        "max_surge_24hz_m": sampled["max_surge_m"],
    }


def run(path: Path, jobs: int = DEFAULT_JOBS, duration: int = DURATION) -> Path:
    if duration < 1:
        raise ValueError("--duration must be a positive number of whole seconds")
    if jobs < 1:
        raise ValueError("--jobs must be positive")
    cases = read_cases(path)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    folder = Path(mkdtemp(prefix=datetime.now().strftime("%Y%m%d-%H%M%S-"), dir=OUTPUT))
    data = folder / "cases"
    data.mkdir()
    print(f"Simulation files in {data}", flush=True)
    rows = []
    width = max(3, len(str(len(cases))))
    files = [data / f"case-{i:0{width}d}.json" for i in range(1, len(cases) + 1)]
    workers = min(jobs, len(cases))
    print(
        f"Running {len(cases)} cases with {workers} workers. Uncalibrated 100 m reach.", flush=True
    )
    with ProcessPoolExecutor(workers) if workers > 1 else nullcontext() as pool:
        results = (
            pool.map(_run_one, cases, files, repeat(duration))
            if pool
            else map(_run_one, cases, files, repeat(duration))
        )
        for i, case in enumerate(cases, 1):
            try:
                row = next(results)
            except (ArithmeticError, ValueError, RuntimeError) as error:
                raise ValueError(f"Scenario {i} ({case['name']}) failed: {error}") from error
            rows.append(row)
            print(
                f"[{i}/{len(cases)}] {case['name']} · maximum top tension over {duration} s "
                f"at {HZ} Hz · {row['peak_top_240hz_line']} "
                f"{row['peak_top_240hz_N'] / 1000:.3f} kN at {row['peak_top_240hz_time_s']:.3f} s",
                flush=True,
            )
    write_table(folder / "summary.csv", rows)
    render(data, folder / "replay.html")
    return folder


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, help="Scenario CSV, e.g. data/examples/weather-cases.csv")
    parser.add_argument(
        "--jobs", type=int, default=DEFAULT_JOBS, help="Parallel cases (default up to four)"
    )
    parser.add_argument(
        "--duration",
        type=int,
        default=DURATION,
        help="Seconds to record after warm-up for each case (default 10)",
    )
    args = parser.parse_args()
    try:
        folder = run(args.csv, args.jobs, args.duration)
    except (ValueError, csv.Error, OSError) as error:
        parser.exit(1, f"{error}\n")
    print(folder / "summary.csv")
    print(folder / "replay.html")


if __name__ == "__main__":
    main()
