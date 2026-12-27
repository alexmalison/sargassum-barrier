// Uniform offshore drift for a single mat. A patch outline can behave differently.
const assert = require("node:assert/strict");
const { driftWeather, driftVelocity, seaState } = require("./bay_model.cjs");
const photo = require("../data/site/fortuna-2026-02-28.json");
const air = require("../data/metocean/fortuna-2026-02-28-wind.json");
const sea = require("../data/metocean/fortuna-2026-02-28-sea.json");
const hour = 3600000;
const time = Date.parse(photo.camera_timestamp + photo.assumed_utc_offset);
const nearest = Math.round(time / hour) * hour;
function value(data, field, unit, stamp) {
  assert.equal(data.utc_offset_seconds, 0);
  assert.equal(data.hourly_units[field], unit);
  const x = data.hourly[field][data.hourly.time.indexOf(stamp)];
  assert(Number.isFinite(x), "Missing " + field + " at " + stamp);
  return x;
}
// Choose axes with north along +x and east along -y for a geographic result.
function velocity() {
  const [n, minusE] = driftVelocity({ x: 1, z: 0 });
  const speed = Math.hypot(n, minusE);
  const to = (Math.atan2(-minusE, n) * 180 / Math.PI + 360) % 360;
  return { speed, to };
}
console.log("Fortuna camera time assumed UTC offset", photo.assumed_utc_offset,
  "· model inputs only · windage", seaState.windage, "%");
for (const delta of [-1, 0, 1]) {
  const stamp = new Date(nearest + delta * hour).toISOString().slice(0,16);
  const wind = value(air, "wind_speed_10m", "m/s", stamp);
  const from = value(air, "wind_direction_10m", "°", stamp);
  const current = value(sea, "ocean_current_velocity", "km/h", stamp) / 3.6;
  const to = value(sea, "ocean_current_direction", "°", stamp);
  Object.assign(driftWeather, { wind_mps: wind, wind_from: from,
    current_mps: current, current_to: to });
  const v = velocity();
  console.log(stamp+"Z", v.speed.toFixed(3), "m/s toward", v.to.toFixed(1),
    "degrees · steady drift in ten minutes", Math.round(v.speed*600), "m");
  // A hypothetical local current that cancels windage, never an observation.
  const cancel = wind * seaState.windage / 100;
  Object.assign(driftWeather, { current_mps: cancel, current_to: from });
  assert(velocity().speed < 1e-10);
  if (!delta) console.log("Exact cancellation would require", cancel.toFixed(3),
    "m/s toward", from, "degrees in the two-term model.");
}
