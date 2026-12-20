import base64
import json
import re
import zlib
from pathlib import Path

import pytest

from barrier.replay import render


def sample(case: str) -> dict:
    return {
        "case": case,
        "title": "No external scripts </script>",
        "frames": [
            {
                "t_s": t,
                "lines": [
                    {
                        "id": station,
                        "chain_end": 1,
                        "nodes": [[0, y, -8], [0, y / 2, -4], [0, 0, t]],
                        "tension_N": 50 + t,
                        "anchor_N": 40 + t,
                    }
                    for station, y in (("O1", -20), ("I1", 20))
                ],
            }
            for t in (0, 0.041667)
        ],
    }


def test_offline_bundle_preserves_cases_and_node_trajectories(tmp_path: Path):
    cases = [sample("case1"), sample("blocked")]
    for case in cases:
        (tmp_path / f"{case['case']}.json").write_text(json.dumps(case))
    html = render(tmp_path, tmp_path / "reports/replay.html").read_text()
    assert cases[0]["title"] not in html
    match = re.search(
        r'<script id="samples" type="application/octet-stream">([^<]+)</script>', html
    )
    assert match
    assert json.loads(zlib.decompress(base64.b64decode(match[1]))) == cases


def test_changed_station_order_cannot_silently_swap_histories(tmp_path: Path):
    case = sample("case1")
    case["frames"][1]["lines"].reverse()
    (tmp_path / "case1.json").write_text(json.dumps(case))
    with pytest.raises(ValueError, match="moorings changed"):
        render(tmp_path, tmp_path / "replay.html")
