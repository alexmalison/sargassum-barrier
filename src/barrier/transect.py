"""Optional 1-D SWAN wave transformation along the normal through the middle of the test reach.

Illustrative local boundary states only. Nothing here feeds the mooring model.
"""

import json
import math
import shutil
import subprocess
import tempfile
from pathlib import Path

from .bed import Bed, write_table

CASE = Path("data/derived/sim/case1.json")
DESTINATION = Path("data/derived/transect")
G = 9.81
# Shortest seaward run that still holds a few wavelengths of the longest state.
MIN_SEAWARD_M = 200.0
SPREADING_DEG = 20.0
# Round numbers chosen to span moderate to energetic seas. They come from no record.
STATES = {
    "a": {"hs_m": 1.0, "tp_s": 6.0},
    "b": {"hs_m": 2.0, "tp_s": 8.0},
    "c": {"hs_m": 3.0, "tp_s": 10.0},
    "d": {"hs_m": 2.0, "tp_s": 5.0},
}
BREAKING = "BREAKING CONSTANT 1.0 0.73"
RUNS: dict[str, dict] = {
    "flat": {"bottom": "flat.bot", "sinks": []},
    "shoal": {"bottom": "bed.bot", "sinks": []},
    "bed": {"bottom": "bed.bot", "sinks": [BREAKING, "FRICTION JONSWAP CONSTANT 0.038"]},
    "rough": {"bottom": "bed.bot", "sinks": [BREAKING, "FRICTION MADSEN 0.16"]},
}
COLUMNS = ("x_m", "depth_m", "hs_m", "rtp_s", "tm01_s", "dir_deg", "dspr_deg", "qb")


class CoverageError(ValueError):
    """The raster cannot support the experiment. `coverage` says why."""

    def __init__(self, coverage: dict):
        super().__init__(coverage["verdict"])
        self.coverage = coverage


def transect(bed: Bed, case: dict) -> tuple[list[dict], dict]:
    """Contiguous valid pixels along the reach normal, ordered from seaward to shoreward.

    Each sample takes the value of the pixel that contains it. Nothing is interpolated or filled.
    """
    reach = case["reach"]
    step = float(bed.transform.a)
    along = math.radians(reach["grid_bearing_deg"])
    seaward = math.radians(reach["seaward_grid_bearing_deg"])
    half = 2 * case["assumptions"]["spacing_m"]
    mx = reach["origin_utm16n_m"][0] + half * math.sin(along)
    my = reach["origin_utm16n_m"][1] + half * math.cos(along)

    def point(i: int) -> tuple[float, float]:
        return mx + i * step * math.sin(seaward), my + i * step * math.cos(seaward)

    def inside(i: int) -> bool:
        a, (x, y) = bed.transform, point(i)
        rows, cols = bed.z.shape
        return 0 <= (x - a.c) / a.a < cols and 0 <= (y - a.f) / a.e < rows

    def extent(sign: int) -> int:
        i = 0
        while bed.depth(*point(sign * (i + 1))) is not None:
            i += 1
        return i

    if bed.depth(mx, my) is None:
        n_sea = n_shore = 0
    else:
        n_sea, n_shore = extent(1), extent(-1)
    rows = []
    for i in range(n_sea, -n_shore - 1, -1):
        x, y = point(i)
        depth = bed.depth(x, y)
        if depth is not None:
            rows.append(
                {
                    "x_m": round((n_sea - i) * step, 3),
                    "seaward_offset_m": round(i * step, 3),
                    "easting_m": round(x, 3),
                    "northing_m": round(y, 3),
                    "depth_m": depth,
                }
            )

    def limit(i: int) -> str:
        return "NoData inside the raster" if inside(i) else "raster edge"

    coverage = {
        "raster": "data/site/arrecifesam-v4.tif",
        "reach_source": str(CASE),
        "midpoint_utm16n_m": [round(mx, 3), round(my, 3)],
        "seaward_grid_bearing_deg": reach["seaward_grid_bearing_deg"],
        "step_m": step,
        "samples": len(rows),
        "seaward_run_m": n_sea * step,
        "shoreward_run_m": n_shore * step,
        "seaward_limit": limit(n_sea + 1),
        "shoreward_limit": limit(-n_shore - 1),
        "boundary_depth_m": rows[0]["depth_m"] if rows else None,
        "midpoint_depth_m": bed.depth(mx, my),
        "shoreward_end_depth_m": rows[-1]["depth_m"] if rows else None,
        "min_seaward_run_m": MIN_SEAWARD_M,
    }
    coverage["adequate"] = coverage["seaward_run_m"] >= MIN_SEAWARD_M
    coverage["verdict"] = (
        f"Valid bed runs {coverage['seaward_run_m']:g} m seaward of the reach midpoint to "
        f"{coverage['seaward_limit']} and {coverage['shoreward_run_m']:g} m shoreward to "
        f"{coverage['shoreward_limit']}. "
        + (
            "The local run starts where contiguous coverage stops."
            if coverage["adequate"]
            else f"Shorter than the {MIN_SEAWARD_M:g} m needed seaward. No run attempted."
        )
    )
    if not coverage["adequate"]:
        raise CoverageError(coverage)
    return rows, coverage


