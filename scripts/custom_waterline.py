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


def free_heave(sim):
    return "heave" in sim["assumptions"]


def central_levels(sim, row):
    i = len(row["boom"]) // 2
    top = row["boom"][i][2] + sim["assumptions"]["freeboard_m"]
    water = row["incident_z_m"][i]
    return top, water, top - water


def clearance_frame(sim):
    return min(
        range(1, len(sim["frames"]) + 1), key=lambda i: central_levels(sim, sim["frames"][i - 1])[2]
    )


def vulnerable_sample(sim):
    frame, row = min(enumerate(sim["frames"], 1), key=lambda pair: pair[1]["min_freeboard_m"])
    station = min(range(len(row["boom"])), key=lambda i: row["boom"][i][2] - row["incident_z_m"][i])
    return frame, station


def peak_frame(sim):
    return max(
        range(1, len(sim["frames"]) + 1),
        key=lambda i: max(line["tension_N"] for line in sim["frames"][i - 1]["lines"]),
    )


def validate_connections(sim):
    """Accept legacy replays without buoy data, reject obsolete shared-eye rigs."""
    spec = sim["assumptions"].get("bridle")
    if spec is not None:
        if spec.get("eye_above_center_m", 0) <= 0 or spec["eye_below_center_m"] <= 0:
            raise ValueError(
                "This buoy needs distinct upper and lower eyes. Regenerate the replay."
            )
    for index, frame in enumerate(sim["frames"], 1):
        for line in frame["lines"]:
            label = f"Frame {index}, leg {line['id']}"
            if spec is None:
                if {"bridle_upper", "bridle_lower", "buoy_center"} & line.keys():
                    raise ValueError(f"{label} lacks bridle assumptions")
                continue
            x, y, z = line["buoy_center"]
            top = (x, y, z + spec["eye_above_center_m"])
            bottom = (x, y, z - spec["eye_below_center_m"])
            for part, endpoint, target in [
                ("upper bridle", line["bridle_upper"][1], top),
                ("lower bridle", line["bridle_lower"][1], bottom),
                ("mooring rope", line["nodes"][-1], bottom),
            ]:
                if not math.dist(endpoint, target) < 0.0001:
                    raise ValueError(
                        f"{label} {part} misses its buoy fitting. Regenerate the replay."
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
        if free_heave(sim):
            incident = row.get("incident_z_m", [])
            if len(stations) % 2 != 1 or len(incident) != len(stations):
                raise ValueError(
                    "Free heave requires a central post and one water level per station"
                )
            for (_, y, _), z in zip(row["boom"], incident, strict=True):
                expected = wave["amplitude_m"] * math.cos(
                    wave["k_rad_m"] * y - wave["omega_rad_s"] * row["t_s"]
                )
                # Replay y coordinates, levels, and times are rounded separately.
                tolerance = 0.00005 + wave["amplitude_m"] * (
                    0.0005 * wave["k_rad_m"] + 0.0000005 * wave["omega_rad_s"]
                )
                if not math.isclose(z, expected, abs_tol=tolerance):
                    raise ValueError(
                        f"Incident elevation disagrees with the prescribed wave at frame {i + 1}"
                    )
