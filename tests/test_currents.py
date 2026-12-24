"""The browser's solver for the waves and currents in the bay."""

import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

VIEW = Path("src/barrier/three")
CHART = """
const site=(()=>{const t=require("fs").readFileSync("reports/assets/site.js","utf8");
  return JSON.parse(t.slice(t.indexOf("{"),t.lastIndexOf("}")+1))})(),g=site.grid;
const open=k=>require("zlib").inflateSync(Buffer.from(g[k],"base64"));
const cm=open("height_cm");
const chart={...g,height:Float32Array.from(new Int16Array(cm.buffer.slice(cm.byteOffset,
  cm.byteOffset+cm.length)),v=>v/100),kind:open("kind"),classes:open("cover")};
"""


def javascript(body: str, *args) -> dict:
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node is not installed")
    source = (VIEW / "currents.js").read_text()
    script = (
        f"{source}\n{CHART}\nconst args={json.dumps(args)};"
        f"\nconsole.log(JSON.stringify((()=>{{{body}}})()))"
    )
    done = subprocess.run([node, "-"], input=script, capture_output=True, text=True, check=True)
    return json.loads(done.stdout)


def solve(height=1.2, period=6.4, toward=(-0.26, 0.97), current=(-0.2, 0), wind=(-2.9, 3.2)):
    result = javascript(
        """const r=bayCurrents(chart,args[0]);
        return Object.fromEntries(Object.entries(r).map(([k,v])=>[k,v.length?[...v]:v]))""",
        dict(current=current, wind=wind, wave=dict(height=height, period=period, toward=toward)),
    )
    shape = result["ny"], result["nx"]
    return {k: np.reshape(v, shape) if isinstance(v, list) else v for k, v in result.items()}


def mean(flow, name, x0, x1, y0, y1):
    x = flow["x0"] + (np.arange(flow["nx"]) + 0.5) * flow["step"]
    y = flow["y0"] + (np.arange(flow["ny"]) + 0.5) * flow["step"]
    here = np.ix_((y > y0) & (y < y1), (x > x0) & (x < x1))
    return flow[name][here][flow["wet"][here] == 1].mean()


# Conditions of the drone photograph of 15 April 2026, 10:38. Wind and waves from the Open-Meteo
# archive; the current along the coast is the one value chosen to suit the photograph.
@pytest.fixture(scope="module")
def april() -> dict:
    return solve()


def test_water_enters_over_the_reefs_and_leaves_by_the_middle(april):
    assert april["leak"] < 0.005
    assert mean(april, "v", -280, -200, 180, 260) > 0.05
    assert mean(april, "v", 380, 430, 240, 320) > 0.05
    assert mean(april, "v", 0, 100, 200, 320) < -0.05
    # What is set is the current at the barrier.
    assert mean(april, "u", -300, 350, -60, -10) == pytest.approx(-0.2, abs=0.04)


# White water in drone photographs laid on the map, as shares of the north reef, the south
# reef, the deep gap between them and the water from 300 to 430 m. Photographs of the days with
# the heights and periods given, from the Open-Meteo archive.
photographed = {
    "2026-04-15": ((1.12, 6.4), (0.115, 0.126, 0.000, 0.023)),
    "2026-03-16": ((1.24, 5.9), (0.132, 0.091, 0.022, 0.037)),
    "2026-02-28": ((0.66, 6.25), (0.015, 0.038, 0.000, 0.001)),
    "2025-06-09": ((0.84, 5.9), (0.049, 0.062, 0.000, 0.002)),
    "2025-05-15": ((0.88, 5.15), (0.103, 0.063, 0.002, 0.013)),
}


@pytest.mark.parametrize("day", photographed)
def test_the_sea_is_white_where_the_photographs_show_it(day):
    (height, period), seen = photographed[day]
    flow = solve(height=height, period=period, toward=(0, 1))
    places = [
        (200, 430, 150, 290),
        (-330, -120, 120, 290),
        (-110, 170, 120, 290),
        (-300, 420, 300, 430),
    ]
    white = [mean(flow, "white", *place) for place in places]
    assert white == pytest.approx(seen, abs=0.08)
    # Calm behind the reefs, as in every photograph.
    assert white[3] < 0.05 and white[2] < 0.03


