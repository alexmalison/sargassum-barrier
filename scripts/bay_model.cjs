// Use the same chart, wind/current convention and first-contact solver as the viewer.
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const read = path => readFileSync(path, "utf8");
const js = name => read("src/barrier/three/" + name + ".js");
const data = read("reports/assets/site.js");
const site = JSON.parse(data.slice(data.indexOf("{"), data.lastIndexOf("}") + 1));
const saved = require("../data/derived/live-moorings.json");
const run = require("../data/derived/route/case1-h1.json");
const pattern = require("../data/site/april-2026-windrows.json");
const archive = require("../data/metocean/april-2026-drone.json");
const g = site.grid;
const unpack = k => require("node:zlib").inflateSync(Buffer.from(g[k], "base64"));
const cm = unpack("height_cm");
const chart = { ...g, kind: unpack("kind"), classes: unpack("cover"),
  height: Float32Array.from(new Int16Array(cm.buffer, cm.byteOffset, cm.length / 2), v => v / 100) };
const code = js("site");
const surveyed = new Function("chart", "const {x0,y0,nx,ny,step,height}=chart," +
  "clamp=(v,a,b)=>Math.min(b,Math.max(a,v));" +
  code.slice(code.indexOf("  function cell("), code.indexOf("  function nearest(")) +
  "return surveyed;")(chart);
const b = site.frame.grid_bearing_deg * Math.PI / 180;
const north = { x: Math.cos(b), z: -Math.sin(b) };
const { createDrift, seaState, driftWeather, localFlow, bayCurrents, liveLayout, scenarioPeaks,
  bearing, reachAxes, driftVelocity, arrivedFraction } = new Function("droneSurvey",
  ["loads", "buildup", "transport", "currents", "sargassum"].map(js).join("\n") +
  js("live").split("const liveSource")[0] +
  "const matSolver={heldMat,netCells,buildUp};return {createDrift,seaState,driftWeather,localFlow," +
  "bayCurrents,liveLayout,scenarioPeaks,bearing,reachAxes,driftVelocity,arrivedFraction};")({ pattern });
const layout = angle => liveLayout(saved, "optimized", angle);
const drift = createDrift(run, { north, surveyed }, { line: saved.posts, layout });
const arm = angle => {
  const theta = saved.straight_rad - angle * Math.PI / 180;
  const dir = [Math.cos(theta), Math.sin(theta)];
  return { angle, dir, normal: [-dir[1], dir[0]], length: 200, end: saved.posts.at(-1) };
};
function water(height = 1, toward = [0, 1]) {
  const wave = { height, period: seaState.period, toward, drawn: 5, number: run.wave.k_rad_m };
  const flow = bayCurrents(chart, { ...localFlow(north), level: seaState.level, inferredCrest: seaState.inferredCrest, wave });
  drift.weather(flow);
  return flow;
}
function check(angle = null, bare = false) {
  const result = drift.share(angle === null ? null : arm(angle), bare);
  const { supplied, initial, held, beach, rocks, outside, afloat, parts } = result.balance;
  const total = held + beach + rocks + outside + afloat;
  assert(Math.abs(total - supplied - initial) < 1e-7 * (1 + total), "Wet mass balance");
  assert(Math.abs(parts.reduce((a,b) => a+b) - beach) < 1e-7 * (1 + total));
  assert([held, beach, rocks, outside, afloat].every(m => m >= -1e-6));
  return result;
}
module.exports = { site, saved, run, archive, pattern, surveyed, north, driftWeather, seaState, layout,
  arm, drift, water, check, localFlow, scenarioPeaks, reachAxes, bearing, driftVelocity, arrivedFraction };
