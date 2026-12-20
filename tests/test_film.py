import json
import re

import pytest

from barrier.film import IRREGULAR, REPORT, render, timeline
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
            line["bridle_upper_N"],
            line["bridle_lower_N"],
        ]
    case["frames"][10]["t_s"] = case["frames"][9]["t_s"]
    with pytest.raises(ValueError, match="Movie time"):
        timeline(case)


def test_irregular_film_matches_the_peak_and_last_rendered_sample(tmp_path):
    case = json.loads(IRREGULAR.read_text())
    page = render(IRREGULAR, tmp_path / "irregular.html").read_text()
    assert page == REPORT.with_name("irregular.html").read_text()
    assert 'src="irregular.mp4"' in page and "waterline.mp4" not in page
    assert f"{case['excerpt_start_s']:.2f} s" in page and "seed 17" in page
    data = timeline(case)
    samples = data["samples"]
    assert len(samples) == 20 * data["fps"]
    assert max(range(len(samples)), key=lambda i: samples[i][0]) == 10 * data["fps"]
    for index in (0, 10 * data["fps"], len(samples) - 1):
        frame = case["frames"][index]
        line = next(leg for leg in frame["lines"] if leg["id"] == "O3")
        assert samples[index] == [
            line["tension_N"],
            line["anchor_horizontal_N"],
            line["anchor_vertical_N"],
            frame["max_surge_m"],
            line["bridle_upper_N"],
            line["bridle_lower_N"],
        ]
