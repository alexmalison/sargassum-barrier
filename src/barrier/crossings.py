"""Reproduce both sampled weather settings around each reported reference crossing."""

import argparse
import csv
import json
import math
import re
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from . import freeboard, heave, limits, replay
from .history import ForceHistory
from .mooring import IDS
from .simulate import FPS, INTERVALS, case_config, simulate

OUTPUT = Path("reports/crossings")


@dataclass(frozen=True)
class Pair:
    path: str
    metric: str
    title: str
    vary: str
    reference: float
    above: dict
    below: dict

    @property
    def slug(self) -> str:
        return f"{self.metric}-{self.path}"


def _rows(directory: Path):
    with (directory / "brackets.csv").open(newline="") as source:
        for row in csv.DictReader(source):
            if not re.fullmatch(r"[A-Za-z0-9_]+", row["path"]):
                raise ValueError("Invalid bracket path")
            yield row


def pairs() -> list[Pair]:
    """Use the saved bracket endpoints, including the sign of reverse currents."""
    model = json.loads(limits.CONFIG.read_text())
    result = []
    for row in _rows(limits.OUTPUT):
        metric = row["reference"]
        if row["status"] != "bracketed" or metric not in {"anchor", "axial"}:
            continue
        path = row["path"]
        spec = model["paths"][path]
        level = float(row["level_N"])
        if level != model["references"][metric]["level_N"] or row["metric"] != f"{metric}_N":
            raise ValueError(f"{path}: reference changed, rebuild the load brackets")
        points = []
        for side in ("upper", "lower"):
            value = float(row[side])
            inputs = limits.path_inputs(model["base"], spec, value)
            points.append(dict(inputs=inputs, setting=value, expected=float(row[f"{side}_peak_N"])))
        result.append(Pair(path, metric, spec["title"], spec["vary"], level, *points))

    for row in _rows(freeboard.OUTPUT):
        path = row["path"]
        points = []
        for side in ("wet", "clear"):
            value = float(row[f"{side}_current_mps"])
            inputs = dict(freeboard.PATHS[path], current_mps=value)
            points.append(
                dict(inputs=inputs, setting=value, expected=float(row[f"{side}_freeboard_m"]))
            )
        title = {
            "no_waves": "Shoreward current without waves or wind",
            "one_metre": "Shoreward current with 1 m waves",
            "two_metres": "Shoreward current with 2 m waves",
            "sketch_two_metres": "2 m waves and 30 m mooring ropes",
            "heavy_blockage": "1 m waves and 60% blockage",
            "reverse": "Seaward current without waves or wind",
        }[path]
        result.append(Pair(path, "freeboard", title, "current_mps", 0.0, *points))
    if len({p.slug for p in result}) != len(result):
        raise ValueError("Duplicate crossing page")
    return result


def verify(pair: Pair, above: bool, value: float) -> None:
    expected = (pair.above if above else pair.below)["expected"]
    clearance = pair.metric == "freeboard"
    tolerance = 0.00000051 if clearance else 0.0051
    crossed = value <= pair.reference if clearance else value >= pair.reference
    if not math.isclose(value, expected, rel_tol=0, abs_tol=tolerance) or crossed != above:
        raise ValueError(f"{pair.slug}: full-rate result {value} disagrees with bracket {expected}")


def case_title(pair: Pair, above: bool) -> str:
    setting = (pair.above if above else pair.below)["setting"]
    if pair.metric == "freeboard":
        status = "First submerged" if above else "Last clear"
    else:
        status = "First crossing" if above else "Last below"
    unit = {
        "height_m": " m",
        "current_mps": " m/s",
        "wind_mps": " m/s",
        "period_s": " s",
        "scale": "×",
        "blocked_fraction": "%",
    }[pair.vary]
    if pair.vary == "blocked_fraction":
        setting *= 100
    return f"{status} · {setting:.8g}{unit}"


def run(pair: Pair, above: bool) -> dict:
    """Keep the numerical extremum and trace independent of the displayed frame rate."""
    point = pair.above if above else pair.below
    cfg = case_config("case1")
    cfg.update(point["inputs"])
    clearance = pair.metric == "freeboard"
    if clearance:
        cfg["heave"] = heave.reference()
        duration = freeboard.DURATION
    else:
        duration = max(10, math.ceil(2 * cfg["period_s"]))
    cfg.update(case="above" if above else "below", title=case_title(pair, above))
    substeps = int(limits.NUMERICS["substeps"])
    hz = FPS * substeps
    loads = ForceHistory(duration, hz)
    levels = np.full((duration * hz + 1, INTERVALS + 1), np.nan) if clearance else None
    with limits._quiet(), np.errstate(over="raise", invalid="raise"):
        data = simulate(
            cfg,
            duration=duration,
            history=loads,
            freeboard_trace=levels,
            substeps=substeps,
            warmup=int(limits.NUMERICS["warmup"]),
            max_line_step=limits.NUMERICS["max_line_step"],
        )

    if levels is not None:
        series = levels.min(axis=1)
        locations = levels.argmin(axis=1)
        index = int(series.argmin())
    elif pair.metric == "anchor":
        resultant = np.hypot(loads.anchor[:, :, 0], loads.anchor[:, :, 1])
        series = resultant.max(axis=1)
        locations = resultant.argmax(axis=1)
        index = int(series.argmax())
    else:
        series = loads.axial
        locations = loads.segment
        index = int(series.argmax())
    if not np.isfinite(series).all():
        raise ValueError(f"{pair.slug}: incomplete history")
    value = float(series[index])
    verify(pair, above, value)
    event = {
        "metric": pair.metric,
        "wave_flags": limits.wave_flags(cfg["height_m"], cfg["period_s"], data["depth_m"]),
        "title": pair.title,
        "reference": pair.reference,
        "setting": point["setting"],
        "hz": hz,
        "index": index,
        "value": value,
        "trace": series.round(7 if clearance else 3).tolist(),
        "locations": locations.tolist(),
    }
    if pair.metric == "anchor":
        event["line"] = IDS[locations[index]]
        event["horizontal_N"], event["vertical_N"] = loads.anchor[index, locations[index]].tolist()
    data["crossing"] = event
    return data


def record(pair: Pair, directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for above in (True, False):
        data = run(pair, above)
        path = directory / f"{data['case']}.json"
        path.write_text(json.dumps(data, allow_nan=False, separators=(",", ":")))
        print(f"{pair.slug} #{data['case']} verified at {data['crossing']['hz']} Hz", flush=True)


def render(pair: Pair, directory: Path) -> Path:
    return replay.render(directory, OUTPUT / f"{pair.slug}.html", linked=True)


def build(pair: Pair) -> Path:
    with TemporaryDirectory() as folder:
        directory = Path(folder)
        record(pair, directory)
        return render(pair, directory)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("slugs", nargs="*", help="Only these pages, e.g. anchor-current")
    parser.add_argument("--jobs", type=int, default=1)
    args = parser.parse_args()
    catalog = {p.slug: p for p in pairs()}
    if args.jobs < 1:
        parser.error("Use a positive worker count")
    if unknown := set(args.slugs) - catalog.keys():
        parser.error("Unknown crossing page: " + ", ".join(sorted(unknown)))
    chosen = [catalog[name] for name in dict.fromkeys(args.slugs or catalog)]
    if args.jobs == 1:
        for pair in chosen:
            print(build(pair), flush=True)
        return
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        for output in pool.map(build, chosen):
            print(output, flush=True)


if __name__ == "__main__":
    main()
