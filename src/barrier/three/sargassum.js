/* global THREE, seaState, surf */

// Illustrative surface drift past the whole barrier. Where it first meets the net feeds the
// build-up in buildup.js, and that sets the width of the band drawn along the net.
// The wind pushes the mats everywhere. The current set by the reader is the one at the
// barrier. From there to the beach they follow the flow that currents.js works out.
// Mats that meet the barrier or its extension slide along it, on whichever side they
// meet it, or go under it where the current is too fast to hold them. Mats that miss both
// or go under and reach the bay strand on its beach.
// The usual south-east wind and no current outside, so the wind alone carries the mats in
// along their own streaks, as the owner sees them move. Only the opening wave is that of the
// photograph of 15 April 2026.
const usualWeather = {
  current_mps: 0,
  current_to: 180, // degrees from north that it flows towards
  wind_mps: 8,
  wind_from: 135, // degrees from north that it blows from
  windage: 0.03, // share of the wind speed passed to the mats, waves included
};
const driftWeather = { ...usualWeather };
const solid = 1 / 1.7; // share of a drawn mat's disc that is weed
// Weed on the beach is drawn this deep, in bands up to this wide. Assumed, for looks only.
const beachDepth = 0.3,
  beachWidth = 15;
const slowestDrift = 0.01; // m/s, below which the mats count as still

// Turn metres per second [north, east] into reach axes [along, shoreward].
function reachAxes([northward, eastward], north) {
  // `north` is a scene direction, whose third axis points offshore.
  const n = [north.x, -north.z],
    e = [-north.z, -north.x];
  return [0, 1].map((i) => northward * n[i] + eastward * e[i]);
}
const bearing = (deg) => [
  Math.cos((deg * Math.PI) / 180),
  Math.sin((deg * Math.PI) / 180),
];
// Drift at the barrier and out to sea: the current and the wind's share together.
function driftVelocity(north) {
  const w = driftWeather;
  const to = bearing(w.current_to),
    from = bearing(w.wind_from);
  return reachAxes(
    [0, 1].map((i) => w.current_mps * to[i] - w.windage * w.wind_mps * from[i]),
    north,
  );
}

// The solved flow, ready to read at any place. Dry cells take the mean of wet neighbours,
// so the water beside the beach keeps its own speed.
const fadeOver = 80; // metres behind the barrier over which the solved flow takes over
const eddies = 0.1, // m²/s, how fast small eddies spread mats apart in the bay. Assumed.
  eddyLasts = 120; // s
function bayWater(flow) {
  const { nx, ny, step, x0, y0 } = flow,
    field = [new Float32Array(nx * ny), new Float32Array(nx * ny)];
  const known = Uint8Array.from(flow.wet);
  for (let n = 0; n < nx * ny; n++) {
    field[0][n] = flow.u[n] + flow.pushX[n];
    field[1][n] = flow.v[n] + flow.pushY[n];
  }
  for (let pass = 0; pass < 3; pass++) {
    const old = known.slice();
    for (let n = nx; n < nx * (ny - 1); n++) {
      if (old[n]) continue;
      const near = [n - 1, n + 1, n - nx, n + nx].filter((m) => old[m]);
      if (!near.length) continue;
      for (const f of field) f[n] = near.reduce((sum, m) => sum + f[m], 0) / near.length;
      known[n] = 1;
    }
  }
  const read = (f, x, y) => {
    const a = Math.max(0, Math.min(nx - 1.001, (x - x0) / step - 0.5)),
      b = Math.max(0, Math.min(ny - 1.001, (y - y0) / step - 0.5));
    const i = Math.floor(a), j = Math.floor(b), n = j * nx + i, p = a - i, q = b - j;
    return (f[n] * (1 - p) + f[n + 1] * p) * (1 - q) + (f[n + nx] * (1 - p) + f[n + nx + 1] * p) * q;
  };
  return { at: (x, y) => [read(field[0], x, y), read(field[1], x, y)], flow };
}
// Metres shoreward of the main barrier's line, carried on past both of its ends.
const behind = (x, y) => y - 5 - Math.max(0, Math.min(33, 0.132 * (x - 133)));
// The surface current where the reader's own gives way to the solved one.
function currentAt(water, set, x, y) {
  const u = Math.min(1, Math.max(0, behind(x, y) / fadeOver));
  if (!u || !water) return set;
  const w = u * u * (3 - 2 * u),
    [a, b] = water.at(x, y);
  return [set[0] + (a - set[0]) * w, set[1] + (b - set[1]) * w];
}

