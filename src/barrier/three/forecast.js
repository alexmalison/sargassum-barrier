// Open-Meteo forecast fields are model values. Match the two grids by valid
// UTC hour, never by array index or the browser's local time zone.
const forecastHour = 3600000;
const forecastStart = now => Math.floor(now / forecastHour) * forecastHour;
const forecastTimes = new Intl.DateTimeFormat("en-GB", {
  timeZone: "America/Cancun", day: "numeric", month: "short",
  hour: "2-digit", minute: "2-digit", hourCycle: "h23",
});
const forecastFeeds = [
  ["https://api.open-meteo.com/v1/forecast", {
    latitude: 20.4027, longitude: -87.3042, wind_speed_unit: "ms",
    hourly: "wind_speed_10m,wind_direction_10m,wind_gusts_10m",
  }],
  ["https://marine-api.open-meteo.com/v1/marine", {
    latitude: 20.40, longitude: -87.21,
    hourly: "wave_height,wave_direction,wave_period,swell_wave_height,swell_wave_direction," +
      "swell_wave_period,ocean_current_velocity,ocean_current_direction,sea_level_height_msl",
  }],
].map(([url, params]) => url + "?" + new URLSearchParams({
  ...params, cell_selection: "sea", timeformat: "unixtime", timezone: "UTC",
  past_days: 2, forecast_days: 5,
}));

function forecastGrid(response) {
  const { hourly, hourly_units: units } = response;
  if (units?.time !== "unixtime" || !Array.isArray(hourly?.time))
    throw new Error("Invalid forecast time axis");
  const index = new Map();
  hourly.time.forEach((t, i) => {
    if (!Number.isSafeInteger(t) || t % 3600 || index.has(t * 1000))
      throw new Error("Invalid forecast hour");
    index.set(t * 1000, i);
  });
  return (time, key, unit, min = 0, max = 360) => {
    const n = hourly[key]?.[index.get(time)];
    return units[key] === unit && Number.isFinite(n) && n >= min && n <= max ? n : null;
  };
}

function forecastSeries(atmosphere, ocean, now) {
  const air = forecastGrid(atmosphere), sea = forecastGrid(ocean);
  const start = forecastStart(now);
  const levelAt = t => sea(t, "sea_level_height_msl", "m", -5, 5);
  // Our chart has no established offset to global mean sea level. Use only
  // variations relative to the same 24 completed hours for this entire run.
  const prior = Array.from({length:24}, (_, i) => levelAt(start - (i+1)*forecastHour));
  const reference = prior.includes(null) ? null : prior.reduce((a,b)=>a+b,0)/24;
  const frames = new Map();
  for (let h = 0; h <= 96; h++) {
    const t = start + h*forecastHour;
    const speed = air(t,"wind_speed_10m","m/s",0,25);
    const direction = air(t,"wind_direction_10m","°");
    const height = sea(t,"wave_height","m",0,5);
    const period = sea(t,"wave_period","s",2,20);
    const raw = sea(t,"wave_direction","°");
    if ([speed,direction,height,period,raw].includes(null)) continue;
    // Only approximate modest excursions beyond the viewer's incidence sector.
    // Never turn an outgoing sea into an incoming one.
    if (raw < 67 || raw > 187) continue;
    const from = Math.max(87, Math.min(167,raw));
    const msl = levelAt(t);
    const offset = msl === null || reference === null ? null : +(msl-reference).toFixed(3);
    const kmh = sea(t,"ocean_current_velocity","km/h",0,7.2);
    const to = sea(t,"ocean_current_direction","°");
    frames.set(t, {
      t, speed, direction: direction%360, height, period, raw, from, clipped: raw!==from,
      gust: air(t,"wind_gusts_10m","m/s",0,120),
      current: kmh === null || to === null ? null : { speed: kmh/3.6, to: to%360 },
      msl, level: offset !== null && Math.abs(offset)<=0.30 ? offset : null,
      swell: sea(t,"swell_wave_height","m",0,15),
      swellPeriod: sea(t,"swell_wave_period","s",0,30),
      swellFrom: sea(t,"swell_wave_direction","°"),
    });
  }
  if (!frames.size) throw new Error("No usable forecast hours");
  return frames;
}

// One pair of requests per refresh. Scrubbing, changing the camera or moving
// the extension reads the same in-memory series without another API call.
function forecastClient(onChange, get = fetch, clock = Date.now) {
  let frames = new Map(), fetched = 0, attempted = 0, failed = false, request = null;
  function state(lead) {
    const now = clock(), target = forecastStart(now) + lead*forecastHour;
    const expired = !fetched || now-fetched >= forecastHour || now<fetched;
    return { target, fetched, failed, loading: !!request, expired,
      point: expired ? null : frames.get(target) ?? null };
  }
  function stop() {
    if (request) attempted = fetched;
    request?.abort();
    request = null;
  }
  async function refresh(force = false) {
    const age = clock()-attempted;
    if (request || (!force && attempted && age >= 0 && age < 900000)) return;
    attempted = clock();
    const controller = request = new AbortController();
    const timer = setTimeout(()=>controller.abort(),12000);
    onChange();
    try {
      const [air,sea] = await Promise.all(forecastFeeds.map(async url => {
        const response = await get(url, { signal: controller.signal, cache: "no-store",
          credentials: "omit", referrerPolicy: "no-referrer" });
        if (!response.ok) throw new Error("Weather service unavailable");
        return response.json();
      }));
      if (request !== controller) return;
      const now = clock();
      frames = forecastSeries(air,sea,now);
      fetched = now;
      failed = false;
    } catch {
      if (request === controller) failed = true;
      controller.abort();
    } finally {
      clearTimeout(timer);
      if (request === controller) {
        request = null;
        onChange();
      }
    }
  }
  return { state, refresh, stop };
}