def wavenumber(period: float, depth: float) -> float:
    omega2 = math.tau**2 / period**2
    k = omega2 / G / math.sqrt(math.tanh(omega2 * depth / G))
    for _ in range(20):
        t = math.tanh(k * depth)
        k -= (G * k * t - omega2) / (G * t + G * k * depth * (1 - t * t))
    return k


def group_speed(period: float, depth: float) -> float:
    kh = wavenumber(period, depth) * depth
    return math.tau / period / (kh / depth) * 0.5 * (1 + 2 * kh / math.sinh(2 * kh))


def deck(state: str, run: str, samples: int, step: float) -> str:
    """SWAN input. x runs shoreward from the boundary and direction 0 propagates along +x."""
    s, r = STATES[state], RUNS[run]
    n = samples - 1
    return "\n".join(
        [
            f"PROJECT 'hmb-transect' '{state}{run[0]}'",
            "$ Illustrative boundary state. Not a calibration and not a site load.",
            "SET LEVEL 0. CARTESIAN",
            "MODE STATIONARY ONEDIMENSIONAL",
            f"CGRID REGULAR 0. 0. 0. {n * step:g} 0. {n} 0 CIRCLE 72 0.05 1.0 31",
            f"INPGRID BOTTOM REGULAR 0. 0. 0. {n} 0 {step:g} {step:g}",
            f"READINP BOTTOM 1. '{r['bottom']}' 1 0 FREE",
            "BOUND SHAPE JONSWAP 3.3 PEAK DSPR DEGREES",
            f"BOUNDSPEC SIDE W CCW CONSTANT PAR {s['hs_m']:g} {s['tp_s']:g} 0. {SPREADING_DEG:g}",
            "GEN3",
            "OFF QUAD",
            "OFF WCAP",
            *(r["sinks"] or ["OFF BREAKING"]),
            f"TABLE 'COMPGRID' NOHEADER 'out.tbl' {' '.join(_SWAN_NAMES)}",
            "COMPUTE",
            "STOP",
            "",
        ]
    )


_SWAN_NAMES = ("XP", "DEPTH", "HSIGN", "RTP", "TM01", "DIR", "DSPR", "QB")


def bottom(depths: list[float]) -> str:
    return "".join(f"{d:.3f}\n" for d in depths)


