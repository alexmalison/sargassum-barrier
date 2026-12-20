"""Bundle the SWAN transect, midpoint spectra and available mooring results for offline use."""

import csv
import json
import math
from pathlib import Path

TRANSECT = Path("data/derived/transect")
IRREGULAR = Path("data/derived/irregular")
REPORT = Path("reports/waves.html")
STATES = ("a", "b", "c", "d")


def _read(path: Path) -> list[dict]:
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def _column(rows: list[dict], key: str) -> list[float]:
    values = [float(row[key]) for row in rows]
    if not all(map(math.isfinite, values)):
        raise ValueError(f"Non-finite transect values in {key}")
    return values


def _loads(folder: Path, states: dict) -> None:
    path = folder / "summary.csv"
    if not path.exists():
        return
    rows = _read(path)
    for name, state in states.items():
        records = [r for r in rows if r["case"] == f"swan-{name}"]
        records.sort(key=lambda r: int(r["seed"]))
        if [int(r["seed"]) for r in records] != [17, 29, 43]:
            raise ValueError(f"Incomplete or repeated mooring seeds for {name}")
        for r in records:
            duration = float(r["duration_s"])
            peak, time = float(r["sampled_peak_top_N"]), float(r["time_s"])
            if not (
                float(r["spectral_hs_m"]) == state["integrated"]
                and duration == 180
                and 0 <= time <= duration
                and math.isfinite(peak)
                and peak >= 0
            ):
                raise ValueError(
                    f"Mooring runs disagree with the midpoint spectrum or timing for {name}"
                )
            state["peaks"].append(
                {
                    "seed": int(r["seed"]),
                    "line": r["line"],
                    "time": time,
                    "newtons": peak,
                    "duration": duration,
                }
            )


def payload(transect: Path = TRANSECT, irregular: Path = IRREGULAR) -> dict:
    coverage = json.loads((transect / "coverage.json").read_text())
    samples = _read(transect / "transect.csv")
    profiles = _read(transect / "profiles.csv")
    summary = _read(transect / "summary.csv")
    spectra = _read(irregular / "spectra.csv")
    step = coverage["step_m"]
    sea, shore = coverage["seaward_run_m"], coverage["shoreward_run_m"]
    x = _column(samples, "x_m")
    offset = _column(samples, "seaward_offset_m")
    depth = _column(samples, "depth_m")
    if not (
        coverage["adequate"]
        and len(x) == coverage["samples"]
        and step > 0
        and x == [i * step for i in range(len(x))]
        and offset == [sea - v for v in x]
        and 0 in offset
        and offset[-1] == -shore
        and min(depth) > 0
        and depth[0] == coverage["boundary_depth_m"]
        and depth[-1] == coverage["shoreward_end_depth_m"]
        and depth[offset.index(0)] == coverage["midpoint_depth_m"]
    ):
        raise ValueError("Depth samples disagree with the declared SWAN coverage")
    barrier = offset.index(0)
    states = {}
    for name in STATES:
        state: dict = {"peaks": []}
        for run in ("bed", "rough"):
            rows = [r for r in profiles if r["state"] == name and r["run"] == run]
            if any(
                _column(rows, key) != values
                for key, values in (("x_m", x), ("seaward_offset_m", offset), ("depth_m", depth))
            ):
                raise ValueError(f"Misaligned SWAN samples for {name} {run}")
            (result,) = [r for r in summary if r["state"] == name and r["run"] == run]
            hs, qb = _column(rows, "hs_m"), _column(rows, "qb")
            forcing = [float(result[k]) for k in ("boundary_hs_m", "boundary_tp_s")]
            if run == "bed":
                state["forcing"] = forcing
            first = next((i for i, q in enumerate(qb) if q >= 0.01), None)
            recorded = result["first_1pct_breaking_seaward_offset_m"]
            if not (
                min(hs) > 0
                and min(qb) >= 0
                and max(qb) <= 1
                and min(forcing) > 0
                and state["forcing"] == forcing
                and float(result["swan_hs_at_boundary_m"]) == hs[0]
                and float(result["swan_hs_at_barrier_m"]) == hs[barrier]
                and float(result["barrier_depth_m"]) == depth[barrier]
                and (offset[first] if first is not None else None)
                == (float(recorded) if recorded else None)
            ):
                raise ValueError(f"Inconsistent SWAN profile and summary for {name} {run}")
            state[run] = {"hs": hs, "qb": qb, "first": first}
        (spectrum,) = [r for r in spectra if r["state"] == name]
        height = state["bed"]["hs"][barrier]
        integrated = float(spectrum["integrated_hs_m"])
        if not (
            float(spectrum["midpoint_m"]) == sea
            and float(spectrum["depth_m"]) == depth[barrier]
            and float(spectrum["swan_hs_m"]) == height
            and abs(integrated - height) <= 0.005 * height
        ):
            raise ValueError(f"Midpoint spectrum disagrees with the sand run for {name}")
        states[name] = {
            **state,
            "integrated": integrated,
            "peakPeriod": float(spectrum["peak_bin_period_s"]),
            "components": int(spectrum["components"]),
        }
    _loads(irregular, states)
    return {
        "offset": offset,
        "depth": depth,
        "barrier": barrier,
        "step": step,
        "bearing": coverage["seaward_grid_bearing_deg"],
        "states": states,
    }


def build(
    destination: Path = REPORT, *, transect: Path = TRANSECT, irregular: Path = IRREGULAR
) -> Path:
    data = json.dumps(payload(transect, irregular), allow_nan=False, separators=(",", ":"))
    template = Path(__file__).with_name("waves.html").read_text()
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(template.replace("__WAVE_DATA__", data.replace("<", r"\u003c")))
    return destination


if __name__ == "__main__":
    print(build())