// The same current and wind as they push on the net, both in reach axes.
const localFlow = (north) => {
  const w = driftWeather;
  return {
    current: reachAxes(bearing(w.current_to).map((c) => c * w.current_mps), north),
    wind: reachAxes(bearing(w.wind_from).map((c) => -c * w.wind_mps), north),
  };
};

// The bay starts at this line between the inner corners of its two rocky headlands, as
// [along, shoreward]. What strands on the headlands themselves is outside it.
const bayMouth = [
  [-320, 165],
  [430, 245],
];
function inBay(x, y) {
  const [[x0, y0], [x1, y1]] = bayMouth;
  return x > x0 && x < x1 && y > y0 + ((y1 - y0) * (x - x0)) / (x1 - x0);
}
// Thirds of the bay's beach, by the way they lie from the middle of the bay.
const stretches = ["south", "middle", "north"];
function stretchOf([x, y]) {
  const turn = (Math.atan2(y - 250, x - 60) * 180) / Math.PI;
  return turn > 120 || turn < -90 ? 0 : turn > 60 ? 1 : 2;
}
// Drift from any direction starts upstream of all of these.
const outline = [...bayMouth, [-400, 0], [370, 0], [570, -80], [480, 230]];

// Where one mat goes, as stretches of free drift and of sliding along a net.
// `line` is the main barrier and `ext` its extension. Either may be missing.
// `v` is the drift at the barrier and `drift` gives it at any place and time in seconds.
// `hold` has the grip of the net on the mats, the breadth in metres of the held band and
// where mats go under.
// `side` is -1 on the seaward face of a net and 1 on the bay's.
function driftPath(start, radius, slack, v, drift, line, ext, shoal, hold) {
  const speed = Math.hypot(...v);
  const south = line ? line.x(0) : 0,
    north = line ? line.x(line.count - 1) : 0;
  const slide = ext ? v[0] * ext.dir[0] + v[1] * ext.dir[1] : 0;
  const into = ext ? v[0] * ext.normal[0] + v[1] * ext.normal[1] : 0;
  // Friction with the net slows a sliding mat, and stops one pressed on harder than it is
  // pushed along.
  const slowed = (along, across) =>
    along && along * Math.max(0, 1 - (hold.grip * Math.abs(across)) / Math.abs(along));
  let crawl = 0; // the same along the main barrier, as metres of `x` per second
  if (line) {
    const chord = [north - south, line.y(north) - line.y(south)];
    crawl = slowed(v[0], (v[0] * v[1] * chord[0] - v[0] * v[0] * chord[1]) /
      (v[0] * chord[0] + v[1] * chord[1] || 1e-9));
  }
  // Mats can pass from one net to the other where the two meet.
  const joined = Boolean(ext && line && slide * v[0] > 0);
  const band = (broad) => 0.3 + radius + slack * Math.max(1, broad);
  const gap = (x) =>
    band(hold.breadth("main", (750 * (x - south)) / (north - south)));
  const extGap = (s) => band(hold.breadth("ext", s));
  const underMain = (x) =>
    Boolean(hold.under?.("main", (750 * (x - south)) / (north - south)));
  const underExt = Boolean(ext && hold.under?.("ext", 0));
  const beside = (x, side) => [x, line.y(x) + side * gap(x)];
  function besideExt(s, side) {
    // Ease round the corner between the two nets.
    const u = joined ? Math.min(1, Math.max(0, s / 15)) : 1;
    const turn = u * u * (3 - 2 * u);
    const g = side * extGap(s);
    return [
      ext.end[0] + ext.dir[0] * s + ext.normal[0] * g * turn,
      ext.end[1] + ext.dir[1] * s + (ext.normal[1] * turn + 1 - turn) * g,
    ];
  }
  // Does the drift hold a mat against this face? The net's bows are smoothed out.
  function pressed(x, side) {
    const a = Math.max(south, x - 25),
      b = Math.min(north, x + 25);
    const slope = (line.y(b) - line.y(a)) / (b - a);
    return (v[1] - slope * v[0]) * side < 0;
  }
  const path = {
    parts: [],
    hit: Infinity,
    exit: Infinity,
    land: Infinity,
    entered: false,
    beside,
    besideExt,
  };
  let [x, y] = start,
    t = 0,
    steps = 0,
    slides = 0,
    since = Infinity, // when it came into the bay
    shed = 0; // the face of the extension that it has just slid off
  const free = (place, now) =>
    path.parts.push({ kind: "free", since: t, from: place, v: now });
  function release(place) {
    [x, y] = place;
    free(place, drift(x, y, t));
  }
  function alongMain(x0, side) {
    if (underMain(x0)) return release(beside(x0, side));
    slides++;
    const part = { kind: "main", since: t, x0, side, speed: crawl, until: Infinity };
    path.parts.push(part);
    if (path.hit === Infinity) path.hit = t;
    if (Math.abs(crawl) < 1e-3 * speed) return void (path.land = t);
    // Follow the net to its end, or to where it turns away from the drift.
    const stop = v[0] < 0 ? south : north;
    let x1 = x0;
    while (x1 !== stop && pressed(x1, side) && !underMain(x1))
      x1 = v[0] < 0 ? Math.max(stop, x1 - 10) : Math.min(stop, x1 + 10);
    t = part.until = t + (x1 - x0) / crawl;
    if (path.exit === Infinity) path.exit = t;
    if (x1 === north && v[0] > 0 && ext && into * side < 0 && !underExt) {
      if (slide > 0) return alongExt(0, side);
      part.until = Infinity;
      part.rest = north;
      path.land = t;
      return;
    }
    release(beside(x1, side));
  }
  // The flow changes along the extension, which reaches in towards the shore, so follow it
  // in short stretches.
  function alongExt(s0, side) {
    slides++;
    let s = s0, way = 0;
    while (true) {
      const d = drift(...besideExt(s, side), t);
      const push = d[0] * ext.normal[0] + d[1] * ext.normal[1],
        creep = slowed(d[0] * ext.dir[0] + d[1] * ext.dir[1], push);
      const part = { kind: "ext", since: t, s0: s, side, speed: creep, until: Infinity };
      path.parts.push(part);
      path.slide ??= part;
      if (way && push * side >= 0) return release(besideExt(s, side));
      if (Math.abs(creep) < 1e-3 * speed || creep * way < 0) {
        part.speed = 0;
        return void (path.land = t);
      }
      way = Math.sign(creep);
      // Against the shore they pile up in the corner.
      const last = way < 0 ? 0 : ext.closed ? Math.max(s0, ext.length - 12 - 45 * slack) : ext.length;
      const next = way < 0 ? Math.max(last, s - 10) : Math.min(last, s + 10);
      t = part.until = t + (next - s) / creep;
      s = next;
      if (s !== last) continue;
      if (way > 0 && ext.closed) {
        part.until = Infinity;
        part.rest = s;
        path.land = t;
        return;
      }
      if (way < 0 && line && pressed(north, side) && !underMain(north)) {
        if (v[0] < 0) return alongMain(north, side);
        part.until = Infinity;
        part.rest = 0;
        path.land = t;
        return;
      }
      shed = side;
      return release(besideExt(s, side));
    }
  }
  // Mats come from open water.
  if (shoal(x, y) || inBay(x, y)) {
    path.end = 0;
    return path;
  }
  release(start);
  while (steps++ < 4000 && path.land === Infinity && slides < 9) {
    const old = [x, y];
    // Four metres at a time, along the flow half way.
    let now = drift(x, y, t);
    let step = Math.min(60, 4 / Math.hypot(...now));
    now = drift(x + (now[0] * step) / 2, y + (now[1] * step) / 2, t);
    step = Math.min(60, 4 / Math.hypot(...now));
    x += now[0] * step;
    y += now[1] * step;
    t += step;
    // Keep one straight stretch for as long as it stays true to the path.
    const part = path.parts.at(-1),
      gone = t - part.since;
    if (Math.hypot(part.from[0] + part.v[0] * gone - x, part.from[1] + part.v[1] * gone - y) > 0.1) {
      t -= step;
      if (t - part.since < 1e-6) part.v = now;
      else free(old, now);
      t += step;
    }
    if (ext) {
      const slide = now[0] * ext.dir[0] + now[1] * ext.dir[1],
        into = now[0] * ext.normal[0] + now[1] * ext.normal[1];
      const local = ([a, b]) => {
        const dx = a - ext.end[0],
          dy = b - ext.end[1];
        return {
          s: dx * ext.dir[0] + dy * ext.dir[1],
          d: dx * ext.normal[0] + dy * ext.normal[1],
        };
      };
      const was = local(old),
        is = local([x, y]);
      const side = was.d < 0 ? -1 : 1;
      const over = extGap(is.s) - side * is.d;
      if (over < -15) shed = 0;
      if (over >= 0 && into * side < 0 && side !== shed) {
        const back =
          step * Math.min(1, Math.max(0, over / Math.abs(is.d - was.d)));
        const met = is.s - slide * back;
        // Where this step passes the net itself. Near an end that can differ.
        const cut =
          is.d * side < 0
            ? is.s - (slide * step * is.d) / (is.d - was.d)
            : met;
        const on = (at) => at >= 0 && at <= ext.length;
        if (on(met) || on(cut)) {
          path.met ??= { kind: "ext", at: Math.min(ext.length, Math.max(0, met)) };
        }
        if (!underExt && (on(met) || on(cut))) {
          t -= back;
          alongExt(Math.min(ext.length, Math.max(0, met)), side);
          continue;
        }
      }
    }
    if (line && x > south && x < north) {
      const before = old[1] - line.y(old[0]),
        after = y - line.y(x);
      const side = before < 0 ? -1 : 1;
      const over = gap(x) - side * after;
      if (over >= 0 && pressed(x, side)) {
        // Step back to the moment the mat first touches the held band.
        const closed = side * (before - after);
        const back =
          closed > 0 ? step * Math.min(1, Math.max(0, over / closed)) : 0;
        const at = Math.min(north, Math.max(south, x - now[0] * back));
        path.met ??= { kind: "main", at };
        if (!underMain(at)) {
          t -= back;
          alongMain(at, side);
          continue;
        }
      }
    }
    const bay = inBay(x, y);
    if (bay && !path.entered) {
      path.entered = true;
      since = t;
    }
    if (shoal(x, y)) {
      path.land = t;
      path.beach = [x, y];
      path.ashore = bay;
      path.onRocks = !bay && Math.abs(x) < 700;
    } else if (t - since > longestStay || Math.hypot(...now) < 1e-3) {
      // Still afloat, going round in the bay or lying in still water.
      path.afloat = true;
      break;
    }
    // Past the coast or back out to sea.
    if (steps > 550 && (x < -750 || x > 700 || y < -150)) break;
  }
  path.end = path.afloat ? t : Math.min(t, path.land) + 440 / speed;
  return path;
}
const longestStay = 6 * 3600; // seconds that a mat is followed inside the bay

