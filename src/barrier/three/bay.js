/* global THREE, driftWeather, localFlow */

// The bay's waves and currents, solved by currents.js in a worker of its own, and what the
// page draws from them: arrows, spray on the rocks, and the surf that sea.js reads.
const surf = {
  version: 0,
  read: null, // (out, x, y): height ratio, crest lag, share breaking, white at the shore
};

const baySource = () => document.getElementById("bay-source").textContent;
let bayWorker, bayAsked = 0, solveBayHere;
function askBay(chart, conditions) {
  if (bayWorker === undefined) {
    const source = baySource() + ";let chart;onmessage=({data})=>{if(data.chart)chart=data.chart;" +
      "try{postMessage({n:data.n,r:bayCurrents(chart,data.conditions)})}" +
      "catch(e){postMessage({n:data.n,error:e.message})}}";
    try {
      bayWorker = new Worker(URL.createObjectURL(new Blob([source], { type: "text/javascript" })));
      bayWorker.fresh = true;
    } catch {
      bayWorker = null;
    }
  }
  // Browsers that refuse the worker solve on the page instead.
  const here = () => {
    solveBayHere ??= new Function(baySource() + ";return bayCurrents")();
    return solveBayHere(chart, conditions);
  };
  if (!bayWorker) return Promise.resolve().then(here);
  const n = ++bayAsked, worker = bayWorker;
  return new Promise((done, fail) => {
    const finish = (act) => {
      worker.onmessage = worker.onerror = null;
      act();
    };
    worker.onmessage = ({ data }) => {
      if (data.n === n)
        finish(() => (data.error ? fail(new Error(data.error)) : done(data.r)));
    };
    worker.onerror = () =>
      finish(() => {
        bayWorker = null;
        Promise.resolve().then(here).then(done, fail);
      });
    worker.postMessage({ n, conditions, ...(worker.fresh && { chart }) });
    worker.fresh = false;
  });
}

// Metres to the nearest land on the charted grid, by two sweeps.
function shoreDistance({ nx, ny, step, kind }) {
  const far = new Float32Array(nx * ny).map((_, n) => (kind[n] === 2 ? 0 : 1e6));
  const reach = (n, m, d) => (far[n] = Math.min(far[n], far[m] + d * step));
  for (let j = 0; j < ny; j++)
    for (let i = 0; i < nx; i++) {
      const n = j * nx + i;
      if (i) reach(n, n - 1, 1);
      if (j) reach(n, n - nx, 1);
      if (i && j) reach(n, n - nx - 1, Math.SQRT2);
      if (i < nx - 1 && j) reach(n, n - nx + 1, Math.SQRT2);
    }
  for (let j = ny - 1; j >= 0; j--)
    for (let i = nx - 1; i >= 0; i--) {
      const n = j * nx + i;
      if (i < nx - 1) reach(n, n + 1, 1);
      if (j < ny - 1) reach(n, n + nx, 1);
      if (i < nx - 1 && j < ny - 1) reach(n, n + nx + 1, Math.SQRT2);
      if (i && j < ny - 1) reach(n, n + nx - 1, Math.SQRT2);
    }
  return far;
}
// The straight rocky shores on both sides of the bay.
const rocky = (x, y) => (x < -305 && y < 230) || (x > 425 && x < 700 && y < 330);

