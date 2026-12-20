"""Optional vertical motion sensitivity for a buoyant, upright, porous screen."""

import json
from pathlib import Path

import numpy as np

from .scene import SPEC

SETTINGS = Path("data/heave.json")


def reference() -> dict:
    values = json.loads(SETTINGS.read_text())
    values["mass_kg_m"] = json.loads(SPEC.read_text())["illustrative_geometry"][
        "total_mass_kg_per_m"
    ]
    return values


def area_coefficients(immersion: np.ndarray, cfg: dict) -> tuple[np.ndarray, np.ndarray]:
    """Only the wet portion of the clogged band contributes to water drag."""
    net = cfg["net"]
    depth = cfg["draft_m"]
    height = depth + cfg["freeboard_m"]
    band = depth * cfg["blocked_fraction"]
    wet = np.clip(depth + immersion, 0, height)
    plugged = np.clip(band + immersion, 0, band)
    return (
        plugged * net["blocked_cd"] + (wet - plugged) * net["clean_cd"],
        (height - wet) * net["air_cd"],
    )


def support(immersion: np.ndarray, relative_speed: np.ndarray, cfg: dict) -> np.ndarray:
    """Vertical resultant per metre, zero at the unloaded reference waterline."""
    heave = cfg["heave"]
    mass = heave["mass_kg_m"]
    capacity = heave["float_volume_m3_m"] * cfg["seawater_kg_m3"]
    displaced = np.clip(mass + capacity * immersion / heave["float_height_m"], 0, capacity)
    wet_fraction = np.clip(1 + immersion / cfg["draft_m"], 0, 1)
    return (displaced - mass) * cfg["g_m_s2"] + heave[
        "damping_Ns_m2"
    ] * wet_fraction * relative_speed


def vertical_coupling(axial: np.ndarray, dx: float, y: np.ndarray, z: np.ndarray) -> np.ndarray:
    dz = np.diff(z)
    shear = axial * dz / np.sqrt(dx**2 + np.diff(y) ** 2 + dz**2)
    force = np.zeros_like(y)
    force[:-1] += shear
    force[1:] -= shear
    return force


def validate(cfg: dict):
    h = cfg["heave"]
    if (
        not all(
            np.isfinite(h[k]) and h[k] > 0
            for k in ("float_volume_m3_m", "mass_kg_m", "float_height_m", "inertia_kg_m")
        )
        or not np.isfinite(h["damping_Ns_m2"])
        or h["damping_Ns_m2"] < 0
    ):
        raise ValueError("Invalid vertical screen properties")
    if h["mass_kg_m"] >= h["float_volume_m3_m"] * cfg["seawater_kg_m3"]:
        raise ValueError("Screen displacement must support its own mass at rest")


def submerged_length(freeboard: np.ndarray, dx: float) -> np.ndarray:
    """Length in reference coordinates with the top below water, interpolated per segment."""
    left, right = freeboard[..., :-1], freeboard[..., 1:]
    low, high = np.minimum(left, right), np.maximum(left, right)
    crossing = (low < 0) & (high >= 0)
    portion = np.divide(-low, high - low, out=np.zeros_like(low, dtype=float), where=crossing)
    return dx * np.sum((high < 0) + portion, axis=-1)
