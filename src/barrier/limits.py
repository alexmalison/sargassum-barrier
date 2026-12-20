"""Locate where simulated peaks first reach adjustable reference levels along weather paths.

The levels in data/limits.json are hypothetical comparison values. A crossing is a model
result conditional on the illustrative reach, its assumptions and the chosen path.
"""

import argparse
import csv
import hashlib
import json
import math
import multiprocessing
import os
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from pathlib import Path

CONFIG = Path("data/limits.json")
OUTPUT = Path("data/derived/limits")
INPUTS = ("height_m", "period_s", "current_mps", "wind_mps", "blocked_fraction")
NUMERICS = {"warmup": 80, "substeps": 10, "max_line_step": 0.00026}
MODEL_FILES = (
    "src/barrier/simulate.py",
    "src/barrier/bridle.py",
    "src/barrier/mooring.py",
    "src/barrier/history.py",
    "src/barrier/spectrum.py",
    "src/barrier/bed.py",
    "src/barrier/survey.py",
    "data/illustrative-reach.json",
    "data/barrier-inputs.json",
    "data/site/arrecifesam-v4.tif",
    "data/site/hmb-anchors-april-2026.kml",
)
# Relative fall in a peak, between successive points along a path, reported as nonmonotone.
DROP = 0.01


def model_hash() -> str:
    digest = hashlib.sha256()
    for name in MODEL_FILES:
        digest.update(Path(name).read_bytes())
    return digest.hexdigest()[:12]


def path_inputs(base: dict, path: dict, value: float) -> dict:
    """Inputs at one point along a path. Combined paths scale height, current and wind."""
    point = {**base, **path.get("set", {})}
    if path["vary"] == "scale":
        point["height_m"] *= value
        point["current_mps"] *= value
        point["wind_mps"] *= value
        point["period_s"] *= math.sqrt(value)
    else:
        point[path["vary"]] = value
    return {k: round(float(point[k]), 6) for k in INPUTS}


def key(inputs: dict, numerics: dict) -> tuple:
    return tuple(round(float(inputs[k]), 6) for k in INPUTS) + tuple(
        float(numerics[k]) for k in NUMERICS
    )


def wave_flags(height: float, period: float, depth: float) -> dict:
    """Regime indicators for a single regular wave. Linear kinematics are applied regardless."""
    from .simulate import wave_parameters

    k = wave_parameters(height, period, depth, 9.81)["k_rad_m"]
    length = math.tau / k
    # Miche's limiting steepness in finite depth and the McCowan solitary-wave ratio.
    limit = min(0.142 * length * math.tanh(k * depth), 0.78 * depth)
    return {
        "wavelength_m": round(length, 3),
        "steepness": round(height / length, 4),
        "height_to_depth": round(height / depth, 4),
        "breaking_height_m": round(limit, 3),
        "ursell": round(height * length**2 / depth**3, 2),
        "beyond_breaking": height >= limit,
    }


def refresh(row: dict) -> dict:
    if row["status"] == "ok":
        row.update(wave_flags(row["height_m"], row["period_s"], row["depth_m"]))
    return row


@contextmanager
def _quiet():
    # MoorDyn writes initialization diagnostics to the native stdout descriptor.
    with open(os.devnull, "w") as sink:
        saved = os.dup(1)
        try:
            os.dup2(sink.fileno(), 1)
            yield
        finally:
            os.dup2(saved, 1)
            os.close(saved)


def evaluate(task: tuple[dict, dict]) -> dict:
    import numpy as np

    from .history import ForceHistory
    from .simulate import FPS, case_config, simulate

    inputs, numerics = task
    cfg = case_config("case1")
    cfg.update(case="limits", **inputs)
    duration = max(10, math.ceil(2 * inputs["period_s"]))
    hz = FPS * numerics["substeps"]
    history = ForceHistory(duration, hz)
    row = {**inputs, **numerics, "duration_s": duration}
    try:
        with _quiet(), np.errstate(over="raise", invalid="raise"):
            result = simulate(
                cfg,
                warmup=numerics["warmup"],
                substeps=numerics["substeps"],
                max_line_step=numerics["max_line_step"],
                duration=duration,
                history=history,
                capture_frames=range(0, duration * FPS + 1, 2),
            )
    except (ArithmeticError, FloatingPointError, ValueError) as error:
        return {**row, "status": f"failed: {type(error).__name__}: {error}"}
    frames = result["frames"]
    immersion = [leg["immersed_fraction"] for f in frames for leg in f["lines"]]
    peaks = history.peaks()
    return {
        **row,
        "status": "ok",
        "depth_m": result["depth_m"],
        **wave_flags(inputs["height_m"], inputs["period_s"], result["depth_m"]),
        **peaks,
        "anchor_uplift_present": peaks["anchor_uplift_N"] > 0,
        "max_surge_12hz_m": max(f["max_surge_m"] for f in frames),
        "max_immersion_12hz": max(immersion),
        "min_immersion_12hz": min(immersion),
    }


