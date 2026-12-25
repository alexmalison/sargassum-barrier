"""The browser's load solver against MoorDyn, and its saved mooring layouts."""

import csv
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from barrier import extension, live_view
from barrier.route import DESTINATION
from barrier.simulate import case_config

SOLVER = "".join(
    (Path("src/barrier/three") / name).read_text() for name in ("loads.js", "buildup.js")
)


@pytest.fixture(scope="module")
def saved() -> dict:
    return json.loads(live_view.DESTINATION.read_text())


def javascript(body: str, *args) -> dict:
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node is not installed")
    script = (
        f"{SOLVER}\nconst args={json.dumps(args)};\nconsole.log(JSON.stringify((()=>{{{body}}})()))"
    )
    done = subprocess.run([node, "-"], input=script, capture_output=True, text=True, check=True)
    return json.loads(done.stdout)


@pytest.mark.parametrize("angle", [-59, -25, 13])
def test_saved_layouts_match_the_model(saved, angle):
    model = extension.assemble(case_config("case1"), "high", angle)
    legs = [leg for leg in model["legs"] if leg["part"] == "extension"]
    rows = saved["profiles"]["high"]["turned"][angle - saved["least_deg"]]
    assert [row[0] for row in rows] == [leg["id"] for leg in legs]
    assert [row[6] for row in rows] == [leg["rope_m"] for leg in legs]
    assert np.allclose([row[3:5] for row in rows], [leg["anchor"] for leg in legs], atol=0.006)


@pytest.mark.parametrize(
    ("stem", "tension", "worst"),
    [("case1-h0", "optimized", 600), ("case1", "optimized", 1500), ("case1-high-h5", "high", 3000)],
)
def test_live_peaks_follow_moordyn(saved, stem, tension, worst):
    case = json.loads((DESTINATION / f"{stem}.json").read_text())
    with (DESTINATION / f"{stem}-legs.csv").open() as stream:
        reference = {row["id"]: float(row["tension_N"]) for row in csv.DictReader(stream)}
    result = javascript(
        """const [saved,spec,wave,tension]=args;const layout=liveLayout(saved,tension,null);
        const r=solveLoads(spec,wave,layout,{current:[0,spec.current_mps],wind:[0,spec.wind_mps],
          blocked:layout.posts.map(()=>spec.blocked_fraction)});
        return {ids:layout.legs.map(l=>l.id),peak:[...r.peak.tension_N],drift:r.drift_m}""",
        saved,
        case["assumptions"],
        case["wave"],
        tension,
    )
    assert result["drift"] < 0.01
    error = [abs(p - reference[i]) for i, p in zip(result["ids"], result["peak"], strict=True)]
    assert len(error) == 45 and max(error) < worst and np.median(error) < worst / 2


def test_build_up_keeps_its_mass_and_depends_on_grip(saved):
    spec = json.loads((DESTINATION / "case1-h0.json").read_text())["assumptions"]
    result = javascript(
        """const [saved,spec]=args;const layout=liveLayout(saved,"optimized",null);
        const run=(drift,grip,hours,cover=.01)=>{const b=buildUp(spec,layout,{drift,grip,hours,cover,
          clogged:0,closed:false,caught:new Array(75).fill(8)});
          return {...b,most:Math.max(...b.blocked)}};
        const drift=[-.05,.55],caught=new Array(75).fill(8);
        const test=(current,escape=.35)=>buildUp(spec,layout,{drift,current,grip:.5,hours:24,
          cover:.01,clogged:0,closed:false,caught,escape});
        const under=test(drift);
        return {under:{...under,most:Math.max(...under.blocked),all:under.leakage.every(p=>p===1),
            partial:test([-.05,.3]).leakage.some(p=>p>0 && p<1),
            along:test([-.5,.0]).leakage.some(Boolean),
            never:test(drift,0).leakage.some(Boolean)},
          along:run([-.3,.1],.5,24),onto:run([-.05,.3],.5,24),none:run([-.05,.3],.5,0),
          flood:run([0,1],.5,72,.2)}""",
        saved,
        spec,
    )
    for case in result.values():
        total = case["held_t"] + case["off_t"] + case["under_t"] + case["past_t"]
        assert case["arrived_t"] == pytest.approx(total)
    # Flow along the net carries the mats off its end. Flow square to it leaves them there.
    assert result["along"]["off_t"] > 0.8 * result["along"]["arrived_t"]
    assert result["onto"]["off_t"] == 0
    assert result["onto"]["most"] > 2 * result["along"]["most"]
    assert result["none"]["most"] == 0
    # A current faster than the limit, square to the net, takes everything under it.
    under = result["under"]
    assert under["all"] and under["held_t"] == 0 and under["most"] == 0
    assert under["under_t"] == pytest.approx(under["arrived_t"]) and under["arrived_t"] > 0
    assert under["partial"] and not (under["along"] or under["never"])
    assert result["flood"]["most"] == 1 and result["flood"]["past_t"] > 0


def test_scenario_loads_recover_uniform_reference(saved):
    """On a flat bed the local wave and current equations reduce to the reference replay."""
    spec = json.loads((DESTINATION / "case1-h1.json").read_text())["assumptions"]
    result = javascript(
        """const [saved,spec]=args,layout=liveLayout(saved,"optimized",null);
        const y0=layout.posts[0][1];
        for(const p of layout.posts) p[1]-=y0;
        for(const leg of layout.legs) {leg.y-=y0; leg.depth_m=7.5;}
        layout.depth.fill(7.5);
        const w=2*Math.PI/spec.period_s, g=spec.g_m_s2;
        let lo=0,hi=1;
        for(let n=0;n<60;n++) {
          const k=(lo+hi)/2;
          if(g*k*Math.tanh(7.5*k)<w*w) lo=k; else hi=k;
        }
        const load={current:[-.1,.08],wind:[2,3],blocked:layout.posts.map(()=>.2)};
        const wave={k_rad_m:hi,omega_rad_s:w,amplitude_m:.5};
        const ref=solveLoads(spec,wave,layout,load);
        const nodes=layout.posts.map(()=>({current:load.current,dx:0,dy:1,rms:1}));
        const r=scenarioPeaks(spec,layout,load,{nodes,period:spec.period_s,level:0});
        return {net:r.net-ref.peak_net_N,errors:Object.entries(r.peaks).map(
          ([key,p])=>p.force-Math.max(...ref.peak[key]))}""",
        saved,
        spec,
    )
    assert abs(result["net"]) < 0.01
    assert len(result["errors"]) == 4 and max(map(abs, result["errors"])) < 0.01