def run_swan(
    text: str, depths: list[float], step: float, *, spectrum: Path | None = None
) -> list[dict]:
    """Run one deck in a scratch folder and return checked samples."""
    swan = shutil.which("swan")
    if swan is None:
        raise RuntimeError("swan is not on PATH. Use `direnv exec .`")
    name = next(r["bottom"] for r in RUNS.values() if f"'{r['bottom']}'" in text)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "INPUT").write_text(text)
        (work / name).write_text(bottom(depths))
        done = subprocess.run([swan], cwd=work, capture_output=True, text=True, timeout=300)
        log = (work / "PRINT").read_text() if (work / "PRINT").exists() else ""
        end = work / "norm_end"
        ok = done.returncode == 0 and end.exists() and "Normal end of run" in end.read_text()
        if not ok or (work / "Errfile").exists() or "rror" in log:
            raise RuntimeError(f"SWAN did not end normally\n{log[-2000:]}")
        if spectrum is not None:
            data = (work / "midpoint.spc").read_text().splitlines()
            spectrum.write_text("".join(line.rstrip() + "\n" for line in data))
        table = [
            [float(v) for v in line.split()]
            for line in (work / "out.tbl").read_text().split("\n")
            if line.strip()
        ]
    rows = [dict(zip(COLUMNS, values, strict=True)) for values in table]
    if len(rows) != len(depths):
        raise RuntimeError(f"Expected {len(depths)} samples from SWAN, found {len(rows)}")
    for i, (row, depth) in enumerate(zip(rows, depths, strict=True)):
        if abs(row["x_m"] - i * step) > 0.01 or abs(row["depth_m"] - depth) > 0.01:
            raise RuntimeError(f"SWAN sample {i} does not match the input bed")
        if not (all(math.isfinite(v) for v in row.values()) and row["hs_m"] > 0):
            raise RuntimeError(f"SWAN returned an invalid sample at x = {row['x_m']} m")
        if not (row["rtp_s"] > 0 and 0 <= row["qb"] <= 1):
            raise RuntimeError(f"SWAN returned an invalid sample at x = {row['x_m']} m")
    return rows


def experiment(samples: list[dict]) -> tuple[list[dict], list[dict]]:
    """Run every state on a flat bed at the boundary depth and on the sampled bed."""
    step = samples[1]["x_m"] - samples[0]["x_m"]
    bed = [s["depth_m"] for s in samples]
    flat = [bed[0]] * len(bed)
    barrier = next(i for i, s in enumerate(samples) if s["seaward_offset_m"] == 0)
    profiles, summary = [], []
    for state, forcing in STATES.items():
        tp = forcing["tp_s"]
        shoaling = math.sqrt(group_speed(tp, bed[0]) / group_speed(tp, bed[barrier]))
        for run, spec in RUNS.items():
            depths = flat if spec["bottom"] == "flat.bot" else bed
            rows = run_swan(deck(state, run, len(samples), step), depths, step)
            hs = [r["hs_m"] for r in rows]
            # QB is meaningless when breaking is off.
            qb = [r["qb"] if spec["sinks"] else 0.0 for r in rows]
            breaking = next((r["x_m"] for r, q in zip(rows, qb, strict=True) if q >= 0.01), None)
            summary.append(
                {
                    "state": state,
                    "run": run,
                    "boundary_hs_m": forcing["hs_m"],
                    "boundary_tp_s": tp,
                    "boundary_depth_m": depths[0],
                    "boundary_kh": round(wavenumber(tp, depths[0]) * depths[0], 3),
                    "swan_hs_at_boundary_m": round(hs[0], 4),
                    "barrier_depth_m": depths[barrier],
                    "swan_hs_at_barrier_m": round(hs[barrier], 4),
                    "barrier_over_boundary": round(hs[barrier] / hs[0], 4),
                    "linear_peak_shoaling": 1.0 if run == "flat" else round(shoaling, 4),
                    "qb_at_barrier": round(qb[barrier], 6) if spec["sinks"] else None,
                    "min_hs_ratio": round(min(hs) / hs[0], 4),
                    "max_hs_ratio": round(max(hs) / hs[0], 4),
                    "first_1pct_breaking_seaward_offset_m": None
                    if breaking is None
                    else samples[0]["seaward_offset_m"] - breaking,
                }
            )
            if spec["sinks"]:
                profiles += [
                    {"state": state, "run": run, "seaward_offset_m": s["seaward_offset_m"]}
                    | {k: round(v, 5) for k, v in r.items()}
                    for s, r in zip(samples, rows, strict=True)
                ]
    return profiles, summary