def _initialize():
    os.nice(10)


def run_batch(tasks: list[tuple[dict, dict]], cache: dict, jobs: int, version: str) -> None:
    pending = {}
    for inputs, numerics in tasks:
        pending.setdefault(key(inputs, numerics), (inputs, numerics))
    pending = {k: t for k, t in pending.items() if k not in cache}
    if not pending:
        return
    print(f"Evaluating {len(pending)} points with {jobs} workers", flush=True)
    os.environ["OPENBLAS_NUM_THREADS"] = "1"
    context = multiprocessing.get_context("spawn")
    with ProcessPoolExecutor(jobs, mp_context=context, initializer=_initialize) as pool:
        for k, row in zip(pending, pool.map(evaluate, pending.values()), strict=True):
            row["model"] = version
            cache[k] = refresh(row)
            summary = {n: row.get(n) for n in ("anchor_N", "axial_N")}
            print(row["status"], {i: row[i] for i in INPUTS}, summary, flush=True)
    save(cache)


def save(cache: dict) -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    write_csv(OUTPUT / "evaluations.csv", sorted(cache.values(), key=lambda r: key(r, r)))


def crossing(points: list[tuple[float, float]], level: float) -> dict:
    """First crossing along ordered (path value, peak) pairs, with monotonicity checks.

    Points must already be in path order, least to most severe.
    """
    values = [p for _, p in points]
    above = [v >= level for v in values]
    drops = [
        (points[i][0], points[i + 1][0])
        for i in range(len(values) - 1)
        if values[i + 1] < values[i] * (1 - DROP)
    ]
    changes = sum(above[i] != above[i + 1] for i in range(len(above) - 1))
    row = {
        "points": len(points),
        "nonmonotone_steps": ";".join(f"{a:g}>{b:g}" for a, b in drops),
        "level_changes": changes,
        "max_peak_N": max(values),
        "max_ratio": round(max(values) / level, 4),
    }
    if not any(above):
        return {
            **row,
            "status": "not reached",
            "lower": points[-1][0],
            "upper": None,
            "lower_peak_N": values[-1],
            "upper_peak_N": None,
        }
    i = above.index(True)
    if i == 0:
        return {
            **row,
            "status": "reached at first point",
            "lower": None,
            "upper": points[0][0],
            "lower_peak_N": None,
            "upper_peak_N": values[0],
        }
    return {
        **row,
        "status": "bracketed",
        "lower": points[i - 1][0],
        "upper": points[i][0],
        "lower_peak_N": values[i - 1],
        "upper_peak_N": values[i],
    }


def path_points(cfg: dict, name: str, cache: dict, extra: list[float]) -> list[tuple]:
    """Evaluated (value, row) pairs along a path, ordered from least to most severe."""
    path = cfg["paths"][name]
    values = sorted(set(path["values"]) | set(extra))
    if path["values"][0] > path["values"][-1]:
        values.reverse()
    rows = []
    for value in values:
        row = cache.get(key(path_inputs(cfg["base"], path, value), NUMERICS))
        if row is None or row["status"] != "ok":
            raise ValueError(f"Missing or failed simulation on {name} at {value}")
        rows.append((value, row))
    return rows


