// Loads on the whole barrier, worked out in the browser for the chosen current, wind and
// held sargassum. The net, buoys and bridles follow barrier.route. Each mooring is an
// elastic line with its own weight instead of MoorDyn's moving line elements.
// It runs inside a worker, so it must not touch the page.
"use strict";

// The net and moorings with or without the extension, in reach axes.
function liveLayout(saved, tension, angle) {
  const profile = saved.profiles[tension];
  const posts = saved.posts.map((p) => [...p]),
    depth = [...saved.depth],
    rows = [...profile.legs];
  const main = posts.length;
  if (angle !== null) {
    const k = angle - saved.least_deg,
      heading = saved.straight_rad - (angle * Math.PI) / 180;
    const [x, y] = posts.at(-1);
    saved.arm_depth[k].forEach((d, i) => {
      const s = (i + 1) * saved.step_m;
      posts.push([x + s * Math.cos(heading), y + s * Math.sin(heading)]);
      depth.push(d);
    });
    rows.push(...profile.turned[k]);
  }
  const legs = rows.map(([id, sign, node, x, y, d, rope, chain, offset], i) => ({
    id, sign, node, x, y, offset_m: offset,
    depth_m: d, rope_m: rope, chain_m: chain,
    part: i < profile.legs.length ? "main" : "extension",
  }));
  return { posts, depth, legs, main, pretension: profile.pretension_N, eye: saved.eye,
    along: saved.along_cd_area };
}

