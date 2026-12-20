"""Link the waterline film to the numerical samples used to render it."""

import json
from pathlib import Path

from .simulate import DESTINATION

REPORT = Path("reports/waterline.html")
TEMPLATE = Path(__file__).with_suffix(".html")


def timeline(result: dict) -> dict:
    fps = result["fps"]
    frames = result["frames"]
    if result["case"] != "case1" or fps != 24 or len(frames) != 241:
        raise ValueError("Expected the 10-second Case 1 sequence at 24 fps")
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
            ]
        )
    # The inclusive sample at 10 s has no matching video frame.
    return {"fps": fps, "samples": values[:-1]}


def render(source: Path = DESTINATION / "case1.json", output: Path = REPORT) -> Path:
    payload = json.dumps(
        timeline(json.loads(source.read_text())), allow_nan=False, separators=(",", ":")
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(TEMPLATE.read_text().replace("__TIMELINE__", payload))
    return output


if __name__ == "__main__":
    print(render())
