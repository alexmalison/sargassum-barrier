"""Mooring layouts for the viewer's live load solver, at every whole degree of the extension."""

import json
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

import numpy as np

from .extension import MOST_DEG, SHARED, assemble, hinge, least_angle
from .route import ALONG_CD_AREA, course, layout, lower_eye
from .simulate import case_config

DESTINATION = Path("data/derived/live-moorings.json")
# The live solver's own node spacing along the net. Joints fall on whole nodes.
NODE_STEP_M = 2.5


def every_node(points: np.ndarray) -> np.ndarray:
    """Points 1 m apart, read again at the live solver's spacing."""
    s = np.arange(0, len(points) - 1 + 1e-9, NODE_STEP_M)
    columns = np.atleast_2d(points.T)
    return np.array([np.interp(s, np.arange(len(points)), row) for row in columns]).T


def leg_row(leg: dict) -> list:
    x, y = leg["anchor"]
    return [
        leg["id"],
        int(leg["sign"]),
        round(float(leg["node"]) / NODE_STEP_M),
        round(float(x), 2),
        round(float(y), 2),
        round(float(leg["depth_m"]), 2),
        leg["rope_m"],
        leg["chain_m"],
        round(float(leg["offset_m"]), 2),
    ]


@lru_cache
def _course(tension: str) -> dict:
    return course(case_config("case1"), tension=tension)


def _turned(job: tuple[str, int]) -> tuple[list, list]:
    """Extension legs and water depths at one angle. The survey is read once per worker."""
    tension, angle = job
    cfg = case_config("case1")
    model = assemble(cfg, tension, angle, _course(tension))
    first = len(_course(tension)["rest"]) - 1 - SHARED
    rows = [
        leg_row({**leg, "node": leg["node"] + first})
        for leg in model["legs"]
        if leg["part"] == "extension"
    ]
    return rows, every_node(model["depth"][SHARED:]).ravel()[1:].round(2).tolist()


def moorings() -> dict:
    """Net and legs of both tension profiles, before any load moves them."""
    cfg = case_config("case1")
    reach_m, eye_z = lower_eye(cfg)
    path = _course("optimized")
    work, straight = hinge(path)
    least = least_angle(path, cfg["draft_m"])
    turns = list(range(least, MOST_DEG + 1))
    tensions = ("optimized", "high")
    with ProcessPoolExecutor(4) as pool:
        jobs = [(tension, angle) for tension in tensions for angle in turns]
        solved = list(pool.map(_turned, jobs, chunksize=10))
    profiles = {}
    for i, tension in enumerate(tensions):
        path = _course(tension)
        profiles[tension] = {
            "pretension_N": float(path["plan"]["longitudinal_pretension_N"]),
            "legs": [leg_row(leg) for leg in layout(cfg, path)],
            "turned": [rows for rows, _ in solved[i * len(turns) : (i + 1) * len(turns)]],
        }
    arms = [depth for _, depth in solved[: len(turns)]]
    return {
        "step_m": NODE_STEP_M,
        "posts": every_node(work).round(3).tolist(),
        "depth": every_node(path["depth"]).ravel().round(2).tolist(),
        "straight_rad": round(straight, 6),
        "least_deg": least,
        "arm_depth": arms,
        "eye": [round(reach_m, 4), round(eye_z, 4)],
        "along_cd_area": ALONG_CD_AREA,
        "profiles": profiles,
    }


def main():
    text = json.dumps(moorings(), allow_nan=False, separators=(",", ":"))
    DESTINATION.write_text(text + "\n")
    print(DESTINATION)


if __name__ == "__main__":
    main()
