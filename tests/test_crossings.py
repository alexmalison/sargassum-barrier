import base64
import json
import re
import zlib

import pytest

from barrier import crossings


@pytest.fixture
def pulse(monkeypatch):
    """An event halfway between replay frames must survive independent of frame rounding."""

    def simulate(cfg, *, duration, history, freeboard_trace, **kwargs):
        assert history.hz == 240
        above = cfg["case"] == "above"
        value = 5 if above else 4
        history.anchor.fill(0)
        history.anchor[5, -1] = (3, -4) if above else (0, -4)
        history.axial.fill(0)
        history.axial[5] = value
        history.segment[5] = 49
        if freeboard_trace is not None:
            assert cfg["heave"] and duration == 10
            freeboard_trace.fill(0.5)
            freeboard_trace[5, 13] = -0.001 if above else 0.01
        else:
            assert duration == 16
        return {
            "case": cfg["case"],
            "title": cfg["title"],
            "depth_m": 7.1,
            "frames": [
                {
                    "t_s": t,
                    "lines": [
                        {"id": "I1", "chain_end": 1, "nodes": [[0, 1, -8], [0, 2, -7], [0, 3, 0]]}
                    ],
                }
                for t in (0, 1 / 24)
            ],
        }

    monkeypatch.setattr(crossings, "simulate", simulate)


def bracket(metric: str) -> crossings.Pair:
    wet = metric == "freeboard"
    return crossings.Pair(
        "reverse",
        metric,
        "Reverse current",
        "current_mps",
        0 if wet else 4.5,
        {
            "setting": -1,
            "inputs": {"current_mps": -1, "period_s": 8},
            "expected": -0.001 if wet else 5,
        },
        {
            "setting": -0.5,
            "inputs": {"current_mps": -0.5, "period_s": 8},
            "expected": 0.01 if wet else 4,
        },
    )


@pytest.mark.parametrize("metric", ["anchor", "axial", "freeboard"])
def test_both_linked_cases_capture_between_frame_events(tmp_path, monkeypatch, pulse, metric):
    monkeypatch.setattr(crossings.replay, "REPORT", tmp_path / "replay.html")
    monkeypatch.setattr(crossings, "OUTPUT", tmp_path / "crossings")
    pair = bracket(metric)
    output = crossings.build(pair)
    assert output.name == f"{metric}-reverse.html"
    html = output.read_text()
    target = "../limits.html#wet" if metric == "freeboard" else "../limits.html"
    assert f'href="{target}"' in html
    assert f'data-player="../three.html?case={metric}-reverse-"' in html
    assert html.index('<option value="above">') < html.index('<option value="below">')
    match = re.search(
        r'<script id="samples" type="application/octet-stream">([^<]+)</script>', html
    )
    assert match
    cases = json.loads(zlib.decompress(base64.b64decode(match[1])))
    assert [c["case"] for c in cases] == ["above", "below"]
    for record, expected in zip(cases, (pair.above, pair.below), strict=True):
        e = record["crossing"]
        assert e["hz"] == 240 and e["index"] == 5
        assert e["wave_flags"] == crossings.limits.wave_flags(2, 8, 7.1)
        assert e["trace"][5] == e["value"] == expected["expected"]
        assert e["value"] not in e["trace"][::10]
        assert e["setting"] == expected["setting"]
        if metric == "anchor":
            assert e["line"] == "I1" and e["vertical_N"] == -4
        else:
            assert e["locations"][5] == (13 if metric == "freeboard" else 49)


def test_site_links_excluded_from_private_and_standalone_exports(tmp_path, monkeypatch, pulse):
    sample = crossings.run(bracket("anchor"), True)
    del sample["crossing"]
    monkeypatch.chdir(tmp_path)
    source = crossings.replay.SOURCE
    source.mkdir(parents=True)
    (source / "case1.json").write_text(json.dumps(sample))
    public = crossings.replay.render().read_text()
    assert 'href="../index.html"' in public and 'href="limits.html"' in public
    standalone = crossings.replay.render(output=tmp_path / "standalone.html").read_text()
    assert '<nav class="report-nav"' not in standalone
    private = tmp_path / "private"
    private.mkdir()
    (private / "mine.json").write_text(json.dumps(sample))
    assert '<nav class="report-nav"' not in crossings.replay.render(private).read_text()


def test_rejects_stale_or_wrong_side_results():
    pair = bracket("freeboard")
    with pytest.raises(ValueError, match="disagrees"):
        crossings.verify(pair, False, 0.01001)
    pair.above["expected"] = 0
    with pytest.raises(ValueError, match="disagrees"):
        crossings.verify(pair, True, 0.0000001)
    with pytest.raises(ValueError, match="disagrees"):
        crossings.verify(bracket("anchor"), True, float("nan"))


def test_only_bracketed_paths_and_signed_inputs(tmp_path, monkeypatch):
    loads = tmp_path / "loads"
    heave = tmp_path / "heave"
    loads.mkdir()
    heave.mkdir()
    monkeypatch.setattr(crossings.limits, "OUTPUT", loads)
    monkeypatch.setattr(crossings.freeboard, "OUTPUT", heave)
    level = json.loads(crossings.limits.CONFIG.read_text())["references"]["anchor"]["level_N"]
    (loads / "brackets.csv").write_text(
        "path,status,reference,metric,level_N,upper,lower,upper_peak_N,lower_peak_N\n"
        f"combined_blocked,bracketed,anchor,anchor_N,{level},1.21,1.1,59000,56000\n"
        "combined,not reached,axial,axial_N,156906.4,,,,\n"
    )
    (heave / "brackets.csv").write_text(
        "path,clear_current_mps,wet_current_mps,clear_freeboard_m,wet_freeboard_m\n"
        "reverse,-1,-1.125,0.03,-0.04\n"
    )
    combined, reverse = crossings.pairs()
    assert combined.above["inputs"]["period_s"] == 5.5
    assert combined.below["inputs"]["blocked_fraction"] == 0.6
    assert reverse.above["inputs"]["current_mps"] == -1.125
    assert reverse.below["inputs"]["wind_mps"] == 0
