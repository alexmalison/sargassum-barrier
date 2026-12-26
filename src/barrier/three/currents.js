// Depth-averaged currents between the barrier and the beach, from the waves that break over
// the shallows, the wind and the current along the coast. Steady flow on the charted depths.
// Axes are the reach's [along, shoreward], in metres. docs/model.md lists what is assumed.
const bayRules = {
  gravity: 9.81,
  // Bed drag coefficients by mapped cover: 0 unmapped, 1 sand, 2 seagrass, 3-4 algae,
  // 5 coral, 6 stumps and boulders, 7 octocorals, 9 rock.
  drag: [0.01, 0.005, 0.01, 0.015, 0.015, 0.05, 0.04, 0.03, 0.03, 0.03],
  // The same for the orbital motion of waves, which reefs wear down faster.
  waveDrag: [0.02, 0.01, 0.02, 0.03, 0.03, 0.1, 0.08, 0.06, 0.06, 0.06],
  spread: [-30, -15, 0, 15, 30], // directions of a short-crested sea, in degrees
  spreadWidth: 20,
  mixing: 0.3, // m²/s, plus a part from breaking
  breakMixing: 0.5,
  rollerSlope: 0.1,
  // The north reef breaks in one narrow line in the photographs, where the survey surface
  // slopes smoothly from 2.5 to 2 m. This crest is inferred from that surf, not measured.
  crest: { x: [235, 430], y: [195, 225], depth: 1.2 },
  // Share of the sea that is white, from the energy that breaking takes out of the waves:
  // none up to the first figure, all of it that much further on. In W/m², fitted to drone
  // photographs of 16 days.
  whiteFrom: 6,
  whiteOver: 100,
  shallowest: 0.3, // m of water kept in the last wet cells
};

// Average the charted heights into the solver's cells. Both ends repeat their last column.
function bayGrid(chart, step = 10, level = 0, inferredCrest = true) {
  const x0 = -800, x1 = 700, y0 = -150, y1 = 610, skirt = Math.round(150 / step);
  const inner = Math.round((x1 - x0) / step),
    nx = inner + 2 * skirt, ny = Math.round((y1 - y0) / step);
  const depth = new Float64Array(nx * ny), cd = new Float64Array(nx * ny),
    fw = new Float64Array(nx * ny);
  const at = (values, x, y) => {
    const i = Math.round((x - chart.x0) / chart.step), j = Math.round((y - chart.y0) / chart.step);
    return values[j * chart.nx + i];
  };
  const parts = 4;
  for (let j = 0; j < ny; j++)
    for (let i = 0; i < inner; i++) {
      let sum = 0, wet = 0, drag = 0, waves = 0;
      for (let a = 0; a < parts; a++)
        for (let b = 0; b < parts; b++) {
          const x = x0 + (i + (a + 0.5) / parts) * step, y = y0 + (j + (b + 0.5) / parts) * step;
          const { crest } = bayRules;
          const over = inferredCrest && x > crest.x[0] && x < crest.x[1] && y > crest.y[0] && y < crest.y[1];
          const height = Math.max(at(chart.height, x, y), over ? -crest.depth : -Infinity) - level;
          if (at(chart.kind, x, y) === 2 || height > -0.1) continue;
          const cover = at(chart.classes, x, y);
          wet++;
          sum -= height;
          drag += bayRules.drag[cover] ?? bayRules.drag[0];
          waves += bayRules.waveDrag[cover] ?? bayRules.waveDrag[0];
        }
      const n = j * nx + i + skirt;
      if (2 * wet < parts * parts) continue;
      depth[n] = Math.max(bayRules.shallowest, sum / wet);
      cd[n] = drag / wet;
      fw[n] = waves / wet;
    }
  for (let j = 0; j < ny; j++)
    for (let i = 0; i < skirt; i++)
      for (const [to, from] of [[i, skirt], [nx - 1 - i, nx - 1 - skirt]])
        for (const v of [depth, cd, fw]) v[j * nx + to] = v[j * nx + from];
  // The skirts carry a straight coast: no water behind the first land.
  for (const i of [...Array(skirt + 1).keys()].flatMap((i) => [i, nx - 1 - i]))
    for (let j = 1; j < ny; j++)
      if (!depth[(j - 1) * nx + i]) depth[j * nx + i] = 0;
  // Keep only the water joined to the sea.
  const joined = new Uint8Array(nx * ny), open = [];
  for (let i = 0; i < nx; i++) if (depth[i]) (joined[i] = 1), open.push(i);
  while (open.length) {
    const n = open.pop(), i = n % nx;
    for (const m of [i ? n - 1 : -1, i < nx - 1 ? n + 1 : -1, n - nx, n + nx])
      if (m >= 0 && m < nx * ny && depth[m] && !joined[m]) (joined[m] = 1), open.push(m);
  }
  for (let n = 0; n < nx * ny; n++) if (!joined[n]) depth[n] = 0;
  return { nx, ny, step, x0: x0 - skirt * step, y0, skirt, depth, cd, fw };
}

