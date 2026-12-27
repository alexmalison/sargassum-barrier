// UTC grids intentionally have different offsets, as can happen across midnight.
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const H = 3600000;
function feed(url, now) {
  const wind = url.includes("/forecast");
  const fields = wind ? {
    wind_speed_10m: ["m/s", 7], wind_direction_10m: ["°", 98], wind_gusts_10m: ["m/s", 12],
  } : {
    wave_height: ["m", h => h >= 72 ? 1.8 : 1.2], wave_period: ["s", 7], wave_direction: ["°", 101],
    swell_wave_height: ["m", 0.9], swell_wave_period: ["s", 9], swell_wave_direction: ["°", 110],
    ocean_current_velocity: ["km/h", 0.72], ocean_current_direction: ["°", 27],
    sea_level_height_msl: ["m", h => h < 0 ? 0.5 : 0.58],
  };
  const hours = Array.from({length: 160}, (_, i) => i - (wind ? 36 : 48));
  const hourly = {time: hours.map(h => (Math.floor(now/H)+h)*3600)};
  const hourly_units = {time: "unixtime"};
  for (const [key, [unit, value]] of Object.entries(fields)) {
    hourly_units[key] = unit;
    hourly[key] = hours.map(h => typeof value === "function" ? value(h) : value);
  }
  return {hourly, hourly_units};
}
module.exports = { feed };

async function test() {
  const {forecastSeries, forecastClient, forecastFeeds} = new Function(
    readFileSync("src/barrier/three/forecast.js","utf8") +
    "\nreturn {forecastSeries,forecastClient,forecastFeeds};")();
  const t = Date.UTC(2026, 11, 31, 23);
  let now = t + H/2, calls = 0, fail = false;
  const [air, ocean] = forecastFeeds.map(url => feed(url, now));
  const series = () => forecastSeries(air, ocean, now);
  const current = series().get(t);
  assert.equal(current.height, 1.2);
  assert.equal(current.level, 0.08);
  assert.equal(current.direction, 98);
  assert.equal(current.gust, 12);
  assert.equal(current.current.to, 27);
  assert(Math.abs(current.current.speed - 0.2) < 1e-9);
  assert.equal(series().get(t+72*H).height, 1.8);
  ocean.hourly.wave_direction[48] = 84;
  assert.equal(series().get(t).from,87);
  assert(series().get(t).clipped);
  ocean.hourly.wave_direction[49] = 250;
  assert(!series().has(t+H));
  air.hourly.wind_speed_10m[38] = null;
  assert(!series().has(t+2*H));
  ocean.hourly.sea_level_height_msl[47] = null;
  ocean.hourly_units.ocean_current_velocity = "kn";
  assert.equal(series().get(t).level,null);
  assert.equal(series().get(t).current,null);
  air.hourly_units.wind_speed_10m = "km/h";
  assert.throws(series, /No usable/);
  air.hourly.time[1] = air.hourly.time[0];
  assert.throws(series, /Invalid forecast hour/);

  const client = forecastClient(()=>{}, async url => {
    calls++;
    return {ok: !fail, json: async () => feed(url,now)};
  }, () => now);
  assert.equal(calls,0);
  await Promise.all([client.refresh(),client.refresh()]);
  await client.refresh();
  assert.equal(calls,2);
  assert.equal(client.state(72).point.height,1.8);
  fail = true;
  now += H/4;
  await client.refresh();
  assert.equal(calls,4);
  assert(client.state(0).failed && client.state(0).point);
  now += H/2;
  assert.equal(client.state(0).point.t, t+H);
  now += H/4;
  assert.equal(client.state(0).point,null);
  fail = false;
  const pending = client.refresh(true);
  client.stop();
  await pending;
  assert.equal(client.state(0).point,null);
  await client.refresh(true);
  assert(!client.state(0).failed && client.state(0).point);
  console.log("Forecast grids, limits, unit conversion, cache, cancellation and recovery passed");
}
if (require.main === module) test().catch(e=>{ console.error(e); process.exitCode=1; });
