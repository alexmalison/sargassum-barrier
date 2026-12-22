/* global THREE */

// Illustrative surface drift past the whole barrier. It feeds no load calculation.
// The wind pushes the mats everywhere. The current runs only outside the bay's mouth.
// Mats that meet the barrier or its extension slide along it, on whichever side they
// meet it. Mats that miss both and reach the bay strand on its beach.
const usualWeather = {
  current_mps: 0.2,
  current_to: 180, // degrees from north that it flows towards
  wind_mps: 8,
  wind_from: 135, // degrees from north that it blows from
  windage: 0.03, // share of the wind speed passed to the mats, waves included
};
const driftWeather = { ...usualWeather };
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
// `side` is -1 on the seaward face of a net and 1 on the bay's.
function driftPath(start, radius, slack, v, inner, line, ext, shoal) {
  const speed = Math.hypot(...v);
  const south = line ? line.x(0) : 0,
    north = line ? line.x(line.count - 1) : 0;
  const slide = ext ? v[0] * ext.dir[0] + v[1] * ext.dir[1] : 0;
  const into = ext ? v[0] * ext.normal[0] + v[1] * ext.normal[1] : 0;
  // Mats can pass from one net to the other where the two meet.
  const joined = Boolean(ext && line && slide * v[0] > 0);
  // The held band widens downstream as more mats join it.
  const band = (run) => 0.3 + radius + slack * (1 + (8 * run) / 746);
  const gap = (x) =>
    band(v[0] < 0 ? north - x + (joined ? ext.length : 0) : x - south);
  const extGap = (s) =>
    band(slide < 0 ? ext.length - s : s + (joined ? north - south : 0));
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
    const part = { kind: "main", since: t, x0, side, until: Infinity };
    path.parts.push(part);
    if (path.hit === Infinity) path.hit = t;
    if (Math.abs(v[0]) < 1e-3 * speed) return void (path.land = t);
    // Follow the net to its end, or to where it turns away from the drift.
    const stop = v[0] < 0 ? south : north;
    let x1 = x0;
    while (x1 !== stop && pressed(x1, side))
      x1 = v[0] < 0 ? Math.max(stop, x1 - 10) : Math.min(stop, x1 + 10);
    t = part.until = t + (x1 - x0) / v[0];
    if (path.exit === Infinity) path.exit = t;
    if (x1 === north && v[0] > 0 && ext && into * side < 0) {
      if (slide > 0) return alongExt(0, side);
      part.until = Infinity;
      part.rest = north;
      path.land = t;
      return;
    }
    release(beside(x1, side));
  }
  function alongExt(s0, side) {
    const part = { kind: "ext", since: t, s0, side, until: Infinity };
    path.parts.push(part);
    path.slide ??= part;
    if (Math.abs(slide) < 1e-3 * speed) return void (path.land = t);
    if (slide > 0 && ext.closed) {
      // Against the shore they pile up in the corner.
      part.rest = Math.max(s0, ext.length - 12 - 45 * slack);
      path.land = t + (part.rest - s0) / slide;
      return;
    }
    const stop = slide < 0 ? 0 : ext.length;
    t = part.until = t + (stop - s0) / slide;
    if (stop === 0 && line && pressed(north, side)) {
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
        t -= back;
        alongMain(Math.min(north, Math.max(south, x - v[0] * back)), side);
        continue;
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

function createSargassum(scene, run, scenery) {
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
  const alone = survey(); // the main barrier with no extension
  let line = alone;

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
        radius: 0.5 + 2.1 * random() ** 1.8,
        shallow: 0.25 + 0.7 * random(),
        slack: random() ** 1.4,
      });
  }

  let v, inner, speed, cycle, heading, across, lanes, begin, open;
  let ext = null,
    extSlide = 0,
    stale = false; // new weather, but no new paths yet
  // Read `driftWeather` again and send every mat in from upstream.
  function weather() {
    stale = true;
    v = driftVelocity(scenery.north);
    inner = driftVelocity(scenery.north, false);
    speed = Math.hypot(...v);
    if (speed < slowestDrift) {
      open = 0;
      return;
    }
    // Leave time for a slower trip inside the bay.
    cycle = 1950 / Math.min(speed, Math.max(0.3 * speed, Math.hypot(...inner)));
    heading = v.map((c) => c / speed);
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
    open = arrivals(null, null);
  }
  const upstream = (side) =>
    [0, 1].map((k) => side * across[k] + begin * heading[k]);
  const follow = (mat, line, ext) =>
    driftPath(
      mat.start,
      mat.radius,
      mat.slack,
      v,
      inner,
      line,
      ext,
      (x, y) => scenery.surveyed(x, y) > -mat.shallow,
    );
  function route(next) {
    stale = false;
    line = next ? survey() : alone;
    ext = next;
    extSlide = ext ? v[0] * ext.dir[0] + v[1] * ext.dir[1] : 0;
    for (const mat of mats) {
      mat.path =
        speed < slowestDrift ? { end: 0, parts: [] } : follow(mat, line, ext);
      mat.path.end = Math.min(mat.path.end, cycle);
    }
  }
  // Evenly spaced mats across the whole approach. Every one that crosses the bay
  // mouth counts, however long its trip.
  function arrivals(line, ext) {
    let count = 0;
    for (let i = 0; i < 1500; i++) {
      const mat = {
        start: upstream(lanes[0] + ((lanes[1] - lanes[0]) * (i + 0.5)) / 1500),
        // The same spread of sizes as the drawn mats, in a fixed order.
        radius: 0.5 + 2.1 * ((i * 0.618) % 1) ** 1.8,
        slack: ((i * 0.4142) % 1) ** 1.4,
        shallow: 0.25 + 0.7 * ((i * 0.7321) % 1),
      };
      if (follow(mat, line, ext).entered) count++;
    }
    return count;
  }
  // Share of the sargassum that would enter with no barrier at all, or null if
  // this drift would bring none.
  const share = (ext) =>
    open
      ? Math.min(1, arrivals(ext ? survey() : alone, ext) / open)
      : null;
  weather();
  route(null);

  const geometry = new T.InstancedBufferGeometry();
  const quad = new T.PlaneGeometry(2, 2, 4, 4);
  geometry.setIndex(quad.index);
  geometry.setAttribute("position", quad.getAttribute("position"));
  const placed = new T.InstancedBufferAttribute(
    new Float32Array(4 * mats.length),
    4,
  ).setUsage(T.DynamicDrawUsage);
  geometry.setAttribute("placed", placed);
  mats.forEach((_, i) => placed.setW(i, random()));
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
          : part.s0 + (beached ? 0 : extSlide * (t - part.since));
      [x, y] = path.besideExt(s, part.side);
      if (live) y += live(x1) - line.y(x1);
    } else if (part.kind === "main") {
      x = beached
        ? (part.rest ?? part.x0)
        : part.x0 + v[0] * (t - part.since);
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
    share,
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
        const at = locate(mat, time, live);
        if (at) placed.setXYZ(i, at.x, at.y, mat.radius * at.size);
        else placed.setXYZ(i, 0, 0, 0);
      });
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
