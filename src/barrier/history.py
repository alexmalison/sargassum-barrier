"""Capture time-coincident component demands at the coupling rate."""

import numpy as np

from .bridle import Bridles
from .mooring import IDS, Moorings


class ForceHistory:
    def __init__(self, duration: int, hz: int):
        self.hz = hz
        n = duration * hz + 1
        self.rope = np.full((n, len(IDS)), np.nan)
        self.anchor = np.full((n, len(IDS), 2), np.nan)
        self.branches = np.full_like(self.anchor, np.nan)
        self.contact = np.full_like(self.rope, np.nan)
        self.axial = np.full(n, np.nan)
        self.segment = np.zeros(n, dtype=np.int32)
        self.post_z = np.full((n, 5), np.nan)

    def record(
        self, i: int, lines: Moorings, rig: Bridles, axial: np.ndarray, reactions: np.ndarray
    ):
        self.rope[i] = lines.top_tensions()
        self.anchor[i] = lines.anchor_components()
        self.branches[i] = rig.tension
        self.contact[i] = rig.contact
        j = axial.argmax()
        self.axial[i] = axial[j]
        self.segment[i] = j
        self.post_z[i] = reactions[:, 2]

    def peaks(self, window: slice = slice(None)) -> dict:
        """Find component maxima independently, preserving direction at peak resultant."""
        start, stop, step = window.indices(len(self.rope))
        if start >= stop or step != 1:
            raise ValueError("Expected a nonempty, contiguous window of samples")
        rows = {}
        components = self.anchor[window]
        horizontal, vertical = components[:, :, 0], components[:, :, 1]
        fields = {
            "rope": self.rope[window],
            "anchor": np.hypot(horizontal, vertical),
            "anchor_horizontal": horizontal,
            "anchor_uplift": np.maximum(0, vertical),
            "upper": self.branches[window, :, 0],
            "lower": self.branches[window, :, 1],
            "contact": self.contact[window],
            "axial": self.axial[window, None],
            "post_down": np.maximum(0, -self.post_z[window]),
        }
        for key, values in fields.items():
            if not np.isfinite(values).all():
                raise ValueError(f"Nonfinite or incomplete {key} history")
            n, j = np.unravel_index(values.argmax(), values.shape)
            i = start + int(n)
            rows[f"{key}_N"] = round(float(values[n, j]), 2)
            rows[f"{key}_s"] = round(i / self.hz, 6)
            if key == "axial":
                rows["axial_segment_index"] = int(self.segment[i])
            elif key == "post_down":
                rows["post_index"] = int(j)
            else:
                rows[f"{key}_line"] = IDS[j]
            if key == "anchor":
                rows["horizontal_at_anchor_peak_N"] = round(float(horizontal[n, j]), 2)
                rows["vertical_at_anchor_peak_N"] = round(float(vertical[n, j]), 2)
        return rows

    def sample(self, fps: int) -> dict:
        if fps < 1 or self.hz % fps:
            raise ValueError("Output rate must divide the coupling rate")
        window = slice(None, None, self.hz // fps)
        return {
            "line_ids": IDS,
            "fps": fps,
            "top_N": self.rope[window].astype("f4"),
            "anchor_horizontal_N": self.anchor[window, :, 0].astype("f4"),
            "anchor_vertical_N": self.anchor[window, :, 1].astype("f4"),
            "upper_N": self.branches[window, :, 0].astype("f4"),
            "lower_N": self.branches[window, :, 1].astype("f4"),
            "contact_N": self.contact[window].astype("f4"),
            "axial_N": self.axial[window].astype("f4"),
            "segment_index": self.segment[window],
            "post_z_N": self.post_z[window].astype("f4"),
        }
