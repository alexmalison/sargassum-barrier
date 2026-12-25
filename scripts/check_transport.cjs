const assert = require("node:assert/strict");
const { site, run, archive, pattern, north, seaState, driftWeather, layout, drift, water, check, localFlow,
  scenarioPeaks, reachAxes, bearing, arrivedFraction } = require("./bay_model.cjs");

assert.equal(arrivedFraction(10, 30, 20, 40), 0.5);
assert.equal(arrivedFraction(10, 30, 100, 40), 0);
assert.equal(arrivedFraction(0, 0, 40, 40), 1);
const land = [152, 153].map(wind_from => {
  Object.assign(driftWeather, { wind_from });
  water();
  return check().ashore;
});
console.log("24 h beach fractions for wind from 152 and 153 degrees", land);
assert(Math.abs(land[1] - land[0]) < 0.15);
const shore = (site.frame.grid_bearing_deg + 270) % 360;
const shares = [0.34, 0.36].map(current_mps => {
  Object.assign(driftWeather, { wind_mps: 0, current_mps, current_to: shore });
  water();
  return check().share;
});
console.log("24 h entry ratios for normal current 0.34 and 0.36 m/s", shares);
assert(shares[0] > 0 && shares[1] > shares[0] && shares[1] - shares[0] < 0.4);
Object.assign(seaState, { escape: 0, hours: 0.25 });
assert.equal(check().balance.beach, 0);
Object.assign(seaState, { influx: 50000, hours: 24, cover: 20 });
const flood = check();
assert(flood.build.past_t > 0 && flood.balance.beach > 1000000);
Object.assign(seaState, { initial: flood.build.inventory, influx: 0, hours: 0 });
assert(Math.abs(check().balance.held - flood.balance.held) < 0.001);
seaState.hours = 3;
driftWeather.current_to = (shore + 180) % 360;
water(0);
const reversed = check();
assert(reversed.balance.held === 0 && reversed.balance.initial > 0 && reversed.balance.supplied === 0);
Object.assign(seaState, { initial: null, hours: 24, cover: 1, escape: 0.35, influx: 100 });
driftWeather.current_mps = 0;
for (const [i, wind] of archive.archive.hours.entries()) {
  const wave = archive.marine.hours[i];
  Object.assign(driftWeather, { wind_mps: wind.wind_speed_10m, wind_from: wind.wind_direction_10m });
  seaState.period = wave.wave_period;
  water(wave.wave_height, reachAxes(bearing(wave.wave_direction + 180), north));
  const main = check(), both = check(-25);
  assert.equal(main.balance.supplied, both.balance.supplied);
  assert.equal(check(null, true).share, 1);
  console.log(wind.time, "main mass held, kg", main.balance.held, "entry ratios", main.share, both.share);
  if (i !== 3) continue;
  const overlap = ({ build }) => {
    let matched = 0;
    build.inventory.forEach((mass, j) => {
      const x = pattern.south_tip_px[0] + (pattern.north_tip_px[0] - pattern.south_tip_px[0]) *
        (j + 0.5) / build.inventory.length;
      if (pattern.contact_runs_x_px.some(([a, b]) => a <= x && x <= b)) matched += Math.abs(mass);
    });
    return matched / (1000 * build.held_t);
  };
  seaState.pattern = true;
  water(wave.wave_height, reachAxes(bearing(wave.wave_direction + 180), north));
  const rows = check();
  console.log("April 26 share of held mass beside visible patches, uniform / streaks",
    overlap(main), overlap(rows));
  assert(overlap(rows) > overlap(main));
}
Object.assign(driftWeather, { wind_from: 90, wind_mps: 4, current_mps: 0.2, current_to: 215 });
Object.assign(seaState, { pattern: false, period: 6.5 });
const levels = [-0.15, 0, 0.15].map(level => {
  seaState.level = level;
  water();
  const a = check(-25), tide = drift.forcing(-25);
  const forces = scenarioPeaks(run.assumptions, layout(-25), { ...localFlow(north), ...a.build }, tide);
  assert(forces.net > 0 && Object.values(forces.peaks).every(p => p.force > 0 && p.id));
  const entry = [-59, -25, 0, 20].map(angle => check(angle).share);
  console.log("Level, entry by angle, rope peak N, cycle displacement m", level, entry,
    forces.peaks.tension_N.force, forces.drift);
  return { entry, forces };
});
assert.notDeepEqual(levels[0].entry, levels[2].entry);
assert.notEqual(levels[0].forces.net, levels[2].forces.net);

// A small along-barrier residual, in both directions. This is a sensitivity
// test and makes no assumption about the phase or amplitude of the local tide.
seaState.level = 0;
const direction = bearing(215);
for (const change of [-0.03, 0.03]) {
  const [n, e] = direction.map((v, i) => 0.2 * v + change * bearing(site.frame.grid_bearing_deg)[i]);
  Object.assign(driftWeather, { current_mps: Math.hypot(n, e),
    current_to: (Math.atan2(e, n) * 180 / Math.PI + 360) % 360 });
  water();
  console.log("Along-barrier perturbation m/s and entry", change,
    [-59, -25, 0, 20].map(angle => check(angle).share));
}

Object.assign(driftWeather, { current_mps: 0.2, current_to: 215 });
seaState.inferredCrest = false;
water();
const chartEntry = [-59, -25, 0, 20].map(angle => check(angle).share);
console.log("Entry with chart depths alone", chartEntry);
assert.notDeepEqual(chartEntry, levels[1].entry);