const erf = (x) => {
  const t = 1 / (1 + 0.3275911 * x);
  return 1 - t * (0.254829592 + t * (-0.284496736 + t * (1.421413741 +
    t * (-1.453152027 + t * 1.061405429)))) * Math.exp(-x * x);
};

// Waves marched from the open edge to the beach: they turn with the depth, break where it is
// shallow (Janssen & Battjes 2007) and rub on the bed. `height` is the significant height.
// Where only the tallest waves break, no more is white than they and their foam cover. Foam
// lasts for some six waves (assumed).
const whiteShare = (lost, breaking) =>
  Math.min(1 - (1 - Math.min(1, breaking)) ** 6,
    Math.max(0, (lost - bayRules.whiteFrom) / bayRules.whiteOver));

function bayWaves(grid, { height, period, toward, drawn = period, number: plain }) {
  const { nx, ny, step, depth, fw } = grid, { gravity: g } = bayRules, rho = 1025;
  const size = nx * ny, zeros = () => new Float64Array(size);
  const out = { dirX: zeros(), dirY: zeros(), hrms: zeros(), orbit: zeros(), breaking: zeros(), fx: zeros(), fy: zeros(),
    pushX: zeros(), pushY: zeros(), phase: zeros(), white: zeros(), power: zeros(), over: zeros() };
  if (!(height > 0)) return out;
  const omega = (2 * Math.PI) / period;
  const number = (h, omega) => {
    let k = omega ** 2 / g / Math.sqrt(Math.tanh((omega ** 2 * h) / g));
    for (let i = 0; i < 6; i++) {
      const t = Math.tanh(k * h);
      k -= (g * k * t - omega ** 2) / (g * t + g * k * h * (1 - t * t));
    }
    return k;
  };
  const k = depth.map((h) => (h ? number(h, omega) : 0));
  const crests = drawn === period ? k : depth.map((h) => (h ? number(h, (2 * Math.PI) / drawn) : 0));
  const group = (n) => {
    const kh = k[n] * depth[n];
    return (omega / k[n]) * (0.5 + kh / Math.sinh(2 * kh));
  };
  // The usual fit for the breaking height over depth (Battjes & Stive 1985).
  const first = height / Math.SQRT2, deep = (omega ** 2) / g;
  const gamma = 0.5 + 0.4 * Math.tanh((33 * first * deep) / (2 * Math.PI));
  const weights = bayRules.spread.map((d) => Math.exp(-0.5 * (d / bayRules.spreadWidth) ** 2));
  const whole = weights.reduce((a, b) => a + b, 0);
  const straight = Math.atan2(toward[0], toward[1]);
  const parts = weights.map((w, c) => {
    const angle = straight + (bayRules.spread[c] * Math.PI) / 180;
    const kx = new Float64Array(nx), flux = new Float64Array(nx);
    for (let i = 0; i < nx; i++) {
      kx[i] = k[i] * Math.sin(angle);
      flux[i] = (w / whole) * (rho * g * first ** 2 / 8) * group(i) * Math.cos(angle);
    }
    return { kx, flux };
  });
  const steepest = Math.sin((65 * Math.PI) / 180), inner = 4, dy = step / inner;
  const energy = parts.map(() => new Float64Array(nx));
  // Broken crests hold their push for a way before the water below feels it (the roller).
  const roll = [new Float64Array(nx), new Float64Array(nx)];
  for (let j = 0; j < ny; j++) {
    for (let sub = 0; sub < (j ? inner : 1); sub++) {
      const row = j * nx;
      for (const part of j ? parts : []) {
        const { kx, flux } = part, ky = new Float64Array(nx), slope = new Float64Array(nx);
        for (let i = 0; i < nx; i++) {
          const n = row + i;
          if (!depth[n]) { kx[i] = 0; flux[i] = 0; continue; }
          kx[i] = Math.max(-steepest * k[n], Math.min(steepest * k[n], kx[i]));
          ky[i] = Math.sqrt(k[n] ** 2 - kx[i] ** 2);
          slope[i] = kx[i] / ky[i];
        }
        const nextK = kx.slice(), nextF = flux.slice();
        for (let i = 0; i < nx; i++) {
          if (!depth[row + i]) continue;
          const a = i && depth[row + i - 1] ? i - 1 : i,
            b = i < nx - 1 && depth[row + i + 1] ? i + 1 : i;
          // Turning, with a little smoothing where rays would cross.
          nextK[i] += (dy * (ky[b] - ky[a])) / (Math.max(1, b - a) * step) +
            0.06 * (kx[a] - 2 * kx[i] + kx[b]);
          // Energy moves aside with the rays, from the upwind cell.
          const across = (l, r) => {
            const s = (slope[l] + slope[r]) / 2;
            return s > 0 ? s * flux[l] : s * flux[r];
          };
          const left = i ? across(i - 1, i) : slope[i] * flux[i],
            right = i < nx - 1 ? across(i, i + 1) : slope[i] * flux[i];
          nextF[i] -= (dy / step) * (right - left);
          nextF[i] += 0.02 * ((i ? flux[i - 1] : flux[i]) - 2 * flux[i] +
            (i < nx - 1 ? flux[i + 1] : flux[i]));
        }
        kx.set(nextK);
        for (let i = 0; i < nx; i++) flux[i] = Math.max(0, nextF[i]);
      }
      for (let i = 0; i < nx; i++) {
        const n = row + i, h = depth[n];
        if (!h) {
          roll[0][i] = roll[1][i] = 0;
          continue;
        }
        const cg = group(n);
        let total = 0;
        parts.forEach(({ kx, flux }, c) => {
          const s = Math.max(-steepest, Math.min(steepest, kx[i] / k[n]));
          total += energy[c][i] = flux[i] / (cg * Math.sqrt(1 - s * s));
        });
        if (total <= 1e-9) continue;
        // No sea stays higher than the water is deep.
        const most = (rho * g * h * h) / 8;
        const H = Math.sqrt((8 * Math.min(total, most)) / (rho * g));
        const limit = Math.max(0.88 / k[n] * Math.tanh((gamma / 0.88) * k[n] * h), 1e-6);
        const R = limit / H;
        const share = 1 + (4 / (3 * Math.sqrt(Math.PI))) * (R ** 3 + 1.5 * R) *
          Math.exp(-R * R) - erf(R);
        const broken = ((3 * Math.sqrt(Math.PI)) / 16 / period) * rho * g * (H ** 3 / h) * share;
        const orbit = (omega * H) / (2 * Math.sinh(k[n] * h));
        const rub = (rho * fw[n] * orbit ** 3) / (2 * Math.sqrt(Math.PI));
        // Implicit in the height, so a wave cannot lose more than it has.
        const kept = 1 / (1 + (dy * (broken + rub)) / (Math.min(total, most) * cg));
        const cap = Math.min(1, most / total);
        for (const { flux } of parts) flux[i] *= kept * cap;
        const lost = (total * cg * (1 - kept * cap)) / dy;
        const breaks = lost * (broken / (broken + rub || 1));
        if (sub === (j ? inner - 1 : 0)) {
          out.hrms[n] = H;
          out.orbit[n] = orbit / Math.SQRT2;
          out.power[n] = Math.min(total, most) * cg; // W per metre of crest
          out.over[n] = Math.exp(-R * R); // share of the waves tall enough to break here
        }
        const part = 1 / (j ? inner : 1);
        out.breaking[n] += part * breaks;
        out.white[n] = whiteShare(out.breaking[n], share);
        parts.forEach(({ kx }, c) => {
          const s = Math.max(-steepest, Math.min(steepest, kx[i] / k[n]));
          if (sub === (j ? inner - 1 : 0)) {
            out.dirX[n] += s * energy[c][i] / total;
            out.dirY[n] += Math.sqrt(1 - s * s) * energy[c][i] / total;
          }
          const f = (dy * breaks * (energy[c][i] / total) * k[n]) / omega / rho;
          roll[0][i] += f * s;
          roll[1][i] += f * Math.sqrt(1 - s * s);
        });
        const passed = (dy * bayRules.rollerSlope) / h, given = passed / (1 + passed);
        [out.fx, out.fy].forEach((f, axis) => {
          f[n] += (part * roll[axis][i] * given) / dy;
          roll[axis][i] *= 1 - given;
        });
      }
    }
    // For drawing: how far the crests lag a sea of even depth, in radians, from 150 m
    // shoreward of the barrier on.
    if (j && plain && grid.y0 + j * step > 150) {
      const { kx } = parts[(parts.length - 1) / 2];
      for (let i = 0; i < nx; i++) {
        const n = j * nx + i, a = Math.max(0, i - 1), b = Math.min(nx - 1, i + 1);
        const ahead = depth[n] ? crests[n] * Math.sqrt(1 - Math.min(1, Math.abs(kx[i]) / k[n]) ** 2) : plain;
        out.phase[n] = 0.25 * (out.phase[n - i - nx + a] + 2 * out.phase[n - nx] +
          out.phase[n - i - nx + b]) + (ahead - plain) * step;
      }
    }
    // Broken crests also carry what floats with them, faster than the water below.
    for (let i = 0; i < nx; i++) {
      const n = j * nx + i, F = Math.hypot(out.fx[n], out.fy[n]);
      if (!F || !out.hrms[n]) continue;
      const flow = (F * omega) / k[n] / (g * bayRules.rollerSlope);
      const push = Math.min(0.3 * (omega / k[n]), flow / Math.min(out.hrms[n], depth[n]));
      out.pushX[n] = (push * out.fx[n]) / F;
      out.pushY[n] = (push * out.fy[n]) / F;
    }
  }
  return out;
}

