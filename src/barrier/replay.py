"""Bundle the sampled MoorDyn cases and the viewer as an offline HTML document."""

import base64
import json
import zlib
from pathlib import Path

SOURCE = Path("data/derived/sim")
REPORT = Path("reports/replay.html")
TEMPLATE = Path(__file__).with_suffix(".html")


def _read_case(path: Path) -> dict:
    case = json.loads(path.read_text())
    frames = case["frames"]
    if len(frames) < 2 or any(a["t_s"] >= b["t_s"] for a, b in zip(frames, frames[1:])):
        raise ValueError(f"{path}: expected increasing sample times")

    # The viewer follows each line by its index across the entire case.
    ids = [line["id"] for line in frames[0]["lines"]]
    if not ids or len(set(ids)) != len(ids):
        raise ValueError(f"{path}: expected unique mooring IDs")
    for frame in frames:
        if [line["id"] for line in frame["lines"]] != ids:
            raise ValueError(f"{path}: moorings changed at {frame['t_s']} s")
        for line in frame["lines"]:
            if not 0 < line["chain_end"] < len(line["nodes"]) - 1:
                raise ValueError(f"{path}: invalid chain endpoint on {line['id']}")
    return case


def render(source: Path = SOURCE, output: Path = REPORT) -> Path:
    """Keep every sampled value, including all the chain and rope node positions."""
    paths = sorted(source.glob("*.json"), key=lambda p: (p.stem != "case1", p.name))
    if not paths:
        raise FileNotFoundError(f"No simulation cases in {source}")
    cases = [_read_case(path) for path in paths]
    data = json.dumps(cases, allow_nan=False, separators=(",", ":")).encode()
    payload = base64.b64encode(zlib.compress(data, level=9)).decode("ascii")
    page = TEMPLATE.read_text().replace("__REPLAY_DATA__", payload)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(page, encoding="utf-8")
    return output


if __name__ == "__main__":
    print(render())
