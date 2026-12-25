// How much sargassum the net holds after some hours of steady drift, and how it loads the net.
// It runs in the same worker as loads.js, so it must not touch the page.
"use strict";

// Assumed values. No measurement of sargassum held by a net was found.
const heldMat = {
  // Free-floating mats hold about 3.34 kg of wet sargassum per square metre (Wang et al. 2018).
  cover_kg_m2: 3.34,
  // An influx may need heavier mats than that, up to half a metre of loose weed.
  heaviest_kg_m2: 150,
  // The owner's figure for loose, drained weed. Used for the influx and on the net alike.
  loose_kg_m3: 300,
  // The mat is a wedge, deepest at the net and this many times wider than deep.
  spread: 10,
  // A pile in a corner spreads along the net until its edge is no steeper than this.
  edge: 1,
  // A band wider than this loses the surplus under or over the net.
  widest_m: 20,
  // Friction of the flow along the mat. The wind's share comes in through the drift speed.
  friction: 0.03,
};
const buildCell = 4; // solver nodes in one cell

// Resolve flow on the same 10 m stretches for transport, animation and net loads.
// The extension reaches into the bay, where current can vary along its length.
function netCells(layout, sea) {
  const { posts, depth } = layout;
  const cells = [];
  for (let i = 0; i < posts.length - 1; i += buildCell) {
    const a = posts[i], b = posts[i + buildCell];
    const length = Math.hypot(b[0] - a[0], b[1] - a[1]);
    const tx = (b[0] - a[0]) / length, ty = (b[1] - a[1]) / length;
    const x = (a[0] + b[0]) / 2, y = (a[1] + b[1]) / 2;
    const current = sea.currentAt ? sea.currentAt(x, y) : sea.current;
    const [dx, dy] = sea.currentAt
      ? current.map((u, k) => u + sea.drift[k] - sea.current[k])
      : sea.drift;
    const along = dx * tx + dy * ty, press = dy * tx - dx * ty;
    const slide = Math.sign(along) * Math.max(0, Math.abs(along) - sea.grip * Math.abs(press));
    const square = current ? Math.abs(current[1] * tx - current[0] * ty) : 0;
    cells.push({ x, y, tx, ty, length, along, press, slide, square,
      height: sea.heightAt?.(x, y) ?? sea.height ?? 0,
      depth: Math.max(0.05, (depth?.[i + buildCell / 2] ?? Infinity) + (sea.level ?? 0)) });
  }
  return cells;
}

// Fraction of arriving weed passing a cell. The setting is the midpoint in
// calm water. A deeper pile and more wave exposure lower it. All are assumptions.
function leakage(cell, sea, spec, deep) {
  if (!sea.escape) return 0;
  const draft = Math.min(spec.draft_m, cell.depth);
  const height = Math.min(cell.height, 0.78 * cell.depth);
  const exposure = height / (height + 2 * spec.freeboard_m || 1) * 5 / (sea.period || 5);
  const loading = Math.min(1, deep / draft);
  const threshold = sea.escape * (1 - 0.15 * exposure - 0.2 * loading);
  const u = Math.min(1, Math.max(0, (cell.square / threshold - 0.75) / 0.5));
  return u * u * (3 - 2 * u);
}

// Depth at the net and breadth of a mat holding `mass` kilograms per metre of net.
function matShape(mass, draft) {
  const area = mass / heldMat.loose_kg_m3,
    k = heldMat.spread;
  const deep = Math.min(draft, Math.sqrt((2 * area) / k));
  return [deep, deep < draft ? k * deep : area / draft + (k * draft) / 2];
}

