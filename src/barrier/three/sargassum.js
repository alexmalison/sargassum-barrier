/* global THREE, seaState */

// Illustrative surface drift past the whole barrier. Where it first meets the net feeds the
// build-up in buildup.js, and that sets the width of the band drawn along the net.
// The wind pushes the mats everywhere. The current runs only outside the bay's mouth.
// Mats that meet the barrier or its extension slide along it, on whichever side they
// meet it, or go under it where the current is too fast to hold them. Mats that miss both
// or go under and reach the bay strand on its beach.
const usualWeather = {
  current_mps: 0.2,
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
// Outside the bay the mats ride the current as well as the wind.
function driftVelocity(north, outside = true) {
  const w = driftWeather;
  const to = bearing(w.current_to),
    from = bearing(w.wind_from);
  const current = outside ? w.current_mps : 0;
  return reachAxes(
    [0, 1].map((i) => current * to[i] - w.windage * w.wind_mps * from[i]),
    north,
  );
}

// The same current and wind as they push on the net, both in reach axes.
const localFlow = (north) => {
  const w = driftWeather;
  return {
    current: reachAxes(bearing(w.current_to).map((c) => c * w.current_mps), north),
    wind: reachAxes(bearing(w.wind_from).map((c) => -c * w.wind_mps), north),
  };
};

// The bay starts at this line between its two headlands, as [along, shoreward].
const bayMouth = [
  [-450, 125],
  [430, 245],
];
function inBay(x, y) {
  const [[x0, y0], [x1, y1]] = bayMouth;
  return x > x0 && x < x1 && y > y0 + ((y1 - y0) * (x - x0)) / (x1 - x0);
}
// Whether a drift crosses the mouth into the bay rather than out of it.
const inward = (v) =>
  v[1] * (bayMouth[1][0] - bayMouth[0][0]) >
  v[0] * (bayMouth[1][1] - bayMouth[0][1]);
// Drift from any direction starts upstream of all of these.
const outline = [...bayMouth, [-400, 0], [370, 0], [570, -80], [480, 230]];

// Where one mat goes, as stretches of free drift and of sliding along a net.
// `line` is the main barrier and `ext` its extension. Either may be missing.
// `v` is the drift outside the bay and `inner` the one inside it.
// `hold` has the grip of the net on the mats, the breadth in metres of the held band and
// where mats go under.
// `side` is -1 on the seaward face of a net and 1 on the bay's.
function driftPath(start, radius, slack, v, inner, line, ext, shoal, hold) {
  const speed = Math.hypot(...v);
  const south = line ? line.x(0) : 0,
    north = line ? line.x(line.count - 1) : 0;
  const slide = ext ? v[0] * ext.dir[0] + v[1] * ext.dir[1] : 0;
  const into = ext ? v[0] * ext.normal[0] + v[1] * ext.normal[1] : 0;
  // Friction with the net slows a sliding mat, and stops one pressed on harder than it is
  // pushed along.
  const slowed = (along, across) =>
    along && along * Math.max(0, 1 - (hold.grip * Math.abs(across)) / Math.abs(along));
  const creep = ext ? slowed(slide, into) : 0;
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
    now, // the drift where the mat is
    shed = 0, // the face of the extension that it has already slid off
    step;
  function release(place, drift = v) {
    [x, y] = place;
    steps = 0;
    now = drift;
    step = 4 / Math.hypot(...now);
    path.parts.push({ kind: "free", since: t, from: place, v: now });
  }
  function alongMain(x0, side) {
    if (underMain(x0)) return release(beside(x0, side));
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
  function alongExt(s0, side) {
    const part = { kind: "ext", since: t, s0, side, speed: creep, until: Infinity };
    path.parts.push(part);
    path.slide ??= part;
    if (Math.abs(creep) < 1e-3 * speed) return void (path.land = t);
    if (slide > 0 && ext.closed) {
      // Against the shore they pile up in the corner.
      part.rest = Math.max(s0, ext.length - 12 - 45 * slack);
      path.land = t + (part.rest - s0) / creep;
      return;
    }
    const stop = slide < 0 ? 0 : ext.length;
    t = part.until = t + (stop - s0) / creep;
    if (stop === 0 && line && pressed(north, side) && !underMain(north)) {
      if (v[0] < 0) return alongMain(north, side);
      part.until = Infinity;
      part.rest = 0;
      path.land = t;
      return;
    }
    shed = side;
    release(besideExt(stop, side));
  }
  // Mats come from open water.
  if (shoal(x, y) || inBay(x, y)) {
    path.end = 0;
    return path;
  }
  release(start);
  while (steps++ < 550 && path.land === Infinity && path.parts.length < 9) {
    const old = [x, y];
    x += now[0] * step;
    y += now[1] * step;
    t += step;
    const within = now === inner;
    if (ext && !within) {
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
    if (line && !within && x > south && x < north) {
      const before = old[1] - line.y(old[0]),
        after = y - line.y(x);
      const side = before < 0 ? -1 : 1;
      const over = gap(x) - side * after;
      if (over >= 0 && pressed(x, side)) {
        // Step back to the moment the mat first touches the held band.
        const closed = side * (before - after);
        const back =
          closed > 0 ? step * Math.min(1, Math.max(0, over / closed)) : 0;
        const at = Math.min(north, Math.max(south, x - v[0] * back));
        path.met ??= { kind: "main", at };
        if (!underMain(at)) {
          t -= back;
          alongMain(at, side);
          continue;
        }
      }
    }
    const bay = inBay(x, y);
    // With no wind to carry them in, mats stop where the current does.
    const stuck = bay && !within && !(inward(inner) && Math.hypot(...inner) > 1e-3);
    if (shoal(x, y) || stuck) {
      path.entered ||= bay && !stuck;
      path.land = t;
      path.beach = [x, y];
    } else if (bay !== within) {
      path.entered ||= bay;
      release([x, y], bay ? inner : v);
    }
  }
  path.end = Math.min(t, path.land) + 440 / speed;
  return path;
}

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
        shallow: 0.25 + 0.7 * random(),
        slack: random() ** 1.4,
      });
  }

  let v, inner, speed, cycle, heading, across, lanes, begin, open;
  let openLanded = []; // where that many mats would strand with no barrier
  let front = 0; // metres of approaching front that would reach the bay with no barrier
  let ext = null,
    bare = false, // no barrier in the water
    stale = false; // new weather, but no new paths yet
  // Read `driftWeather` again and send every mat in from upstream.
  function weather() {
    stale = true;
    v = driftVelocity(scenery.north);
    inner = driftVelocity(scenery.north, false);
    speed = Math.hypot(...v);
    if (speed < slowestDrift) {
      open = front = 0;
      openLanded = [];
      return;
    }
    // Leave time for a slower trip inside the bay.
    cycle = 1950 / Math.min(speed, Math.max(0.3 * speed, Math.hypot(...inner)));
    heading = v.map((c) => c / speed);
    // And for friction with the net, unless the mats hardly move along it.
    const chord = [line.x1 - line.x0, line.y(line.x1) - line.y(line.x0)];
    const size = Math.hypot(...chord);
    const ahead = Math.abs(v[0] * chord[0] + v[1] * chord[1]) / size,
      onto = Math.abs(v[1] * chord[0] - v[0] * chord[1]) / size;
    const creep = Math.max(1e-6, ahead - seaState.grip * onto);
    cycle += Math.min(1.5 * cycle, 950 / creep - 950 / Math.max(creep, speed));
    across = [heading[1], -heading[0]];
    const reach = (axis) =>
      outline.map((p) => p[0] * axis[0] + p[1] * axis[1]);
    lanes = [Math.min(...reach(across)) - 60, Math.max(...reach(across)) + 60];
    begin = Math.min(-650, Math.min(...reach(heading)) - 150);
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
    ({ count: open, landed: openLanded } = arrivals(null, null));
    front = (open * (lanes[1] - lanes[0])) / 1500;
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
  const follow = (mat, line, ext, broad = breadth) =>
    driftPath(
      mat.start,
      mat.radius,
      mat.slack,
      v,
      inner,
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
    for (const mat of mats) {
      mat.path =
        mat.radius ? follow(mat, bare ? null : line, ext) : { end: 0, parts: [] };
      mat.path.end = Math.min(mat.path.end, cycle);
    }
  }
  // Evenly spaced mats across the whole approach. Every one that crosses the bay
  // mouth counts, however long its trip. `caught` adds up the metres of approaching front
  // that first meet each 10 m of the net, and `landed` lists where they strand in the bay.
  function arrivals(line, ext) {
    const caught = new Array(line ? (ext ? 95 : 75) : 0).fill(0);
    if (speed < slowestDrift) return { count: 0, caught, landed: [] };
    let count = 0;
    const landed = [];
    const lane = (lanes[1] - lanes[0]) / 1500;
    for (let i = 0; i < 1500; i++) {
      const mat = {
        start: upstream(lanes[0] + ((lanes[1] - lanes[0]) * (i + 0.5)) / 1500),
        // The same spread of sizes as the drawn mats, in a fixed order.
        radius: 0.5 + 2.1 * ((i * 0.618) % 1) ** 1.8,
        slack: ((i * 0.4142) % 1) ** 1.4,
        shallow: 0.25 + 0.7 * ((i * 0.7321) % 1),
      };
      const path = follow(mat, line, ext, () => 1);
      if (path.entered) count++;
      if (path.entered && path.beach) landed.push(path.beach);
      const { met } = path;
      if (!met) continue;
      const cell =
        met.kind === "ext"
          ? Math.min(94, 75 + Math.floor(met.at / 10))
          : Math.min(74, Math.floor((75 * (met.at - line.x0)) / (line.x1 - line.x0)));
      caught[cell] += lane;
    }
    return { count, caught, landed };
  }
  // Share of the sargassum that would enter with no barrier at all, or null if
  // this drift would bring none, and where the rest meets the net.
  function share(ext, none = false) {
    if (none) return { share: open ? 1 : null, caught: [], landed: openLanded };
    const { count, caught, landed } = arrivals(survey(), ext);
    return { share: open ? Math.min(1, count / open) : null, caught, landed };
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
    const pace = Math.hypot(...inner),
      ahead = inner.map((c) => c / pace);
    // Mats ground a little way out. The waves carry the weed on to the waterline.
    const shore = landed.map(([x, y]) => {
      for (let i = 0; i < 80 && scenery.surveyed(x, y) < -0.05; i++) {
        x += ahead[0];
        y += ahead[1];
      }
      return [x, y];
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
        x: p[0] - back * ahead[0] - aside * ahead[1],
        y: p[1] - back * ahead[1] + aside * ahead[0],
        radius,
      });
    }
  }
  weather();
  route(null);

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
  const uniforms = {
    bedMap: { value: scenery.depthMap },
    bedBox: { value: scenery.depthBox },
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
      uniform sampler2D bedMap;
      uniform vec4 bedBox;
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
        float least = texture2D(bedMap,(p-bedBox.xy)*bedBox.zw).g*25.5;
        float limit = min(1.,.39*least/max(swell.x,.001));
        limit *= 1.-smoothstep(700.,950.,max(abs(p.x-50.),abs(p.y)));
        vec2 rim = 1.-smoothstep(vec2(150.),vec2(205.),abs(p-centre));
        float h = swell.x*mix(limit,1.,rim.x*rim.y)*cos(swell.y*p.y-swell.z*clockS);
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
    const part = path.parts.findLast((p) => t >= p.since);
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
