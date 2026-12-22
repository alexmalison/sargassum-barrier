/* global THREE, createRoute */

// 200 m extension hinged at the main barrier's north end. barrier.extension solves it
// together with the last 250 m of the main barrier, with its anchors laid out again at
// each saved angle. Angles in between are blended from the two solved neighbours.
// Zero continues the main barrier, minus turns shoreward and plus turns seaward.
const mappedAngle = -25; // the line on the April 2026 map

async function decodeExtension(saved) {
  if (!saved) return null;
  const frames = Math.round(saved.fps * saved.period_s);
  async function unpack(text) {
    const packed = Uint8Array.from(atob(text), (c) => c.charCodeAt(0));
    const stream = new Blob([packed])
      .stream()
      .pipeThrough(new DecompressionStream("deflate"));
    const bytes = new Uint8Array(await new Response(stream).arrayBuffer());
    const count = bytes.length / 2;
    const out = new Int16Array(count);
    // Low bytes first, then high bytes, each row differenced in time.
    for (let i = 0, last = 0; i < count; i++) {
      if (i % frames === 0) last = 0;
      last += ((bytes[i] | (bytes[count + i] << 8)) << 16) >> 16;
      out[i] = last;
    }
    return out;
  }
  const rows = [saved.off, ...saved.turned];
  const samples = await Promise.all(rows.map((row) => unpack(row.samples)));
  rows.forEach((row, i) => (row.samples = samples[i]));
  return { ...saved, frames };
}

