// Exercise the same grouping and comparison functions as the viewer.
const assert = require("node:assert/strict");
const source = require("node:fs").readFileSync("src/barrier/three/breakers.js", "utf8");
const { breakingZones, comparisonAlerts } =
  new Function(source + ";return {breakingZones, comparisonAlerts}")();

// A 40 m main barrier and 20 m arm, with the worst conditions at the free tip.
const line = Array.from({length: 25}, (_, i) => [i * 2.5, 0]);
const grid = {
  step: 10, nx: 7, ny: 1, x0: 0, y0: 0,
  depth: [6, 5, 4, 5, 5, 4, 3],
  over: Float32Array.from([0.001, 0.004, 0, 0.01, 0.01, 0.008, 0.05]),
  power: [60, 50, 40, 50, 50, 40, 30],
  hrms: [2, 2, 2, 2, 2, 2, 1],
};
const zones = breakingZones(grid, line, 17, 2.5);
assert.deepEqual(zones.map(z => [z.ext, z.start, z.end, z.band]), [
  [true, 0, 20, 2], [false, 30, 40, 2], [false, 0, 20, 1],
]);
assert.deepEqual([zones[0].at, zones[0].power, zones[0].depth, zones[0].height], [20, 30, 3, Math.SQRT2]);
assert.equal(zones[2].power, 50);
assert.equal(breakingZones(grid, line.slice(0,17), 17, 2.5).length, 2);
grid.over.fill(0);
assert.deepEqual(breakingZones(grid, line, 17, 2.5), []);

const legs = [{id:"A",node:0}, {id:"B",node:20}];
const scenario = {net:900, peakSpan:16, byLeg:{
  anchor_N:[200,90], tension_N:[300,400], bridle_upper_N:[20,100], bridle_lower_N:[75,10],
}};
const alerts = refs => comparisonAlerts(scenario, legs, refs, 17, 2.5);
assert.deepEqual(alerts({}), []);
assert.deepEqual(alerts({anchor:200}).map(a => a.id), ["A"]);
assert.deepEqual(alerts({rope:350, tie:60, net:850}).map(a => [a.metric,a.ext,a.at]), [
  ["upper",true,10], ["lower",false,0], ["rope",true,10], ["net",true,1.25],
]);
assert.deepEqual(comparisonAlerts({error:"Exposed bed"}, legs, {net:5}, 17, 2.5), []);
console.log("Verified breaking thresholds, zones, local values and independent component references.");