def search(cfg: dict, cache: dict, jobs: int, version: str) -> tuple[dict, list[dict]]:
    base, paths, refs = cfg["base"], cfg["paths"], cfg["references"]
    tasks = [
        (path_inputs(base, path, v), dict(NUMERICS))
        for path in paths.values()
        for v in path["values"]
    ]
    run_batch(tasks, cache, jobs, version)
    extra = {name: [] for name in paths}
    for _ in range(cfg["refine_steps"]):
        tasks = []
        for name, path in paths.items():
            points = path_points(cfg, name, cache, extra[name])
            for ref in refs.values():
                found = crossing([(v, r[ref["metric"]]) for v, r in points], ref["level_N"])
                if found["status"] == "bracketed":
                    middle = round((found["lower"] + found["upper"]) / 2, 6)
                    extra[name].append(middle)
                    tasks.append((path_inputs(base, path, middle), dict(NUMERICS)))
        if not tasks:
            break
        run_batch(tasks, cache, jobs, version)
    brackets = []
    for name, path in paths.items():
        points = path_points(cfg, name, cache, extra[name])
        for ref_name, ref in refs.items():
            found = crossing([(v, r[ref["metric"]]) for v, r in points], ref["level_N"])
            upper = next((r for v, r in points if v == found["upper"]), None)
            brackets.append(
                {
                    "path": name,
                    "vary": path["vary"],
                    "reference": ref_name,
                    "metric": ref["metric"],
                    "level_N": ref["level_N"],
                    **found,
                    **{f"upper_{k}": upper[k] if upper else None for k in INPUTS},
                    "upper_line": upper.get(f"{ref['metric'][:-2]}_line") if upper else None,
                    "upper_horizontal_N": upper["horizontal_at_anchor_peak_N"]
                    if upper and ref_name == "anchor"
                    else None,
                    "upper_vertical_N": upper["vertical_at_anchor_peak_N"]
                    if upper and ref_name == "anchor"
                    else None,
                    **{
                        f"upper_{k}": upper[k] if upper else None
                        for k in (
                            "breaking_height_m",
                            "beyond_breaking",
                            "ursell",
                            "max_surge_12hz_m",
                            "max_immersion_12hz",
                        )
                    },
                }
            )
    return extra, brackets


def level_scan(cfg: dict, cache: dict, extra: dict) -> list[dict]:
    """Unrefined first-crossing brackets at alternative levels, from existing evaluations."""
    rows = []
    for ref_name, ref in cfg["references"].items():
        for level in ref.get("scan_levels_N", []):
            for name in cfg["paths"]:
                points = path_points(cfg, name, cache, extra[name])
                found = crossing([(v, r[ref["metric"]]) for v, r in points], level)
                rows.append(
                    {
                        "reference": ref_name,
                        "metric": ref["metric"],
                        "level_N": level,
                        "path": name,
                        **{k: found[k] for k in ("status", "lower", "upper", "max_ratio")},
                    }
                )
    return rows


def minimal_set(rows: list[dict], metric: str, level: float) -> list[dict]:
    """Crossing points not dominated by a milder crossing with the same current sign.

    Milder means no larger in height, period, wind, blocked fraction and current magnitude.
    Treating a longer period as more severe follows the tested period path, not physics.
    """
    hits = [r for r in rows if r["status"] == "ok" and r[metric] >= level]

    def milder(a: dict, b: dict) -> bool:
        if (a["current_mps"] < 0) != (b["current_mps"] < 0):
            return False
        pairs = [
            (a["height_m"], b["height_m"]),
            (a["period_s"], b["period_s"]),
            (a["wind_mps"], b["wind_mps"]),
            (a["blocked_fraction"], b["blocked_fraction"]),
            (abs(a["current_mps"]), abs(b["current_mps"])),
        ]
        return all(x <= y for x, y in pairs) and any(x < y for x, y in pairs)

    return [r for r in hits if not any(milder(o, r) for o in hits)]


def numerics_check(
    cfg: dict, brackets: list[dict], cache: dict, jobs: int, version: str
) -> list[dict]:
    """Repeat both endpoints of selected brackets with finer time steps and longer settling."""
    check = cfg["numerics_check"]
    wanted = [(c["path"], c["reference"]) for c in check["brackets"]]
    chosen = [
        b for b in brackets if b["status"] == "bracketed" and (b["path"], b["reference"]) in wanted
    ]
    variants = {"default": {}, **check["runs"]}
    tasks = [
        (path_inputs(cfg["base"], cfg["paths"][b["path"]], b[side]), {**NUMERICS, **variant})
        for b in chosen
        for variant in variants.values()
        for side in ("lower", "upper")
    ]
    run_batch(tasks, cache, jobs, version)
    rows = []
    for b in chosen:
        for label, variant in variants.items():
            numerics = {**NUMERICS, **variant}
            for side in ("lower", "upper"):
                inputs = path_inputs(cfg["base"], cfg["paths"][b["path"]], b[side])
                row = cache[key(inputs, numerics)]
                rows.append(
                    {
                        "path": b["path"],
                        "reference": b["reference"],
                        "level_N": b["level_N"],
                        "variant": label,
                        "endpoint": side,
                        "value": b[side],
                        **numerics,
                        "status": row["status"],
                        "peak_N": row.get(b["metric"]),
                        "line": row.get(f"{b['metric'][:-2]}_line"),
                        "reaches_level": row.get(b["metric"], 0) >= b["level_N"],
                    }
                )
    return rows


