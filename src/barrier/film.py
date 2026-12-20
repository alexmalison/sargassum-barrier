"""Link the waterline film to the numerical samples used to render it."""

import json
from pathlib import Path

from .simulate import DESTINATION

IRREGULAR = Path("data/derived/irregular/replay.json")
REPORT = Path("reports/waterline.html")
TEMPLATE = Path(__file__).with_suffix(".html")


def timeline(result: dict) -> dict:
    fps = result["fps"]
    frames = result["frames"]
    duration = {"case1": 10, "swan-d": 20}.get(result["case"])
    if duration is None or fps != 24 or len(frames) != duration * fps + 1:
        raise ValueError("Expected the regular or irregular sequence at 24 fps")
    values = []
    for index, frame in enumerate(frames):
        if abs(frame["t_s"] - index / fps) > 1e-6:
            raise ValueError(f"Movie time differs from sample {index}")
        center = next(line for line in frame["lines"] if line["id"] == "O3")
        values.append(
            [
                center["tension_N"],
                center["anchor_horizontal_N"],
                center["anchor_vertical_N"],
                frame["max_surge_m"],
                center["bridle_upper_N"],
                center["bridle_lower_N"],
            ]
        )
    # The final inclusive sample has no matching video frame.
    return {"fps": fps, "samples": values[:-1]}


def render(source: Path = DESTINATION / "case1.json", output: Path = REPORT) -> Path:
    result = json.loads(source.read_text())
    payload = json.dumps(timeline(result), allow_nan=False, separators=(",", ":"))
    output.parent.mkdir(parents=True, exist_ok=True)
    page = TEMPLATE.read_text().replace("__TIMELINE__", payload).replace("__CASE__", result["case"])
    if result["case"] == "swan-d":
        offset = result["excerpt_start_s"]
        page = page.replace("waterline.mp4", "irregular.mp4").replace(
            "Case 1", "Irregular waves · SWAN D"
        )
        page = page.replace("a single regular wave", "a synthetic directional spectrum")
        page = page.replace(
            "Drag the chart to seek.",
            f"This excerpt starts {offset:.2f} s into a {result['full_duration_s']:g} s simulation (seed {result['seed']}). Drag the chart to seek.",
        )
    output.write_text(page)
    return output


if __name__ == "__main__":
    print(render())
    print(render(IRREGULAR, REPORT.with_name("irregular.html")))