def test_the_north_reef_breaks_in_one_line(april):
    """About a quarter white in the strip and calm on either side, as photographed."""
    assert mean(april, "white", 240, 420, 195, 230) > 0.2
    assert mean(april, "white", 240, 420, 240, 300) < 0.03
    assert mean(april, "white", 240, 420, 130, 170) < 0.05


def test_taller_waves_break_farther_out():
    """The outer edge of the surf on both reefs moves to sea as the waves grow."""
    for x0, x1 in [(260, 420), (-300, -200)]:
        edges = []
        for height in (0.5, 1, 1.5, 2, 3):
            flow = solve(height=height, period=6.5, toward=(0, 1))
            rows = np.arange(-60, 260, 10)
            edges.append(next(y for y in rows if mean(flow, "white", x0, x1, y, y + 10) > 0.05))
        assert edges == sorted(edges, reverse=True) and edges[0] - edges[-1] > 80


def test_wave_power_and_breaking_on_the_barrier():
    """Power follows linear theory, and breaking starts at the shallow south end."""
    rows = javascript(
        """const line=JSON.parse(args[0]),grid=bayGrid(chart,10),out=[];
        for(const period of [5,6.5,8,10]){const row={period,seas:[]};
          for(const height of [1,2,3,4]){const wave={height,period,toward:[0,1]};
            row.seas.push(wavesOnLine(grid,bayWaves(grid,wave),line))}
          row.first=seaThatBreaks(grid,{period,toward:[0,1]},line,.001);
          row.often=seaThatBreaks(grid,{period,toward:[0,1]},line,.01);out.push(row)}
        return out""",
        json.dumps([[x, 0] for x in range(-380, 365, 5)]),
    )
    for row in rows:
        calm = row["seas"][0]
        omega = 2 * np.pi / row["period"]
        k = next(k for k in np.arange(0.01, 1, 1e-5) if 9.81 * k * np.tanh(k * 7.4) > omega**2)
        group = omega / k * (0.5 + k * 7.4 / np.sinh(2 * k * 7.4))
        assert calm["power"] == pytest.approx(
            1025 * 9.81 * calm["height"] ** 2 / 16 * group, rel=0.07
        )
        assert calm["breaking"] < 1e-4
        shares = [sea["breaking"] for sea in row["seas"]]
        assert shares == sorted(shares) and shares[-1] > 0.01
        assert row["seas"][-1]["at"] < -200
        assert 0.2 < row["first"]["height"] < row["often"]["height"] < 3
        assert 8e3 < row["first"]["power"] < 12e3 and 14e3 < row["often"]["power"] < 21e3


def test_stained_water_keeps_to_the_photographed_side(april):
    """Follow the edge of the water that has passed the weed on the southern beach."""
    dx, wet = april["step"], april["wet"] == 1
    x = april["x0"] + (np.arange(april["nx"]) + 0.5) * dx
    y = april["y0"] + (np.arange(april["ny"]) + 0.5) * dx
    xx, yy = np.meshgrid(x, y)
    near = np.zeros_like(wet)
    near[2:-2, 2:-2] = ~(
        wet[2:-2, 2:-2] & wet[4:, 2:-2] & wet[:-4, 2:-2] & wet[2:-2, 4:] & wet[2:-2, :-4]
    )
    source = wet & near & (xx > -290) & (xx < 60) & (yy > 380)
    u, v = april["u"], april["v"]
    stain, dt = np.zeros(wet.shape), 3.0

    def beside(axis, step):
        moved = np.roll(stain, -step, axis)
        return np.where(np.roll(wet, -step, axis), moved, stain)

    for _ in range(3600):
        west, east, south, north = beside(1, -1), beside(1, 1), beside(0, -1), beside(0, 1)
        moved = np.where(u > 0, u * (stain - west), u * (east - stain)) + np.where(
            v > 0, v * (stain - south), v * (north - stain)
        )
        mixed = 0.3 / dx * (west + east + south + north - 4 * stain)
        stain = np.where(wet, stain + dt / dx * (mixed - moved), 0)
        stain[source] = 1
    # Read off the photograph after fitting it to the coast and the barrier, to about 20 m.
    photograph = {500: 58, 300: 16, 200: 2, 100: -60, 50: -92}
    columns = (x > -300) & (x < 260)
    edge = {
        row: x[columns][np.argmin(np.gradient(stain[int((row - y[0]) / dx + 0.5)][columns]))]
        for row in photograph
    }
    assert max(abs(edge[row] - photograph[row]) for row in photograph) < 40, edge