def readme(coverage: dict, summary: list[dict]) -> str:
    def cell(state: str, run: str, key: str) -> str:
        return str(next(r[key] for r in summary if r["state"] == state and r["run"] == run))

    table = "\n".join(
        f"| {k} | {s['hs_m']:g} | {s['tp_s']:g} | {cell(k, 'bed', 'boundary_kh')} | "
        f"{cell(k, 'flat', 'barrier_over_boundary')} | {cell(k, 'bed', 'linear_peak_shoaling')} | "
        f"{cell(k, 'shoal', 'barrier_over_boundary')} | "
        f"{cell(k, 'bed', 'barrier_over_boundary')} | {cell(k, 'rough', 'barrier_over_boundary')} | "
        f"{cell(k, 'bed', 'first_1pct_breaking_seaward_offset_m')} |"
        for k, s in STATES.items()
    )
    c = coverage
    return f"""# 1-D SWAN transect through the test reach

Generated by `direnv exec . python -m barrier.transect` with SWAN 41.51. Do not edit by hand.

This experiment tests how the mapped bed transforms an assumed sea state between the edge of contiguous satellite coverage and the barrier. It supplies no measured or calibrated conditions. The regular-wave replays run separately. An [irregular-wave experiment](../irregular/README.md) uses the midpoint spectra.

## Transect

The line passes through the midpoint of the 100 m reach in `{c["reach_source"]}` at UTM 16N {c["midpoint_utm16n_m"]} and follows its seaward normal, grid bearing {c["seaward_grid_bearing_deg"]}°. Samples are {c["step_m"]:g} m apart and take the value of the ArrecifeSAM pixel that contains them. Nothing is interpolated or filled.

{c["verdict"]}

- The boundary is {c["seaward_run_m"]:g} m seaward of the reach, depth {c["boundary_depth_m"]} m. Beyond it is {c["seaward_limit"]}. The cause of missing pixels is unknown.
- The reach midpoint has depth {c["midpoint_depth_m"]} m.
- The shoreward end is {c["shoreward_run_m"]:g} m landward of the reach, depth {c["shoreward_end_depth_m"]} m, then {c["shoreward_limit"]}.

The satellite transect does not extend continuously to the offshore weather grid. No offshore record is propagated through the gap. `boundary_kh` is below about 3 for every state, which means the boundary is already in intermediate depth and its sea state is a local assumption.

## Conventions

- `x_m` is distance from the boundary, positive shoreward. This is the SWAN x axis.
- `seaward_offset_m` is distance from the reach midpoint, positive seaward. The barrier is at 0.
- SWAN uses its Cartesian convention. Direction 0° propagates along +x, which is square onto the reach from grid bearing {c["seaward_grid_bearing_deg"]}°. Grid north differs slightly from true north.
- Depths are positive down from the raster zero. Its vertical reference is unspecified. Water level is 0 with no tide, surge or setup.

## Boundary states and physics

See the [SWAN User Manual](https://swanmodel.sourceforge.io/online_doc/swanuse/swanuse.html) for spectral boundary conditions and the breaking and friction commands.

JONSWAP spectrum with γ = 3.3, peak period Tp, mean direction 0° and one-sided directional standard deviation {SPREADING_DEG:g}°, uniform alongshore as 1-D mode implies. States A to C sample different heights and periods. State D puts the reported Case 1 pair of 2 m and 5 s at the local boundary as an illustrative spectrum. The Case 1 mooring replay instead uses a single regular wave directly at the barrier. Neither analysis establishes where the original pair was specified.

Stationary, 72 directions of 5°, 31 frequency intervals from 0.05 to 1 Hz. Wind, currents, quadruplets, whitecapping and triads are off.

| Run | Bed | Sinks |
|---|---|---|
| `flat` | Constant boundary depth | None. Hs must stay at the boundary value. |
| `shoal` | Sampled raster | None. Shoaling and refraction of the whole spectrum only. |
| `bed` | Sampled raster | Depth-induced breaking (α 1, γ 0.73) and JONSWAP friction 0.038 m²/s³, a sand friction example. |
| `rough` | Sampled raster | Same breaking and Madsen friction with roughness 0.16 m, an assumed rougher bed. Reef roughness has not been measured. |

## Result

Hs at the barrier divided by Hs at the boundary.

| State | Hs m | Tp s | Boundary kh | `flat` | Linear shoaling at Tp | `shoal` | `bed` | `rough` | First 1% breaking, seaward offset m |
|---|---|---|---|---|---|---|---|---|---|
{table}

Linear shoaling is the monochromatic, normally incident, lossless ratio for the peak period between the two depths. `shoal` sits below it because energy above the peak frequency and away from the mean direction shoals less. The gap between `shoal` and the runs with dissipation illustrates the effect of the chosen breaking and friction terms. A negative breaking offset lies landward of the barrier.

## Files

| File | Contents |
|---|---|
| `coverage.json` | Extent and limits of valid bed along the line. |
| `transect.csv` | Sample positions and depths. |
| `summary.csv` | One row per state and run. |
| `profiles.csv` | Hs, peak and mean period, mean direction, spreading and breaking fraction at every sample for `bed` and `rough`. |
| `swan/*.swn`, `swan/*.bot` | Input decks and bottom files. To rerun one by hand, copy a deck to `INPUT` beside the `.bot` files and run `swan`. |

## Limits

- This one-dimensional calculation omits alongshore variation, two-dimensional reef effects, diffraction, reflection and channels.
- Phase averaging omits individual waves. This run also omits infragravity motion and setup.
- Satellite depths are quantised to 0.1 m and have an uncertain observation date.
- Friction over the reef is unknown. The two friction runs illustrate sensitivity and do not bound the actual value.
- The barrier itself is absent from the wave model.
"""


