"""Illustrative, transverse-only floating screen coupled to MoorDyn-C."""

import argparse
import csv
import json
import math
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from scipy.optimize import brentq

from .bed import Bed
from .mooring import Moorings
from .scene import SPEC
from .spectrum import kinematics
from .survey import MAIN, read_marks, reference_lines

CONFIG = Path("data/illustrative-reach.json")
DESTINATION = Path("data/derived/sim")
FPS = 24
INTERVALS = 100
DURATION = 10


def reach(spacing: float) -> dict:
    line = reference_lines(read_marks())[MAIN]
    bed = Bed()
    start = line.length / 2 - 2 * spacing
    points = [line.interpolate(start + i * spacing) for i in range(5)]
    depths = [bed.depth(p.x, p.y) for p in points]
    if None in depths:
        raise ValueError("Missing water depths on the selected reach")
    dx = points[-1].x - points[0].x
    dy = points[-1].y - points[0].y
    bearing = math.degrees(math.atan2(dx, dy))
    return {
        "origin_utm16n_m": [round(points[0].x, 3), round(points[0].y, 3)],
        "start_chainage_m": round(start, 3),
        "grid_bearing_deg": round(bearing, 5),
        "seaward_grid_bearing_deg": round((bearing + 90) % 360, 5),
        "axes": "Local X along the south-to-north chord, Y shoreward, Z upward in metres",
        "sampled_depths_m": depths,
        "depth_m": float(np.median([v for v in depths if v is not None])),
    }


def case_config(name: str) -> dict:
    cfg = json.loads(CONFIG.read_text())
    data = json.loads(SPEC.read_text())
    user = data["user_entered_case"]
    sketch = data["illustrative_geometry"]
    if any(
        user[key] != 0
        for key in (
            "direction_deg_to_barrier_normal",
            "wind_direction_deg",
            "current_direction_deg",
        )
    ):
        raise ValueError("The transverse test only supports forcing normal to the boom")
    cfg.update(
        case=name,
        height_m=user["hs_m"],
        period_s=user["tp_s"],
        current_mps=user["current_speed_mps"],
        wind_mps=user["wind_speed_mps"],
        blocked_fraction=user["sargassum_loaded_depth_m"] / sketch["draft_m"],
        draft_m=sketch["draft_m"],
        freeboard_m=sketch["freeboard_m"],
    )
    cfg.update(cfg.pop("cases")[name])
    if cfg["height_m"] < 0 or cfg["period_s"] <= 0 or not 0 <= cfg["blocked_fraction"] <= 1:
        raise ValueError("Invalid wave parameters or blockage fraction")
    return cfg


def wave_parameters(height: float, period: float, depth: float, gravity: float) -> dict:
    """Use a single regular wave of the entered height. Solve finite-depth dispersion."""
    omega = math.tau / period
    k = brentq(
        lambda v: gravity * v * math.tanh(v * depth) - omega**2, 0, max(10, 2 * omega**2 / gravity)
    )
    return {"amplitude_m": height / 2, "k_rad_m": k, "omega_rad_s": omega}


def internal_forces(
    y: np.ndarray, z: np.ndarray, v: np.ndarray, vz: np.ndarray, dx: float, net: dict
) -> tuple[np.ndarray, np.ndarray]:
    """Elastic, tension-only chords with axial dashpots and free transverse ends."""
    dy, dz = np.diff(y), np.diff(z)
    length = np.sqrt(dx**2 + dy**2 + dz**2)
    rate = (dy * np.diff(v) + dz * np.diff(vz)) / length
    tension = np.maximum(
        0.0, (net["combined_ea_N"] * (length - dx) + net["damping_Ns"] * rate) / dx
    )
    shear = tension * dy / length
    force = np.zeros_like(y)
    force[:-1] += shear
    force[1:] -= shear
    return force, tension


def screen_drag(
    relative: np.ndarray, width: np.ndarray, area_cd_per_m: float, density: float
) -> np.ndarray:
    return 0.5 * density * area_cd_per_m * width * relative * np.abs(relative)