// The waves along the barrier, given as [along, shoreward] points: significant height in m,
// power in W per metre of crest, and the share of waves that break where most do.
function wavesOnLine(grid, waves, line) {
  const { nx, step, x0, y0, depth } = grid;
  const out = { height: 0, power: 0, breaking: 0, at: line[0][0], depth: 0 };
  for (const [x, y] of line) {
    const n = Math.floor((y - y0) / step) * nx + Math.floor((x - x0) / step);
    out.height += (Math.SQRT2 * waves.hrms[n]) / line.length;
    out.power += waves.power[n] / line.length;
    if (waves.over[n] > out.breaking)
      Object.assign(out, { breaking: waves.over[n], at: x, depth: depth[n] });
  }
  return out;
}
// The sea in which a given share of the waves breaks somewhere on the barrier, or null
// where even 6 m waves do not.
function seaThatBreaks(grid, wave, line, share) {
  const ny = Math.ceil((Math.max(...line.map((p) => p[1])) - grid.y0) / grid.step) + 1;
  const strip = { ...grid, ny, depth: grid.depth.subarray(0, grid.nx * ny) };
  const at = (height) =>
    wavesOnLine(strip, bayWaves(strip, { ...wave, height, number: 0 }), line);
  let low = 0.2, high = 6;
  if (at(high).breaking < share) return null;
  for (let i = 0; i < 9; i++) {
    const height = (low + high) / 2;
    if (at(height).breaking < share) low = height;
    else high = height;
  }
  return { height: high, power: at(high).power };
}