// Uniform inputs in kg/s begin when each upstream lane first reaches its cell.
// A release retains its source cell and time interval for the trip to shore.
function buildUp(spec, layout, sea) {
  const { posts, main } = layout;
  const grid = sea.grid ?? netCells(layout, sea);
  const cells = grid.length, mainCells = (main - 1) / buildCell;
  const length = grid.map(c => c.length), along = grid.map(c => c.along),
    press = grid.map(c => c.press), slide = grid.map(c => c.slide);
  const mass = Float64Array.from(grid, (_, i) => Math.abs(sea.initial?.[i] ?? 0));
  const stock = mass.reduce((sum, m) => sum + m, 0);
  const seconds = 3600 * sea.hours, speed = Math.hypot(...sea.drift);
  const inflow = sea.cover * (sea.weight ?? heldMat.cover_kg_m2) * speed;
  const rate = new Float64Array(cells), move = new Float64Array(cells);
  const same = (a, b) => press[a] * press[b] > 0;
  const breadth = (m) => matShape(m, spec.draft_m)[1];
  const full = heldMat.loose_kg_m3 * spec.draft_m *
    (heldMat.widest_m - heldMat.spread * spec.draft_m / 2);
  const contacts = sea.contacts ?? sea.caught.map((width, cell) => ({ cell, width, time: 0 }));
  const fastest = Math.max(...grid.map(c => Math.abs(c.slide) / c.length));
  const steps = Math.ceil(seconds * Math.max(1 / 120, fastest / 0.8));
  const dt = steps ? seconds / steps : 0;
  let arrived = 0, off = 0, under = 0, past = 0, next = 0;
  const chance = new Float64Array(cells);
  const fraction = (c) => leakage(grid[c], sea, spec, matShape(mass[c] / length[c], spec.draft_m)[0]);
  for (let n = 0; n < steps; n++) {
    const start = n * dt, end = start + dt;
    move.fill(0);
    // Contacts are sorted by travel time. Prorate the first interval exactly.
    while (next < contacts.length && contacts[next].time < end) {
      const { cell, width, time } = contacts[next++];
      rate[cell] += width * inflow;
      move[cell] -= width * inflow * (time - start);
    }
    for (let c = 0; c < cells; c++) {
      const gain = Math.max(0, rate[c] * dt + move[c]);
      arrived += gain;
      move[c] = gain;
      chance[c] = fraction(c);
      if (!gain && !mass[c]) continue;
      // Previously retained weed is exposed once on a weather change. A
      // reversal peels the old band away from its original face.
      if (!n && mass[c] && sea.initial[c] * press[c] < 0) {
        off += mass[c];
        sea.release?.(c, "lift", mass[c], 0, 0);
        mass[c] = 0;
      }
      const through = (gain + (n ? 0 : mass[c])) * chance[c];
      if (through) {
        under += through;
        const old = n ? 0 : mass[c] * chance[c];
        if (old) sea.release?.(c, "through", old, 0, 0);
        mass[c] -= old;
        move[c] -= through - old;
        if (through > old) sea.release?.(c, "through", through - old, Math.max(start, end - gain / rate[c]), end);
      }
    }
    for (let c = 0; c < cells; c++) {
      const out = mass[c] * Math.abs(slide[c]) * dt / length[c];
      if (!out) continue;
      const to = c + Math.sign(slide[c]);
      move[c] -= out;
      if (to < 0 || to >= cells || !same(c, to)) {
        off += out;
        sea.release?.(c, "end", out, start, end);
      } else {
        // Only the increase in escape probability applies to a survivor.
        const before = chance[c], after = chance[to];
        const lost = after > before ? out * (after - before) / (1 - before) : 0;
        move[to] += out - lost;
        under += lost;
        if (lost) sea.release?.(to, "through", lost, start, end);
      }
    }
    for (let c = 0; c < cells; c++) mass[c] += move[c];
    for (let c = 0; c < cells - 1; c++) {
      if (!same(c, c + 1) || chance[c] === 1 || chance[c + 1] === 1) continue;
      const a = mass[c] / length[c], b = mass[c + 1] / length[c + 1];
      const excess = Math.abs(breadth(a) - breadth(b)) - heldMat.edge * length[c];
      if (excess <= 0) continue;
      const shift = 0.25 * (mass[c] - mass[c + 1]) * Math.min(1, excess / (heldMat.edge * length[c]));
      mass[c] -= shift;
      mass[c + 1] += shift;
    }
    for (let c = 0; c < cells; c++) {
      const spare = mass[c] - full * length[c];
      if (spare <= 0) continue;
      mass[c] -= spare;
      past += spare;
      sea.release?.(c, "through", spare, start, end);
    }
  }
  // Read the cells at the solver's nodes.
  const blocked = [], mat = [], held = [], face = [];
  const drag = 0.5 * spec.seawater_kg_m3 * heldMat.friction;
  for (let i = 0; i < posts.length; i++) {
    const u = Math.min(cells - 1, Math.max(0, i / buildCell - 0.5));
    let a = Math.floor(u), b = Math.min(cells - 1, a + 1);
    // The main barrier and the extension keep their own mats at the hinge.
    if (a < mainCells && b >= mainCells && press[a] * press[b] <= 0) i < main ? (b = a) : (a = b);
    const w = u - Math.floor(u);
    const read = (row) => row[a] + (row[b] - row[a]) * w;
    const per = mass[a] / length[a] + (mass[b] / length[b] - mass[a] / length[a]) * w;
    const [deep, broad] = matShape(per, spec.draft_m);
    held.push(per);
    // The face the mats lie against: -1 seaward, 1 towards the bay.
    face.push(-Math.sign(read(press)));
    blocked.push(Math.max(sea.clogged, deep / spec.draft_m));
    const p = posts[Math.max(0, i - 1)], q = posts[Math.min(posts.length - 1, i + 1)];
    const l = Math.hypot(q[0] - p[0], q[1] - p[1]),
      tx = (q[0] - p[0]) / l, ty = (q[1] - p[1]) / l;
    const force = drag * Math.hypot(read(along), read(press)) * broad;
    const square = force * read(press);
    // A sliding mat passes on only its friction. A held one passes on the whole push.
    const pull = force * read(along);
    const most = sea.grip * Math.abs(square);
    const line = Math.sign(pull) * Math.min(Math.abs(pull), most);
    mat.push([line * tx - square * ty, line * ty + square * tx]);
  }
  const stays = mass.reduce((a, b) => a + b, 0);
  const inventory = Array.from(mass, (m, c) => m * (Math.sign(press[c]) || Math.sign(sea.initial?.[c]) || 1));
  return { blocked, mat, held, face, slide, inventory, leakage: grid.map((_, c) => fraction(c)),
    initial_t: stock / 1000, arrived_t: arrived / 1000, held_t: stays / 1000,
    off_t: off / 1000, under_t: under / 1000, past_t: past / 1000 };
}