def build(destination: Path = DESTINATION) -> dict:
    case = json.loads(CASE.read_text())
    destination.mkdir(parents=True, exist_ok=True)
    try:
        samples, coverage = transect(Bed(), case)
    except CoverageError as error:
        (destination / "coverage.json").write_text(json.dumps(error.coverage, indent=2) + "\n")
        raise
    profiles, summary = experiment(samples)
    (destination / "coverage.json").write_text(json.dumps(coverage, indent=2) + "\n")
    write_table(destination / "transect.csv", samples)
    write_table(destination / "profiles.csv", profiles)
    write_table(destination / "summary.csv", summary)
    (destination / "README.md").write_text(readme(coverage, summary))
    decks = destination / "swan"
    decks.mkdir(exist_ok=True)
    depths = [s["depth_m"] for s in samples]
    (decks / "bed.bot").write_text(bottom(depths))
    (decks / "flat.bot").write_text(bottom([depths[0]] * len(depths)))
    for state in STATES:
        for run in RUNS:
            text = deck(state, run, len(samples), coverage["step_m"])
            (decks / f"{state}-{run}.swn").write_text(text)
    return {"coverage": coverage, "summary": summary}


if __name__ == "__main__":
    result = build()
    print(result["coverage"]["verdict"])
    for row in result["summary"]:
        print(
            f"{row['state']} {row['run']:5} Hs {row['boundary_hs_m']:g} m Tp {row['boundary_tp_s']:g} s"
            f"  barrier/boundary {row['barrier_over_boundary']}"
        )
