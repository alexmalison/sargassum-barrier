/* global THREE, createRoute, driftWeather */

// The whole barrier and its 200 m extension under the current, wind and sargassum the
// reader sets. loads.js and buildup.js solve one wave period in a worker, and the clip
// is replaced with the result. Zero degrees continues the main barrier, minus turns the
// extension shoreward and plus turns it seaward.
const mappedAngle = -25; // the line on the April 2026 map

const usualSea = {
  cover: 1, // per cent of the sea surface under mats
  influx: 100, // m³ a day that would enter the bay with no barrier
  hours: 24, // how long the present drift has lasted
  grip: 0.5, // friction over pressing force between mats and net
  clogged: 20, // per cent of the draft closed before any sargassum arrives
  // Current square to the net, in m/s, above which mats go under it. 0 holds them always.
  // Assumed: the usual figure for oil booms. None was found for sargassum.
  escape: 0.35,
  period: 6.5, // s between waves, for the surf and currents in the bay. The loads keep 5 s.
};
const seaState = { ...usualSea };

const liveSource = () => document.getElementById("live-source").textContent;
// The assumed weights of the mats, which buildup.js holds.
let matWeights;
const matWeight = () =>
  (matWeights ??= new Function(liveSource() + ";return heldMat")());
// The parts of the net that this current carries mats under, one for every 10 m.
let findEscapes;
function escapesAt(saved, tension, angle, current, limit) {
  findEscapes ??= new Function(liveSource() +
    ";return (saved, tension, angle, current, limit) => " +
    "escaping(liveLayout(saved, tension, angle), current, limit)")();
  return findEscapes(saved, tension, angle, current, limit);
}
let liveWorker;
function startWorker() {
  const source = liveSource() + ";onmessage=({data})=>{try{const r=liveRun(data.job);" +
    "postMessage({n:data.n,r},[r.net.buffer,r.lines.buffer,r.loads.buffer,r.top.buffer])}" +
    "catch(e){postMessage({n:data.n,error:e.message})}}";
  try {
    return new Worker(URL.createObjectURL(new Blob([source], { type: "text/javascript" })));
  } catch {
    return null;
  }
}
// Browsers that refuse the worker solve on the page instead.
let onPage;
const solveHere = (job) =>
  (onPage ??= new Function(liveSource() + ";return liveRun")())(job);
let asked = 0;
function solveLive(job) {
  if (liveWorker === undefined) liveWorker = startWorker();
  if (!liveWorker) return Promise.resolve().then(() => solveHere(job));
  const n = ++asked;
  return new Promise((done, fail) => {
    const finish = (act) => {
      liveWorker?.removeEventListener("message", heard);
      liveWorker?.removeEventListener("error", broken);
      act();
    };
    const heard = ({ data }) => {
      if (data.n !== n) return;
      finish(() => (data.error ? fail(new Error(data.error)) : done(data.r)));
    };
    const broken = () =>
      finish(() => {
        liveWorker = null;
        Promise.resolve().then(() => solveHere(job)).then(done, fail);
      });
    liveWorker.addEventListener("message", heard);
    liveWorker.addEventListener("error", broken);
    liveWorker.postMessage({ n, job });
  });
}



const lineKnots = 16; // points along each drawn mooring, from the anchor up

