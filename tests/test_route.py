import json

import numpy as np
import pytest

from barrier import replay, route
from barrier.simulate import case_config


@pytest.fixture(scope="module")
def short():
    return route.simulate(case_config("case1"), warmup=3, duration=1)


def test_mapped_main_barrier_covers_all_750m_sections_and_anchors():
    cfg = case_config("case1")
    path = route.course(cfg)
    legs = route.layout(cfg, path)
    assert len(path["rest"]) == 751
    assert path["chainage"][-1] - path["chainage"][0] == pytest.approx(750.0)
    offshore = [leg for leg in legs if leg["side"] == "offshore"]
    inshore = [leg for leg in legs if leg["side"] == "inshore"]
    assert len(offshore) == 31 and len(inshore) == 14
    # Moorings meet the net only at the doubled posts, one offshore leg at every 25 m joint.
    assert [leg["node"] for leg in offshore] == list(range(0, 751, 25))
    nodes = [leg["node"] for leg in inshore]
    assert nodes[0] == 0 and nodes[-1] == 750 and nodes == sorted(set(nodes))
    assert all(node % 25 == 0 for node in nodes) and max(np.diff(nodes)) <= 100
    # The barrier lies along its line where the anchors are opposite their joints on average.
    work = path["rest"] + [0, path["plan"]["target_surge_m"]]
    tangent = np.gradient(work, axis=0)
    tangent /= np.linalg.norm(tangent, axis=1)[:, None]
    slip = [(leg["anchor"] - work[leg["node"]]) @ tangent[leg["node"]] for leg in offshore[1:-1]]
    assert abs(np.mean(slip)) < 1 and np.abs(slip).max() < 18
    assert offshore[0]["id"] == "79F" and offshore[-1]["id"] == "32"
    assert inshore[0]["id"] == "77F" and inshore[-1]["id"] == "63"
    assert "86F" not in {leg["id"] for leg in legs}
    assert "Anclajes Abril 2026" not in {leg["id"] for leg in legs}
    for leg in legs:
        assert leg["chain_m"] == pytest.approx(cfg["chain_m"])
        assert leg["rope_m"] > 8.0
        assert 3 < leg["depth_m"] < 12
        assert leg["depth_source"] in {
            "2025 echo sounding at anchor",
            "satellite at anchor",
        }
    assert sum(leg["depth_source"] == "2025 echo sounding at anchor" for leg in legs) >= 40
    # Working barrier sits roughly along the center line between offshore and inshore anchors.
    target = path["plan"]["target_surge_m"]
    work_y = path["rest"][:, 1] + target
    ox = np.array([leg["anchor"][0] for leg in offshore])
    oy = np.array([leg["anchor"][1] for leg in offshore])
    ix = np.array([leg["anchor"][0] for leg in inshore])
    iy = np.array([leg["anchor"][1] for leg in inshore])
    order_o, order_i = np.argsort(ox), np.argsort(ix)
    xs = path["rest"][:, 0]
    mid_y = 0.5 * (
        np.interp(xs, ox[order_o], oy[order_o]) + np.interp(xs, ix[order_i], iy[order_i])
    )
    assert float(np.sqrt(np.mean((work_y - mid_y) ** 2))) < 2.0


def test_synthetic_rule_still_repeats_the_pilot_pattern(tmp_path, monkeypatch):
    plan = json.loads(route.CONFIG.read_text())
    plan.update(include_south_section=False, use_mapped_anchors=False)
    source = tmp_path / "route.json"
    source.write_text(json.dumps(plan))
    monkeypatch.setattr(route, "CONFIG", source)
    cfg = case_config("case1")
    path = route.course(cfg)
    legs = route.layout(cfg, path)
    assert [leg["id"] for leg in legs] == [f"O{i:02d}" for i in range(1, 28)] + [
        f"I{i:02d}" for i in range(1, 8)
    ]
    middle = len(path["rest"]) // 2
    assert {(leg["node"] - middle) % 25 for leg in legs} == {0}
    assert {middle - 50, middle, middle + 50} <= {leg["node"] for leg in legs}
    for leg in legs:
        gap = leg["anchor"] - path["rest"][leg["node"]]
        assert np.hypot(*gap) == pytest.approx(cfg["horizontal_offset_m"])
        assert np.sign(gap[1]) == leg["sign"]
        assert 4 < leg["depth_m"] < 12
        assert leg["depth_source"] == "2025 echo sounding at anchor"


def test_listed_legs_replace_the_rule(tmp_path, monkeypatch):
    plan = json.loads(route.CONFIG.read_text())
    plan["moorings"] = [
        {"id": "north", "side": "offshore", "chainage_m": 400.2, "rope_m": 30, "offset_m": 24},
        {"id": "south", "side": "inshore", "chainage_m": 120.0},
    ]
    source = tmp_path / "route.json"
    source.write_text(json.dumps(plan))
    monkeypatch.setattr(route, "CONFIG", source)
    cfg = case_config("case1")
    legs = route.layout(cfg, route.course(cfg))
    assert [(leg["id"], leg["rope_m"], leg["offset_m"]) for leg in legs] == [
        ("north", 30, 24),
        ("south", cfg["rope_m"], cfg["horizontal_offset_m"]),
    ]
    assert abs(legs[0]["chainage_m"] - 400.2) <= plan["node_spacing_m"] / 2


