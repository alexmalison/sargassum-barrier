import base64
import json
import re
import zlib
from pathlib import Path

import pytest

from barrier.replay import IRREGULAR, SOURCE, render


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


def unpack(html: str) -> list[dict]:
    match = re.search(
        r'<script id="samples" type="application/octet-stream">([^<]+)</script>', html
    )
    assert match
    return json.loads(zlib.decompress(base64.b64decode(match[1])))


def test_offline_bundle_preserves_cases_and_node_trajectories(tmp_path: Path):
    cases = [sample("case1"), sample("blocked")]
    for case in cases:
        (tmp_path / f"{case['case']}.json").write_text(json.dumps(case))
    html = render(tmp_path, tmp_path / "reports/replay.html").read_text()
    assert cases[0]["title"] not in html
    assert unpack(html) == cases


def test_only_default_bundle_appends_the_swan_excerpt(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    SOURCE.mkdir(parents=True)
    IRREGULAR.parent.mkdir(parents=True)
    regular = sample("case1")
    (SOURCE / "case1.json").write_text(json.dumps(regular))
    assert unpack(render().read_text()) == [regular]
    irregular = sample("swan-d")
    irregular.update(
        title="Irregular · SWAN",
        excerpt_start_s=51.125,
        full_duration_s=180,
        seed=28,
        wave={"kind": "directional", "components": [[0.2, -0.11, 0.29, 1.05, -2.7]]},
    )
    IRREGULAR.write_text(json.dumps(irregular))
    assert unpack(render().read_text()) == [regular, irregular]
    custom = tmp_path / "other"
    custom.mkdir()
    (custom / "case1.json").write_text(json.dumps(regular))
    assert unpack(render(custom).read_text()) == [regular]
    irregular["wave"]["components"][0].pop()
    IRREGULAR.write_text(json.dumps(irregular))
    with pytest.raises(ValueError, match="directional components"):
        render()


def test_changed_station_order_cannot_silently_swap_histories(tmp_path: Path):
    case = sample("case1")
    case["frames"][1]["lines"].reverse()
    (tmp_path / "case1.json").write_text(json.dumps(case))
    with pytest.raises(ValueError, match="moorings changed"):
        render(tmp_path, tmp_path / "replay.html")
