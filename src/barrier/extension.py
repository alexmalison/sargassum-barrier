"""Loads on a 200 m extension hinged at the main barrier's north end, solved for many angles.

The last stretch of the main barrier and the extension move together. The stretch is cut from the
whole-route run at the same wave and tension, which must be saved first and leads its cut end.
"""

import argparse
import base64
import json
import math
import os
import zlib
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.interpolate import CubicSpline

from .bed import Bed
from .route import (
    CONFIG,
    DESTINATION,
    course,
    layout,
    lower_eye,
    march,
    sounded_depth,
    survey_depth,
)
from .simulate import case_config
from .survey import EXTENSION, read_marks, reference_lines

LENGTH = 200
# Main barrier nodes solved again with the extension.
SHARED = 250
MOST_DEG = 20
STEP_DEG = 5
# Shallower or dry places cannot take a mapped anchor, so it moves in towards its post.
SHALLOWEST_ANCHOR_M = 1.0
# The usual mooring step is stable for ropes at least this long.
STEADY_ROPE_M = 10.0
SAVED_FPS = 12
PERIOD_S = 5


def unit(angle: float) -> np.ndarray:
    return np.array([math.cos(angle), math.sin(angle)])


def mapped_anchors(path: dict) -> list[dict]:
    """The April 2026 extension anchors as distances along and shoreward of the mapped line."""
    marks = read_marks()
    line = np.array(reference_lines(marks)[EXTENSION].coords)
    origin = np.asarray(path["frame"]["origin_utm16n_m"])
    start, tip = (line[[0, -1]] - origin) @ path["axes"].T
    along = (tip - start) / np.linalg.norm(tip - start)
    normal = np.array([-along[1], along[0]])
    anchors: list[dict] = []
    for mark in marks:
        if mark.layer != EXTENSION or not mark.is_point or mark.role != "candidate":
            continue
        rel = (np.array(mark.xy[0]) - origin) @ path["axes"].T - start
        side = "inshore" if rel @ normal > 0 else "offshore"
        anchors.append({"id": mark.label, "side": side, "s": rel @ along, "off": rel @ normal})
    for side in ("offshore", "inshore"):
        free = list(range(25, LENGTH + 1, 25))
        for item in sorted((a for a in anchors if a["side"] == side), key=lambda a: -a["s"]):
            item["node"] = min(free, key=lambda n: abs(n - item["s"]))
            free.remove(item["node"])
    return anchors


def hinge(path: dict) -> tuple[np.ndarray, float]:
    """Working position of the main barrier's north end and its direction over the last 50 m."""
    work = path["rest"] + [0.0, float(path["plan"]["target_surge_m"])]
    span = work[-1] - work[-51]
    return work, math.atan2(span[1], span[0])


def depths(path: dict, points: np.ndarray) -> np.ndarray:
    """Surveyed depths in local axes. Dry or unsurveyed places are NaN."""
    utm = np.asarray(path["frame"]["origin_utm16n_m"]) + np.atleast_2d(points) @ path["axes"]
    bed: Bed = path["bed"]
    result = sounded_depth(path["frame"], utm)
    for i in np.flatnonzero(~np.isfinite(result)):
        value = survey_depth(bed, *utm[i])
        result[i] = math.nan if value is None else value
    return result


def least_angle(path: dict, draft: float) -> int:
    """Shoreward limit: the first whole degree at which the outer end of the net grounds."""
    work, straight = hinge(path)
    for deg in range(0, -91, -1):
        tip = work[-1] + LENGTH * unit(straight - math.radians(deg))
        depth = depths(path, tip)[0]
        if not depth > draft:
            return deg
    raise ValueError("The extension never reaches the shore")