function createSargassum(scene, run, scenery, breadth, under) {
  const T = THREE;
  // Barrier position by distance along the reach, averaged over the saved clip.
  // The extension shifts the main barrier's north end, so read it at every change.
  const count = run.frames[0].route.boom.length;
  function survey() {
    const mean = [new Float64Array(count), new Float64Array(count)];
    const sampled = run.frames.filter((_, i) => i % 12 === 0);
    mean.forEach((row, k) => {
      for (const f of sampled)
        f.route.boom.forEach((p, i) => (row[i] += p[k] / sampled.length));
    });
    const [x0, x1] = [mean[0][0], mean[0][count - 1]];
    const along = (read, x) => {
      const u = T.MathUtils.clamp(
        ((x - x0) / (x1 - x0)) * (count - 1),
        0,
        count - 1.001,
      );
      const i = Math.floor(u);
      return read(i) + (read(i + 1) - read(i)) * (u - i);
    };
    return {
      count,
      x0,
      x1,
      along,
      x: (i) => mean[0][i],
      y: (x) => along((i) => mean[1][i], x),
    };
  }
  let line = survey();

  let seed = 20261221;
  const random = () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let r = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    r = (r + Math.imul(r ^ (r >>> 7), 61 | r)) ^ r;
    return ((r ^ (r >>> 14)) >>> 0) / 4294967296;
  };
  const bell = () => random() + random() + random() - 1.5;
  const mats = [];
  for (let row = 0; row < 420; row++) {
    const lane = random(),
      turn = random(),
      length = 25 + 45 * random();
    for (let k = 0; k < 18; k++)
      mats.push({
        lane,
        turn,
        off: [length * bell(), 2.6 * bell()],
        base: 0.5 + 2.1 * random() ** 1.8,
        radius: 0,
        shallow: 0.2 + 0.3 * random(),
        slack: random() ** 1.4,
      });
  }

  let v = [0, 0], set = v, speed = 0, cycle = 1, open = 0;
  let water, heading, across, lanes, begin;
  let openRocks = 0,
    openLanded = []; // where that many mats would strand with no barrier
  let front = 0; // metres of approaching front that would reach the bay with no barrier
  let ext = null,
    bare = false, // no barrier in the water
    stale = true; // new weather, but no new paths yet
  // The drift at a place, with the stirring of small eddies once in the bay's own flow.
  // Every mat has its own, the same each time it is followed.
  function drifter(key) {
    const wind = v.map((c, i) => c - set[i]);
    const stir = Math.sqrt((2 * eddies) / eddyLasts);
    const chance = (n) => {
      const r = Math.sin(n * 12.9898 + key * 78.233) * 43758.5453;
      return 3.46 * (r - Math.floor(r) - 0.5);
    };
    let when = -1, extra = [0, 0];
    return (x, y, t) => {
      const c = currentAt(water, set, x, y);
      if (behind(x, y) < fadeOver) return [c[0] + wind[0], c[1] + wind[1]];
      const n = Math.floor(t / eddyLasts);
      if (n !== when) {
        when = n;
        extra = [stir * chance(2 * n), stir * chance(2 * n + 1)];
      }
      return [c[0] + wind[0] + extra[0], c[1] + wind[1] + extra[1]];
    };
  }
  // Read `driftWeather` again and send every mat in from upstream, through this flow.
  function weather(flow) {
    if (flow !== undefined) water = flow && bayWater(flow);
    stale = true;
    v = driftVelocity(scenery.north);
    set = localFlow(scenery.north).current;
    speed = Math.hypot(...v);
    if (speed < slowestDrift) {
      open = front = 0;
      openLanded = [];
      return;
    }
    heading = v.map((c) => c / speed);
    across = [heading[1], -heading[0]];
    const reach = (axis) =>
      outline.map((p) => p[0] * axis[0] + p[1] * axis[1]);
    lanes = [Math.min(...reach(across)) - 60, Math.max(...reach(across)) + 60];
    begin = Math.min(-650, Math.min(...reach(heading)) - 150);
    let trips;
    ({ count: open, landed: openLanded, trips, rocks: openRocks } = arrivals(null, null));
    front = (open * (lanes[1] - lanes[0])) / 1500;
    // Leave time for all but the slowest trips inside the bay.
    trips.sort((a, b) => a - b);
    const usual = 1950 / speed;
    cycle = Math.min(4 * usual, Math.max(usual, trips[Math.floor(0.95 * trips.length)] ?? 0));
    // And for friction with the net, unless the mats hardly move along it.
    const chord = [line.x1 - line.x0, line.y(line.x1) - line.y(line.x0)];
    const size = Math.hypot(...chord);
    const ahead = Math.abs(v[0] * chord[0] + v[1] * chord[1]) / size,
      onto = Math.abs(v[1] * chord[0] - v[0] * chord[1]) / size;
    const creep = Math.max(1e-6, ahead - seaState.grip * onto);
    cycle += Math.min(1.5 * cycle, 950 / creep - 950 / Math.max(creep, speed));
    // Windrows run along the wind.
    const from = reachAxes(bearing(driftWeather.wind_from), scenery.north);
    const wind = driftWeather.wind_mps > 0 ? from : heading;
    for (const mat of mats) {
      const [l, w] = mat.off;
      const off = [l * wind[0] - w * wind[1], l * wind[1] + w * wind[0]];
      const side =
        lanes[0] +
        (lanes[1] - lanes[0]) * mat.lane +
        off[0] * across[0] +
        off[1] * across[1];
      const ahead = off[0] * heading[0] + off[1] * heading[1];
      mat.start = upstream(side);
      mat.phase = mat.turn * cycle + ahead / speed;
    }
  }
  // Draw as much weed as covers this share of the sea: fewer mats, or larger ones once
  // all are in use.
  function stock(cover) {
    let short = speed < slowestDrift ? 0 : cover * (lanes[1] - lanes[0]) * cycle * speed;
    const area = (r) => solid * Math.PI * r ** 2;
    const all = mats.reduce((sum, mat) => sum + area(mat.base), 0);
    const grow = Math.sqrt(Math.max(1, short / all));
    for (const mat of mats) {
      mat.radius = short > 0 ? mat.base * grow : 0;
      short -= area(mat.radius);
    }
  }
  const upstream = (side) =>
    [0, 1].map((k) => side * across[k] + begin * heading[k]);
  const follow = (mat, key, line, ext, broad = breadth) =>
    driftPath(
      mat.start,
      mat.radius,
      mat.slack,
      v,
      drifter(key),
      line,
      ext,
      (x, y) => scenery.surveyed(x, y) > -mat.shallow,
      { grip: seaState.grip, breadth: broad, under },
    );
  function route(next, cover = 0, none = false) {
    stale = false;
    bare = none;
    stock(cover);
    line = survey();
    ext = next;
    mats.forEach((mat, i) => {
      mat.path =
        mat.radius ? follow(mat, i, bare ? null : line, ext) : { end: 0, parts: [] };
      mat.path.end = Math.min(mat.path.end, cycle);
    });
  }
  // Evenly spaced mats across the whole approach. Every one that crosses the bay
  // mouth counts, however long its trip. `caught` adds up the metres of approaching front
  // that first meet each 10 m of the net, `landed` lists where they strand in the bay and
  // `trips` how long the ones that entered it took. `rocks` counts those that end on the
  // headlands on either side, where the surf breaks them up.
  function arrivals(line, ext) {
    const caught = new Array(line ? (ext ? 95 : 75) : 0).fill(0);
    if (speed < slowestDrift) return { count: 0, caught, landed: [], trips: [], rocks: 0 };
    let count = 0,
      rocks = 0;
    const landed = [],
      trips = [];
    const lane = (lanes[1] - lanes[0]) / 1500;
    for (let i = 0; i < 1500; i++) {
      const mat = {
        start: upstream(lanes[0] + ((lanes[1] - lanes[0]) * (i + 0.5)) / 1500),
        // The same spread of sizes as the drawn mats, in a fixed order.
        radius: 0.5 + 2.1 * ((i * 0.618) % 1) ** 1.8,
        slack: ((i * 0.4142) % 1) ** 1.4,
        shallow: 0.2 + 0.3 * ((i * 0.7321) % 1),
      };
      const path = follow(mat, i, line, ext, () => 1);
      if (path.entered) count++, trips.push(path.end);
      if (path.ashore) landed.push(path.beach);
      if (path.onRocks) rocks++;
      const { met } = path;
      if (!met) continue;
      const cell =
        met.kind === "ext"
          ? Math.min(94, 75 + Math.floor(met.at / 10))
          : Math.min(74, Math.floor((75 * (met.at - line.x0)) / (line.x1 - line.x0)));
      caught[cell] += lane;
    }
    return { count, caught, landed, trips, rocks };
  }
  // Share of the sargassum that would enter with no barrier at all, or null if
  // this drift would bring none, and where the rest meets the net.
  // `ashore` is the share that lands on the bay's beach. The rest drifts out again or is
  // still afloat after some hours.
  function share(ext, none = false) {
    const { count, caught, landed, rocks } = none
      ? { count: open, caught: [], landed: openLanded, rocks: openRocks }
      : arrivals(survey(), ext);
    const part = (n) => (open ? Math.min(1, n / open) : null);
    return { share: part(count), ashore: part(landed.length), caught, landed,
      rocks: open ? rocks / open : 0 };
  }
  // Mats packed against the net, spread over the area the build-up gives.
  const mostPacked = 2600;
  let packed = [];
  function pack(live, ext) {
    packed = [];
    if (!live) return;
    const step = 2.5,
      total = live.held.map((mass, i) => (mass > 0.5 ? live.breadth[i] * step : 0));
    const area = total.reduce((a, b) => a + b, 0);
    const radius = Math.min(2.4, Math.max(0.4, Math.sqrt((area / solid) / (Math.PI * mostPacked))));
    const count = Math.min(mostPacked, Math.round((area / solid) / (Math.PI * radius ** 2)));
    const { x0, x1 } = line;
    let i = 0, sum = total[0];
    for (let k = 0; k < count; k++) {
      while (sum < ((k + 0.5) / count) * area) sum += total[++i];
      const s = (i + random() - 0.5) * step,
        off = live.face[i] * (0.2 + live.breadth[i] * random());
      if (i < live.main)
        packed.push({ x: x0 + ((x1 - x0) * s) / (step * (live.main - 1)), off, radius });
      else {
        const along = s - step * (live.main - 1);
        packed.push({
          at: [0, 1].map((c) => ext.end[c] + ext.dir[c] * along + ext.normal[c] * off),
          radius,
        });
      }
    }
  }
  // Weed that has landed, `m3` of it, in a band along the waterline.
  const mostStranded = 1500;
  let stranded = [];
  function strand(landed, m3) {
    stranded = [];
    if (!landed.length || !(m3 > 0)) return;
    // Mats ground a little way out. The waves carry the weed on to the nearest waterline.
    const ways = Array.from({ length: 16 }, (_, k) => [
      Math.cos((k * Math.PI) / 8),
      Math.sin((k * Math.PI) / 8),
    ]);
    const shore = landed.map(([x, y]) => {
      for (let far = 0; far < 80; far += 2)
        for (const [a, b] of ways)
          if (scenery.surveyed(x + a * far, y + b * far) >= -0.05)
            return [x + a * far, y + b * far, a, b];
      return [x, y, 0, 1];
    });
    const spot = ([x, y]) => Math.round(x / 10) + "," + Math.round(y / 10);
    const crowd = new Map();
    for (const p of shore) crowd.set(spot(p), (crowd.get(spot(p)) ?? 0) + 1);
    const each = m3 / landed.length / beachDepth;
    const width = (p) => Math.min(beachWidth, (crowd.get(spot(p)) * each) / 10);
    const area =
      shore.reduce((sum, p) => sum + (10 * width(p)) / crowd.get(spot(p)), 0) / solid;
    const radius = Math.min(2.4, Math.max(0.4, Math.sqrt(area / (Math.PI * mostStranded))));
    const count = Math.min(mostStranded, Math.ceil(area / (Math.PI * radius ** 2)));
    for (let k = 0; k < count; k++) {
      const p = shore[Math.floor(((k + 0.5) / count) * shore.length)];
      const back = width(p) * random(),
        aside = 6 * (random() - 0.5);
      stranded.push({
        x: p[0] - back * p[2] - aside * p[3],
        y: p[1] - back * p[3] + aside * p[2],
        radius,
      });
    }
  }
  // Nothing drifts until the first flow is in.
  for (const mat of mats) mat.path = { end: 0, parts: [] };

  const geometry = new T.InstancedBufferGeometry();
  const quad = new T.PlaneGeometry(2, 2, 4, 4);
  geometry.setIndex(quad.index);
  geometry.setAttribute("position", quad.getAttribute("position"));
  const placed = new T.InstancedBufferAttribute(
    new Float32Array(4 * (mats.length + mostPacked + mostStranded)),
    4,
  ).setUsage(T.DynamicDrawUsage);
  geometry.setAttribute("placed", placed);
  for (let i = 0; i < mats.length + mostPacked + mostStranded; i++) placed.setW(i, random());
  const wave = run.wave;
  const surfed = new T.InstancedBufferAttribute(new Float32Array(placed.count * 2), 2)
    .setUsage(T.DynamicDrawUsage);
  geometry.setAttribute("surfed", surfed);
  const here = [0, 0, 0, 0];
  const uniforms = {
    swell: {
      value: new T.Vector3(wave.amplitude_m, wave.k_rad_m, wave.omega_rad_s),
    },
    centre: { value: new T.Vector2(50, 0) },
    clockS: { value: 0 },
  };
  const material = new T.ShaderMaterial({
    uniforms,
    side: T.DoubleSide,
    transparent: true,
    depthWrite: false,
    toneMapped: false,
    // Same surface as sea.js: the saved wave near the rig, then depth-limited swell.
    vertexShader: `
      attribute vec4 placed;
      attribute vec2 surfed;
      uniform vec3 swell;
      uniform vec2 centre;
      uniform float clockS;
      varying vec2 local, weave;
      varying float key, dist, above;
      void main(){
        key = placed.w;
        local = position.xy;
        // Small mats keep a couple of pixels so the drift reads across the whole bay.
        float far = distance(cameraPosition,vec3(placed.x,0.,-placed.y));
        float size = placed.z*max(1.,.0019*far/max(placed.z,.45));
        weave = local*size + 97.*vec2(key, fract(key*57.31));
        float a = 6.2832*fract(key*13.7);
        vec2 p = placed.xy + size*mat2(cos(a),sin(a),-sin(a),cos(a))*(local*vec2(1.25,.8));
        float limit = surfed.x;
        limit *= 1.-smoothstep(700.,950.,max(abs(p.x-50.),abs(p.y)));
        vec2 rim = 1.-smoothstep(vec2(150.),vec2(205.),abs(p-centre));
        float h = swell.x*mix(limit,1.,rim.x*rim.y)*cos(swell.y*p.y+surfed.y-swell.z*clockS);
        above = step(h,cameraPosition.y);
        vec3 world = vec3(p.x,h+.06*above-.03,-p.y);
        vec3 eye = cameraPosition-world;
        dist = length(eye);
        // Clear the coarser sea mesh, by more where it is farther away.
        world += eye/dist*min(.4*dist,.02+.004*dist);
        gl_Position = projectionMatrix*viewMatrix*vec4(world,1.);
      }`,
    fragmentShader: `
      varying vec2 local, weave;
      varying float key, dist, above;
      float hash(vec2 p){p=fract(p*vec2(.1031,.1030));p+=dot(p,p.yx+33.33);return fract((p.x+p.y)*p.x);}
      float noise(vec2 p){
        vec2 i=floor(p),f=fract(p);
        f=f*f*(3.-2.*f);
        return mix(mix(hash(i),hash(i+vec2(1.,0.)),f.x),mix(hash(i+vec2(0.,1.)),hash(i+1.),f.x),f.y);
      }
      void main(){
        float px = max(length(dFdx(weave)),length(dFdy(weave)));
        // Each octave fades to its average once it is finer than a pixel.
        float clump = noise(weave*2.1);
        float tuft = mix(noise(weave*7.),.5,smoothstep(.06,.16,px));
        float frond = mix(noise(weave*mat2(26.,9.,-9.,26.)),.5,smoothstep(.015,.04,px));
        float body = .46*clump+.3*tuft+.24*frond+.36-.62*dot(local,local);
        float soft = .035+.12*smoothstep(.05,.6,px);
        float cover = smoothstep(.4-soft,.4+soft,body);
        if (cover < .02) discard;
        vec3 color = mix(vec3(.27,.19,.055),vec3(.80,.60,.21),clamp(.15+.45*tuft+.75*(frond-.2)+.25*(key-.5),0.,1.));
        color *= mix(.38,1.,above);
        color = mix(color,vec3(.66,.83,.88),.55*smoothstep(500.,4500.,dist));
        gl_FragColor = vec4(color,.95*cover);
      }`,
  });
  const mesh = new T.Mesh(geometry, material);
  mesh.name = "Drifting sargassum";
  mesh.frustumCulled = false;
  scene.add(mesh);

  const smooth = T.MathUtils.smoothstep;
  // A mat's place at `time` seconds of drift, or null while it is out of the scene.
  function locate(mat, time, live) {
    const { path } = mat;
    if (!path.end) return null;
    const t = (((time + mat.phase) % cycle) + cycle) % cycle;
    if (t > path.end) return null;
    const { x0, x1 } = line;
    let low = 0;
    for (let high = path.parts.length; high - low > 1; ) {
      const middle = (low + high) >> 1;
      if (path.parts[middle].since <= t) low = middle;
      else high = middle;
    }
    const part = path.parts[low];
    const beached = t >= path.land;
    let x, y;
    if (part.kind === "ext") {
      const s =
        beached && part.rest !== undefined
          ? part.rest
          : part.s0 + (beached ? 0 : part.speed * (t - part.since));
      [x, y] = path.besideExt(s, part.side);
      if (live) y += live(x1) - line.y(x1);
    } else if (part.kind === "main") {
      x = beached
        ? (part.rest ?? part.x0)
        : part.x0 + part.speed * (t - part.since);
      [x, y] = path.beside(x, part.side);
      if (live) y += live(x) - line.y(x);
    } else if (beached) [x, y] = path.beach;
    else {
      x = part.from[0] + part.v[0] * (t - part.since);
      y = part.from[1] + part.v[1] * (t - part.since);
      // Follow the barrier's own sway when close to it.
      if (live && x > x0 && x < x1) {
        const away = Math.abs(y - line.y(x)) - 3;
        y += (live(x) - line.y(x)) * Math.exp(-Math.max(0, away) / 8);
      }
    }
    const size =
      smooth(speed * t, 0, 70) *
      (1 - smooth(speed * t, speed * path.end - 85, speed * path.end));
    return { x, y, size, held: part.kind !== "free", beached };
  }

  return {
    mesh,
    mats,
    speed: () => speed,
    cycle: () => cycle,
    velocity: () => v,
    current: (x, y) => currentAt(water, set, x, y),
    follow,
    weather,
    locate,
    route,
    pack,
    packed: () => packed.length,
    strand,
    stranded: () => stranded.length,
    share,
    front: () => front,
    update(frame, time, { show, wet, centre }) {
      mesh.visible = show;
      if (!show) return;
      // Without water the first net pass must still draw over the mats behind it.
      mesh.renderOrder = wet ? 2.5 : -2;
      uniforms.clockS.value = frame.t_s;
      uniforms.centre.value.set(...centre);
      if (stale) return;
      const now = frame.route.boom;
      const live = (x) => line.along((i) => now[i][1], x);
      mats.forEach((mat, i) => {
        const at = locate(mat, time, bare ? null : live);
        if (at) placed.setXYZ(i, at.x, at.y, mat.radius * at.size);
        else placed.setXYZ(i, 0, 0, 0);
      });
      packed.forEach((mat, k) => {
        const [x, y] = mat.at ?? [mat.x, live(mat.x) + mat.off];
        placed.setXYZ(mats.length + k, x, y, mat.radius);
      });
      stranded.forEach((mat, k) =>
        placed.setXYZ(mats.length + packed.length + k, mat.x, mat.y, mat.radius),
      );
      geometry.instanceCount = mats.length + packed.length + stranded.length;
      for (let i = 0; i < geometry.instanceCount; i++) {
        surf.read(here, placed.getX(i), placed.getY(i));
        surfed.setXY(i, here[0], here[1]);
      }
      surfed.needsUpdate = true;
      placed.needsUpdate = true;
    },
    dispose() {
      scene.remove(mesh);
      geometry.dispose();
      quad.dispose();
      material.dispose();
    },
  };
}