function createExtension(scene, run, saved) {
  const { lerp, clamp } = THREE.MathUtils;
  const spec = run.assumptions,
    wave = run.wave;
  const { frames, angles_deg: angles, hinge_m: hinge, shared_m: shared } = saved;
  const spacing = saved.boom_step_m;
  const least = angles[0],
    most = angles.at(-1);
  const last = run.frames[0].route.boom.length - 1;
  const first = last - shared;
  const mainNodes = shared / spacing + 1;
  const chainEnd = spec.chain.elements,
    legNodes = chainEnd + 1 + spec.rope.elements / 2,
    legRows = 3 * legNodes + saved.loads.length;
  // The published clip, kept so that every change starts from it.
  const published = run.frames.map((f) => ({
    lines: f.lines,
    boom: f.route.boom,
    net: f.max_net_axial_N,
  }));
  const plan = run.route.legs;

  let angle = 0,
    on = false,
    dir,
    normal,
    data,
    amplitude,
    legs;
  function heading(deg) {
    const h = saved.straight_rad - (deg * Math.PI) / 180;
    dir = [Math.cos(h), Math.sin(h)];
    normal = [-dir[1], dir[0]]; // towards the bay
  }
  // Blend the two solved angles on either side.
  function blend() {
    if (!on) {
      ({ samples: data, amplitude_m: amplitude, legs } = saved.off);
      return;
    }
    let j = 0;
    while (j < angles.length - 2 && angles[j + 1] <= angle) j++;
    const u = (angle - angles[j]) / (angles[j + 1] - angles[j]);
    const [a, b] = [saved.turned[j], saved.turned[j + 1]];
    data = Float32Array.from(a.samples, (v, i) => lerp(v, b.samples[i], u));
    amplitude = a.amplitude_m.map((v, i) => lerp(v, b.amplitude_m[i], u));
    legs = a.legs.map((leg, i) => {
      const next = b.legs[i];
      const mix = (key) => +lerp(leg[key], next[key], u).toFixed(2);
      return {
        ...leg,
        depth_m: mix("depth_m"),
        rope_m: mix("rope_m"),
        offset_m: mix("offset_m"),
      };
    });
  }
  // One saved row at a time in the wave period, in its stored unit.
  function reader(t) {
    const at = (((t % saved.period_s) + saved.period_s) % saved.period_s) * saved.fps;
    const k = Math.floor(at + 1e-6) % frames,
      u = Math.max(0, at - Math.floor(at + 1e-6));
    const next = (k + 1) % frames;
    return (row) =>
      lerp(data[row * frames + k], data[row * frames + next], u);
  }
  const world = (x, y, turned) =>
    turned
      ? [
          hinge[0] + x * dir[0] + y * normal[0],
          hinge[1] + x * dir[1] + y * normal[1],
        ]
      : [hinge[0] + x, hinge[1] + y];
  function post(read, t, s) {
    // `s` runs from the held end of the shared stretch, in metres.
    const i = Math.min(Math.floor(s / spacing), amplitude.length - 2);
    const u = s / spacing - i;
    const knot = (k) =>
      world(read(2 * k) / 100, read(2 * k + 1) / 100, k >= mainNodes);
    const a = knot(i),
      b = u ? knot(i + 1) : a;
    const x = lerp(a[0], b[0], u),
      y = lerp(a[1], b[1], u);
    const high = lerp(amplitude[i], amplitude[i + 1], u);
    return [x, y, high * Math.cos(wave.k_rad_m * y - wave.omega_rad_s * t)];
  }
  function line(read, t, leg, i) {
    const base = 2 * amplitude.length + i * legRows;
    const turned = leg.part === "extension";
    const nodes = Array.from({ length: legNodes }, (_, n) => {
      const [x, y, z] = [0, 1, 2].map((k) => read(base + 3 * n + k) / 100);
      return [...world(x, y, turned), z];
    });
    const eye = nodes.at(-1);
    const [x, y, z] = post(read, t, shared + leg.station_m);
    const out = {
      id: leg.id,
      side: leg.side,
      chain_end: chainEnd,
      nodes,
      buoy_center: [eye[0], eye[1], eye[2] + spec.bridle.eye_below_center_m],
      bridle_upper: [[x, y, z + spec.freeboard_m], eye],
      bridle_lower: [[x, y, z - spec.draft_m], eye],
    };
    saved.loads.forEach(
      (key, k) => (out[key] = 10 * read(base + 3 * legNodes + k)),
    );
    return out;
  }
  // Put the coupled solution into the clip: moved posts, legs and loads.
  function apply(show, deg) {
    on = show;
    angle = Math.round(clamp(deg, least, most));
    heading(angle);
    blend();
    const cycle = Math.round(saved.period_s * run.fps);
    const ready = [];
    run.frames.forEach((f, i) => {
      const step = i % cycle;
      ready[step] ??= (() => {
        const read = reader(f.t_s);
        return {
          lines: legs.map((leg, k) => line(read, f.t_s, leg, k)),
          boom: Array.from({ length: shared + 1 }, (_, s) =>
            post(read, f.t_s, s),
          ),
        };
      })();
      const { lines, boom } = ready[step];
      const solved = new Map(lines.map((l) => [l.id, l]));
      f.lines = published[i].lines.map((l) => {
        const own = solved.get(l.id);
        solved.delete(l.id);
        return own || l;
      });
      f.lines.push(...solved.values());
      f.max_net_axial_N = Math.max(
        published[i].net,
        ...lines.map((l) => l.net_axial_N),
      );
      // Ease from the published shape over the first 25 m, before the first shared leg.
      f.route.boom = published[i].boom.map((p, n) => {
        if (n <= first) return p;
        const w = Math.min(1, (n - first) / 25);
        return p.map((c, k) => lerp(c, boom[n - first][k], w));
      });
    });
    run.route.legs = [
      ...plan,
      ...legs
        .filter((leg) => leg.part === "extension")
        .map((leg) => ({
          ...leg,
          node: -1,
          chainage_m: run.route.length_m + leg.station_m,
        })),
    ];
  }
  const net = (t) => {
    const read = reader(t);
    return Array.from({ length: saved.length_m + 1 }, (_, s) =>
      post(read, t, shared + s),
    );
  };
  apply(true, mappedAngle);
  const drawn = createRoute(scene, {
    assumptions: spec,
    // No node lies in the detailed 100 m section, so every one is drawn here.
    route: { section_first_node: Infinity },
    frames: [{ boom: [], route: { boom: net(0), lines: [] } }],
  });
  drawn.root.name = "Extension";

  return {
    least,
    most,
    apply,
    angle: () => angle,
    // What the drifting sargassum meets. At the shoreward limit the net rests on the
    // bed, and the last shallow metres to the beach count as closed.
    obstacle: (surveyed) => {
      const read = (t) => post(reader(t), t, shared);
      const times = [0, 1, 2, 3, 4];
      const end = [0, 1].map(
        (k) => times.reduce((sum, t) => sum + read(t)[k], 0) / times.length,
      );
      const closed = angle <= least;
      let length = saved.length_m;
      const depthAt = (s) =>
        surveyed(end[0] + dir[0] * s, end[1] + dir[1] * s);
      if (closed)
        while (length < saved.length_m + 40 && depthAt(length) < -0.1) length++;
      return { end, dir, normal, length, closed };
    },
    update(frame, { hidden, solo, gauge }) {
      drawn.root.visible = on;
      if (on)
        drawn.update(
          { route: { boom: net(frame.t_s), lines: [] } },
          { hidden, solo, gauge },
        );
    },
    dispose: drawn.dispose,
  };
}
