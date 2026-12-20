"""Optional regular replay supplied after Blender's argument separator."""

import math
import re
import sys
from pathlib import Path


def custom_input() -> Path | None:
    if "--" not in sys.argv:
        return None
    args = sys.argv[sys.argv.index("--") + 1 :]
    if len(args) != 1 or not args[0]:
        raise ValueError("Expected exactly one regular simulation JSON after --")
    return Path(args[0]).expanduser()


def display_name(sim):
    name = sim.get("case", "")
    return name if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _.-]{0,40}", name) else "regular wave"


def peak_frame(sim):
    return max(
        range(1, len(sim["frames"]) + 1),
        key=lambda i: max(line["tension_N"] for line in sim["frames"][i - 1]["lines"]),
    )


def validate_custom(sim):
    wave = sim.get("wave", {})
    if "components" in wave or not {"amplitude_m", "k_rad_m", "omega_rad_s"} <= wave.keys():
        raise ValueError("Custom Blender builds require a regular wave replay from simulate()")
    if wave["omega_rad_s"] <= 0 or wave["k_rad_m"] <= 0 or wave["amplitude_m"] < 0:
        raise ValueError("Expected a nonnegative wave height and a positive wave period")
    frames = sim.get("frames", [])
    if len(frames) < 2 or sim.get("fps") != 24:
        raise ValueError("Expected at least two frames sampled at 24 fps")
    stations = frames[0]["boom"]
    if len(stations) < 2 or any(
        abs(p[0] - 100 * i / (len(stations) - 1)) > 0.001 for i, p in enumerate(stations)
    ):
        raise ValueError("This scene requires equally spaced stations along the 100 m reach")
    ids = [line["id"] for line in frames[0]["lines"]]
    if sorted(ids) != ["I1", "O1", "O2", "O3", "O4", "O5"]:
        raise ValueError("Expected the six standard MoorDyn mooring legs")
    for i, row in enumerate(frames):
        if not math.isclose(row["t_s"], frames[0]["t_s"] + i / 24, abs_tol=1e-6):
            raise ValueError("Replay times must be spaced at 1/24 s")
        if [line["id"] for line in row["lines"]] != ids:
            raise ValueError("Mooring order changed within the replay")
