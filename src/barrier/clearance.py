"""Build a self-contained inspection of the vertical-motion sensitivity study."""

import base64
import json
from pathlib import Path

import numpy as np

from .freeboard import OUTPUT, PATHS, brackets
from .heave import reference, submerged_length
from .loads import read_csv
from .mooring import IDS

TEMPLATE = Path(__file__).with_suffix(".html")
REPORT = Path("reports/freeboard.html")


def payload(folder: Path = OUTPUT) -> dict:
    rows = read_csv(folder / "sweep.csv")
    (case,) = (r for r in rows if r["path"] == "case1")
    if any(float(case[key]) != value for key, value in reference().items() if key != "description"):
        raise ValueError("Heave estimates differ from the archived run")
    with np.load(folder / "case1.npz", allow_pickle=False) as arrays:
        f = arrays["freeboard_m"].astype(float)
        fps = int(arrays["fps"])
        if tuple(arrays["line_ids"]) != IDS or len(f) != 10 * fps + 1 or not np.isfinite(f).all():
            raise ValueError("Unexpected time base, line order or incomplete clearance record")
        depth = f.min(axis=1)
        dx = float(case["dx_m"])
        wet = submerged_length(f, dx)
        anchor = np.hypot(arrays["anchor_horizontal_N"], arrays["anchor_vertical_N"]).max(axis=1)
        if (
            abs(float(depth.min()) - float(case["min_freeboard_m"])) > 1e-5
            or abs(float(anchor.max()) - float(case["anchor_N"])) > 0.02
            or abs(float(wet.max()) - float(case["submerged_length_max_m"])) > 0.001
        ):
            raise ValueError("Freeboard or anchor peak differs from the numerical sweep")
        scaled = np.rint(10000 * f)
        if np.abs(scaled).max() > 32767:
            raise ValueError("Freeboard outside the compact display range")
        raw = base64.b64encode(scaled.astype("<i2").tobytes()).decode("ascii")
    names = [
        "low_volume",
        "case1",
        "high_volume",
        "clean_mesh",
        "sketch_30m",
        "short_bridle",
        "long_bridle",
        "short_stem",
        "long_stem",
        "low_damping",
        "high_damping",
        "low_inertia",
        "high_inertia",
        "fine_time",
        "fine_mesh",
        "longer_settle",
    ]
    comparisons = {r["path"]: r for r in rows if r["path"] in names}
    bounds = {
        a["path"]: [float(a["current_mps"]), float(b["current_mps"])] for a, b in brackets(rows)
    }
    paths = {}
    for key in PATHS:
        points = sorted(
            [r for r in rows if r["path"] == key], key=lambda r: abs(float(r["current_mps"]))
        )
        if len(points) < 2:
            raise ValueError(f"Incomplete current sweep for {key}")
        arrays = [
            [
                float(p[n])
                for n in (
                    "current_mps",
                    "min_freeboard_m",
                    "anchor_N",
                    "axial_N",
                    "submerged_length_max_m",
                )
            ]
            for p in points
        ]
        paths[key] = {
            "settings": {
                k: float(points[0][k])
                for k in ("height_m", "period_s", "wind_mps", "blocked_fraction", "rope_m")
            },
            "samples": arrays,
            "bracket": bounds.get(key),
        }
    return dict(
        fps=fps,
        dx=dx,
        width=f.shape[1],
        data=raw,
        index=int(depth.argmin()),
        clearance=depth.round(5).tolist(),
        wet=wet.round(3).tolist(),
        anchor=anchor.astype(float).round(2).tolist(),
        paths=paths,
        comparisons=[comparisons[n] for n in names],
    )


def render(output: Path = REPORT):
    data = json.dumps(payload(), allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(TEMPLATE.read_text().replace("__CLEARANCE__", data))
    return output


if __name__ == "__main__":
    print(render())