// Wind stress over density, in m²/s² (Garratt 1977).
function windPull([wx, wy]) {
  const speed = Math.hypot(wx, wy);
  const c = (1.22 / 1025) * (0.75 + 0.067 * speed) * 1e-3 * speed;
  return [c * wx, c * wy];
}

// March the flow to its steady state. The surface is a rigid lid whose pressure stands for
// the setup, and `sound` only sets how fast that pressure spreads.
function bayFlow(grid, { current, wind, wave }, options = {}) {
  const { nx, ny, step: dx, depth, cd } = grid, size = nx * ny;
  const waves = bayWaves(grid, wave), pull = windPull(wind);
  // What the reader sets is the current at the barrier. Only its part along the coast can
  // pass through; the coast turns the rest.
  const along = current[0], drag0 = 0.015, reference = 7;
  const swirl = (n) => 1.16 * waves.orbit[n];
  // The slope of the sea that keeps that current going at the barrier's depth.
  let typical = 0, seen = 0;
  for (let n = 0; n < size; n++)
    if (Math.abs(depth[n] - reference) < 1) (typical += swirl(n)), seen++;
  typical = seen ? typical / seen : 0;
  const slope = (drag0 * Math.hypot(along, typical) * along - pull[0]) / reference;
  // m/s² along the coast, seaward of that depth just what keeps the same current.
  const drive = new Float64Array(size);
  for (let n = 0; n < size; n++) {
    if (!depth[n]) continue;
    drive[n] = depth[n] <= reference ? slope
      : (cd[n] * Math.hypot(along, swirl(n)) * along - pull[0]) / depth[n];
  }
  // Cell n has its u face on the left and its v face on the seaward side.
  const u = new Float64Array(size + ny), v = new Float64Array(size + nx), p = new Float64Array(size);
  const U = (i, j) => j * (nx + 1) + i;
  const push = (n, axis) => (axis ? pull[1] + waves.fy[n] : pull[0] + waves.fx[n]) / depth[n];
  // Far up and down the coast the flow is even, so each cell balances on its own.
  const even = (n) => {
    const f = drive[n] * depth[n] + depth[n] * push(n, 0), c = cd[n], w = swirl(n);
    const q = Math.abs(f) / c;
    return Math.sign(f) * Math.sqrt(Math.max(0, Math.sqrt(w ** 4 + 4 * q * q) - w * w) / 2);
  };
  const wetU = new Uint8Array(u.length), wetV = new Uint8Array(v.length),
    hu = new Float64Array(u.length), hv = new Float64Array(v.length),
    fu = new Float64Array(u.length), fv = new Float64Array(v.length),
    cu = new Float64Array(u.length), cv = new Float64Array(v.length),
    su = new Float64Array(u.length), sv = new Float64Array(v.length),
    nuC = new Float64Array(size);
  let fastest = Math.abs(along);
  for (let j = 0; j < ny; j++)
    for (let i = 0; i <= nx; i++) {
      const a = i ? j * nx + i - 1 : -1, b = i < nx ? j * nx + i : -1, n = U(i, j);
      if (a < 0 || b < 0) {
        const m = a < 0 ? b : a;
        if (depth[m]) (u[n] = even(m)), (hu[n] = depth[m]);
        fastest = Math.max(fastest, Math.abs(u[n]));
        continue;
      }
      if (!depth[a] || !depth[b]) continue;
      wetU[n] = 1;
      hu[n] = (depth[a] + depth[b]) / 2;
      fu[n] = (drive[a] + push(a, 0) + drive[b] + push(b, 0)) / 2;
      cu[n] = (cd[a] + cd[b]) / 2;
      su[n] = ((swirl(a) + swirl(b)) / 2) ** 2;
      u[n] = depth[a] > 4 && depth[b] > 4 ? along : 0;
    }
  for (let j = 0; j < ny; j++)
    for (let i = 0; i < nx; i++) {
      const b = j * nx + i, a = j ? b - nx : b;
      if (depth[b]) nuC[b] = bayRules.mixing +
        bayRules.breakMixing * depth[b] * Math.cbrt(waves.breaking[b] / 1025);
      if (!depth[a] || !depth[b]) continue;
      wetV[b] = 1;
      hv[b] = (depth[a] + depth[b]) / 2;
      fv[b] = (push(a, 1) + push(b, 1)) / 2;
      cv[b] = (cd[a] + cd[b]) / 2;
      sv[b] = ((swirl(a) + swirl(b)) / 2) ** 2;
    }
  // Begin from a coarser answer where there is one.
  const { start } = options;
  if (start) {
    const read = (values, x, y) => {
      const g = start.grid;
      const a = Math.max(0, Math.min(g.nx - 1.001, (x - g.x0) / g.step - 0.5)),
        b = Math.max(0, Math.min(g.ny - 1.001, (y - g.y0) / g.step - 0.5));
      const i = Math.floor(a), j = Math.floor(b), n = j * g.nx + i;
      return (values[n] * (1 - a + i) + values[n + 1] * (a - i)) * (1 - b + j) +
        (values[n + g.nx] * (1 - a + i) + values[n + g.nx + 1] * (a - i)) * (b - j);
    };
    for (let j = 0; j < ny; j++)
      for (let i = 0; i < nx; i++) {
        const x = grid.x0 + i * dx, y = grid.y0 + j * dx, n = j * nx + i;
        if (wetU[U(i, j)]) u[U(i, j)] = read(start.u, x, y + dx / 2);
        if (wetV[n]) v[n] = read(start.v, x + dx / 2, y);
        if (depth[n]) p[n] = bayRules.gravity * read(start.setup, x + dx / 2, y + dx / 2);
      }
  }
  // Slope of a value taken from the side the water comes from, limited to second order.
  const upwind = (w, mm, m, c, q, qq) => {
    if (w > 0) {
      const a = c - m, b = q - c, d = m - mm;
      const hi = a * b > 0 ? Math.sign(a) * Math.min(Math.abs(a), Math.abs(b)) : 0,
        lo = d * a > 0 ? Math.sign(a) * Math.min(Math.abs(a), Math.abs(d)) : 0;
      return a + 0.5 * (hi - lo);
    }
    const a = q - c, b = c - m, d = qq - q;
    const hi = a * b > 0 ? Math.sign(a) * Math.min(Math.abs(a), Math.abs(b)) : 0,
      lo = d * a > 0 ? Math.sign(a) * Math.min(Math.abs(a), Math.abs(d)) : 0;
    return a - 0.5 * (lo - hi);
  };
  const nu2 = u.slice(), nv2 = v.slice();
  const meanU = new Float64Array(u.length), meanV = new Float64Array(v.length),
    meanP = new Float64Array(size);
  // Stop once nothing changes by more than `still` m/s in five minutes. Where eddies keep
  // turning, run to the end and take the average of the last part.
  const total = options.seconds ?? 7200, still = options.still ?? 0.003, look = 300;
  let settled = 0.7 * total, looked = 0, was = [u.slice(), v.slice()];
  let sound = 3, clock = 0, kept = 0, steps = 0;
  while (clock < total) {
    if (steps++ % 50 === 0) {
      fastest = 0;
      for (const w of [u, v]) for (let n = 0; n < w.length; n++) fastest = Math.max(fastest, Math.abs(w[n]));
      sound = Math.max(2, 2.5 * fastest);
    }
    const dt = Math.min(0.55 * dx / (Math.SQRT2 * (sound + fastest)), 0.2 * dx * dx / 1.5);
    clock += dt;
    const r = dt / dx;
    for (let j = 0; j < ny; j++) {
      const row = j * nx;
      for (let i = 1; i < nx; i++) {
        const n = j * (nx + 1) + i;
        if (!wetU[n]) continue;
        const b = row + i, a = b - 1, c = u[n];
        const side = (v[a] + v[b] + v[a + nx] + v[b + nx]) / 4;
        // Coasts are slippery: a neighbour on land counts as moving along.
        const up = j < ny - 1 && hu[n + nx + 1] ? u[n + nx + 1] : c,
          down = j && hu[n - nx - 1] ? u[n - nx - 1] : c,
          up2 = j < ny - 2 && hu[n + 2 * nx + 2] ? u[n + 2 * nx + 2] : up,
          down2 = j > 1 && hu[n - 2 * nx - 2] ? u[n - 2 * nx - 2] : down;
        const l = u[n - 1], q = u[n + 1];
        const move = c * upwind(c, i > 1 ? u[n - 2] : l, l, c, q, i < nx - 1 ? u[n + 2] : q) +
          side * upwind(side, down2, down, c, up, up2);
        const mix = nuC[a] + nuC[b];
        const stir = (mix / 2) * (l + q + up + down - 4 * c);
        const next = c + r * (p[a] - p[b] - move + stir / dx) + dt * fu[n];
        const speed = Math.sqrt(c * c + side * side + su[n]);
        nu2[n] = next / (1 + (dt * cu[n] * speed) / hu[n]);
      }
      for (let i = 0; i < nx; i++) {
        const b = row + i;
        if (!wetV[b]) continue;
        const a = j ? b - nx : b, c = v[b], m = j * (nx + 1) + i, d = j ? m - nx - 1 : m;
        const side = (u[m] + u[m + 1] + u[d] + u[d + 1]) / 4;
        const q = i < nx - 1 && hv[b + 1] ? v[b + 1] : c, l = i && hv[b - 1] ? v[b - 1] : c,
          qq = i < nx - 2 && hv[b + 2] ? v[b + 2] : q, ll = i > 1 && hv[b - 2] ? v[b - 2] : l;
        const up = v[b + nx], down = j ? v[b - nx] : c,
          up2 = j < ny - 2 ? v[b + 2 * nx] : up, down2 = j > 1 ? v[b - 2 * nx] : down;
        const move = side * upwind(side, ll, l, c, q, qq) + c * upwind(c, down2, down, c, up, up2);
        const mix = nuC[a] + nuC[b];
        const stir = (mix / 2) * (l + q + up + down - 4 * c);
        // Open sea beyond the first row stays level.
        const next = c + r * ((j ? p[a] : 0) - p[b] - move + stir / dx) + dt * fv[b];
        const speed = Math.sqrt(c * c + side * side + sv[b]);
        nv2[b] = next / (1 + (dt * cv[b] * speed) / hv[b]);
      }
    }
    u.set(nu2);
    v.set(nv2);
    const stiff = sound * sound * r;
    for (let j = 0; j < ny; j++)
      for (let i = 0; i < nx; i++) {
        const n = j * nx + i, m = j * (nx + 1) + i;
        if (!depth[n]) continue;
        p[n] -= (stiff / depth[n]) * (hu[m + 1] * u[m + 1] - hu[m] * u[m] +
          (n + nx < size ? hv[n + nx] * v[n + nx] : 0) - hv[n] * v[n]);
      }
    if (clock > looked + look && clock < settled) {
      looked = clock;
      let change = 0;
      [u, v].forEach((w, k) => {
        for (let n = 0; n < w.length; n++) change = Math.max(change, Math.abs(w[n] - was[k][n]));
        was[k].set(w);
      });
      if (change < still) settled = clock = total;
    }
    if (clock >= settled) {
      kept++;
      const w = 1 / kept;
      for (let n = 0; n < u.length; n++) meanU[n] += w * (u[n] - meanU[n]);
      for (let n = 0; n < size; n++) {
        meanV[n] += w * (v[n] - meanV[n]);
        meanP[n] += w * (p[n] - meanP[n]);
      }
    }
  }
  // Back to cell centres, with the balance of water left over in each cell.
  const out = { u: new Float32Array(size), v: new Float32Array(size), setup: new Float32Array(size),
    pushX: Float32Array.from(waves.pushX), pushY: Float32Array.from(waves.pushY),
    dirX: Float32Array.from(waves.dirX), dirY: Float32Array.from(waves.dirY),
    hrms: Float32Array.from(waves.hrms), white: Float32Array.from(waves.white),
    power: Float32Array.from(waves.power), over: Float32Array.from(waves.over),
    phase: Float32Array.from(waves.phase), breaking: Float32Array.from(waves.breaking), leak: 0,
    unsteady: 0, steps };
  for (let j = 0; j < ny; j++)
    for (let i = 0; i < nx; i++) {
      const n = j * nx + i, m = j * (nx + 1) + i;
      if (!depth[n]) continue;
      const west = meanU[m], east = meanU[m + 1], south = meanV[n], north = n + nx < size ? meanV[n + nx] : 0;
      out.u[n] = (west + east) / 2;
      out.v[n] = (south + north) / 2;
      out.setup[n] = meanP[n] / bayRules.gravity;
      const lost = hu[m + 1] * east - hu[m] * west + (n + nx < size ? hv[n + nx] * north : 0) - hv[n] * south;
      out.leak = Math.max(out.leak, Math.abs(lost));
      out.unsteady = Math.max(out.unsteady, Math.hypot(u[m] - west, v[n] - south));
    }
  return out;
}

// Solve coarsely, then refine that answer.
function bayCurrents(chart, conditions) {
  const { level, inferredCrest } = conditions;
  const rough = bayGrid(chart, 20, level, inferredCrest), grid = bayGrid(chart, 10, level, inferredCrest);
  const start = { ...bayFlow(rough, conditions), grid: rough };
  const flow = bayFlow(grid, conditions, { start, seconds: 5400 });
  const { nx, ny, step, x0, y0 } = grid, { line, wave } = conditions;
  const barrier = line && { ...wavesOnLine(grid, flow, line),
    first: seaThatBreaks(grid, wave, line, 0.001), often: seaThatBreaks(grid, wave, line, 0.01) };
  return { ...flow, ...(barrier && { barrier }), nx, ny, step, x0, y0,
    depth: Float32Array.from(grid.depth), wet: Uint8Array.from(grid.depth, (d) => (d ? 1 : 0)) };
}