function createBay(scene, scenery) {
  const T = THREE, { chart } = scenery;
  const shore = shoreDistance(chart);
  const awayFromLand = (x, y) => {
    const i = Math.round((x - chart.x0) / chart.step), j = Math.round((y - chart.y0) / chart.step);
    return i < 0 || j < 0 || i >= chart.nx || j >= chart.ny ? 1e6 : shore[j * chart.nx + i];
  };
  let flow = null, key = "", amplitude = 0;

  // Before the first answer, and in the cases without the whole barrier, waves are only
  // held to the depth they have crossed.
  function plain(out, x, y) {
    const least = scenery.least(x, y);
    out[0] = amplitude ? Math.min(1, (0.39 * least) / amplitude) : 0;
    out[1] = 0;
    const steep = (scenery.least(x, y - 10) - least) / 10;
    out[2] = amplitude && out[0] < 0.95 ? Math.min(0.8, Math.max(0, 14 * steep)) : 0;
    out[3] = 0;
  }
  function solved({ nx, ny, step, x0, y0, wet, hrms, broken, phase }, height) {
    const tall = Float32Array.from(hrms, (h) => h / (height / Math.SQRT2 || 1));
    // Waves keep their height up to the land they hit.
    const beside = tall.slice();
    for (let n = nx; n < nx * (ny - 1); n++)
      if (!wet[n]) beside[n] = Math.max(tall[n - 1], tall[n + 1], tall[n - nx], tall[n + nx]);
    return (out, x, y) => {
      const a = (x - x0) / step - 0.5, b = (y - y0) / step - 0.5;
      if (a < 0 || a >= nx - 1 || b < 0 || b >= ny - 1) {
        // Open water out to sea, and nothing in the lagoon behind the coast.
        out[0] = y < 200 && height ? 1 : 0;
        return void (out[1] = out[2] = out[3] = 0);
      }
      const i = Math.floor(a), j = Math.floor(b), n = j * nx + i, p = a - i, q = b - j;
      const read = (f) => (f[n] * (1 - p) + f[n + 1] * p) * (1 - q) +
        (f[n + nx] * (1 - p) + f[n + nx + 1] * p) * q;
      out[0] = Math.min(1.4, read(beside));
      out[1] = read(phase);
      out[2] = Math.min(1, read(broken));
      const metres = out[0] * height;
      // Rocks throw back what a beach lets run up.
      const wide = rocky(x, y) ? 6 + 18 * metres : 2 + 5 * metres;
      out[3] = metres > 0.05 ? Math.max(0, 1 - Math.max(0, awayFromLand(x, y) - 4) / wide) : 0;
    };
  }
  surf.read = plain;
  surf.version++;

  // Arrows every 40 m. Length and colour follow the speed.
  const gap = 40, spots = [];
  for (let y = -130; y < 590; y += gap)
    for (let x = -610; x < 690; x += gap)
      if (awayFromLand(x, y) > 14 && !(x > 690 && y > 260)) spots.push([x, y]);
  const outline = new T.BufferGeometry();
  outline.setAttribute("position", new T.Float32BufferAttribute(
    [[-0.5, 0.05], [-0.5, -0.05], [0.15, -0.05], [0.15, 0.05], [0.12, 0.17], [0.12, -0.17], [0.5, 0]]
      .flatMap(([a, b]) => [a, 0, -b]), 3));
  outline.setIndex([0, 1, 2, 0, 2, 3, 4, 5, 6]);
  const arrows = new T.InstancedMesh(outline,
    new T.MeshBasicMaterial({ transparent: true, opacity: 0.85, depthTest: false,
      depthWrite: false, fog: false, toneMapped: false, side: T.DoubleSide }), spots.length);
  arrows.name = "Bay currents";
  arrows.renderOrder = 4;
  arrows.frustumCulled = false;
  arrows.visible = false;
  scene.add(arrows);
  function point(current) {
    const place = new T.Object3D(), slow = new T.Color(0xffffff), fast = new T.Color(0xffb02e),
      shade = new T.Color();
    spots.forEach(([x, y], i) => {
      const [a, b] = current(x, y), pace = Math.hypot(a, b);
      const size = pace < 0.01 ? 0 : 9 + 65 * Math.min(0.5, pace);
      place.position.set(x, 0.5, -y);
      place.rotation.set(0, Math.atan2(b, a), 0);
      place.scale.set(size, 1, Math.min(26, 10 + 40 * pace));
      place.updateMatrix();
      arrows.setMatrixAt(i, place.matrix);
      arrows.setColorAt(i, shade.lerpColors(slow, fast, Math.min(1, pace / 0.4)));
    });
    arrows.instanceMatrix.needsUpdate = arrows.instanceColor.needsUpdate = true;
  }

  // Spray where waves meet the rocky shores, in step with the crests that arrive.
  const rocks = [];
  let toss = 7;
  const random = () => ((toss = (toss * 16807) % 2147483647) / 2147483647);
  for (let j = 1; j < chart.ny - 1; j++)
    for (let i = 1; i < chart.nx - 1; i++) {
      const x = chart.x0 + i * chart.step, y = chart.y0 + j * chart.step;
      if (!rocky(x, y) || y < 60 || shore[j * chart.nx + i] !== chart.step) continue;
      for (let k = 0; k < 6; k++)
        rocks.push([x + 7 * (random() - 0.5), y + 7 * (random() - 0.5), random()]);
    }
  const drops = new T.BufferGeometry();
  drops.setAttribute("position", new T.Float32BufferAttribute(rocks.flatMap(([x, y]) => [x, 0, -y]), 3));
  const force = new T.BufferAttribute(new Float32Array(rocks.length * 3), 3);
  drops.setAttribute("force", force);
  const splash = { clockS: { value: 0 }, swell: { value: new T.Vector3() }, scale: { value: 1 } };
  const spray = new T.Points(drops, new T.ShaderMaterial({
    uniforms: splash, transparent: true, depthWrite: false, toneMapped: false,
    vertexShader: `
      attribute vec3 force; // wave height in m, crest lag, chance
      uniform float clockS, scale;
      uniform vec3 swell;
      varying float fade;
      void main(){
        float turns = (swell.z*clockS+swell.y*position.z-force.y)/6.2832+.12*force.z;
        float life = fract(turns)*2.2;
        // Not every crest throws spray at every place.
        float luck = fract(sin(floor(turns)*12.9898+floor(position.x/18.)*78.233)*43758.5453);
        float rise = force.x*(1.+2.6*force.z)*step(.35,luck);
        vec3 p = position+vec3(0.,rise*4.*life*(1.-life),-2.*life);
        fade = life<1. ? smoothstep(.12,.7,rise)*(1.-life)*.75 : 0.;
        vec4 at = viewMatrix*vec4(p,1.);
        gl_Position = projectionMatrix*at;
        gl_PointSize = fade>0. ? clamp(scale*(1.8+3.*life*force.x)/-at.z,1.,140.) : 0.;
      }`,
    fragmentShader: `
      varying float fade;
      void main(){
        float r = length(gl_PointCoord-.5)*2.;
        if (r>1. || fade<=0.) discard;
        gl_FragColor = vec4(.96,.98,.97,fade*(1.-r*r));
      }`,
  }));
  spray.name = "Spray";
  spray.frustumCulled = false;
  spray.renderOrder = 3;
  spray.visible = false;
  scene.add(spray);

  return {
    key: () => key,
    flow: () => flow,
    solve: (conditions) => askBay(chart, conditions),
    // Take an answer, or null for a case that has none, with the wave it belongs to.
    install(next, forKey, wave) {
      flow = next;
      key = forKey;
      amplitude = wave.amplitude_m || 0;
      surf.read = next ? solved(next, 2 * amplitude) : plain;
      surf.version++;
      const out = [0, 0, 0, 0];
      splash.swell.value.set(amplitude, wave.k_rad_m || 0, wave.omega_rad_s || 0);
      rocks.forEach(([x, y, chance], i) => {
        if (next) surf.read(out, x, y);
        force.setXYZ(i, next ? out[0] * 2 * amplitude : 0, out[1], chance);
      });
      force.needsUpdate = true;
    },
    point,
    update({ t, currents, water, scale }) {
      arrows.visible = Boolean(flow) && currents;
      spray.visible = Boolean(flow) && water && amplitude > 0;
      splash.clockS.value = t;
      splash.scale.value = scale;
    },
  };
}