const lineNodes = 16;
// Shape of one mooring from its anchor up to the buoy's eye, resting on the bed where slack.
function lineShape(spec, leg, eye, force, out, at) {
  const chain = spec.chain.elements, count = chain + spec.rope.elements;
  const weigh = (line) =>
    (line.mass_kg_m - (spec.seawater_kg_m3 * Math.PI * line.diameter_m ** 2) / 4) * spec.g_m_s2;
  const wc = weigh(spec.chain), wr = weigh(spec.rope);
  const flat = Math.hypot(force[0], force[1]) || 1e-6;
  const ux = (leg.x - eye[0]), uy = (leg.y - eye[1]), far = Math.hypot(ux, uy) || 1e-6;
  const run = new Float64Array(count + 1), z = new Float64Array(count + 1);
  let pull = -force[2]; // downwards at the eye
  z[count] = eye[2];
  for (let i = count; i > 0; i--) {
    const rope = i > chain;
    const l = rope ? leg.rope_m / spec.rope.elements : leg.chain_m / chain,
      w = rope ? wr : wc, ea = rope ? spec.rope.ea_N : spec.chain.ea_N;
    if (i === chain) pull -= spec.junction_mass_kg * spec.g_m_s2;
    const down = Math.max(0, pull - (w * l) / 2);
    pull -= w * l;
    const t = Math.hypot(flat, down), long = l * (1 + t / ea);
    let dz = (long * down) / t;
    if (z[i] - dz < -leg.depth_m) dz = Math.max(0, z[i] + leg.depth_m);
    z[i - 1] = z[i] - dz;
    run[i - 1] = run[i] + Math.sqrt(Math.max(0, long * long - dz * dz));
  }
  // Close the small gap left at the anchor evenly along the line.
  const gap = -leg.depth_m - z[0], ratio = far / run[0];
  for (let i = 0; i <= count; i++) {
    const s = (run[i] * ratio) / far;
    out[at + 3 * i] = eye[0] + ux * s;
    out[at + 3 * i + 1] = eye[1] + uy * s;
    out[at + 3 * i + 2] = Math.max(-leg.depth_m, z[i] + gap * (1 - i / count));
  }
}

// Everything the page draws and plots for one wave period, packed frame by frame.
function liveRun({ saved, spec, wave, tension, angle, sea, build, current, wind, forcing }) {
  const layout = liveLayout(saved, tension, angle);
  build ??= buildUp(spec, layout, { ...sea, current });
  const result = solveLoads(spec, wave, layout, { current, wind, ...build });
  const { legs } = layout, n = layout.posts.length, m = legs.length, count = result.frames.length;
  const net = new Float32Array(count * n * 3),
    lines = new Float32Array(count * m * lineNodes * 3),
    loads = new Float32Array(count * m * 5),
    top = new Float32Array(count);
  result.frames.forEach((f, k) => {
    top[k] = f.top;
    for (let i = 0; i < n; i++) net.set([f.x[i], f.y[i], f.z[i]], 3 * (k * n + i));
    legs.forEach((leg, j) => {
      const at = k * m + j;
      loads.set([f.tension[j], f.anchor[j], f.upper[j], f.lower[j], f.axial[j]], 5 * at);
      lineShape(spec, leg, [f.ex[j], f.ey[j], f.ez[j]], [f.hx[j], f.hy[j], f.hv[j]], lines,
        3 * lineNodes * at);
    });
  });
  let scenario;
  if (forcing) {
    try {
      scenario = scenarioPeaks(spec, layout, { current, wind, ...build }, forcing);
    } catch (error) {
      scenario = { error: error.message };
    }
  }
  return { legs, scenario, main: layout.main, count, net, lines, loads, top, drift_m: result.drift_m,
    peak: result.peak, ...build, breadth:
      build.held.map((mass) => matShape(mass, spec.draft_m)[1]) };
}