// `load` is what the water, wind and sargassum do: current and wind as [along, shoreward]
// metres per second, `blocked` as a share of the draft at each node, and `mat` as the push
// of the held sargassum on each node in newtons per metre, [along, shoreward].
// `from` is an earlier result with the same layout, to start from its last position.
function solveLoads(spec, wave, layout, load, options = {}) {
  const { posts, depth, legs } = layout;
  const { from = null, settle = from ? 30 : 60, fps = 24, period = spec.period_s, hz = 240,
    ramp: rampTime = 20 } = options;
  const g = spec.g_m_s2, rho = spec.seawater_kg_m3, air = spec.air_kg_m3;
  const net = spec.net, rig = spec.bridle;
  const n = posts.length, m = legs.length, dt = 1 / hz;
  const F = (k) => new Float64Array(k);

  // The reference replay has one shoreward wave. In the scenario comparison
  // each post samples its own depth, orbital velocity, current and phase.
  const local = load.local;
  const angle = (i, x, y, t) => local
    ? local[i].phase + local[i].kx * (x - x0[i]) + local[i].ky * (y - y0[i]) - w * t
    : k * y - w * t;
  const k = wave.k_rad_m, w = wave.omega_rad_s;
  const swell = (d, i) => {
    const k = local ? local[i].k : wave.k_rad_m;
    const a = Math.min(local ? local[i].rms / 2 : wave.amplitude_m, 0.39 * d);
    return [a, (a * w * Math.cosh(k * (d - Math.min(spec.draft_m, d) / 2))) / Math.sinh(k * d)];
  };
  const amp = F(n), orb = F(n), bAmp = F(m), bOrb = F(m);
  depth.forEach((d, i) => ([amp[i], orb[i]] = swell(d, i)));

  const x0 = F(n), y0 = F(n), rest = F(n - 1), width = F(n);
  posts.forEach(([x, y], i) => ((x0[i] = x), (y0[i] = y)));
  for (let i = 0; i < n - 1; i++) {
    rest[i] = Math.hypot(x0[i + 1] - x0[i], y0[i + 1] - y0[i]);
    width[i] += rest[i] / 2;
    width[i + 1] += rest[i] / 2;
  }
  const wet = F(n), side = F(n), dry = F(n), matX = F(n), matY = F(n);
  for (let i = 0; i < n; i++) {
    const b = load.blocked[i];
    wet[i] = 0.5 * rho * width[i] * (local ? Math.min(depth[i], spec.draft_m) : spec.draft_m) * ((1 - b) * net.clean_cd + b * net.blocked_cd);
    side[i] = 0.5 * rho * width[i] * layout.along;
    dry[i] = 0.5 * air * width[i] * spec.freeboard_m * net.air_cd;
    if (load.mat) {
      matX[i] = load.mat[i][0] * width[i];
      matY[i] = load.mat[i][1] * width[i];
    }
  }

  // Each mooring: 10 m of chain, a 2 kg joint, then rope.
  const sink = (line) => (line.mass_kg_m - (rho * Math.PI * line.diameter_m ** 2) / 4) * g;
  const wc = sink(spec.chain), wr = sink(spec.rope), joint = spec.junction_mass_kg * g;
  const node = new Int32Array(m), slackL = F(m), give = F(m), sag = F(m), mean = F(m),
    full = F(m), damp = F(m);
  legs.forEach((leg, i) => {
    const c = leg.chain_m, r = leg.rope_m;
    node[i] = leg.node;
    slackL[i] = c + r;
    give[i] = c / spec.chain.ea_N + r / spec.rope.ea_N;
    const a = wc * c, b = a + joint, e = b + wr * r;
    full[i] = e;
    mean[i] = ((c * a) / 2 + (r * (b + e)) / 2) / (c + r);
    const square = (from, to, l) =>
      (l * ((from - mean[i]) ** 2 + (from - mean[i]) * (to - mean[i]) + (to - mean[i]) ** 2)) / 3;
    sag[i] = (square(0, a, c) + square(b, e, r)) / 2;
    damp[i] = (spec.rope.damping_ratio * Math.sqrt(spec.rope.ea_N * spec.rope.mass_kg_m)) /
      spec.rope.elements;
    [bAmp[i], bOrb[i]] = swell(local ? depth[leg.node] : leg.depth_m, leg.node);
  });

  const s = from?.state;
  const qx = s ? s.qx.slice() : F(n), qy = s ? s.qy.slice() : F(n),
    vx = s ? s.vx.slice() : F(n), vy = s ? s.vy.slice() : F(n),
    z = s ? s.z.slice() : F(n), vz = F(n);
  const ex = s ? s.ex.slice() : F(m), ey = s ? s.ey.slice() : F(m), ez = s ? s.ez.slice() : F(m),
    ux = s ? s.ux.slice() : F(m), uy = s ? s.uy.slice() : F(m), uz = s ? s.uz.slice() : F(m);
  const bs = s ? s.bs.slice() : F(m), bv = F(m);
  if (!s)
    legs.forEach((leg, i) => {
      const dx = leg.x - x0[leg.node], dy = leg.y - y0[leg.node], d = Math.hypot(dx, dy);
      ex[i] = x0[leg.node] + (layout.eye[0] * dx) / d;
      ey[i] = y0[leg.node] + (layout.eye[0] * dy) / d;
      ez[i] = layout.eye[1];
    });
  const fx = F(n), fy = F(n), tx = F(n), ty = F(n), axial = F(n - 1);
  const T = F(m), low = F(m), up = F(m), down = F(m), Hx = F(m), Hy = F(m), Hv = F(m);
  const ea = net.combined_ea_N, c = net.damping_Ns;
  const mass = net.inertia_kg_m;
  const dryBuoy = rig.dry_mass_kg, allBuoy = dryBuoy + rig.added_mass_kg;
  const lift0 = g * rho * rig.float_volume_m3;
  const buoyDrag = 0.5 * rho * rig.cd * rig.float_diameter_m * 2 * rig.float_height_m;
  const steps = Math.round((settle + period) * hz), every = hz / fps,
    begin = Math.round(settle * hz);
  // Whole periods of settling, so the saved clip starts at the same wave phase each time.
  const start = -settle;
  const frames = [];
  const peak = { tension_N: F(m), anchor_N: F(m), bridle_upper_N: F(m), bridle_lower_N: F(m),
    net_axial_N: F(m) };
  const [cx, cy] = load.current, [wx, wy] = load.wind;
  let peakNet = 0, peakSpan = 0, sumX = 0, sumY = 0;
  const first = { qx: null, qy: null };

  for (let step = 0; ; step++) {
    const t = start + step * dt;
    const ramp = s ? 1 : 0.5 - 0.5 * Math.cos(Math.PI * Math.min(1, (step * dt) / rampTime));
    const saving = step >= begin;
    fx.fill(0); fy.fill(0); tx.fill(0); ty.fill(0);
    // Net ropes.
    const pre = ramp * layout.pretension;
    for (let i = 0; i < n - 1; i++) {
      const dx = x0[i + 1] + qx[i + 1] - x0[i] - qx[i],
        dy = y0[i + 1] + qy[i + 1] - y0[i] - qy[i],
        dz = z[i + 1] - z[i];
      const l = Math.sqrt(dx * dx + dy * dy + dz * dz);
      const rate = (dx * (vx[i + 1] - vx[i]) + dy * (vy[i + 1] - vy[i]) +
        dz * (vz[i + 1] - vz[i])) / l;
      const pull = Math.max(0, pre + (ea * (l - rest[i]) + c * rate) / rest[i]);
      axial[i] = pull;
      const ax = dx / l, ay = dy / l;
      fx[i] += pull * ax; fy[i] += pull * ay;
      fx[i + 1] -= pull * ax; fy[i + 1] -= pull * ay;
      tx[i] += ax; ty[i] += ay;
      tx[i + 1] += ax; ty[i + 1] += ay;
    }
    // Bridles and moorings.
    for (let j = 0; j < m; j++) {
      const i = node[j], leg = legs[j];
      const px = x0[i] + qx[i], py = y0[i] + qy[i];
      const dx = ex[j] - px, dy = ey[j] - py, h = Math.sqrt(dx * dx + dy * dy);
      const dvx = ux[j] - vx[i], dvy = uy[j] - vy[i], dvz = uz[j] - vz[i];
      let sum = 0, vertical = 0;
      for (let b = 0; b < 2; b++) {
        const dz = ez[j] - z[i] - (b ? -spec.draft_m : spec.freeboard_m);
        const l = Math.sqrt(h * h + dz * dz), stretch = l - rig.length_m;
        let pull = 0;
        if (stretch > 0)
          pull = Math.max(0, (rig.ea_N * stretch) / rig.length_m +
            (rig.damping_Ns_m * (dx * dvx + dy * dvy + dz * dvz)) / l);
        (b ? down : up)[j] = pull;
        sum += pull / l;
        vertical += (dz * pull) / l;
      }
      const rx = h > 1e-6 ? dx / h : 0, ry = h > 1e-6 ? dy / h : leg.sign;
      const deep = rig.post_clearance_m - h;
      const touch = deep > 0
        ? Math.max(0, rig.contact_stiffness_N_m * deep -
            rig.contact_damping_Ns_m * (rx * dvx + ry * dvy)) : 0;
      const bx = dx * sum - rx * touch, by = dy * sum - ry * touch;
      fx[i] += bx; fy[i] += by;
      // The line's pull for this distance: stretch less the bow its own weight puts in it.
      const ax = leg.x - ex[j], ay = leg.y - ey[j], az = -leg.depth_m - ez[j];
      const flat2 = ax * ax + ay * ay, chord = Math.sqrt(flat2 + az * az);
      const room = chord - slackL[j], bow = (sag[j] * flat2) / (chord * chord);
      let pull = room > 0
        ? room / give[j] + Math.cbrt(bow / give[j])
        : Math.min(Math.sqrt(bow / Math.max(1e-9, -room)), Math.cbrt(bow / give[j]));
      for (let a = 0; a < 6; a++) {
        const value = pull * pull * (give[j] * pull - room) - bow;
        const next = pull - value / (pull * (3 * give[j] * pull - 2 * room));
        if (Math.abs(next - pull) < 0.5) { pull = next; break; }
        pull = next;
      }
      if (room > 0)
        pull = Math.max(0, pull - (damp[j] * (ax * ux[j] + ay * uy[j] + az * uz[j])) / chord);
      const per = pull / chord;
      Hx[j] = ax * per; Hy[j] = ay * per; Hv[j] = az * per - (full[j] - mean[j]);
      const rise = Math.max(0, -az * per - mean[j]);
      const flat = per * per * flat2;
      T[j] = Math.sqrt(flat + Hv[j] * Hv[j]);
      low[j] = Math.sqrt(flat + rise * rise);
      // Buoy: two flat floats, half sunk at rest.
      const over = (bs[j] - ez[j] - rig.eye_below_center_m) / rig.float_height_m;
      const l1 = Math.min(1, Math.max(0, 1 + over)), l2 = Math.min(1, Math.max(0, over));
      const sunk = (l1 * l1 * (3 - 2 * l1) + l2 * l2 * (3 - 2 * l2)) / 2;
      const swing = bOrb[j] * Math.cos(angle(i, ex[j], ey[j], t));
      const sx = ramp * (local ? local[i].current[0] + local[i].dx * swing : cx) - ux[j],
        sy = ramp * (local ? local[i].current[1] + local[i].dy * swing : cy + swing) - uy[j],
        sz = bv[j] - uz[j];
      const drag = buoyDrag * sunk * Math.sqrt(sx * sx + sy * sy + sz * sz);
      const go = dt / allBuoy;
      ux[j] += go * (Hx[j] - bx + drag * sx);
      uy[j] += go * (Hy[j] - by + drag * sy);
      uz[j] += go * (Hv[j] - vertical + drag * sz + lift0 * sunk - g * dryBuoy);
    }
    if (saving) {
      for (let i = 0; i < n - 1; i++) if (axial[i] > peakNet) {
        peakNet = axial[i];
        peakSpan = i;
      }
      const save = (step - begin) % every === 0;
      const near = save ? F(m) : null;
      for (let j = 0; j < m; j++) {
        const a = Math.max(axial[Math.max(0, node[j] - 1)], axial[Math.min(n - 2, node[j])]);
        if (save) near[j] = a;
        if (a > peak.net_axial_N[j]) peak.net_axial_N[j] = a;
        if (T[j] > peak.tension_N[j]) peak.tension_N[j] = T[j];
        if (low[j] > peak.anchor_N[j]) peak.anchor_N[j] = low[j];
        if (up[j] > peak.bridle_upper_N[j]) peak.bridle_upper_N[j] = up[j];
        if (down[j] > peak.bridle_lower_N[j]) peak.bridle_lower_N[j] = down[j];
        sumX += Hx[j]; sumY += Hy[j];
      }
      if (step === begin) { first.qx = qx.slice(); first.qy = qy.slice(); }
      if (step === steps) break;
      if (save)
        frames.push({
          t_s: t,
          x: qx.map((q, i) => x0[i] + q), y: qy.map((q, i) => y0[i] + q), z: z.slice(),
          ex: ex.slice(), ey: ey.slice(), ez: ez.slice(),
          hx: Hx.slice(), hy: Hy.slice(), hv: Hv.slice(),
          tension: T.slice(), anchor: low.slice(), upper: up.slice(), lower: down.slice(),
          axial: near, top: axial.reduce((a, b) => Math.max(a, b), 0),
        });
    }
    // Water and wind on the net, square to it and along it.
    const nextRamp = s ? 1
      : 0.5 - 0.5 * Math.cos(Math.PI * Math.min(1, ((step + 1) * dt) / rampTime));
    for (let i = 0; i < n; i++) {
      const l = Math.sqrt(tx[i] * tx[i] + ty[i] * ty[i]);
      const ax = tx[i] / l, ay = ty[i] / l;
      const swing = orb[i] * Math.cos(angle(i, x0[i] + qx[i], y0[i] + qy[i], t));
      const rx = ramp * (local ? local[i].current[0] + local[i].dx * swing : cx) - vx[i],
        ry = ramp * (local ? local[i].current[1] + local[i].dy * swing : cy + swing) - vy[i];
      const square = -rx * ay + ry * ax, along = rx * ax + ry * ay;
      const blow = -(ramp * wx - vx[i]) * ay + (ramp * wy - vy[i]) * ax;
      const press = wet[i] * square * Math.abs(square) + dry[i] * blow * Math.abs(blow);
      const slide = side[i] * along * Math.abs(along);
      const go = dt / (mass * width[i]);
      vx[i] += go * (fx[i] - press * ay + slide * ax + ramp * matX[i]);
      vy[i] += go * (fy[i] + press * ax + slide * ay + ramp * matY[i]);
      if (!(Math.abs(vx[i]) + Math.abs(vy[i]) < 50)) throw new Error("The live loads did not settle.");
      qx[i] += dt * vx[i];
      qy[i] += dt * vy[i];
      const high = nextRamp * amp[i] * Math.cos(angle(i, x0[i] + qx[i], y0[i] + qy[i], t + dt));
      vz[i] = (high - z[i]) / dt;
      z[i] = high;
    }
    for (let j = 0; j < m; j++) {
      ex[j] += dt * ux[j]; ey[j] += dt * uy[j]; ez[j] += dt * uz[j];
      const high = nextRamp * bAmp[j] * Math.cos(angle(node[j], ex[j], ey[j], t + dt));
      bv[j] = (high - bs[j]) / dt;
      bs[j] = high;
    }
  }
  // How far the shape still moves from one wave to the next.
  let drift = 0;
  for (let i = 0; i < n; i++)
    drift = Math.max(drift, Math.hypot(qx[i] - first.qx[i], qy[i] - first.qy[i]));
  const count = steps - begin + 1;
  return { frames, peak, peak_net_N: peakNet, peakSpan, drift_m: drift,
    pull_N: [sumX / count, sumY / count],
    state: { qx, qy, vx, vy, z, ex, ey, ez, ux, uy, uz, bs } };
}