def assemble(cfg: dict, tension: str, angle: float | None, path: dict | None = None) -> dict:
    """Posts and legs of the shared stretch, plus the extension unless ``angle`` is None."""
    path = path or course(cfg, tension=tension)
    plan = path["plan"]
    pretension = float(plan["longitudinal_pretension_N"])
    work, straight = hinge(path)
    first = len(work) - 1 - SHARED
    posts = work[first:]
    depth = path["depth"][first:]
    legs = []
    for leg in layout(cfg, path):
        if leg["node"] > first:
            legs.append({**leg, "node": leg["node"] - first, "part": "main"})
    if angle is not None:
        along = unit(straight - math.radians(angle))
        normal = np.array([-along[1], along[0]])
        arm = work[-1] + np.arange(1, LENGTH + 1)[:, None] * along
        # The net grounds where the water is shallower than its draft, near the shoreward limit.
        water = np.fmax(depths(path, arm), cfg["draft_m"])
        reach_m, eye_z = lower_eye(cfg)
        extra: list[dict] = []
        for item in mapped_anchors(path):
            post = work[-1] + item["node"] * along
            place = work[-1] + item["s"] * along + item["off"] * normal
            pull = place - post
            distance = np.linalg.norm(pull)
            # Bring an anchor in towards its post when the turn would put it ashore.
            while True:
                bed = depths(path, place)[0]
                if bed >= SHALLOWEST_ANCHOR_M or distance <= 16:
                    break
                distance -= 1.0
                place = post + pull / np.linalg.norm(pull) * distance
            bed = max(SHALLOWEST_ANCHOR_M, bed) if math.isfinite(bed) else SHALLOWEST_ANCHOR_M
            extra.append(
                {
                    "id": item["id"],
                    "part": "extension",
                    "side": item["side"],
                    "sign": 1.0 if item["side"] == "inshore" else -1.0,
                    "node": SHARED + item["node"],
                    "chain_m": float(cfg["chain_m"]),
                    "anchor": place,
                    "depth_m": round(float(bed), 3),
                    "post": post,
                }
            )
        # Working pull of one 25 m section, reduced for the angle at which the flow meets the net.
        section = 16000.0 * max(normal[1], 0.0) ** 2
        ties = {}
        tip = {leg["side"]: leg for leg in extra if leg["node"] == SHARED + LENGTH}
        flat = {}
        for leg in extra:
            aim = leg["anchor"] - leg["post"]
            eye = leg["post"] + reach_m * aim / np.linalg.norm(aim)
            chord = np.array([*(leg["anchor"] - eye), -leg["depth_m"] - eye_z])
            leg["slant"] = float(np.linalg.norm(chord))
            flat[leg["id"]] = chord[:2] / leg["slant"]
        pair = np.column_stack([flat[tip[side]["id"]] for side in ("offshore", "inshore")])
        ends = np.linalg.solve(pair, pretension * along - section / 2 * normal)
        for side, value in zip(("offshore", "inshore"), ends, strict=True):
            ties[tip[side]["id"]] = max(float(value), float(plan["inshore_pretension_N"]))
        slack = float(plan["inshore_pretension_N"])
        inshore = {leg["node"] for leg in extra if leg["side"] == "inshore"}
        for leg in extra:
            across = abs(flat[leg["id"]] @ normal)
            if leg["id"] in ties:
                load = ties[leg["id"]]
            elif leg["side"] == "inshore":
                load = slack
            else:
                load = max(slack, (section + (slack if leg["node"] in inshore else 0.0)) / across)
            rope = leg.pop("slant") - leg["chain_m"]
            leg["rope_m"] = round(rope * (1 - load / cfg["rope"]["ea_N"]), 2)
            if leg["rope_m"] <= 0:
                raise ValueError(f"Anchor {leg['id']} leaves no room for a rope at {angle}°")
            leg["offset_m"] = round(float(np.linalg.norm(leg["anchor"] - leg.pop("post"))), 3)
        legs += extra
        posts = np.vstack([posts, arm])
        depth = np.concatenate([depth, water])
    return {
        "path": path,
        "posts": posts,
        "depth": depth,
        "legs": legs,
        "straight": straight,
        "pretension": pretension,
        "wave_depth": float(np.median(path["depth"])),
    }


