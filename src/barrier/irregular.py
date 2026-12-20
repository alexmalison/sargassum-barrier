"""One-way SWAN directional spectra to seeded time-domain mooring runs."""

import argparse
import json
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from . import transect as tr
from .bed import Bed, write_table
from .simulate import FPS, case_config, simulate, summary
from .spectrum import realize

OUTPUT = Path("data/derived/irregular")
SEEDS = (17, 29, 43)
DURATION = 180
CLIP = 20
DETAIL = 6


def excerpt(result: dict) -> dict:
    """Rebase a peak-centred window while preserving the absolute wave phases."""
    size = CLIP * FPS
    frames = result["frames"]
    peak = round(summary(result)["time_s"] * FPS)
    start = min(max(0, peak - size // 2), len(frames) - size - 1)
    if start < 0:
        raise ValueError("The time series is shorter than the requested excerpt")
    return rebase(result, start, frames[-1]["t_s"])


def rebase(result: dict, start: int, duration: float, length: int = CLIP) -> dict:
    size = length * FPS
    offset = start / FPS
    first = start - round(result["frames"][0]["t_s"] * FPS)
    frames = result["frames"][first : first + size + 1]
    if len(frames) != size + 1 or abs(frames[0]["t_s"] - offset) > 1e-6:
        raise ValueError("Incomplete replay interval")
    wave = result["wave"]
    rebased = [
        [a, kx, ky, omega, (phase - omega * offset) % math.tau]
        for a, kx, ky, omega, phase in wave["components"]
    ]
    return {
        **result,
        "excerpt_start_s": offset,
        "full_duration_s": duration,
        "wave": {**wave, "components": rebased},
        "frames": [{**f, "t_s": round(i / FPS, 6)} for i, f in enumerate(frames)],
    }


def save_detail(result: dict, clip: dict):
    """Six seconds ending exactly at the start of the waterline shot."""
    start = round((clip["excerpt_start_s"] - DETAIL) * FPS)
    if start < 0:
        raise ValueError("The waterline event needs six preceding seconds for the detail shot")
    detail = rebase(result, start, clip["full_duration_s"], DETAIL)
    if {**detail["frames"][-1], "t_s": 0} != clip["frames"][0]:
        raise ValueError("Discontinuous solver frames at the cut to waterline")
    (OUTPUT / "rig.json").write_text(
        json.dumps(detail, separators=(",", ":"), allow_nan=False) + "\n"
    )


def save_clip(result: dict):
    clip = excerpt(result)
    save_detail(result, clip)
    (OUTPUT / "replay.json").write_text(
        json.dumps(clip, separators=(",", ":"), allow_nan=False) + "\n"
    )


def spectra(output: Path = OUTPUT) -> dict:
    case = json.loads(tr.CASE.read_text())
    samples, coverage = tr.transect(Bed(), case)
    mid = coverage["seaward_run_m"]
    step = coverage["step_m"]
    depth = case["reach"]["depth_m"]
    if abs(depth - coverage["midpoint_depth_m"]) > 0.001:
        raise ValueError("Choose a consistent SWAN midpoint and model depth")
    folder = output / "swan"
    folder.mkdir(parents=True, exist_ok=True)
    depths = [s["depth_m"] for s in samples]
    (folder / "bed.bot").write_text(tr.bottom(depths))
    results = {}
    for state in tr.STATES:
        text = tr.deck(state, "bed", len(samples), step)
        text = text.replace(
            "TABLE 'COMPGRID'",
            f"POINTS 'MID' {mid:.3f} 0.\nSPECOUT 'MID' SPEC2D ABSOLUTE 'midpoint.spc'\nTABLE 'COMPGRID'",
        )
        (folder / f"{state}.swn").write_text(text)
        path = folder / f"{state}.spc"
        rows = tr.run_swan(text, depths, step, spectrum=path)
        height = rows[round(mid / step)]["hs_m"]
        wave = realize(path, mid, depth, SEEDS[0])
        if abs(wave["hs_m"] - height) > 0.005 * height:
            raise ValueError("Integrated spectrum differs from SWAN Hs by over 0.5%")
        results[state] = dict(
            state=state,
            midpoint_m=mid,
            depth_m=depth,
            swan_hs_m=height,
            integrated_hs_m=round(wave["hs_m"], 6),
            peak_bin_period_s=round(wave["peak_period_s"], 6),
            components=len(wave["components"]),
        )
    write_table(output / "spectra.csv", list(results.values()))
    return results


def setup(info: dict, seed: int) -> tuple[dict, dict]:
    state = info["state"]
    wave = realize(OUTPUT / "swan" / f"{state}.spc", info["midpoint_m"], info["depth_m"], seed)
    boundary = tr.STATES[state]
    wave.update(boundary_hs_m=boundary["hs_m"], boundary_tp_s=boundary["tp_s"])
    cfg = case_config("case1")
    cfg.update(
        case=f"swan-{state}",
        title="Irregular · SWAN",
        height_m=boundary["hs_m"],
        period_s=boundary["tp_s"],
    )
    return cfg, wave


def run(task: tuple[dict, int]) -> dict:
    info, seed = task
    state = info["state"]
    cfg, wave = setup(info, seed)
    result = simulate(cfg, duration=DURATION, directional_wave=wave)
    result["seed"] = seed
    if state == "d" and seed == SEEDS[0]:
        save_clip(result)
    rows = []
    for f in result["frames"]:
        rows.append(
            {
                "t_s": f["t_s"],
                "screen_force_N": f["screen_force_N"],
                "net_axial_max_N": f["max_net_axial_N"],
                "max_surge_m": f["max_surge_m"],
                **{leg["id"] + "_top_N": leg["tension_N"] for leg in f["lines"]},
                **{leg["id"] + "_anchor_N": leg["anchor_N"] for leg in f["lines"]},
                **{leg["id"] + "_upper_N": leg["bridle_upper_N"] for leg in f["lines"]},
                **{leg["id"] + "_lower_N": leg["bridle_lower_N"] for leg in f["lines"]},
                **{leg["id"] + "_contact_N": leg["contact_N"] for leg in f["lines"]},
            }
        )
    write_table(OUTPUT / "loads" / f"{state}-{seed}.csv", rows)
    # A finite record's standard deviation need not equal the target spectrum.
    a, _, _, omega, phi = np.asarray(wave["components"]).T
    time = np.arange(DURATION * FPS) / FPS
    eta = np.cos(phi - time[:, None] * omega) @ a
    row = {
        **summary(result),
        "seed": seed,
        "duration_s": DURATION,
        "spectral_hs_m": info["integrated_hs_m"],
        "realized_four_sigma_m": round(float(4 * np.std(eta)), 4),
        "crest_at_midpoint_m": round(float(np.max(eta)), 4),
        "trough_at_midpoint_m": round(float(np.min(eta)), 4),
    }
    print("Result", row, flush=True)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=1)
    args = parser.parse_args()
    states = spectra()
    (OUTPUT / "loads").mkdir(exist_ok=True)
    tasks = [(states[state], seed) for state in ("d", "a", "b", "c") for seed in SEEDS]
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        rows = list(pool.map(run, tasks))
    write_table(OUTPUT / "summary.csv", rows)


if __name__ == "__main__":
    main()
