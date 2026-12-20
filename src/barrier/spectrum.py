"""Construct seeded regular components from SWAN's local directional variance spectrum."""

import math
from pathlib import Path

import numpy as np

from .transect import G, wavenumber


def load_spectrum(path: Path, x_m: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Read the single-point, stationary, absolute-frequency SWAN output used here."""
    rows = [r.split() for r in path.read_text().splitlines() if r.strip() and not r.startswith("$")]
    if rows[0][:2] != ["SWAN", "1"] or rows[1][0] != "LOCATIONS" or rows[2][0] != "1":
        raise ValueError("Expected a single stationary location in SWAN 1 format")
    if list(map(float, rows[3])) != [x_m, 0.0]:
        raise ValueError("Spectrum location differs from the reach midpoint")
    if rows[4][0] != "AFREQ":
        raise ValueError("Expected absolute frequency in Hz")
    n = int(rows[5][0])
    frequencies = np.array([float(r[0]) for r in rows[6 : 6 + n]])
    offset = 6 + n
    if rows[offset][0] != "CDIR":
        raise ValueError("Expected Cartesian propagation directions")
    m = int(rows[offset + 1][0])
    directions = np.array([float(r[0]) for r in rows[offset + 2 : offset + 2 + m]])
    offset += m + 2
    if [r[0] for r in rows[offset : offset + 4]] != ["QUANT", "1", "VaDens", "m2/Hz/degr"] or rows[
        offset + 5
    ][0] != "FACTOR":
        raise ValueError("Expected SWAN variance density in m²/Hz/degree")
    values = float(rows[offset + 6][0]) * np.asarray(rows[offset + 7 :], dtype=float)
    if (
        values.shape != (n, m)
        or not np.isfinite(values).all()
        or np.any(values < 0)
        or not values.any()
    ):
        raise ValueError("Invalid directional spectral density")
    if n < 2 or not (0 < frequencies[0] < frequencies[-1]):
        raise ValueError("Invalid frequency range")
    exact_f = np.geomspace(frequencies[0], frequencies[-1], n)
    if not np.allclose(frequencies, exact_f, rtol=0, atol=5.1e-5):
        raise ValueError("Expected SWAN logarithmic frequency grid")
    if not np.allclose(directions, (np.arange(m) + 0.5) * 360 / m):
        raise ValueError("Expected a full circle of cell-centred directions")
    return exact_f, directions, values


def realize(path: Path, x_m: float, depth: float, seed: int) -> dict:
    f, directions, density = load_spectrum(path, x_m)
    df = np.gradient(f)
    df[0] = (f[1] - f[0] ** 2 / f[1]) / 2
    df[-1] = (f[-1] ** 2 / f[-2] - f[-2]) / 2
    variance = density * df[:, None] * (360 / len(directions))
    i, j = np.nonzero(variance)
    rng = np.random.default_rng(seed)
    # A distinct frequency inside each energetic bin avoids locking every direction
    # at the same frequency into a fixed interference pattern.
    lower = (f + np.r_[f[0] ** 2 / f[1], f[:-1]]) / 2
    frequency = lower[i] + df[i] * rng.random(len(i))
    angle = np.deg2rad(directions[j])
    a = np.sqrt(2 * variance[i, j])
    k = np.array([wavenumber(1 / hz, depth) for hz in frequency])
    # SWAN +x = shoreward (+y on the boom), +y = toward the south end (-x).
    kx, ky = -k * np.sin(angle), k * np.cos(angle)
    phase = rng.uniform(0, math.tau, len(i))
    return {
        "kind": "directional",
        "hs_m": float(4 * np.sqrt(variance.sum())),
        "peak_period_s": float(1 / f[density.sum(axis=1).argmax()]),
        "components": np.column_stack((a, kx, ky, math.tau * frequency, phase)).tolist(),
    }


def kinematics(wave: dict, x: np.ndarray, depth: float, draft: float):
    """Return elevation and shoreward orbital speed at the moving screen."""
    a, kx, ky, omega, phi = np.asarray(wave["components"]).T
    k = np.hypot(kx, ky)
    if not np.allclose(G * k * np.tanh(k * depth), omega**2, atol=1e-8):
        raise ValueError("Wave components and local depth disagree")
    base = (x[:, None] - wave.get("origin_x_m", x[-1] / 2)) * kx + phi
    u = a * omega * ky / k * np.cosh(k * (depth - draft / 2)) / np.sinh(k * depth)
    weights = np.stack((a, u), axis=1)

    def evaluate(y: np.ndarray, time: float) -> tuple[np.ndarray, np.ndarray]:
        phase = base + y[:, None] * ky - time * omega
        np.cos(phase, out=phase)
        values = phase @ weights
        return values[:, 0], values[:, 1]

    return evaluate