def cut_motion(cfg: dict, tension: str) -> Callable[[float], np.ndarray]:
    """How the whole barrier moves the post where the shared stretch begins, from its saved run."""
    source = DESTINATION / f"{stem(tension, cfg['height_m'])}.json"
    run = json.loads(source.read_text())
    work, _ = hinge(course(cfg, tension=tension))
    node = len(work) - 1 - SHARED
    cycle = round(PERIOD_S * run["fps"])
    seen = np.array([frame["route"]["boom"][node][:2] for frame in run["frames"][: cycle + 1]])
    if np.abs(seen[0] - seen[-1]).max() > 0.01:
        raise ValueError(f"{source} does not repeat every {PERIOD_S} s")
    seen[-1] = seen[0]
    curve = CubicSpline(np.arange(cycle + 1) / run["fps"], seen - work[node], bc_type="periodic")
    return lambda time: curve(time % PERIOD_S)


def simulate(
    cfg: dict,
    tension: str,
    angle: float | None,
    *,
    warmup: int = 60,
    duration: int = PERIOD_S,
    substeps: int = 10,
) -> dict:
    model = assemble(cfg, tension, angle)
    # A short rope has short, stiff elements, which need a finer step to stay stable.
    shortest = min(leg["rope_m"] for leg in model["legs"])
    result = march(
        cfg,
        model["path"],
        model["posts"],
        model["depth"],
        model["legs"],
        model["wave_depth"],
        model["pretension"],
        warmup=warmup,
        duration=duration,
        substeps=substeps,
        fps=SAVED_FPS,
        max_line_step=0.00026 * min(1.0, shortest / STEADY_ROPE_M),
        lead=cut_motion(cfg, tension),
    )
    return {**result, "angle": angle, "model": model, "frames": result["frames"][:-1]}


BOOM_STEP = 5
ROPE_STEP = 2
SAVED = Path("data/derived/extension")
CHANNEL_LOADS = ("tension_N", "anchor_N", "bridle_upper_N", "bridle_lower_N", "net_axial_N")


def angles(least: int) -> list[int]:
    """Solved angles, ending at the shoreward limit and at the seaward one."""
    first = math.ceil(least / STEP_DEG) * STEP_DEG
    return sorted({least, *range(first, MOST_DEG + 1, STEP_DEG)})


def channels(result: dict) -> np.ndarray:
    """One row per saved quantity and one column per frame, in centimetres and tens of newtons.

    Main barrier rows are measured from the hinge in the local axes. Extension rows are measured
    along and shoreward of the extension, so that blending two angles turns it like a door.
    """
    model = result["model"]
    origin = model["posts"][SHARED]
    along = unit(model["straight"] - math.radians(result["angle"] or 0))
    turn = np.array([along, [-along[1], along[0]]])
    rows: list[np.ndarray] = []
    boom = (
        np.array([np.array(frame["boom"])[::BOOM_STEP, :2] for frame in result["frames"]]) - origin
    )
    fixed = SHARED // BOOM_STEP + 1
    boom[:, fixed:] = boom[:, fixed:] @ turn.T
    rows.extend(100 * boom.reshape(len(boom), -1).T)
    for i, leg in enumerate(model["legs"]):
        nodes = np.array([frame["lines"][i]["nodes"] for frame in result["frames"]])
        chain = result["frames"][0]["lines"][i]["chain_end"]
        nodes = np.concatenate([nodes[:, :chain], nodes[:, chain::ROPE_STEP]], axis=1)
        nodes[:, :, :2] -= origin
        if leg["part"] == "extension":
            nodes[:, :, :2] = nodes[:, :, :2] @ turn.T
        rows.extend(100 * nodes.reshape(len(nodes), -1).T)
        for key in CHANNEL_LOADS:
            rows.append(np.array([frame["lines"][i][key] for frame in result["frames"]]) / 10)
    return np.round(np.array(rows)).astype(np.int64)


