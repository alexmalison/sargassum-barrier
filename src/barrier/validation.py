"""Re-run the pilot with controlled numerical and physical perturbations."""

import argparse
import csv
import json
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import fmean
from typing import TypedDict

from .scene import SPEC
from .simulate import case_config, simulate, summary

OUTPUT = Path("data/derived/validation")


class Numerics(TypedDict, total=False):
    intervals: int
    substeps: int
    max_line_step: float
    warmup: int


RUNS: dict[str, Numerics] = {
    "case1": {},
    "coarse_5m": {"intervals": 20},
    "fine_0.5m": {"intervals": 200, "substeps": 20},
    "half_time_steps": {"substeps": 20, "max_line_step": 0.00013},
    "longer_settling": {"warmup": 120},
    "still_water": {},
    "current_only": {},
    "height_1.414m": {},
    "height_3m": {},
    "half_rope_stiffness": {},
    "double_rope_stiffness": {},
    "no_wind": {},
    "sketch_30m_rope": {},
    "bridle_1.75m": {},
    "bridle_2.25m": {},
    "soft_bridle": {},
    "half_buoy": {},
    "reverse_current": {},
}


def parameters(name: str) -> dict:
    cfg = case_config("case1")
    if name in ("still_water", "current_only"):
        cfg.update(height_m=0, wind_mps=0)
        if name == "still_water":
            cfg["current_mps"] = 0
    elif name == "height_1.414m":
        cfg["height_m"] = math.sqrt(2)
    elif name == "height_3m":
        cfg["height_m"] = 3.0
    elif name == "half_rope_stiffness":
        cfg["rope"]["ea_N"] /= 2
    elif name == "double_rope_stiffness":
        cfg["rope"]["ea_N"] *= 2
    elif name == "sketch_30m_rope":
        cfg["rope_m"] = json.loads(SPEC.read_text())["owner_sketch"]["rope_m"]
    elif name == "bridle_1.75m":
        cfg["bridle"]["length_m"] = 1.75
    elif name == "bridle_2.25m":
        cfg["bridle"]["length_m"] = 2.25
    elif name == "soft_bridle":
        cfg["bridle"]["ea_N"] /= 2
    elif name == "half_buoy":
        cfg["bridle"]["float_volume_m3"] /= 2
    elif name == "reverse_current":
        cfg.update(height_m=0, wind_mps=0, current_mps=-0.75)
    elif name == "no_wind":
        cfg["wind_mps"] = 0
    cfg["case"] = name
    return cfg


def power_comparison(result: dict) -> dict:
    """Linear regular-wave energy flux, ignoring mean current."""
    k = result["wave"]["k_rad_m"]
    kd = k * result["depth_m"]
    group = 0.5 * result["wave"]["omega_rad_s"] / k * (1 + 2 * kd / math.sinh(2 * kd))
    cfg = result["assumptions"]
    energy = cfg["seawater_kg_m3"] * cfg["g_m_s2"] * cfg["height_m"] ** 2 / 8
    return {
        "height_m": cfg["height_m"],
        "period_s": cfg["period_s"],
        "depth_m": result["depth_m"],
        "wavelength_m": round(math.tau / k, 4),
        "group_velocity_mps": round(group, 4),
        "regular_flux_kW_m": round(energy * group / 1000, 3),
        "reported_flux_kW_m": json.loads(SPEC.read_text())["user_entered_case"][
            "wavePower_kw_per_m"
        ],
        "note": "Regular wave in still water. Significant height and peak period alone cannot identify a spectrum or its energy flux. Reported power is not added to drag.",
    }


def metrics(result: dict) -> dict:
    cfg = result["assumptions"]
    # Omit the duplicate periodic endpoint from time averages.
    frames = result["frames"][:-1]
    drag = fmean(f["screen_force_N"] for f in frames)
    reaction = fmean(f["top_reaction_y_N"] for f in frames)
    return {
        **summary(result),
        **result["numerics"],
        "height_m": round(cfg["height_m"], 6),
        "wind_mps": cfg["wind_mps"],
        "current_mps": cfg["current_mps"],
        "rope_ea_N": cfg["rope"]["ea_N"],
        "rope_m": cfg["rope_m"],
        "bridle_m": cfg["bridle"]["length_m"],
        "bridle_ea_N": cfg["bridle"]["ea_N"],
        "volume_m3": cfg["bridle"]["float_volume_m3"],
        "mean_drag_N": round(drag, 3),
        "mean_reaction_y_N": round(reaction, 3),
        "mean_residual_N": round(drag + reaction, 3),
        "peak_down_at_station_N": round(
            -min(min(f["top_reaction_z_N"]) for f in result["frames"]), 1
        ),
    }


def run_one(name: str) -> dict:
    result = simulate(parameters(name), **RUNS[name])
    row = metrics(result)
    if name == "case1":
        (OUTPUT / "wave-power.json").write_text(
            json.dumps(power_comparison(result), indent=2) + "\n"
        )
    print(name, row["sampled_peak_top_N"], "N", flush=True)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=1)
    args = parser.parse_args()
    OUTPUT.mkdir(exist_ok=True, parents=True)
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        rows = list(pool.map(run_one, RUNS))
    with (OUTPUT / "sweep.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