function createLive(scene, run, saved) {
  const { clamp } = THREE.MathUtils;
  const spec = run.assumptions, wave = run.wave;
  const tension = run.route.tension_profile;
  const step = saved.step_m;
  const mainPosts = Math.round(run.route.length_m) + 1,
    armPosts = saved.arm_depth[0].length * step + 1;
  const first = run.route.section_first_node,
    sectionPosts = run.frames[0].boom.length;
  const least = saved.least_deg, most = least + saved.arm_depth.length - 1;
  const fps = 24;
  let result = null, state = { angle: mappedAngle, on: true };

  const heading = (deg) => saved.straight_rad - (deg * Math.PI) / 180;
  const direction = (deg) => [Math.cos(heading(deg)), Math.sin(heading(deg))];

  // One post per metre, read between the solver's nodes.
  function posts(r, k, from, count) {
    return Array.from({ length: count }, (_, s) => {
      const u = s / step, i = Math.min(Math.floor(u), (count - 1) / step - 1);
      const at = 3 * (k * r.nodes + from + i), w = u - i;
      return [0, 1, 2].map((c) => r.net[at + c] + (r.net[at + 3 + c] - r.net[at + c]) * w);
    });
  }
  const once = (object, key, make) =>
    Object.defineProperty(object, key, {
      configurable: true, enumerable: true,
      get() {
        const value = make();
        Object.defineProperty(object, key, { value, enumerable: true });
        return value;
      },
    });
  function lineAt(r, k, j) {
    const leg = r.legs[j], at = k * r.legs.length + j;
    const [tension_N, anchor_N, bridle_upper_N, bridle_lower_N, net_axial_N] =
      r.loads.subarray(5 * at, 5 * at + 5);
    const line = { id: leg.id, side: leg.sign > 0 ? "inshore" : "offshore",
      chain_end: spec.chain.elements, tension_N, anchor_N, bridle_upper_N, bridle_lower_N,
      net_axial_N };
    once(line, "nodes", () =>
      Array.from({ length: lineKnots }, (_, i) => {
        const p = 3 * (lineKnots * at + i);
        return [r.lines[p], r.lines[p + 1], r.lines[p + 2]];
      }));
    const post = (z) => {
      const p = 3 * (k * r.nodes + leg.node);
      return [r.net[p], r.net[p + 1], r.net[p + 2] + z];
    };
    once(line, "bridle_upper", () => [post(spec.freeboard_m), line.nodes.at(-1)]);
    once(line, "bridle_lower", () => [post(-spec.draft_m), line.nodes.at(-1)]);
    once(line, "buoy_center", () => {
      const [x, y, z] = line.nodes.at(-1);
      return [x, y, z + spec.bridle.eye_below_center_m];
    });
    return line;
  }
  // The clip is one wave period. Its last frame repeats the first, where playback loops.
  function frames(r) {
    return Array.from({ length: r.count + 1 }, (_, i) => {
      const k = i % r.count;
      const route = { lines: [] };
      once(route, "boom", () => posts(r, k, 0, mainPosts));
      once(route, "arm", () => posts(r, k, r.main - 1, armPosts));
      const f = { t_s: i / fps, route, max_net_axial_N: r.top[k],
        lines: r.legs.map((_, j) => lineAt(r, k, j)) };
      once(f, "boom", () => route.boom.slice(first, first + sectionPosts));
      return f;
    });
  }

  const drawn = createRoute(scene, {
    assumptions: spec,
    // No node lies in the detailed 100 m section, so every one is drawn here.
    route: { section_first_node: Infinity },
    frames: [{ boom: [], route: {
      boom: Array.from({ length: armPosts }, (_, i) => [i, 0, 0]), lines: [] } }],
  });
  drawn.root.name = "Extension";
  drawn.root.visible = false;

  // At the shoreward limit the net rests on the bed, and the last shallow metres to the
  // beach count as closed.
  function obstacle(deg, surveyed) {
    const dir = direction(deg), closed = deg <= least;
    let end = saved.posts.at(-1);
    if (result) {
      const shown = run.frames.filter((_, i) => i % 24 === 0 && i < result.count);
      end = [0, 1].map((c) =>
        shown.reduce((sum, f) => sum + f.route.boom.at(-1)[c], 0) / shown.length);
    }
    let length = armPosts - 1;
    if (closed)
      while (length < armPosts + 39 &&
        surveyed(end[0] + dir[0] * length, end[1] + dir[1] * length) < -0.1) length++;
    return { end, dir, normal: [-dir[1], dir[0]], length, closed };
  }

  return {
    least,
    most,
    limit: (deg) => clamp(Math.round(deg), least, most),
    angle: () => state.angle,
    on: () => state.on,
    result: () => result,
    line: saved.posts.map(([x, y]) => [x, y]),
    obstacle,
    escapes: (angle, current, limit) => escapesAt(saved, tension, angle, current, limit),
    async solve({ on, angle, sea, current, wind }) {
      const next = await solveLive({ saved, spec, wave, tension, angle: on ? angle : null,
        sea, current, wind });
      next.nodes = next.net.length / 3 / next.count;
      return () => {
        state = { on, angle };
        result = next;
        run.frames = frames(next);
        run.route.legs = next.legs.map((leg) => ({
          ...leg,
          side: leg.sign > 0 ? "inshore" : "offshore",
          node: leg.part === "extension" ? -1 : Math.round(leg.node * step),
          station_m: (leg.node - (next.main - 1)) * step,
          chainage_m: leg.node * step,
        }));
      };
    },
    // Breadth in metres of the mat held at a place on the net.
    breadth(kind, metres) {
      if (!result) return 0;
      const i = (kind === "ext" ? result.main - 1 : 0) + metres / step;
      return result.breadth[clamp(Math.round(i), 0, result.breadth.length - 1)];
    },
    update(frame, { hidden, solo, gauge }) {
      drawn.root.visible = Boolean(result) && state.on && !hidden.has("barrier");
      if (drawn.root.visible)
        drawn.update({ route: { boom: frame.route.arm, lines: [] } }, { hidden, solo, gauge });
    },
    dispose: drawn.dispose,
  };
}
