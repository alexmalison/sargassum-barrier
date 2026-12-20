import base64
import json
import re
import zlib
from pathlib import Path

import pytest

from barrier.replay import IRREGULAR, PEAKS, SOURCE, render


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


def unpack_peaks(html: str) -> dict[str, dict]:
    blocks = re.findall(r'<script [^>]*data-peak="([^"]+)">([^<]+)</script>', html)
    return {link: json.loads(zlib.decompress(base64.b64decode(blob))) for link, blob in blocks}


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


@pytest.fixture
def buoy_case() -> dict:
    case = json.loads((SOURCE / "case1.json").read_bytes())
    case["frames"] = [case["frames"][0], case["frames"][-1]]
    return case


def test_two_buoys_use_the_same_post_and_separate_eyes(tmp_path: Path, buoy_case: dict):
    (tmp_path / "case1.json").write_text(json.dumps(buoy_case))
    [export] = unpack(render(tmp_path, tmp_path / "replay.html").read_text())
    assert export == buoy_case
    rig = export["assumptions"]["bridle"]
    for frame in export["frames"]:
        lines = {line["id"]: line for line in frame["lines"]}
        outer, inner = lines["O3"], lines["I1"]
        for key in ("bridle_upper", "bridle_lower"):
            assert outer[key][0] == inner[key][0]
            assert outer[key][1][1] < outer[key][0][1] < inner[key][1][1]
            for line in (outer, inner):
                assert line[key + "_N"] >= 0
        for line in (outer, inner):
            top, bottom = line["bridle_upper"][1], line["bridle_lower"][1]
            assert bottom == line["nodes"][-1]
            assert top[:2] == bottom[:2] == line["buoy_center"][:2]
            assert top[2] - bottom[2] == pytest.approx(
                rig["eye_above_center_m"] + rig["eye_below_center_m"], abs=0.00051
            )


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("bridle_upper", [[0, 0, 0], [99, 0, 0]], "stem"),
        ("bridle_lower", [[0, 0, 0]], "two 3D points"),
        ("buoy_center", [0, 0, 0], "stem"),
        ("bridle_lower_N", -1, "nonnegative"),
        ("bridle_upper_N", float("nan"), "finite"),
        ("bridle_lower_N", None, "finite"),
    ],
)
def test_invalid_rig_cannot_enter_replay(tmp_path: Path, buoy_case: dict, field, value, message):
    buoy_case["frames"][-1]["lines"][-1][field] = value
    (tmp_path / "case1.json").write_text(json.dumps(buoy_case))
    with pytest.raises(ValueError, match=message):
        render(tmp_path, tmp_path / "replay.html")


@pytest.mark.parametrize("key", ["bridle_upper", "bridle_lower"])
@pytest.mark.parametrize("error", [-0.001, 0.001])
def test_bridle_meets_the_post_and_net_edge(
    tmp_path: Path, buoy_case: dict, key: str, error: float
):
    line = buoy_case["frames"][-1]["lines"][0]
    line[key][0][2] += error
    (tmp_path / "case1.json").write_text(json.dumps(buoy_case))
    with pytest.raises(ValueError, match="detached from the net post"):
        render(tmp_path, tmp_path / "replay.html")


def test_shared_eye_rejected_even_when_lower_end_is_correct(tmp_path: Path, buoy_case: dict):
    line = buoy_case["frames"][-1]["lines"][0]
    line["bridle_upper"][1] = line["nodes"][-1]
    (tmp_path / "case1.json").write_text(json.dumps(buoy_case))
    with pytest.raises(ValueError, match="separate eyes"):
        render(tmp_path, tmp_path / "replay.html")


def test_old_shared_eye_configuration_is_rejected(tmp_path: Path, buoy_case: dict):
    del buoy_case["assumptions"]["bridle"]["eye_above_center_m"]
    for frame in buoy_case["frames"]:
        for line in frame["lines"]:
            line["bridle_upper"][1] = line["nodes"][-1]
    (tmp_path / "case1.json").write_text(json.dumps(buoy_case))
    with pytest.raises(ValueError, match="buoy and bridle dimensions"):
        render(tmp_path, tmp_path / "replay.html")


