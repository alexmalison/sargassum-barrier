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

// Which cells of the net meet the current too squarely to hold anything. There the mats
// go under the net. `limit` is the current square to the net in m/s, or 0 for no limit.
function escaping({ posts }, current, limit) {
  return Array.from({ length: (posts.length - 1) / buildCell }, (_, c) => {
    const a = posts[c * buildCell], b = posts[(c + 1) * buildCell];
    const tx = b[0] - a[0], ty = b[1] - a[1];
    const square = Math.abs(current[1] * tx - current[0] * ty) / Math.hypot(tx, ty);
    return limit > 0 && square > limit;
  });
}

// Depth at the net and breadth of a mat holding `mass` kilograms per metre of net.
function matShape(mass, draft) {
  const area = mass / heldMat.loose_kg_m3,
    k = heldMat.spread;
  const deep = Math.min(draft, Math.sqrt((2 * area) / k));
  return [deep, deep < draft ? k * deep : area / draft + (k * draft) / 2];
}

// `sea`: `drift` as [along, shoreward] m/s of a free mat, `cover` as the share of the sea under
// mats, `weight` as their kg/m² where it differs from the usual one, `hours` of steady drift, `grip` as friction over pressing force between mats and net,
// and `caught` as metres of approaching front that first meet each cell of the net.
// `escapes` marks the cells whose mats go under the net.
// `closed` marks an outer end against the shore, where nothing slides off.
function buildUp(spec, layout, sea) {
  const { posts, main } = layout;
  const cells = (posts.length - 1) / buildCell,
    mainCells = (main - 1) / buildCell;
  const speed = Math.hypot(...sea.drift);
  const length = new Float64Array(cells),
    along = new Float64Array(cells),
    press = new Float64Array(cells),
    slide = new Float64Array(cells),
    mass = new Float64Array(cells);
  let fastest = 0;
  for (let c = 0; c < cells; c++) {
    const a = posts[c * buildCell],
      b = posts[(c + 1) * buildCell];
    length[c] = Math.hypot(b[0] - a[0], b[1] - a[1]);
    const tx = (b[0] - a[0]) / length[c],
      ty = (b[1] - a[1]) / length[c];
    along[c] = sea.drift[0] * tx + sea.drift[1] * ty;
    press[c] = sea.drift[1] * tx - sea.drift[0] * ty;
    // The flow drags the mat along the net until friction with the net balances it.
    slide[c] = Math.sign(along[c]) *
      Math.max(0, Math.abs(along[c]) - sea.grip * Math.abs(press[c]));
    fastest = Math.max(fastest, Math.abs(slide[c]));
  }
  // What arrives is held, slides off an end, goes under in a fast current or gets past a
  // band that is too wide. All wet sargassum.
  let arrived = 0, off = 0, under = 0, past = 0;
  const seconds = 3600 * sea.hours,
    inflow = sea.cover * (sea.weight ?? heldMat.cover_kg_m2) * speed; // kg/s per metre of front
  if (seconds > 0 && inflow > 0) {
    const steps = Math.ceil(Math.max(seconds / 600, (seconds * fastest) / (0.8 * length[0])));
    const dt = seconds / steps;
    const full = heldMat.loose_kg_m3 * spec.draft_m *
      (heldMat.widest_m - (heldMat.spread * spec.draft_m) / 2); // kg per metre of net
    const move = new Float64Array(cells);
    const same = (a, b) => press[a] * press[b] > 0;
    const breadth = (m) => matShape(m, spec.draft_m)[1];
    for (let n = 0; n < steps; n++) {
      move.fill(0);
      for (let c = 0; c < cells; c++) {
        const gain = inflow * sea.caught[c] * dt;
        move[c] += gain;
        arrived += gain;
        const out = (mass[c] * Math.abs(slide[c]) * dt) / length[c];
        if (!out) continue;
        const next = c + Math.sign(slide[c]);
        if (next >= 0 && next < cells && same(c, next)) {
          move[c] -= out;
          move[next] += out;
        } else if (!(next === cells && sea.closed)) {
          move[c] -= out;
          off += out;
        }
      }
      for (let c = 0; c < cells; c++) {
        mass[c] += move[c];
        if (!sea.escapes?.[c]) continue;
        under += mass[c];
        mass[c] = 0;
      }
      // Piles spread sideways along the net.
      for (let c = 0; c < cells - 1; c++) {
        if (!same(c, c + 1) || sea.escapes?.[c] || sea.escapes?.[c + 1]) continue;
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
      }
    }
  }
  // Read the cells at the solver's nodes.
  const blocked = [], mat = [], held = [], face = [];
  const drag = 0.5 * spec.seawater_kg_m3 * heldMat.friction * speed;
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
    const square = drag * read(press) * broad;
    // A sliding mat passes on only its friction. A held one passes on the whole push.
    const pull = drag * read(along) * broad;
    const most = sea.grip * Math.abs(square);
    const line = Math.sign(pull) * Math.min(Math.abs(pull), most);
    mat.push([line * tx - square * ty, line * ty + square * tx]);
  }
  const stays = mass.reduce((a, b) => a + b, 0);
  return { blocked, mat, held, face, slide: [...slide], arrived_t: arrived / 1000, held_t: stays / 1000,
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
function liveRun({ saved, spec, wave, tension, angle, sea, current, wind }) {
  const layout = liveLayout(saved, tension, angle);
  const build = buildUp(spec, layout, { ...sea, escapes: escaping(layout, current, sea.escape) });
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
  return { legs, main: layout.main, count, net, lines, loads, top, drift_m: result.drift_m,
    peak: result.peak, held: build.held, face: build.face, blocked: build.blocked, breadth:
      build.held.map((mass) => matShape(mass, spec.draft_m)[1]), arrived_t: build.arrived_t,
    held_t: build.held_t, off_t: build.off_t, under_t: build.under_t, past_t: build.past_t };
}
