"""Build the offline record-length and sample-rate comparison."""

import base64
import csv
import json
from pathlib import Path

import numpy as np

from .irregular import DURATION, OUTPUT, SEEDS
from .longrun import DESTINATION, MULTIPLE
from .mooring import IDS
from .simulate import FPS
from .transect import STATES

TEMPLATE = Path(__file__).with_suffix(".html")
REPORT = Path("reports/loads.html")


def read_csv(path: Path) -> list[dict]:
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def envelopes(top: np.ndarray, eta: np.ndarray, fps: int) -> np.ndarray:
    """Min and max over the two inclusive endpoints of each second and all samples within."""
    count = len(top) - 1
    if (
        count <= 0
        or fps < 1
        or count % fps
        or top.shape != (count + 1, len(IDS))
        or eta.shape != (count + 1,)
        or not np.isfinite(top).all()
        or not np.isfinite(eta).all()
        or top.min() < 0
    ):
        raise ValueError("Invalid line tensions, time base or probe elevations")
    series = np.column_stack((top.max(axis=1), top, eta))
    chunks = series[:-1].reshape((count // fps, fps, -1))
    ends = series[fps::fps]
    lo = np.minimum(chunks.min(axis=1), ends)
    hi = np.maximum(chunks.max(axis=1), ends)
    return np.stack((lo, hi), axis=2).astype("<f4")


def realization(path: Path, reference: dict) -> dict:
    records = read_csv(path.with_suffix(".csv"))
    with np.load(path.with_suffix(".npz"), allow_pickle=False) as data:
        if (
            tuple(data["line_ids"]) != IDS
            or int(data["fps"]) != FPS
            or len(data["top_N"]) != DURATION * MULTIPLE * FPS + 1
        ):
            raise ValueError(f"{path}: wrong line order, cadence or duration")
        bands = envelopes(data["top_N"], data["eta_m"], FPS)
    if len(records) != MULTIPLE + 1:
        raise ValueError(f"{path}: expected a full run and {MULTIPLE} windows")
    peaks = []
    spans = [
        (0, DURATION * MULTIPLE),
        *[(i * DURATION, (i + 1) * DURATION) for i in range(MULTIPLE)],
    ]
    for row, (start, end) in zip(records, spans, strict=True):
        peak = float(row["peak_240hz_N"])
        sampled = float(row["peak_24hz_N"])
        t = float(row["time_s"])
        if (
            (int(row["start_s"]), int(row["end_s"])) != (start, end)
            or not start <= t <= end
            or row["line"] not in IDS
            or row["state"] != reference["case"].removeprefix("swan-")
            or row["seed"] != reference["seed"]
            or not 0 <= sampled <= peak
            or abs(float(bands[start:end, 0, 1].max()) - sampled) > 0.02
        ):
            raise ValueError(f"{path}: inconsistent record from {start} to {end} seconds")
        peaks.append(
            {
                "start": start,
                "end": end,
                "top": peak,
                "sampled": sampled,
                "t": t,
                "line": row["line"],
                "hs": float(row["four_sigma_m"]),
                "maxWave": float(row["max_upcrossing_height_m"]),
            }
        )
    if abs(peaks[1]["sampled"] - float(reference["sampled_peak_top_N"])) > 0.06:
        raise ValueError(f"{path}: first three minutes disagree with original replay archive")
    if peaks[0]["top"] != max(p["top"] for p in peaks[1:]):
        raise ValueError(f"{path}: full peak disagrees with individual windows")
    return {
        "state": records[0]["state"],
        "seed": int(records[0]["seed"]),
        "spectral": float(records[0]["spectral_hs_m"]),
        "spans": peaks,
        "bands": base64.b64encode(bands.tobytes()).decode("ascii"),
    }


def collect() -> dict:
    reference = {
        (r["case"].removeprefix("swan-"), int(r["seed"])): r
        for r in read_csv(OUTPUT / "summary.csv")
    }
    return {
        "states": STATES,
        "lines": IDS,
        "runs": [
            realization(DESTINATION / f"{key}-{seed}", reference[(key, seed)])
            for key in STATES
            for seed in SEEDS
        ],
    }


def render(output: Path = REPORT) -> Path:
    payload = json.dumps(collect(), allow_nan=False, separators=(",", ":"))
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(TEMPLATE.read_text().replace("__LOAD_DATA__", payload))
    return output


if __name__ == "__main__":
    print(render())