def test_rope_at_upper_eye_rejected(tmp_path: Path, buoy_case: dict):
    line = buoy_case["frames"][-1]["lines"][0]
    line["nodes"][-1] = line["bridle_upper"][1]
    (tmp_path / "case1.json").write_text(json.dumps(buoy_case))
    with pytest.raises(ValueError, match="lower eye"):
        render(tmp_path, tmp_path / "replay.html")


def test_distinct_moorings_cannot_share_one_buoy(tmp_path: Path, buoy_case: dict):
    lines = {line["id"]: line for line in buoy_case["frames"][0]["lines"]}
    outer, inner = lines["O3"], lines["I1"]
    inner["nodes"][-1] = outer["nodes"][-1]
    for field in ("buoy_center", "bridle_upper", "bridle_lower"):
        inner[field] = outer[field]
    (tmp_path / "case1.json").write_text(json.dumps(buoy_case))
    with pytest.raises(ValueError, match="distinct buoy eyes"):
        render(tmp_path, tmp_path / "replay.html")


@pytest.mark.parametrize(
    ("key", "reason"),
    [
        ("eye_above_center_m", "above the top float"),
        ("eye_below_center_m", "below the bottom float"),
    ],
)
def test_eye_must_clear_both_floats(tmp_path: Path, buoy_case: dict, key: str, reason: str):
    rig = buoy_case["assumptions"]["bridle"]
    rig[key] = rig["float_height_m"] / 2
    (tmp_path / "case1.json").write_text(json.dumps(buoy_case))
    with pytest.raises(ValueError, match=reason):
        render(tmp_path, tmp_path / "replay.html")


def test_peak_links_keep_seeds_distinct_and_private_runs_isolated(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    SOURCE.mkdir(parents=True)
    PEAKS.mkdir()
    regular = sample("case1")
    (SOURCE / "case1.json").write_text(json.dumps(regular))
    records = {}
    for seed in (17, 43):
        link = f"d-{seed}"
        peak = sample("swan-d")
        peak.update(
            title=f"Sea D · {seed} · 30 min peak",
            full_duration_s=1800,
            excerpt_start_s=seed + 0.5,
            seed=seed,
            wave={"kind": "directional", "components": [[0.2, -0.11, 0.29, 1.05, -2.7]]},
            peak_240hz_line="I1",
            peak_240hz_N=123.45 + seed,
            peak_240hz_time_s=seed + 0.5125,
        )
        peak["frames"][1]["lines"][0]["tension_N"] = 95 + seed
        records[link] = peak
        (PEAKS / f"{link}.json").write_text(json.dumps(peak))

    html = render().read_text()
    assert unpack(html) == [regular]
    assert regular["title"] not in html
    for link, peak in records.items():
        assert f'<option value="{link}">{peak["title"]}</option>' in html
    assert unpack_peaks(html) == records

    private = tmp_path / "custom"
    private.mkdir()
    (private / "d-17.json").write_text(json.dumps(sample("d-17")))
    html = render(private).read_text()
    assert unpack(html) == [sample("d-17")]
    assert not unpack_peaks(html)
    assert '<option value="d-17">' not in html

    (PEAKS / "d-17.json").write_text(json.dumps(records["d-43"]))
    with pytest.raises(ValueError, match="state or seed"):
        render()


@pytest.mark.parametrize("archive", sorted(PEAKS.glob("*.json"))[:1])
def test_archived_peak_retains_all_frames_and_full_rate_diagnostics(
    archive: Path, tmp_path: Path, monkeypatch
):
    data = archive.read_bytes()
    record = json.loads(data)
    monkeypatch.chdir(tmp_path)
    SOURCE.mkdir(parents=True)
    (SOURCE / "case1.json").write_text(json.dumps(sample("case1")))
    PEAKS.mkdir()
    (tmp_path / PEAKS / archive.name).write_bytes(data)
    pages = unpack_peaks(render().read_text())
    assert pages == {archive.stem: record}
    peak = pages[archive.stem]
    assert len(peak["frames"]) == 20 * peak["fps"] + 1
    assert peak["peak_240hz_line"] in {line["id"] for line in peak["frames"][0]["lines"]}
    assert 0 <= peak["peak_240hz_time_s"] - peak["excerpt_start_s"] <= 20
    sampled = max(line["tension_N"] for frame in peak["frames"] for line in frame["lines"])
    assert sampled <= peak["peak_240hz_N"] + 0.06  # Stored loads round to 0.1 N and 0.01 N.