def write_csv(target: Path, rows: list[dict]) -> None:
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with target.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _parse(value: str):
    if value in ("", "None"):
        return None
    if value in ("True", "False"):
        return value == "True"
    try:
        number = float(value)
    except ValueError:
        return value
    return int(number) if number.is_integer() and "." not in value and "e" not in value else number


def read_cache(version: str) -> dict:
    target = OUTPUT / "evaluations.csv"
    if not target.exists():
        return {}
    cache = {}
    with target.open() as stream:
        for raw in csv.DictReader(stream):
            row = {k: _parse(v) for k, v in raw.items() if v != ""}
            if row.get("model") == version and row.get("status") == "ok":
                cache[key(row, row)] = refresh(row)
    return cache


def memberships(cfg: dict, extra: dict) -> dict:
    found = {}
    for name, path in cfg["paths"].items():
        for value in [*path["values"], *extra.get(name, [])]:
            role = "grid" if value in path["values"] else "refine"
            k = key(path_inputs(cfg["base"], path, value), NUMERICS)
            found.setdefault(k, []).append(f"{name}={value:.12g}:{role}")
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--config", type=Path, default=CONFIG)
    parser.add_argument(
        "--level",
        action="append",
        default=[],
        metavar="REFERENCE=NEWTONS",
        help="Override a reference level, e.g. anchor=40000. Refines only the new brackets.",
    )
    args = parser.parse_args()
    cfg = json.loads(args.config.read_text())
    for item in args.level:
        name, _, value = item.partition("=")
        if name not in cfg["references"]:
            parser.error(f"Unknown reference {name!r}")
        try:
            cfg["references"][name]["level_N"] = float(value)
        except ValueError:
            parser.error("Expected REFERENCE=NEWTONS")
    if args.jobs < 1:
        parser.error("Use a positive worker count")
    for ref in cfg["references"].values():
        if any(
            not math.isfinite(v) or v <= 0 for v in [ref["level_N"], *ref.get("scan_levels_N", [])]
        ):
            parser.error("Comparison levels must be finite and positive")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    version = model_hash()
    cache = read_cache(version)
    extra, brackets = search(cfg, cache, args.jobs, version)
    checks = numerics_check(cfg, brackets, cache, args.jobs, version)
    where = memberships(cfg, extra)
    evaluations = sorted(cache.values(), key=lambda r: key(r, r))
    for row in evaluations:
        row["paths"] = ";".join(where.get(key(row, row), []))
    write_csv(OUTPUT / "evaluations.csv", evaluations)
    write_csv(OUTPUT / "brackets.csv", brackets)
    write_csv(OUTPUT / "numerics.csv", checks)
    write_csv(OUTPUT / "levels.csv", level_scan(cfg, cache, extra))
    minimal = [
        {
            "reference": name,
            "level_N": ref["level_N"],
            **{k: r[k] for k in INPUTS},
            "peak_N": r[ref["metric"]],
            "line": r.get(f"{ref['metric'][:-2]}_line"),
            "beyond_breaking": r["beyond_breaking"],
            "ursell": r["ursell"],
            "paths": r["paths"],
        }
        for name, ref in cfg["references"].items()
        for r in minimal_set(
            [r for r in evaluations if r["paths"]],
            ref["metric"],
            ref["level_N"],
        )
    ]
    write_csv(OUTPUT / "minimal.csv", minimal)
    for b in brackets:
        print(b["path"], b["reference"], b["status"], b["lower"], b["upper"], b["max_ratio"])


if __name__ == "__main__":
    main()