def simulate(
    cfg: dict,
    *,
    warmup: int = 80,
    substeps: int = 10,
    duration: int = DURATION,
    max_line_step: float = 0.00026,
    intervals: int = INTERVALS,
    directional_wave: dict | None = None,
    top_trace: np.ndarray | None = None,
    save_frames: bool = True,
) -> dict:
    if (
        warmup < 0
        or substeps < 1
        or duration <= 0
        or max_line_step <= 0
        or intervals < 4
        or intervals % 4
    ):
        raise ValueError("Invalid simulation interval")
    hz = FPS * substeps
    if top_trace is not None and (
        top_trace.shape != (duration * hz + 1, 6) or top_trace.dtype != np.float64
    ):
        raise ValueError("Expected a float64 row for each integration step and six moorings")
    dt = 1 / hz
    line_steps = math.ceil(dt / max_line_step)
    max_line_step = dt / line_steps
    geometry = reach(cfg["spacing_m"])
    depth = geometry["depth_m"]
    wave = wave_parameters(cfg["height_m"], cfg["period_s"], depth, cfg["g_m_s2"])
    amplitude, k, omega = wave["amplitude_m"], wave["k_rad_m"], wave["omega_rad_s"]
    draft = cfg["draft_m"]
    orbital = amplitude * omega * math.cosh(k * (depth - draft / 2)) / math.sinh(k * depth)
    x = np.linspace(0.0, cfg["spacing_m"] * 4, intervals + 1)
    if directional_wave is not None:
        directional_wave = {**directional_wave, "origin_x_m": float(x[-1] / 2)}
    field = kinematics(directional_wave, x, depth, draft) if directional_wave is not None else None
    dx = float(x[1])
    width = np.full_like(x, dx)
    width[[0, -1]] = dx / 2
    net = cfg["net"]
    inertia = width * net["inertia_kg_m"]
    fraction = cfg["blocked_fraction"]
    wet_area_cd = draft * ((1 - fraction) * net["clean_cd"] + fraction * net["blocked_cd"])
    dry_area_cd = cfg["freeboard_m"] * net["air_cd"]
    y, v, z, vz = (np.zeros_like(x) for _ in range(4))
    step = intervals // 4
    reactions = np.zeros((5, 3))
    speed = np.zeros_like(x)
    frames = []
    ramp_time = max(1, min(20, warmup))
    with (
        TemporaryDirectory(prefix="barrier-") as directory,
        closing(Moorings(Path(directory), cfg, depth, max_line_step)) as moorings,
    ):
        pos = np.column_stack((x[::step], y[::step], z[::step]))
        for n in range(-warmup * hz, duration * hz + 1):
            time = n / hz
            elapsed = time + warmup
            ramp = 0.5 - 0.5 * math.cos(math.pi * min(1.0, elapsed / ramp_time))
            if field is None:
                speed = orbital * np.cos(k * y - omega * time)
            water_u = ramp * (cfg["current_mps"] + speed)
            drag = screen_drag(water_u - v, width, wet_area_cd, cfg["seawater_kg_m3"])
            drag += screen_drag(ramp * cfg["wind_mps"] - v, width, dry_area_cd, cfg["air_kg_m3"])
            coupling, axial = internal_forces(y, z, v, vz, dx, net)
            if n >= 0 and top_trace is not None:
                top_trace[n] = moorings.top_tensions()
            if save_frames and n >= 0 and n % substeps == 0:
                frames.append(
                    {
                        "t_s": round(time, 6),
                        "boom": np.column_stack((x, y, z)).round(3).tolist(),
                        "lines": moorings.snapshot(),
                        "screen_force_N": round(float(drag.sum()), 1),
                        "max_net_axial_N": round(float(axial.max()), 1),
                        "top_reaction_y_N": round(float(reactions[:, 1].sum()), 1),
                        "top_reaction_z_N": reactions[:, 2].round(1).tolist(),
                        "max_surge_m": round(float(np.abs(y).max()), 3),
                    }
                )
            if n == duration * hz:
                break
            force = drag + coupling
            force[::step] += reactions[:, 1]
            v += dt * force / inertia
            y += dt * v
            ramp_next = 0.5 - 0.5 * math.cos(math.pi * min(1.0, (elapsed + dt) / ramp_time))
            if field is None:
                next_z = amplitude * ramp_next * np.cos(k * y - omega * (time + dt))
            else:
                elevation, speed = field(y, time + dt)
                next_z = ramp_next * elevation
            vz = (next_z - z) / dt
            z = next_z
            next_pos = np.column_stack((x[::step], y[::step], z[::step]))
            if not np.isfinite(next_pos).all() or np.max(np.abs(v)) > 50:
                raise ArithmeticError(f"Integration unstable at t = {time} s")
            reactions = moorings.step(pos, (next_pos - pos) / dt, elapsed, dt)
            pos = next_pos
    return {
        "case": cfg["case"],
        "title": cfg["title"],
        "fps": FPS,
        "depth_m": depth,
        "wave": wave if directional_wave is None else directional_wave,
        "current_mps": cfg["current_mps"],
        "wind_mps": cfg["wind_mps"],
        "blocked_fraction": fraction,
        "reach": geometry,
        "assumptions": cfg,
        "numerics": {
            "warmup_s": warmup,
            "ramp_s": ramp_time,
            "screen_intervals": intervals,
            "screen_dt_s": dt,
            "max_moordyn_dt_s": max_line_step,
        },
        "frames": frames,
    }


def summary(result: dict) -> dict:
    frames = result["frames"]
    top = max((line["tension_N"], line["id"], f["t_s"]) for f in frames for line in f["lines"])
    return {
        "case": result["case"],
        "sampled_peak_top_N": top[0],
        "line": top[1],
        "time_s": top[2],
        "sampled_peak_anchor_N": max(line["anchor_N"] for f in frames for line in f["lines"]),
        "sampled_peak_net_axial_N": max(f["max_net_axial_N"] for f in frames),
        "max_surge_m": max(f["max_surge_m"] for f in frames),
    }


def run(
    name: str,
    destination: Path,
    *,
    warmup: int = 80,
    substeps: int = 10,
    max_line_step: float = 0.00026,
):
    result = simulate(
        case_config(name), warmup=warmup, substeps=substeps, max_line_step=max_line_step
    )
    destination.mkdir(parents=True, exist_ok=True)
    target = destination / f"{name}.json"
    target.write_text(json.dumps(result, separators=(",", ":"), allow_nan=False) + "\n")
    print(summary(result), flush=True)
    return summary(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=list(json.loads(CONFIG.read_text())["cases"]))
    parser.add_argument("--out", type=Path, default=DESTINATION)
    parser.add_argument("--warmup", type=int, default=80)
    parser.add_argument("--substeps", type=int, default=10)
    parser.add_argument("--line-dt", type=float, default=0.00026)
    args = parser.parse_args()
    cases = [args.case] if args.case else list(json.loads(CONFIG.read_text())["cases"])
    rows = [
        run(name, args.out, warmup=args.warmup, substeps=args.substeps, max_line_step=args.line_dt)
        for name in cases
    ]
    if not args.case:
        with (args.out / "summary.csv").open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)


if __name__ == "__main__":
    main()