// A second solve, independent of the 5 s animation. Keep the installed lengths
// fixed as the water rises. Integrate the local wave vector along the net to
// avoid artificial jumps in phase at changes of depth or at the hinge.
function scenarioPeaks(spec, layout, load, { nodes, period, level }) {
  const depth = layout.depth.map(d => d + level);
  const legs = layout.legs.map(leg => ({ ...leg, depth_m: leg.depth_m + level }));
  if (depth.some(d => d <= 0) || legs.some(l => l.depth_m <= 0))
    return { error: "Exposed bed. The floating model does not apply." };
  const omega = 2 * Math.PI / period, deep = omega ** 2 / spec.g_m_s2;
  const local = [];
  nodes.forEach((p, i) => {
    const d = depth[i];
    let k = deep / Math.sqrt(Math.tanh(deep * d));
    for (let j = 0; j < 6; j++) {
      const t = Math.tanh(k * d);
      k -= (k * t - deep) / (t + k * d * (1 - t * t));
    }
    const kx = k * p.dx, ky = k * p.dy;
    const a = layout.posts[i - 1], b = layout.posts[i], prev = local[i - 1];
    const phase = i ? prev.phase + ((kx + prev.kx) * (b[0] - a[0]) +
      (ky + prev.ky) * (b[1] - a[1])) / 2 : 0;
    local.push({ ...p, k, kx, ky, phase });
  });
  const r = solveLoads(spec, { omega_rad_s: omega }, { ...layout, legs, depth },
    { ...load, local }, { period, settle: Math.ceil(60 / period) * period });
  const peaks = {};
  for (const key of ["tension_N", "anchor_N", "bridle_upper_N", "bridle_lower_N"]) {
    const force = Math.max(...r.peak[key]);
    peaks[key] = { force, id: legs[r.peak[key].indexOf(force)].id };
  }
  return { peaks, byLeg: r.peak, peakSpan: r.peakSpan, period, net: r.peak_net_N, drift: r.drift_m,
    grounding: depth.some((d, i) => d - Math.min(0.39 * d, local[i].rms / 2) <= spec.draft_m) };
}