def test_a_finer_grid_and_a_longer_run_change_little():
    result = javascript(
        """const c={current:[-.2,0],wind:[-1,7.9],wave:{height:2,period:5,toward:[0,1]}};
        const quick=bayCurrents(chart,c),long=bayFlow(bayGrid(chart,10),c,{seconds:7200,still:0});
        let worst=0;quick.u.forEach((u,n)=>worst=Math.max(worst,Math.hypot(u-long.u[n],quick.v[n]-long.v[n])));
        const rough=bayGrid(chart,20),r=bayFlow(rough,c);let sum=0,size=0,wet=0;
        for(let j=0;j<rough.ny-1;j++)for(let i=8;i<rough.nx-8;i++){const n=j*rough.nx+i;if(!rough.depth[n])continue;
          const m=[0,1,quick.nx,quick.nx+1].map(k=>2*j*quick.nx+2*i+k);if(!m.every(k=>quick.wet[k]))continue;
          const f=a=>m.reduce((s,k)=>s+a[k]/4,0);sum+=Math.hypot(r.u[n]-f(quick.u),r.v[n]-f(quick.v));
          size+=Math.hypot(f(quick.u),f(quick.v));wet++}
        return {worst,rough:sum/size,wet}"""
    )
    assert result["worst"] < 0.01
    assert result["wet"] > 1000 and result["rough"] < 0.25


def test_an_even_coast_gives_the_known_flow():
    """Current alone over a flat bed keeps its speed, and waves keep their energy flux."""
    result = javascript(
        """const nx=60,ny=40,size=nx*ny,f=v=>new Float64Array(size).fill(v);
        const grid={nx,ny,step:10,x0:0,y0:0,skirt:0,depth:f(5),cd:f(.015),fw:f(0)};
        const still={height:0,period:5,toward:[0,1]};
        const flow=bayFlow(grid,{current:[.3,0],wind:[0,0],wave:still},{seconds:3600});
        const slope=grid.depth.map((_,n)=>12-Math.floor(n/nx)*.2);
        const w=bayWaves({...grid,depth:slope},{height:.4,period:6,toward:[0,1]});
        const wind=bayFlow(grid,{current:[0,0],wind:[0,10],wave:still},{seconds:3600,still:0});
        const row=j=>w.hrms[j*nx+30];
        return {u:[Math.min(...flow.u),Math.max(...flow.u)],v:Math.max(...flow.v.map(Math.abs)),
          far:row(0),near:row(35),setup:wind.setup[38*nx+30]-wind.setup[8*nx+30],
          pull:windPull([0,10])[1]}"""
    )
    # Drag balances the slope of the sea at 7 m, so 5 m of water runs sqrt(5/7) as fast.
    assert result["u"] == pytest.approx([0.3 * (5 / 7) ** 0.5] * 2, abs=0.01)
    assert result["v"] < 0.01

    def flux(depth, height):
        k = next(
            k for k in np.arange(0.01, 1, 1e-5) if 9.81 * k * np.tanh(k * depth) > (np.pi / 3) ** 2
        )
        return height**2 * (1 + 2 * k * depth / np.sinh(2 * k * depth)) / k

    # The spread of directions narrows as the waves turn, which costs a little height.
    assert flux(12, result["far"]) == pytest.approx(flux(5, result["near"]), rel=0.06)
    # A wind on to a closed shore piles the water up until the slope holds it.
    assert result["setup"] == pytest.approx(result["pull"] * 300 / (9.81 * 5), rel=0.05)