def solve(job: tuple) -> dict:
    """One angle at one sea state, reduced to what the viewer needs."""
    tension, height, angle = job
    # MoorDyn prints its line properties from C, so silence the whole worker.
    os.dup2(os.open(os.devnull, os.O_WRONLY), 1)
    cfg = case_config("case1")
    cfg["height_m"] = height
    result = simulate(cfg, tension, angle)
    model = result["model"]
    drift = np.abs(
        np.array(result["frames"][0]["boom"])[:, :2] - (model["posts"] + result["end"])
    ).max()
    if drift > 0.02:
        raise ArithmeticError(f"{job} has not settled into the wave period: {drift:.3f} m")
    data = channels(result)
    if np.abs(data).max() > 32767:
        raise ValueError(f"{job} does not fit 16 bits")
    depth = model["depth"][::BOOM_STEP]
    return {
        "job": job,
        "data": data,
        "wave": result["wave"],
        "straight": model["straight"],
        "hinge": model["posts"][SHARED].round(3).tolist(),
        "amplitude": np.minimum(result["wave"]["amplitude_m"], 0.39 * depth).round(3).tolist(),
        "legs": [
            {
                "id": leg["id"],
                "side": leg["side"],
                "part": leg["part"],
                "station_m": leg["node"] - SHARED,
                "depth_m": leg["depth_m"],
                "rope_m": leg["rope_m"],
                "chain_m": leg["chain_m"],
                "offset_m": leg["offset_m"],
                **{
                    f"peak_{key}": round(float(value[i]), 1)
                    for key, value in result["peak"].items()
                },
            }
            for i, leg in enumerate(model["legs"])
        ],
    }


def stem(tension: str, height: float) -> str:
    """The matching file name in the whole-route results."""
    if tension == "optimized" and height == 2:
        return "case1"
    return f"case1{'' if tension == 'optimized' else '-' + tension}-h{height:.0f}"


def pack(rows: list[dict]) -> dict:
    """All angles of one sea state. Rows are differenced in time, then deflated."""
    off, *turned = rows
    main = [leg["id"] for leg in off["legs"]]

    def coded(data: np.ndarray) -> str:
        change = np.diff(data, axis=1, prepend=0)
        # Low and high bytes separately compress much better.
        raw = change.astype("<i2").view(np.uint8).reshape(-1, 2)
        return base64.b64encode(zlib.compress(raw.T.tobytes(), 9)).decode()

    return {
        "description": "Assumed 200 m extension hinged at the main barrier's north end.",
        "angles_deg": [row["job"][2] for row in turned],
        "straight_rad": round(off["straight"], 6),
        "hinge_m": off["hinge"],
        "length_m": LENGTH,
        "shared_m": SHARED,
        "boom_step_m": BOOM_STEP,
        "fps": SAVED_FPS,
        "period_s": PERIOD_S,
        "loads": list(CHANNEL_LOADS),
        "main_legs": len(main),
        "off": {
            "amplitude_m": off["amplitude"],
            "legs": off["legs"],
            "samples": coded(off["data"]),
        },
        "turned": [
            {
                "amplitude_m": row["amplitude"],
                "legs": row["legs"],
                "samples": coded(row["data"]),
            }
            for row in turned
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    parser.add_argument("--heights", type=int, nargs="+", default=list(range(6)))
    parser.add_argument("--tensions", nargs="+", default=["optimized", "high"])
    args = parser.parse_args()
    plans = json.loads(CONFIG.read_text())["tension_profiles"]
    if unknown := set(args.tensions) - set(plans):
        raise SystemExit(f"Unknown tension profiles: {unknown}")
    cfg = case_config("case1")
    turns = [None, *angles(least_angle(course(cfg, tension="optimized"), cfg["draft_m"]))]
    SAVED.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(args.jobs) as pool:
        states = [(tension, height) for tension in args.tensions for height in args.heights]
        waiting = [
            (state, [pool.submit(solve, (*state, angle)) for angle in turns]) for state in states
        ]
        for state, futures in waiting:
            path = SAVED / f"{stem(*state)}.json"
            packed = pack([future.result() for future in futures])
            path.write_text(json.dumps(packed, allow_nan=False, separators=(",", ":")) + "\n")
            print(path, flush=True)


if __name__ == "__main__":
    main()
