import json
import re

import pytest

from barrier.film import REPORT, render, timeline
from barrier.simulate import DESTINATION


def test_film_matches_the_240_rendered_frames(tmp_path):
    case = json.loads((DESTINATION / "case1.json").read_text())
    page = render(output=tmp_path / "waterline.html").read_text()
    assert page == REPORT.read_text()
    match = re.search(
        r'<script id="data" type="application/json">\s*(.+?)\s*</script>', page, re.DOTALL
    )
    assert match
    plot = json.loads(match[1])
    assert plot["fps"] == 24 and len(plot["samples"]) == 240
    for frame, row in zip(case["frames"][:-1], plot["samples"], strict=True):
        line = next(leg for leg in frame["lines"] if leg["id"] == "O3")
        assert row == [
            line["tension_N"],
            line["anchor_horizontal_N"],
            line["anchor_vertical_N"],
            frame["max_surge_m"],
        ]
    case["frames"][10]["t_s"] = case["frames"][9]["t_s"]
    with pytest.raises(ValueError, match="Movie time"):
        timeline(case)
