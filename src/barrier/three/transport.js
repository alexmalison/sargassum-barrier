// A constant flux starts at the upstream boundary at t=0. A path with delay d
// carries only the part of an injection interval that ends before T-d.
function arrivedFraction(start, end, delay, horizon) {
  if (delay > horizon - start) return 0;
  if (delay <= horizon - end) return 1;
  return (horizon - delay - start) / (end - start);
}

// Equal-mass lanes. The optional April pattern puts half the incoming flux in
// observed streaks, the rest across the full approach. Project the same main
// barrier transect onto the incoming front for every extension angle.
function incomingLanes(lanes, across, posts, pattern) {
  if (!pattern) return (u) => u;
  const [lo, hi] = lanes;
  const projection = (pixel) => {
    const north = pattern.north_tip_px[0], south = pattern.south_tip_px[0];
    const i = Math.round((posts.length - 1) * (south - pixel) / (south - north));
    return (posts[i][0] * across[0] + posts[i][1] * across[1] - lo) / (hi - lo);
  };
  const runs = pattern.offshore_runs_x_px.map(([a, b]) => {
    const x = projection(a), y = projection(b);
    return [Math.min(x, y), Math.max(x, y)];
  });
  const bins = 1500, weights = new Float64Array(bins);
  let sum = 0;
  for (let i = 0; i < bins; i++) {
    const u = (i + 0.5) / bins;
    if (runs.some(([a, b]) => u >= a && u <= b)) {
      weights[i] = 1;
      sum++;
    }
  }
  if (!sum) return (u) => u;
  let total = 0;
  for (let i = 0; i < bins; i++) {
    total += 0.5 / bins + 0.5 * weights[i] / sum;
    weights[i] = total;
  }
  return (u) => {
    let a = 0, b = bins - 1;
    while (a < b) {
      const i = (a + b) >> 1;
      if (weights[i] < u) a = i + 1;
      else b = i;
    }
    const start = a ? weights[a - 1] : 0;
    return (a + (u - start) / (weights[a] - start)) / bins;
  };
}

// Wet kg. Entry is a crossing, separate from the mutually exclusive final fates.
// Keep the weight of each landing for the beach map and the three beach totals.
function travelBudget(seconds) {
  const landed = new Map(), parts = [0, 0, 0];
  let entered = 0, beach = 0, rocks = 0, outside = 0, afloat = 0;
  function add(path, mass, start, end) {
    if (mass <= 0) return;
    const by = (delay) => mass * arrivedFraction(start, end, delay, seconds);
    entered += by(path.entry);
    const finished = by(path.finish);
    afloat += mass - finished;
    if (path.met || finished <= 0) return;
    if (path.ashore) {
      beach += finished;
      parts[stretchOf(path.beach)] += finished;
      landed.set(path.beach, (landed.get(path.beach) ?? 0) + finished);
    } else if (path.onRocks) rocks += finished;
    else outside += finished;
  }
  function result() {
    return { entered, beach, rocks, outside, afloat, parts,
      landed: Array.from(landed, ([point, kg]) => ({ point, kg })) };
  }
  return { add, result };
}

// Record mass leaving each cell, preserving the delay from first contact,
// sliding, and filling a saturated band. Trace a small fan of downstream paths
// per outlet once. Weights integrate each release over its actual time window.
function outletBudget(grid, trace, budget) {
  const outlets = new Map();
  function release(c, kind, kg, start, end) {
    const key = 3 * c + (kind === "end" ? 1 : kind === "lift" ? 2 : 0);
    let outlet = outlets.get(key);
    if (!outlet) {
      const cell = grid[c];
      const side = Math.sign(cell.press) || 1;
      const samples = kind === "through" ? 8 : 32;
      outlet = Array.from({ length: samples }, (_, i) => {
        const along = kind === "end"
          ? Math.sign(cell.slide) * (cell.length / 2 + 0.2)
          : ((i + 0.5) / samples - 0.5) * cell.length;
        const normal = side * (kind === "end" ? -1 : 1) * (0.5 + (i % 4) * 0.5);
        const point = [cell.x + along * cell.tx - normal * cell.ty,
          cell.y + along * cell.ty + normal * cell.tx];
        return trace(point, 1500 + 32 * key + i);
      });
      outlets.set(key, outlet);
    }
    for (const path of outlet) budget.add(path, kg / outlet.length, start, end);
  }
  return release;
}