def test_each_leg_keeps_its_own_bed_and_buoy(short):
    legs = short["route"]["legs"]
    assert len(short["frames"]) == 25 and len(legs) == 45
    for frame in short["frames"]:
        boom = np.array(frame["boom"])
        assert np.isfinite(boom).all() and len(boom) == 751
        for leg, line in zip(legs, frame["lines"], strict=True):
            nodes = np.array(line["nodes"])
            assert nodes[0, 2] == pytest.approx(-leg["depth_m"], abs=0.002)
            assert nodes[:, 2].min() > -leg["depth_m"] - 0.05
            assert line["bridle_upper"][0][:2] == frame["boom"][leg["node"]][:2]
            assert line["net_axial_N"] > 0
    assert all(leg["net_axial_N"] > 0 for leg in legs)
    by_id = {leg["id"]: leg for leg in legs}
    assert by_id["32"]["node"] == 750 and by_id["63"]["node"] == 750
    assert by_id["79F"]["node"] == 0 and by_id["77F"]["node"] == 0
    for end_id in ("32", "63", "79F", "77F"):
        assert by_id[end_id]["tension_N"] > 10_000


def test_whole_barrier_forces_balance_in_still_water():
    cfg: dict = case_config("case1")
    cfg.update(height_m=0.0)
    run = route.simulate(cfg, warmup=50, duration=1)
    frame = run["frames"][-1]
    place = np.array(frame["boom"])[:, :2]
    span = np.diff(place, axis=0)
    along = span / np.linalg.norm(span, axis=1)[:, None]
    facing = np.vstack([along[:1], along[:-1] + along[1:], along[-1:]])
    facing /= np.linalg.norm(facing, axis=1)[:, None]
    normal = np.column_stack((-facing[:, 1], facing[:, 0]))
    net, share = cfg["net"], cfg["blocked_fraction"]
    wet = cfg["draft_m"] * ((1 - share) * net["clean_cd"] + share * net["blocked_cd"])
    push = 0.5 * cfg["seawater_kg_m3"] * cfg["current_mps"] ** 2
    air = 0.5 * cfg["air_kg_m3"] * cfg["wind_mps"] ** 2 * cfg["freeboard_m"] * net["air_cd"]
    width = np.ones(len(place))
    width[[0, -1]] = 0.5
    drag = (width * normal[:, 1] ** 2 * (push * wet + air)) @ normal
    slip = facing[:, 1]
    drag = drag + (width * push * route.ALONG_CD_AREA * slip * np.abs(slip)) @ facing
    pull = np.zeros(2)
    for line in frame["lines"]:
        for key in ("bridle_upper", "bridle_lower"):
            post, eye = map(np.array, line[key])
            pull += (line[key + "_N"] * (eye - post) / np.linalg.norm(eye - post))[:2]
    # The barrier settles near where it is laid out, with both ends sharing the pull.
    path = route.course(cfg)
    slid = place[:, 0] - path["rest"][:, 0]
    assert np.abs(slid).max() < 2
    ends = {leg["id"]: leg["tension_N"] for leg in run["route"]["legs"]}
    assert min(ends[k] for k in ("32", "63", "79F", "77F")) > 8000
    # Every newton of drag must reach the buoys, along the line as well as across it.
    assert np.abs(drag + pull).max() < 0.02 * np.linalg.norm(drag)


def test_section_reads_as_a_pilot_case(short, tmp_path):
    cut = route.section(short)
    path = tmp_path / "case1.json"
    path.write_text(json.dumps(cut))
    case = replay._read_case(path)
    frame = case["frames"][0]
    assert len(frame["lines"]) == 45
    assert frame["lines"][0]["id"] == "79F" and frame["lines"][-1]["id"] == "63"
    # Posts may slide along the line, so stations are only near their nominal places.
    along = np.array([p[0] for p in frame["boom"]])
    assert len(along) == 101 and np.abs(along - np.arange(101)).max() < 4
    assert frame["route"]["lines"] == []
    first = case["route"]["section_first_node"]
    assert np.allclose(frame["route"]["boom"][first], frame["boom"][0], atol=0.006)


def test_fractional_height_has_distinct_viewer_case(tmp_path):
    path = route.run("case1", tmp_path, height_m=1.5, tension="high", warmup=2, duration=1)
    assert path.name == "case1-high-h1p5.json"
    case = replay._read_case(path)
    assert case["case"] == "route-case1-high-h1p5"
    assert case["wave"]["amplitude_m"] == 0.75
    assert "1.5 m wave" in case["title"]
    assert path.with_name("case1-high-h1p5-legs.csv").is_file()


def test_wave_height_override_writes_named_route_case(tmp_path):
    path = route.run("case1", tmp_path, height_m=0.0, warmup=2, duration=1)
    assert path.name == "case1-h0.json"
    case = replay._read_case(path)
    assert case["case"] == "route-case1-h0"
    assert case["wave"]["amplitude_m"] == 0.0
    assert (tmp_path / "case1-h0-legs.csv").is_file()
    # With no wave action, all 45 ropes stay lifted clear of the seabed and inshore chains rest on bed.
    legs = case["route"]["legs"]
    last = case["frames"][-1]["lines"]
    inshore_touch = 0
    for leg, line in zip(legs, last, strict=True):
        assert line["tension_N"] > 200.0
        rope_zs = [p[2] for p in line["nodes"][line["chain_end"] + 1 :]]
        assert min(rope_zs) > -leg["depth_m"] + 0.4
        chain_zs = [p[2] for p in line["nodes"][1 : line["chain_end"] + 1]]
        if leg["side"] == "inshore" and min(chain_zs) <= -leg["depth_m"] + 0.15:
            inshore_touch += 1
    assert inshore_touch >= 5
