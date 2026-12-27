/* global THREE, createAssembly, createRoute, createLive, mappedAngle, seaState, usualSea, matWeight, createSargassum, createBay, localFlow, stretches, stretchOf, driftWeather, usualWeather, loadBlenderModel, ocean, loadSite, createSite, rippleMap */
"use strict";
const el = (id) => document.getElementById(id);
const catalog = JSON.parse(el("catalog").textContent);
const byView = [...document.querySelectorAll("[data-view]")];
const canvas = el("viewport");
const query = new URLSearchParams(location.search);
const layerInputs = [...document.querySelectorAll("[data-part]")];
const hiddenAtStart = (query.get("hide") || "").split(",");
const shownAtStart = (query.get("show") || "").split(",");
// Survey overlays start hidden. A shared link lists the ones to show.
const optional = ["contours", "soundings", "coverage"];
// Scenery the Cycles still does not draw.
const scenic = new Set(["land", "route", "places", "barrier", "extension", "currents", ...optional]);
const layers = {
  hidden: new Set(
    layerInputs
      .map((o) => o.dataset.part)
      .filter(
        (id) =>
          hiddenAtStart.includes(id) ||
          // The extension waits for its button, or for a link that sets it.
          (id === "extension" && !query.has("hide") && !query.has("ext")) ||
          (optional.includes(id) && !shownAtStart.includes(id)),
      ),
  ),
  solo: query.get("solo") === "1",
  colored: query.has("colored")
    ? query.get("colored") === "1"
    : query.get("view") !== "surface",
};
let customColor = query.has("colored");
// Comparison loads in newtons. The rope and ties have none on record.
const usual = {
  ...JSON.parse(el("comparison-loads").textContent),
  rope: null,
  tie: null,
};
const limits = { ...usual };
(query.get("ref") || "").split(",").forEach((text, i) => {
  const key = Object.keys(limits)[i];
  if (key && text !== "") limits[key] = text > 0 ? 1000 * text : null;
});
let stress = query.get("load") === "1",
  customLoad = query.has("load"),
  bold = 0;
const shades = [
  [0, 0x2fb8ac],
  [0.5, 0xe9d758],
  [0.8, 0xff8a2b],
  [1, 0xff2e3b],
];
const over = 0xff4dff;
function shade(share) {
  if (share >= 1) return over;
  const u = clamp(Math.round(48 * share), 0, 47) / 48;
  const k = shades.findIndex(([stop]) => u < stop);
  const [u0, low] = shades[k - 1],
    [u1, top] = shades[k];
  const mix = (shift) =>
    Math.round(
      ((low >> shift) & 255) +
        ((((top >> shift) & 255) - ((low >> shift) & 255)) * (u - u0)) /
          (u1 - u0),
    ) << shift;
  return mix(16) | mix(8) | mix(0);
}
const css = (hex) => "#" + hex.toString(16).padStart(6, "0");
// A released leg has no anchor share. Without its own load the rope follows the anchor.
function strain(line) {
  const held =
    !line.anchor_site && limits.anchor ? line.anchor_N / limits.anchor : null;
  const tie = (force) => (limits.tie ? force / limits.tie : null);
  return {
    anchor: held,
    rope: limits.rope ? line.tension_N / limits.rope : held,
    upper: tie(line.bridle_upper_N),
    lower: tie(line.bridle_lower_N),
  };
}
const gauge = {
  color: shade,
  of: strain,
  // A negative radius marks a member with its own drawn shape, sleeved only from afar.
  width: (radius, share) =>
    (radius < 0 ? (bold > -radius ? bold : 0) : Math.max(1.3 * radius, bold)) *
    (share >= 1 ? 1.5 : 1),
  // A whole-route leg saves only its rope tension, within 1% of the anchor pull.
  leg: (line) =>
    limits.rope || limits.anchor
      ? line.tension_N / (limits.rope || limits.anchor)
      : null,
  get net() {
    return limits.net && frame.max_net_axial_N != null
      ? frame.max_net_axial_N / limits.net
      : null;
  },
};
function colourLoads(on) {
  stress = on;
  layers.gauge = on ? gauge : null;
  el("load-key").hidden = !on;
  el("anchors").classList.toggle("loads", on);
}
function highest() {
  let top = null;
  const note = (share, name, limit) => {
    if (share != null && !(top?.share >= share)) top = { share, name, limit };
  };
  for (const l of frame.lines) {
    const s = strain(l);
    note(s.anchor, l.id + " anchor", limits.anchor);
    if (limits.rope) note(s.rope, l.id + " rope", limits.rope);
    note(s.upper, l.id + " upper tie", limits.tie);
    note(s.lower, l.id + " lower tie", limits.tie);
  }
  for (const [k, leg] of (frame.route?.lines || []).entries())
    note(
      gauge.leg(leg),
      run.route.other_legs[k] + " leg",
      limits.rope || limits.anchor,
    );
  note(gauge.net, "Net ropes", limits.net);
  return top;
}
function loadKey() {
  const tabs = document.querySelector(".tabs");
  const ends = el("end-tensions");
  const key = el("load-key");
  const anchorEl = ends && !ends.hidden ? ends : tabs;
  key.style.top = anchorEl.offsetTop + anchorEl.offsetHeight + 8 + "px";
  key.style.left = anchorEl.offsetLeft + "px";
  const top = highest();
  const loose = frame.lines.filter((l) => l.anchor_site).length;
  el("load-worst").textContent = top
    ? top.name +
      " · " +
      Math.round(100 * top.share) +
      "% of " +
      kN(top.limit) +
      " kN" +
      (loose ? " · " + loose + " released" : "")
    : loose
      ? "All " + loose + " anchors released"
      : "No comparison load entered";
  el("load-worst").classList.toggle("over", top?.share >= 1);
}
let customWater = query.has("water");
let keepCamera = null;
const tensionWaveCases = { optimized: {}, high: {} };
for (const [id, { tension, height }] of Object.entries(catalog)) {
  if (Object.hasOwn(tensionWaveCases, tension))
    tensionWaveCases[tension][height] = id;
}
function syncWaveMenu() {
  const waveWrap = el("wave-control");
  const waveSel = el("wave-height");
  const tenWrap = el("tension-control");
  const tenSel = el("tension-mode");
  if (!waveWrap || !waveSel) return;
  const mode = catalog[preset]?.tension ?? "optimized";
  const map = tensionWaveCases[mode];
  const anyWave = Object.values(tensionWaveCases).some((m) => Object.keys(m).length);
  waveWrap.hidden = !anyWave;
  if (anyWave) {
    for (const opt of waveSel.options) {
      if (opt.value === "") continue;
      opt.disabled = !Object.hasOwn(map, opt.value);
    }
    const linked = catalog[preset]?.height != null && (waveMode !== "manual" || seaState.drone);
    for (const option of el("case").options) {
      const info = catalog[option.value];
      if (info?.height == null) continue;
      const source = waveMode === "live"
        ? (estimate?.observed ? "HMB Fortuna" : forecast.state(liveSettings.lead).point ? "Open-Meteo" : "Reference")
        : waveMode === "auto" ? "Automatic" : seaState.drone ? "April" : "Historical";
      const label = linked && option.value === preset
        ? info.title.split(" · ").slice(0,2).join(" · ") + " · " + source
        : info.title;
      if (option.textContent !== label) option.textContent = label;
    }
    waveSel.options[0].textContent = linked && run?.route
      ? (waveMode==="live" ? liveSourceLabel(forecast.state(liveSettings.lead))+" " :
        waveMode==="auto" ? "Auto " : "Past ")+bayHeight().toFixed(2)+" m" +
        (estimate?.weak || estimate?.clipped ? " ⚠" : "")
      : catalog[preset]?.height != null ? "Auto · wind" : "Wave: —";
    waveSel.value = linked ? "" : catalog[preset]?.height ?? "";
  }
  if (tenWrap && tenSel) {
    const hasHigh = Object.keys(tensionWaveCases.high).length > 0;
    tenWrap.hidden = !hasHigh;
    if (hasHigh) tenSel.value = mode;
  }
}
const clamp = (a, lo, hi) => Math.max(lo, Math.min(a, hi));
const kN = (f) => (f / 1000).toFixed(2);
let scene,
  renderer,
  camera,
  controls,
  assembly,
  blender,
  sea,
  site,
  scenery,
  sky,
  run,
  preset,
  frame,
  anchor;
let view = "rig",
  water = 0,
  chosen = "O3",
  labels = true,
  initializing = true,
  busy = true,
  levelled = query.get("level") !== "0",
  barrier,
  probed = null;
let index = 0,
  peak = 0,
  playing = false,
  speed = 1,
  playStart = 0,
  startFrame = 0,
  sargassum = null,
  bay = null, // its waves and currents
  extension = null,
  driftS = 0;
const waterNames = ["Cutaway", "Water on", "Water off"];
const speedModes = [1, 0.5, 0.25, 2];
const positions = {
  rig: [-3.55, 1.15, 1.85],
  surface: [-1.95, 3.8, 3.15],
  dive: [-2.25, -0.82, 1.85],
  reach: [-28, 62, 79],
  bay: [-210, 400, 760],
};
const wide = () => view === "reach" || view === "bay";
const kinds = [
  "Satellite-derived depth, 2010–16 imagery",
  "No survey here. Drawn by interpolation",
  "Land. Indicative relief",
  "Past the survey's optical limit. Drawn slope",
  "Echo-sounded contours, 20 August 2025",
];
const point = ([x, y, z]) => new THREE.Vector3(x, z, -y);
const clock = (s) => s.toFixed(2) + " s";
const current = () => frame.lines.find((l) => l.id === chosen);
const isInshore = (l) => (l.side ? l.side === "inshore" : l.id.startsWith("I"));
const metrics = {
  upper: ["bridle_upper_N", "Upper bridle"],
  lower: ["bridle_lower_N", "Lower bridle"],
  anchor: ["anchor_N", "Anchor pull"],
  rope: ["tension_N", "Rope tension"],
  net: ["net_axial_N", "Top + bottom lines (16 Tn)"],
};
let metric = "rope",
  eventPoint = null,
  measuring = false;
const lineNetAxial = (f, l) => l?.net_axial_N ?? f.max_net_axial_N ?? 0;
const selection = () =>
  run.frames.map((f) => {
    const l = f.lines.find((item) => item.id === chosen);
    return metric === "net" ? lineNetAxial(f, l) : l[metrics[metric][0]];
  });
function selectedMetric(key) {
  metric = key;
  document
    .querySelectorAll("[data-metric]")
    .forEach((btn) =>
      btn.setAttribute("aria-pressed", String(key === btn.dataset.metric)),
    );
  loadSeries();
  el("timeText").textContent = kN(series[index]) + " kN";
  plot();
}
function freeboardAt(f, n) {
  const [, y, z] = f.boom[n];
  const w = run.wave;
  if (f.incident_z_m?.[n] != null)
    return z + run.assumptions.freeboard_m - f.incident_z_m[n];
  return (
    z +
    run.assumptions.freeboard_m -
    w.amplitude_m * Math.cos(w.k_rad_m * y - w.omega_rad_s * f.t_s)
  );
}
// The last saved frame with the chain still attached.
const releaseFrame = (r) => Math.floor(r.t_s * run.fps + 1e-6);
function referenceLoad() {
  if (metric === "net") return limits.net;
  const own =
    metric === "anchor"
      ? limits.anchor
      : metric === "rope"
        ? limits.rope
        : limits.tie;
  if (stress && own) return own;
  if (metric !== "anchor") return null;
  if (run.failure) return run.failure.anchor_N;
  return run.crossing?.metric === "anchor" ? run.crossing.reference : null;
}
function findEvent() {
  const e = run.crossing;
  if (run.failure) {
    const all = run.failure.releases,
      r = all[0];
    const flags = run.failure.wave_flags;
    return {
      n: frame.lines.findIndex((l) => l.id === r.line),
      sample: releaseFrame(r),
      release: true,
      label: r.line + " anchor lets go · " + kN(r.resultant_N) + " kN",
      detail:
        "What-if at " +
        clock(r.t_s) +
        " · " +
        all.length +
        " of " +
        frame.lines.length +
        " released in this clip" +
        (flags?.beyond_breaking ? " · Past breaking estimate" : ""),
    };
  }
  if (e) {
    const n = e.locations[e.index];
    const sample = Math.round((e.index * run.fps) / e.hz);
    const anchorPeak = e.metric === "anchor";
    const label = anchorPeak
      ? frame.lines[n].id + " · " + kN(e.value) + " kN at anchor"
      : frame.boom[n][0] + " m · " + Math.round(1000 * e.value) + " mm clear";
    const warning = e.wave_flags?.beyond_breaking
      ? " · Past breaking estimate"
      : e.wave_flags?.ursell > 25
        ? " · Nonlinear wave caution"
        : "";
    return {
      n,
      sample,
      dip: !anchorPeak,
      label: label.replace("mm clear", "mm freeboard"),
      detail:
        "At " + (e.index / e.hz).toFixed(3) + " s · " + e.hz + " Hz" + warning,
    };
  }
  if (run.case !== "heave-case1") return null;
  let min = Infinity,
    spot = 0,
    sample = 0;
  run.frames.forEach((f, i) =>
    f.boom.forEach((p, n) => {
      const height = freeboardAt(f, n);
      if (height < min) {
        min = height;
        spot = n;
        sample = i;
      }
    }),
  );
  return {
    n: spot,
    sample,
    dip: true,
    label: "Deepest dip · " + Math.abs(Math.round(min * 1000)) + " mm",
    detail:
      "Station " + frame.boom[spot][0] + " m · Sampled at " + run.fps + " Hz",
  };
}
function releaseList() {
  const list = el("releases");
  list.replaceChildren();
  for (const r of run.failure?.releases || []) {
    const item = document.createElement("li");
    const btn = document.createElement("button");
    btn.textContent = clock(r.t_s) + " · " + r.line;
    const load = document.createElement("small");
    load.textContent = " · " + kN(r.resultant_N) + " kN";
    btn.append(load);
    btn.title = "Show " + r.line + " as its anchor lets go";
    btn.onclick = () => {
      if (busy) return;
      chosen = r.line;
      el("station").value = chosen;
      selectedMetric("anchor");
      anchor = null;
      setView(view, false);
      jump(releaseFrame(r));
    };
    item.append(btn);
    list.append(item);
  }
  list.hidden = !list.children.length;
  const text = el("scope");
  text.dataset.usual ??= text.textContent;
  text.textContent = run.failure
    ? "What-if only. Each anchor lets go at an assumed, unverified " +
      kN(run.failure.anchor_N) +
      " kN. The ends of this reach are free. Neighbouring sections neither hold it nor take up its load."
    : text.dataset.usual;
}
function partnerCase() {
  const name = /^release-(.*)$/.exec(preset)?.[1];
  for (const id of name ? ["anchor-" + name + "-above", name] : [])
    if (Object.hasOwn(catalog, id)) return id;
}
function eventControls() {
  eventPoint = findEvent();
  el("event").hidden = !eventPoint;
  releaseList();
  const replay = "release-" + /^anchor-(.*)-above$/.exec(preset)?.[1];
  el("release").hidden = !Object.hasOwn(catalog, replay);
  el("release").href = "three.html?case=" + encodeURIComponent(replay);
  if (!eventPoint) return;
  el("eventName").textContent = eventPoint.label;
  el("eventDetails").textContent = eventPoint.detail;
  el("goto").title = "Show the nearest saved 3D frame";
  if (run.crossing) {
    const upper = preset.endsWith("-above");
    const partner = preset.replace(
      /-(below|above)$/,
      upper ? "-below" : "-above",
    );
    el("other").href =
      "three.html?case=" + encodeURIComponent(partner) + "&event=1";
    el("other").textContent = (upper ? "Last below" : "First crossing") + " ↗";
    if (eventPoint.dip)
      el("other").textContent = (upper ? "Last clear" : "First dip") + " ↗";
  } else if (run.failure && partnerCase()) {
    el("other").href =
      "three.html?case=" + encodeURIComponent(partnerCase()) + "&event=1";
    el("other").textContent = "Same weather, anchors held ↗";
  } else el("other").href = "#";
}
function inspectEvent() {
  if (!eventPoint || busy) return;
  const e = eventPoint;
  if (e.dip) {
    jump(e.sample);
    measuring = true;
    setView("surface", true, true);
  } else {
    chosen = frame.lines[e.n].id;
    el("station").value = chosen;
    selectedMetric("anchor");
    jump(e.sample);
    setView(e.release ? "reach" : "rig");
  }
}
function anchorNames() {
  const list = el("anchors");
  list.replaceChildren();
  for (const l of frame.lines) {
    const btn = document.createElement("button");
    btn.textContent = l.id;
    btn.title = "Inspect " + l.id;
    btn.onclick = () => {
      chosen = l.id;
      el("station").value = chosen;
      loadSeries();
      setView("rig");
      show(index);
    };
    list.append(btn);
  }
}
function clearFrame() {
  const tabs = document.querySelector(".tabs");
  const tools = document.querySelector(".tools");
  // The hidden panels leave everything above the camera box free.
  if (el("app").classList.contains("clean"))
    return {
      top: 27,
      bottom: el("navigation").offsetTop - 19,
      left: 27,
      right: canvas.clientWidth - 27,
    };
  const top = tabs.offsetTop + tabs.offsetHeight + 19;
  const bottom =
    Math.min(el("navigation").offsetTop, el("water-tools").offsetTop) - 19;
  const left = 27;
  const right =
    tools.offsetTop >= top - 20
      ? tools.offsetLeft - 23
      : canvas.clientWidth - 27;
  return { top, bottom, left, right };
}
function fitEyes() {
  const leg = current();
  const { top, bottom, left, right } = clearFrame();
  const w = canvas.clientWidth,
    h = canvas.clientHeight;
  function bounds() {
    camera.updateMatrixWorld();
    // Frame the post top and the shared eye that holds both bridles and the rope.
    // They sit apart along the upper bridle, so fit both screen directions.
    const s = [leg.bridle_upper[0], leg.bridle_lower[1]].map((p) => {
      const v = point(p).project(camera);
      return [((1 + v.x) * w) / 2, ((1 - v.y) * h) / 2];
    });
    const xs = s.map((p) => p[0]),
      ys = s.map((p) => p[1]);
    return {
      x0: Math.min(...xs),
      x1: Math.max(...xs),
      y0: Math.min(...ys),
      y1: Math.max(...ys),
    };
  }
  for (let pass = 0; pass < 3; pass++) {
    const b = bounds();
    if (b.x0 >= left && b.x1 <= right && b.y0 >= top && b.y1 <= bottom) return;
    const fit = Math.min(
      (right - left) / Math.max(1, b.x1 - b.x0),
      (bottom - top) / Math.max(1, b.y1 - b.y0),
    );
    // Perspective makes the dolly approximate, so leave a small margin.
    if (fit < 1) controls.dollyOut(Math.max(0.1, fit * 0.92));
    const c = bounds();
    controls.pan((left + right - c.x0 - c.x1) / 2, (top + bottom - c.y0 - c.y1) / 2);
  }
}
function fitReach(target) {
  // Project the reach inside the space left by the camera controls.
  const w = canvas.clientWidth,
    h = canvas.clientHeight;
  const { top, bottom, left, right } = clearFrame();
  const halfW = Math.max(1, (right - left) / 2);
  const halfH = Math.max(1, (bottom - top) / 2);
  const dx = (w - left - right) / 2;
  const dy = (top + bottom - h) / 2;
  const aspect = halfW / halfH;
  const dir = new THREE.Vector3(
    ...(aspect < 1.1
      ? [-0.75, 1, 0.06]
      : [-0.11, 1, clamp(aspect * 0.36, 0.66, 1.95)]),
  ).normalize();
  const side = new THREE.Vector3().crossVectors(camera.up, dir).normalize();
  const up = new THREE.Vector3().crossVectors(dir, side);
  const focal = h / (2 * Math.tan((camera.fov * Math.PI) / 360));
  let distance = 0;
  const xs = run.route ? [target.x - 50, target.x + 50] : [0, 100];
  const zs = run.route ? [target.z - 35, target.z + 35] : reachSpan;
  for (const x of xs)
    for (const z of zs)
      for (const y of [-run.depth_m, 3]) {
        const p = new THREE.Vector3(x, y, z).sub(target);
        const depth = p.dot(dir);
        distance = Math.max(
          distance,
          depth + Math.abs(focal * p.dot(side) - dx * depth) / halfW,
          depth + Math.abs(focal * p.dot(up) - dy * depth) / halfH,
        );
      }
  target.addScaledVector(side, (dx * distance) / focal);
  target.addScaledVector(up, (dy * distance) / focal);
  return dir.multiplyScalar(distance);
}

function errorMessage(message) {
  playing = false;
  busy = true;
  const msg = el("loading");
  msg.hidden = false;
  msg.querySelector("span").textContent = message;
  msg.querySelector("a").hidden = false;
}
function look() {
  const T = THREE;
  scene = new T.Scene();
  renderer = new T.WebGLRenderer({
    canvas,
    antialias: true,
    alpha: false,
    stencil: true,
    powerPreference: "high-performance",
  });
  renderer.setPixelRatio(Math.min(1.65, window.devicePixelRatio || 1));
  renderer.outputColorSpace = T.SRGBColorSpace;
  renderer.toneMapping = T.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.02;
  camera = new T.PerspectiveCamera(38, 1, 0.025, 16000);
  controls = new T.OrbitControls(camera, canvas);
  controls.minDistance = 0.32;
  controls.maxDistance = 3600;
  controls.minPolarAngle = 0.025;
  controls.maxPolarAngle = Math.PI - 0.025;
  controls.screenSpacePanning = true;
  controls.zoomSpeed = 0.94;
  controls.zoomToCursor = true;
  bindNavigation();
  controls.addEventListener("change", paint);
  scene.background = new T.Color(0x8ad2d8);
  scene.fog = new T.FogExp2(0x8ad2d8, 0.012);
  const sun = new T.DirectionalLight(0xffedd3, 2.38);
  sun.position.set(-3, 7, 3.2);
  scene.add(sun, new T.HemisphereLight(0xe3faff, 0x4a9aaa, 1.58));
  const rim = new T.DirectionalLight(0xbcfbff, 1.2);
  rim.position.set(2, 3, -6);
  scene.add(rim);
  const room = new T.RoomEnvironment();
  const pmrem = new T.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(room, 0, 0.1, 100, { size: 64 }).texture;
  scene.environmentIntensity = 0.55;
  room.dispose();
  pmrem.dispose();
  sky = new T.Mesh(
    new T.SphereGeometry(390, 32, 14),
    new T.ShaderMaterial({
      side: T.BackSide,
      depthWrite: false,
      vertexShader: `varying vec3 d;void main(){d=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
      fragmentShader: `varying vec3 d;void main(){
   vec3 ray=normalize(d);
   float haze=pow(max(0.,1.-abs(ray.y)),4.);
   vec3 tint=mix(vec3(.027,.19,.38),vec3(.69,.885,.93),haze);
   tint=mix(vec3(.009,.145,.19),tint,smoothstep(-.13,.08,ray.y));
   tint+=vec3(1.,.91,.72)*pow(max(0.,dot(ray,normalize(vec3(-.42,.72,.45)))),65.)*2.;
   gl_FragColor=vec4(tint,1.);
   #include <tonemapping_fragment>
   #include <colorspace_fragment>
   }`,
    }),
  );
  sky.renderOrder = -5;
  sky.frustumCulled = false;
  scene.add(sky);
  canvas.addEventListener("webglcontextlost", (e) => {
    e.preventDefault();
    errorMessage(
      "The 3D display lost its graphics context. Reopen the view to reload it.",
    );
  });
  canvas.addEventListener("webglcontextrestored", () => location.reload());
  new ResizeObserver(resize).observe(el("stage"));
  resize();
}

// Separate the directional sum by distance along and across the net.
// Every component contributes to the displayed surface.
function field(wave, xs, ys) {
  if (!wave.components) {
    return (t, out) => {
      let n = 0;
      for (const y of ys) {
        const z =
          wave.amplitude_m * Math.cos(wave.k_rad_m * y - wave.omega_rad_s * t);
        for (let i = 0; i < xs.length; i++) out[n++] = z;
      }
    };
  }
  const components = wave.components;
  const size = components.length * 2;
  function basis(offset, axis) {
    const values = new Float64Array(size);
    for (let n = 0; n < size; n += 2) {
      const angle = components[n / 2][axis] * offset;
      values[n] = Math.cos(angle);
      values[n + 1] = Math.sin(angle);
    }
    return values;
  }
  const along = xs.map((x) => basis(x - wave.origin_x_m, 1)),
    across = ys.map((y) => basis(y, 2));
  const temp = new Float64Array(size),
    row = new Float64Array(size);
  return (t, out) => {
    for (let k = 0; k < size; k += 2) {
      const [a, , , w, p] = components[k / 2],
        angle = p - w * t;
      temp[k] = a * Math.cos(angle);
      temp[k + 1] = a * Math.sin(angle);
    }
    let n = 0;
    for (const y of across) {
      for (let k = 0; k < size; k += 2) {
        row[k] = y[k] * temp[k] - y[k + 1] * temp[k + 1];
        row[k + 1] = y[k] * temp[k + 1] + y[k + 1] * temp[k];
      }
      for (const x of along) {
        let h = 0;
        for (let k = 0; k < size; k += 2)
          h += x[k] * row[k] - x[k + 1] * row[k + 1];
        out[n++] = h;
      }
    }
  };
}
function focus() {
  const leg = current();
  if (measuring)
    return point(frame.boom[eventPoint.n]).add(
      new THREE.Vector3(0, run.assumptions.freeboard_m, 0),
    );
  if (view === "reach")
    return run.route
      ? new THREE.Vector3(
          leg.bridle_upper[0][0],
          -2,
          -leg.bridle_upper[0][1],
        )
      : new THREE.Vector3(50, -2, (reachSpan[0] + reachSpan[1]) / 2);
  if (view === "bay")
    return run.route
      ? new THREE.Vector3(extension ? 50 : 10, 0, extension ? -32 : -20)
      : new THREE.Vector3(50, 0, -150);
  if (view === "dive")
    return point(leg.bridle_lower[1])
      .lerp(point(leg.bridle_lower[0]), 0.32)
      .add(new THREE.Vector3(0, 0.27, 0));
  const target = point(leg.bridle_lower[0]).lerp(
    point(leg.bridle_upper[0]),
    0.5,
  );
  if (view === "surface") target.y += 0.19;
  const opposed = frame.lines.some(
    (l) => l.id !== leg.id && l.bridle_upper[0][0] === leg.bridle_upper[0][0],
  );
  if (!opposed) target.lerp(point(leg.buoy_center), 0.4);
  return target;
}
function setView(next, resetWater = true, measure = false) {
  markedZone = null;
  measuring = Boolean(measure && eventPoint?.dip);
  view = extension && layers.hidden.has("barrier") ? "bay" : next;
  anchor = focus();
  if (resetWater && (!customWater || measure))
    water = view === "rig" ? 0 : view === "reach" ? 2 : 1;
  if (resetWater) probe(null);
  if (!customColor) layers.colored = view !== "surface";
  pose();
  if (resetWater) labels = view !== "surface";
  byView.forEach((b) =>
    b.setAttribute("aria-pressed", String(b.dataset.view === view)),
  );
  const target = anchor.clone();
  const offset = measuring
    ? new THREE.Vector3(0.65, 0.6, 2.65)
    : view === "reach"
      ? fitReach(target)
      : new THREE.Vector3(...positions[view]);
  const aspect = camera.aspect;
  if (isInshore(current()) && view === "dive") offset.z *= -1;
  if (
    !wide() &&
    (run.route
      ? current().bridle_upper[0][0] > 350
      : current().bridle_upper[0][0] > 80)
  )
    offset.x *= -1;
  if (view !== "reach") offset.multiplyScalar(Math.max(1, 1.27 / aspect));
  camera.position.copy(target).add(offset);
  controls.target.copy(target);
  sea?.dispose();
  sea = ocean();
  syncLayers();
  controls.update();
  controls.saveState();
  paint();
}
function resize() {
  const w = Math.max(1, canvas.clientWidth),
    h = Math.max(1, canvas.clientHeight);
  renderer.setSize(w, h, false);
  const previous = camera.aspect;
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
  if (run && !busy) {
    if (
      view === "reach" &&
      previous !== camera.aspect &&
      controls.target.distanceToSquared(controls.target0) < 1e-8 &&
      camera.position.distanceToSquared(controls.position0) < 1e-8
    ) {
      setView(view, false);
      plot();
      return;
    }
    const f = view === "reach" ? 1.1 : 1.27;
    const offset = camera.position.clone().sub(controls.target);
    offset.multiplyScalar(
      Math.max(1, f / camera.aspect) / Math.max(1, f / previous),
    );
    camera.position.copy(controls.target).add(offset);
    controls.update();
    paint();
    plot();
  }
}
function paint() {
  if (!renderer || !run || !frame || !sea || busy) return;
  flowNote();
  syncExtension();
  const leg = current();
  // Keep depth precision for distant shallows when the camera pulls back.
  const range = camera.position.distanceTo(controls.target);
  const near = clamp(0.012 * range, 0.025, 8);
  // Keep the load sleeves about three pixels wide at any zoom.
  const sleeve =
    stress *
    ((3.2 * range * Math.tan((camera.fov * Math.PI) / 360)) /
      canvas.clientHeight);
  if (Math.abs(sleeve - bold) > 0.1 * bold) {
    bold = sleeve;
    pose();
  }
  updateEndTensions();
  if (stress) loadKey();
  if (Math.abs(near - camera.near) > 0.05 * camera.near) {
    camera.near = near;
    camera.updateProjectionMatrix();
  }
  sky.position.copy(camera.position);
  sky.scale.setScalar((0.9 * camera.far) / 390);
  sea.update(frame.t_s, water, point(leg.bridle_lower[0]));
  const under = sea.immersed();
  scenery.update({
    t: frame.t_s,
    depthM: run.depth_m,
    levelled,
    reach: reachSpan,
    immersed: under,
    wet: +(water !== 2),
    hidden: layers.hidden,
    whole: Boolean(run.route),
  });
  assembly.rafts(
    frame,
    sea,
    water === 1 && canShowRafts() && !layers.hidden.has("rafts"),
  );
  sargassum?.update(frame, driftS, {
    show: !layers.hidden.has("rafts"),
    wet: water !== 2,
    centre: sea.centre(),
  });
  bay.update({
    t: frame.t_s,
    currents: Boolean(sargassum) && wide() && water !== 2 && !layers.hidden.has("currents"),
    water: water !== 2,
    scale: renderer.domElement.height / Math.tan((camera.fov * Math.PI) / 360) / 2,
  });
  driftNote();
  scene.fog.density =
    under > 0.5 ? (wide() ? 0.0025 : 0.012) : wide() ? 0.0004 : 0.0012;
  renderer.render(scene, camera);
  drawBreakers();
  placeNames(range);
  compass();
  probeLabel();
  el("water").querySelector("span").textContent = waterNames[water];
  el("water").setAttribute(
    "aria-label",
    waterNames[water] + " · Change water display",
  );
  el("labels").setAttribute("aria-pressed", String(labels));
  el("labels").title = wide() ? "Label moorings" : "Label buoy fittings";
  el("labels").setAttribute("aria-label", el("labels").title);
  const legend = el("anchors");
  legend.hidden =
    !labels ||
    layers.hidden.has("anchors") ||
    !(view === "reach" || (run.route && view === "bay" && range < 750));
  // Buttons collapse onto one spot at full-bay distance.
  if (range > 1200) legend.hidden = true;
  if (!legend.hidden)
    frame.lines.forEach((l, i) => {
      const p = point(l.anchor_site || l.nodes[0]).project(camera);
      const btn = legend.children[i];
      btn.classList.toggle("released", Boolean(l.anchor_site));
      const share = stress ? strain(l).anchor : null;
      btn.dataset.load = share == null ? "" : Math.round(100 * share) + "%";
      btn.style.setProperty("--load", share == null ? "" : css(shade(share)));
      btn.style.left = (1 + p.x) * 50 + "%";
      btn.style.top = (1 - p.y) * 50 + "%";
      btn.setAttribute("aria-pressed", String(l.id === chosen));
      btn.hidden =
        (layers.solo && l.id !== chosen) ||
        Math.abs(p.x) > 0.95 ||
        Math.abs(p.y) > 0.93 ||
        p.z > 1;
    });
  const callout = el("leg-tension");
  const showCallout = labels && !measuring && leg;
  callout.hidden = !showCallout;
  if (showCallout) {
    const spot = wide()
      ? point(leg.buoy_center).lerp(point(leg.anchor_site || leg.nodes[0]), 0.4)
      : point(leg.buoy_center).add(new THREE.Vector3(0, 0.55, 0));
    const at = onScreen(spot);
    callout.hidden = !at.visible;
    if (at.visible) {
      const meta = run.route?.legs?.find((item) => item.id === leg.id);
      const where = meta
        ? place(meta)
        : (isInshore(leg) ? "Inshore " : "Offshore ") +
          Math.round(leg.bridle_upper[0][0]) +
          " m";
      const padX = 110;
      let x = clamp(at.x, padX, Math.max(padX, canvas.clientWidth - padX));
      let y = clamp(at.y, 92, Math.max(92, canvas.clientHeight - 28));
      // On a computer there is room to keep it clear of the controls at the top.
      if (extension && innerWidth > 840 && innerHeight > 620) {
        const [halfW, tall] = [122, 104];
        const foot = (e) => e.offsetTop + e.offsetHeight + tall;
        const loads = el("end-tensions"),
          wind = el("wind-rose");
        const most = wind.offsetLeft - halfW;
        let least = loads.offsetLeft + loads.offsetWidth + halfW;
        y = Math.max(y, foot(el("extension")));
        if (least > most && y < foot(loads)) y = foot(loads);
        if (y >= foot(loads)) least = loads.offsetLeft + halfW;
        if (y < foot(wind)) x = clamp(x, least, Math.max(least, most));
      }
      callout.style.left = x + "px";
      callout.style.top = y + "px";
      const axialN = lineNetAxial(frame, leg);
      const axialPct = limits.net
        ? " (" + Math.round((100 * axialN) / limits.net) + "% of 16 Tn)"
        : "";
      callout.innerHTML =
        "<b>" +
        leg.id +
        " · " +
        where +
        "</b><span>Top+Bot lines " +
        kN(axialN) +
        " kN" +
        axialPct +
        "</span><span>Rope " +
        kN(leg.tension_N) +
        " kN · Anchor " +
        kN(leg.anchor_N) +
        " kN</span><small>Upper " +
        kN(leg.bridle_upper_N) +
        " · Lower " +
        kN(leg.bridle_lower_N) +
        " kN" +
        (meta ? " · Rope " + meta.rope_m + " m" : "") +
        "</small>";
    }
  }
  const measurement = el("dipLabel");
  measurement.hidden = !measuring;
  if (measuring) {
    const p = focus().project(camera);
    const height = freeboardAt(frame, eventPoint.n);
    measurement.style.left = (1 + p.x) * 50 + "%";
    measurement.style.top = (1 - p.y) * 50 + "%";
    measurement.textContent =
      frame.boom[eventPoint.n][0] +
      " m · " +
      (height < 0 ? "−" : "+") +
      Math.abs(Math.round(height * 1000)) +
      " mm";
    measurement.style.color = height < 0 ? "var(--warm)" : "var(--sea)";
    measurement.hidden =
      Math.abs(p.x) > 0.81 || Math.abs(p.y) > 0.76 || p.z > 1;
  }
  const pins = el("pins");
  pins.hidden = !labels || wide() || measuring || layers.hidden.has("hardware");
  if (!pins.hidden) {
    el("top-pin").querySelector("b").textContent =
      "Post top · Upper bridle " + kN(leg.bridle_upper_N) + " kN";
    el("foot-pin").querySelector("b").textContent =
      "Shared eye · Lower bridle " +
      kN(leg.bridle_lower_N) +
      " kN · Rope " +
      kN(leg.tension_N) +
      " kN";
    const base = point(leg.bridle_lower[1]).project(camera);
    let lastY = -Infinity;
    for (const [id, p] of [
      ["top-pin", leg.bridle_upper[0]],
      ["foot-pin", leg.bridle_lower[1]],
    ]) {
      const tag = el(id),
        pos = point(p).project(camera);
      const x = (pos.x + 1) * canvas.clientWidth * 0.5;
      const y = (1 - pos.y) * canvas.clientHeight * 0.5;
      const d = canvas.clientWidth < 620 ? 92 : 117;
      const left = x > canvas.clientWidth - d || (pos.x < base.x && x > d);
      tag.className = "pin " + (left ? "left" : "right");
      tag.hidden =
        pos.z > 1 ||
        pos.z < -1 ||
        Math.abs(pos.x) > 0.98 ||
        y < 56 ||
        y > canvas.clientHeight - 48 ||
        Math.abs(y - lastY) < 25;
      if (!tag.hidden) lastY = y;
      tag.style.left = x + "px";
      tag.style.top = y + "px";
    }
  }
}
function onScreen(p) {
  const s = p.clone().project(camera);
  return {
    x: (1 + s.x) * 0.5 * canvas.clientWidth,
    y: (1 - s.y) * 0.5 * canvas.clientHeight,
    visible: s.z < 1 && Math.abs(s.x) < 1 && Math.abs(s.y) < 1,
  };
}
let endHudKey = "";
function endGroups() {
  if (!run?.route?.legs?.length) return [];
  const lastNode = run.frames[0].route.boom.length - 1;
  const byId = new Map(frame.lines.map((l) => [l.id, l]));
  const pick = (node, label) => {
    const meta = run.route.legs.filter((l) => l.node === node);
    const lines = meta.map((m) => byId.get(m.id)).filter(Boolean);
    if (!lines.length) return null;
    lines.sort((a, b) => Number(isInshore(a)) - Number(isInshore(b)));
    return {
      node,
      label,
      lines,
      post: frame.route.boom[node],
      axialN: Math.max(...lines.map((l) => lineNetAxial(frame, l))),
    };
  };
  const tip = frame.lines.filter((l) => l.id === "40" || l.id === "67");
  const outer = tip.length && {
    label: "Extension",
    lines: tip,
    post: tip[0].bridle_upper[0],
    axialN: Math.max(...tip.map((l) => l.net_axial_N)),
  };
  return [pick(lastNode, "North end"), pick(0, "South end"), outer].filter(
    Boolean,
  );
}
function updateEndTensions() {
  const box = el("end-tensions");
  const northTag = el("north-end-tag");
  const southTag = el("south-end-tag");
  const groups = endGroups();
  box.hidden = !groups.length;
  if (!groups.length) {
    northTag.hidden = southTag.hidden = el("tip-end-tag").hidden = true;
    endHudKey = "";
    return;
  }
  const tabs = document.querySelector(".tabs");
  // Under the extension slider, or under the tabs where there is none.
  const above = extension ? el("extension") : tabs;
  box.style.top =
    above.offsetTop + above.offsetHeight + (extension ? 4 : 8) + "px";
  const rose = el("current-rose");
  box.style.left =
    (rose.hidden ? tabs.offsetLeft : rose.offsetLeft + rose.offsetWidth + 6) +
    "px";
  // Rebuild the buttons only when the lines change. iOS Safari drops a tap when
  // new clickable elements appear during it, which happened on every played frame.
  const key =
    run.case +
    "|" +
    groups.map((g) => g.lines.map((l) => l.id).join(",")).join(";");
  if (key !== endHudKey) {
    endHudKey = key;
    box.replaceChildren();
    for (const g of groups) {
      const row = document.createElement("div");
      row.className = "end-row";
      const title = document.createElement("span");
      title.className = "end-title";
      title.textContent = g.label;
      row.append(title);
      for (const { id } of g.lines) {
        const btn = document.createElement("button");
        btn.title = "Inspect " + g.label.toLowerCase() + " line " + id;
        btn.onclick = () => {
          if (busy) return;
          chosen = id;
          el("station").value = chosen;
          loadSeries();
          anchor = null;
          setView(view, false);
          show(index);
        };
        row.append(btn);
      }
      const net = document.createElement("span");
      net.className = "end-net";
      row.append(net);
      box.append(row);
    }
  }
  groups.forEach((g, i) => {
    const row = box.children[i];
    g.lines.forEach((l, k) => {
      const btn = row.children[k + 1];
      btn.textContent = l.id + " " + kN(l.tension_N) + " kN";
      btn.setAttribute("aria-pressed", String(l.id === chosen));
    });
    row.lastChild.textContent = "Top+Bot " + kN(g.axialN) + " kN";
  });
  const tipTag = el("tip-end-tag");
  tipTag.hidden = true;
  northTag.classList.toggle("below", groups.length > 2);
  const tags = [northTag, southTag, tipTag];
  groups.forEach((g, idx) => {
    const tag = tags[idx];
    const hasSelected = g.lines.some((l) => l.id === chosen);
    const showTag = !markedZone && !measuring && !(labels && hasSelected);
    if (!showTag) {
      tag.hidden = true;
      return;
    }
    const at = onScreen(point(g.post).add(new THREE.Vector3(0, 1.8, 0)));
    tag.hidden = !at.visible;
    if (!at.visible) return;
    // Keep clear of the roses in the upper corners.
    const rose = el("wind-rose");
    const low = rose.offsetTop + rose.offsetHeight + 50;
    const padX = !rose.hidden && at.y < low ? 105 + rose.offsetWidth : 95;
    tag.style.left =
      clamp(at.x, padX, Math.max(padX, canvas.clientWidth - padX)) + "px";
    tag.style.top =
      clamp(at.y, 82, Math.max(82, canvas.clientHeight - 28)) + "px";
    tag.innerHTML =
      "<b>" +
      g.label +
      "</b><span>" +
      g.lines.map((l) => l.id + " " + kN(l.tension_N) + " kN").join(" · ") +
      "</span>";
  });
}
const depthText = (h) =>
  h < 0 ? (-h).toFixed(1) + " m deep" : h.toFixed(1) + " m above the sea";
let noted;
function pose() {
  assembly.update(frame, chosen, layers);
  barrier?.update(frame, layers);
  extension?.update(frame, layers);
  // With no barrier in the water, take away its parts, labels and loads.
  const bare = Boolean(extension) && layers.hidden.has("barrier");
  assembly.root.visible = !bare;
  if (barrier) barrier.root.visible = !bare;
  el("app").classList.toggle("bare", bare);
  for (const b of byView) b.disabled = bare && b.dataset.view !== "bay";
  if (bare && view !== "bay" && !busy) setView("bay");
}
function siteNote(leg) {
  const [x, y] = leg.anchor_site || leg.nodes[0];
  const key = leg.id + run.depth_m + x + y + layers.hidden.has("extension");
  if (key === noted || !scenery) return;
  noted = key;
  const here = scenery.describe(x, y);
  const own = run.route?.legs.find((l) => l.id === leg.id);
  el("site-note").textContent = own?.part === "extension"
    ? "Anchor " +
      leg.id +
      " is laid out again for this angle, " +
      own.offset_m.toFixed(1) +
      " m from its post in " +
      own.depth_m.toFixed(1) +
      " m of water, with " +
      own.rope_m.toFixed(1) +
      " m of rope and " +
      own.chain_m +
      " m of chain."
    : run.route
    ? "The " +
      leg.id +
      " anchor rests on the surveyed bed, " +
      (-leg.nodes[0][2]).toFixed(1) +
      " m deep" +
      (here.cover ? " over " + here.cover.toLowerCase() : "") +
      ". " +
      (run.route.mapped_anchors
        ? "All " +
          run.route.legs.filter((l) => l.part !== "extension").length +
          " anchors along the " +
          Math.round(run.route.length_m) +
          " m main barrier use the April 2026 map coordinates with rope lengths adjusted on 10 m chains." +
          " Each is tied to a doubled post at a 25 m joint. Which joint and the rope lengths are assumed."
        : "All " +
          run.route.legs.length +
          " leg positions along the " +
          Math.round(run.route.length_m) +
          " m route are assumed.")
    : "Survey at the " +
      leg.id +
      " anchor: " +
      depthText(here.height) +
      (here.cover ? " over " + here.cover.toLowerCase() : "") +
      ". The loads assume a level " +
      run.depth_m +
      " m bed.";
}
function placeNames(range) {
  const box = el("places");
  box.hidden =
    !labels || layers.hidden.has("places") || range < 70 || water === 0;
  if (box.hidden) return;
  if (!box.children.length)
    for (const [name, rank, x, y] of [
      ["Modelled 100 m reach", 0, 50, 0],
      ...scenery.places,
    ]) {
      const tag = document.createElement("span");
      tag.textContent = name;
      tag.dataset.rank = rank;
      tag.place = new THREE.Vector3(
        x,
        rank ? Math.max(0, scenery.surveyed(x, y)) + 14 : 4,
        -y,
      );
      box.append(tag);
    }
  box.firstChild.textContent = run.route
    ? "Main barrier · " + Math.round(run.route.length_m) + " m"
    : "Modelled 100 m reach";
  const taken = [];
  for (const tag of box.children) {
    const rank = +tag.dataset.rank;
    const at = onScreen(tag.place);
    const away = camera.position.distanceTo(tag.place);
    const { top, bottom, left, right } = clearFrame();
    tag.hidden =
      !at.visible ||
      at.y < top ||
      at.y > bottom ||
      at.x < left + 40 ||
      at.x > right - 40 ||
      (rank === 0 && (range < 260 || !assembly.root.visible)) ||
      (rank === 3 && away > 800) ||
      taken.some(
        ([x, y]) => Math.abs(x - at.x) < 120 && Math.abs(y - at.y) < 22,
      );
    if (tag.hidden) continue;
    taken.push([at.x, at.y]);
    tag.style.left = at.x + "px";
    tag.style.top = at.y + "px";
  }
}
function compass() {
  const side = new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 0);
  const ahead = camera.getWorldDirection(new THREE.Vector3()).setY(0);
  if (ahead.lengthSq() < 1e-6)
    ahead.setFromMatrixColumn(camera.matrixWorld, 1).setY(0);
  const turn = Math.atan2(
    scenery.north.dot(side),
    scenery.north.dot(ahead.normalize()),
  );
  el("needle").style.transform = "rotate(" + turn + "rad)";
  turnRoses(turn);
}
function probe(p) {
  probed = p;
  scenery.pin.visible = Boolean(p);
  el("probe").hidden = !p;
  if (!p) return;
  const here = scenery.describe(p.x, -p.z);
  scenery.pin.position.copy(p);
  const fix = scenery.nearFix(here.x, here.y);
  el("probe-depth").textContent =
    depthText(here.height) +
    (here.kind !== 2 && here.cover ? " · " + here.cover : "");
  el("probe-place").textContent =
    Math.abs(here.latitude).toFixed(5) +
    "° N  " +
    Math.abs(here.longitude).toFixed(5) +
    "° W";
  el("probe-source").textContent =
    (fix ? "Surface GPS mark " + fix + " · " : "") + kinds[here.kind];
}
function probeLabel() {
  if (!probed) return;
  const at = onScreen(probed);
  const tag = el("probe");
  tag.style.visibility = at.visible ? "" : "hidden";
  tag.style.left = clamp(at.x, 120, canvas.clientWidth - 120) + "px";
  tag.style.top = at.y + "px";
  scenery.pin.scale.setScalar(
    Math.max(0.12, 0.012 * camera.position.distanceTo(probed)),
  );
}
// A click or tap that does not drag reads the ground under the pointer.
function bindProbe() {
  let down = null;
  canvas.addEventListener("pointerdown", (e) => {
    down =
      e.isPrimary && e.button === 0
        ? [e.clientX, e.clientY, e.timeStamp]
        : null;
  });
  canvas.addEventListener("pointerup", (e) => {
    if (
      !down ||
      busy ||
      Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 5 ||
      e.timeStamp - down[2] > 450
    )
      return;
    const area = canvas.getBoundingClientRect();
    const ray = new THREE.Raycaster();
    ray.setFromCamera(
      new THREE.Vector2(
        ((e.clientX - area.left) / area.width) * 2 - 1,
        1 - ((e.clientY - area.top) / area.height) * 2,
      ),
      camera,
    );
    probe(scenery.probe(ray.ray));
    paint();
  });
  el("close-probe").onclick = () => {
    probe(null);
    paint();
  };
}
let series = [],
  high = 0,
  reachSpan = [-22, 22];
function drift() {
  // A released reach travels well beyond its anchors. Keep the whole path in the reach view.
  let low = 22,
    top = -22;
  if (run.failure)
    for (const f of run.frames)
      for (const p of [f.boom[0], f.boom[f.boom.length >> 1], f.boom.at(-1)]) {
        low = Math.min(low, p[1] - 2);
        top = Math.max(top, p[1] + 2);
      }
  return [-Math.max(22, top), -Math.min(-22, low)];
}
function loadSeries() {
  series = selection();
  high = Math.max(...series);
  peak = series.indexOf(high);
  el("series").textContent = chosen + " · " + metrics[metric][1] + " (kN)";
  el("peakText").textContent =
    kN(high) + " kN · " + clock(run.frames[peak].t_s);
  el("peak").title =
    "Go to the peak " +
    metrics[metric][1].toLowerCase() +
    " at " +
    chosen +
    " in this clip";
}
function plot() {
  const trace = el("trace"),
    ctx = trace.getContext("2d");
  const width = trace.clientWidth,
    height = trace.clientHeight,
    ratio = Math.min(2, window.devicePixelRatio || 1);
  if (!width || !height || !series.length) return;
  trace.width = width * ratio;
  trace.height = height * ratio;
  ctx.scale(ratio, ratio);
  const level = referenceLoad();
  const top = Math.max(high, level || 0, 1);
  const x = (i) => 3 + ((width - 6) * i) / (series.length - 1);
  const y = (i) => height - 4 - ((height - 9) * series[i]) / top;
  ctx.strokeStyle = "#284957";
  ctx.lineWidth = 1;
  for (let k = 0; k <= 8; k++) {
    ctx.beginPath();
    ctx.moveTo(3 + ((width - 6) * k) / 8, 4);
    ctx.lineTo(3 + ((width - 6) * k) / 8, height - 3);
    ctx.stroke();
  }
  const grad = ctx.createLinearGradient(0, 0, 0, height);
  grad.addColorStop(0, "#56eacc64");
  grad.addColorStop(1, "#56eacc09");
  ctx.beginPath();
  series.forEach((v, i) => ctx.lineTo(x(i), y(i)));
  ctx.lineWidth = 1.6;
  ctx.strokeStyle = "#68e4ce";
  ctx.stroke();
  ctx.lineTo(width - 3, height);
  ctx.lineTo(3, height);
  ctx.closePath();
  ctx.fillStyle = grad;
  ctx.fill();
  if (level) {
    const h = height - 4 - ((height - 9) * level) / top;
    ctx.setLineDash([5, 4]);
    ctx.strokeStyle = "#ffc475";
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(3, h);
    ctx.lineTo(width - 3, h);
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.fillStyle = "#ffc475";
    ctx.font = "10px system-ui, sans-serif";
    ctx.textAlign = "right";
    ctx.fillText(
      kN(level) + " kN comparison",
      width - 6,
      h + (h < 16 ? 12 : -4),
    );
    ctx.textAlign = "left";
  }
  for (const r of run.failure?.releases || []) {
    const own = r.line === chosen;
    ctx.strokeStyle = own ? "#ff6247" : "#ff624766";
    ctx.lineWidth = own ? 2 : 1;
    ctx.beginPath();
    ctx.moveTo(x(r.t_s * run.fps), own ? 0 : height * 0.55);
    ctx.lineTo(x(r.t_s * run.fps), height);
    ctx.stroke();
  }
  ctx.fillStyle = "#ffc475";
  ctx.beginPath();
  ctx.arc(x(peak), y(peak), 2.7, 0, Math.PI * 2);
  ctx.fill();
  ctx.strokeStyle = "#ffffff";
  ctx.beginPath();
  ctx.moveTo(x(index), 0);
  ctx.lineTo(x(index), height);
  ctx.stroke();
  ctx.beginPath();
  ctx.arc(x(index), y(index), 3.4, 0, Math.PI * 2);
  ctx.fillStyle = "#ffffff";
  ctx.fill();
}
function readings() {
  const leg = current();
  el("upper").textContent = kN(leg.bridle_upper_N);
  el("lower").textContent = kN(leg.bridle_lower_N);
  el("anchor").textContent = kN(leg.anchor_N);
  el("net").textContent = kN(lineNetAxial(frame, leg));
  siteNote(leg);
  el("rope").textContent = kN(leg.tension_N);
  el("timeText").textContent = kN(series[index]) + " kN";
}
function show(i) {
  index = clamp(i, 0, run.frames.length - 1);
  frame = run.frames[index];
  pose();
  const target = focus();
  if (anchor) {
    const move = target.clone().sub(anchor);
    camera.position.add(move);
    controls.target.add(move);
  }
  anchor = target;
  const leg = current();
  el("time").value = index;
  el("time").setAttribute("aria-valuetext", clock(frame.t_s));
  el("clock").innerHTML =
    frame.t_s.toFixed(2) +
    " <small>/ " +
    clock(run.frames.at(-1).t_s) +
    "</small>";
  readings();
  [...el("releases").children].forEach((item, i) =>
    item.classList.toggle(
      "done",
      releaseFrame(run.failure.releases[i]) < index,
    ),
  );
  if (!busy) {
    controls.update();
    paint();
    plot();
  }
}
let timer = 0,
  lastTick = 0;
// Real drift is slow, so the reader can choose a time-lapse for it.
const driftRates = [1, 10, 60];
let driftRate = driftRates.includes(+query.get("drift"))
  ? +query.get("drift")
  : 1;
function driftNote() {
  el("drift").hidden = !sargassum;
  const on = !layers.hidden.has("rafts");
  const toggle = el("drift-toggle");
  if (toggle.getAttribute("aria-pressed") === String(on)) return;
  toggle.setAttribute("aria-pressed", String(on));
  toggle.textContent = "Sargassum: " + (on ? "on" : "off");
  el("drift-rate").hidden = !on;
}
// Current is named by where it flows to and wind by where it blows from.
const flows = {
  current: { speed: "current_mps", way: "current_to", word: "to ", most: 2, step: 0.1 },
  wind: { speed: "wind_mps", way: "wind_from", word: "from ", most: 25, step: 1 },
};
// Sargassum settings, each picked from a short list.
const seaSteps = {
  cover: { steps: [0.1, 0.2, 0.5, 1, 2, 5, 10, 20], text: (v) => v + "% of sea" },
  hours: { steps: [0, 1, 3, 6, 12, 24, 48, 72], text: (v) => v + " h" },
  grip: {
    steps: [0, 0.25, 0.5, 0.75, 1, 1.5, 2],
    text: (v) => v + (v < 0.5 ? " slips" : v > 1 ? " snags" : ""),
  },
  clogged: { steps: [0, 10, 20, 30, 40, 60, 80, 100], text: (v) => v + "%" },
  escape: {
    steps: [0.2, 0.25, 0.3, 0.35, 0.4, 0.5, 0.6, 0.8, 1, 0],
    text: (v) => (v ? v.toFixed(2) + " m/s" : "never"),
  },
  windage: { steps: [0, 1, 2, 3, 4, 5], text: v => v + "% of wind" },
  from: { steps: [0, ...Array.from({ length: 81 }, (_, i) => 87 + i)],
    text: v => v ? v + "°" : "Shoreward" },
  level: { steps: [-0.3, -0.2, -0.15, -0.1, -0.05, 0, 0.05, 0.1, 0.15, 0.2, 0.3],
    text: (v) => (v > 0 ? "+" : "") + v.toFixed(2) + " m" },
  period: { steps: [4, 4.5, 4.7, 5, 5.5, 5.6, 6, 6.5, 7, 7.5, 8, 9, 10], text: (v) => v + " s" },
};
const mostInflux = 50000; // m³ a day
if (parseFloat(query.get("influx")) >= 0)
  seaState.influx = Math.min(mostInflux, parseFloat(query.get("influx")));
const givenSea = (query.get("sea") || "").split(",");
// Older links stopped the sargassum by covering none of the sea.
if (givenSea[0] === "0") seaState.influx = 0;
givenSea.forEach((text, i) => {
  const [key, { steps }] = Object.entries(seaSteps)[i] || ["", {}];
  if (steps?.includes(parseFloat(text))) seaState[key] = parseFloat(text);
});
// Case 1 as the owner entered it: everything straight at the shore on a net 20% blocked.
function stormFlow() {
  const shoreward = new THREE.Vector3(0, 0, -1);
  const east = new THREE.Vector3(-scenery.north.z, 0, scenery.north.x);
  const to =
    (Math.atan2(shoreward.dot(east), shoreward.dot(scenery.north)) * 180) / Math.PI;
  const way = (deg) => +((deg + 360) % 360).toFixed(1);
  Object.assign(driftWeather, {
    current_mps: 1.5,
    current_to: way(to),
    wind_mps: 15,
    wind_from: way(to + 180),
  });
  Object.assign(seaState, { ...usualSea, influx: 0, period: 5 });
}
const winds = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"];
const wayName = (deg) => winds[Math.round(deg / 45) % 8];
for (const [name, f] of Object.entries(flows)) {
  // A shared link carries each one as speed,direction.
  const given = (query.get(name) || "").split(",").map(parseFloat);
  if (given.length === 2 && given.every((n) => n >= 0)) {
    driftWeather[f.speed] = Math.min(f.most, given[0]);
    driftWeather[f.way] = given[1] % 360;
  }
}
const archive = droneSurvey.weather;
seaState.pattern = query.get("rows") === "april";
seaState.inferredCrest = query.get("reef") !== "chart";
const carried = (query.get("stock") || "").split(",").map(Number);
if ([75, 95].includes(carried.length) && carried.every(m => Math.abs(m) <= 50000))
  seaState.initial = carried;
function useDrone(day) {
  seaState.drone = day;
  if (!day) return;
  const wind = archive.archive.hours[day - 1];
  driftWeather.wind_mps = wind.wind_speed_10m;
  driftWeather.wind_from = wind.wind_direction_10m;
  const wave = archive.marine.hours[day - 1];
  seaState.period = wave.wave_period;
  seaState.from = wave.wave_direction;
}
const givenDay = Number(query.get("april"));
if (Number.isInteger(givenDay) && givenDay >= 1 && givenDay <= archive.marine.hours.length)
  useDrone(givenDay);
const defaultWaves = {
  duration: 12, trend: "steady", custom: false, swell: 0.8, seconds: 7, bearing: 125,
};
const tuning = { ...defaultWaves };
const [duration, trend, kind, swell, seconds, bearingFrom] = (query.get("growth") || "").split(",");
for (const [key, value, lo, hi, step] of [
  ["duration",duration,1,48,1], ["swell",swell,0,4,0.1],
  ["seconds",seconds,4,14,0.5], ["bearing",bearingFrom,87,167,1],
]) if (value && +value>=lo && +value<=hi)
  tuning[key] = +(Math.round(+value/step)*step).toFixed(1);
if (["rising","steady","falling"].includes(trend)) tuning.trend = trend;
tuning.custom = kind === "1";
const requestedMode = query.get("waves");
const openingMode = query.has("april") ? "manual" :
  ["auto","manual","history","live"].includes(requestedMode) ? requestedMode :
  query.has("case") || query.has("sea") ? "manual" : "auto";
const stormHour = hourIndex("2024-06-18T03:00");
const requestedHour = hourIndex(query.get("hour") || "");
let hour = windArchive.valid(requestedHour) ? requestedHour : stormHour;
let waveMode = openingMode, estimate = null, hourTimer = null;
let manualPeriod = seaState.period, manualFrom = seaState.from;
// Only a Live selection starts network activity. A shared link follows the
// chosen lead from the current hour and carries only deliberate overrides.
const liveSettings = {
  lead: clamp(Math.round(Number(query.get("ahead")) || 0), 0, 72),
  modelWind: query.get("modelWind")==="1",
  current: query.get("localCurrent")==="1", level: query.get("localLevel")==="1",
};
let beforeLive = null, liveTimer = null, forecastRevision = 0;
function weatherChanged() {
  if (waveMode !== "live") return;
  forecastRevision++;
  if (sargassum && !busy) paint();
}
const forecast = forecastClient(weatherChanged);
const fortuna = fortunaClient(weatherChanged);
function refreshWeather(force = false) {
  return Promise.all([forecast.refresh(force), fortuna.refresh(force)]);
}
function startForecast() {
  if (liveTimer !== null) return;
  beforeLive = { current_mps:driftWeather.current_mps, current_to:driftWeather.current_to,
    level:seaState.level, speed:driftWeather.wind_mps, direction:driftWeather.wind_from,
    period:seaState.period, from:seaState.from, height:bayHeight() };
  function update(force = false) {
    if (waveMode !== "live" || document.hidden) return;
    forecastRevision++;
    if (!busy) paint();
    refreshWeather(force);
  }
  liveTimer = setInterval(()=>update(),60000);
  return refreshWeather();
}
function endForecast() {
  clearInterval(liveTimer);
  liveTimer = null;
  forecast.stop();
  fortuna.stop();
  if (beforeLive) {
    if (!liveSettings.current) {
      driftWeather.current_mps = beforeLive.current_mps;
      driftWeather.current_to = beforeLive.current_to;
    }
    if (!liveSettings.level) seaState.level = beforeLive.level;
    driftWeather.wind_mps = beforeLive.speed;
    driftWeather.wind_from = beforeLive.direction;
  }
  beforeLive = null;
  liveSettings.current = liveSettings.level = false;
}
function liveSourceLabel(state) {
  if (!state.point) return state.loading ? "Fetching" : "No feed";
  if (state.failed) return "Cached";
  return liveSettings.lead ? "+"+liveSettings.lead+"h" : "Live";
}
function showForecast() {
  const { lead, current, level } = liveSettings;
  const state = forecast.state(lead);
  const { point:marine, fetched, failed, loading, target } = state;
  const { wind, last, loading:checking } = fortuna.state();
  const local = !lead && !liveSettings.modelWind && wind;
  // Preserve the model frame for comparison and all future forecast hours.
  const p = marine && local ? {...marine, ...local} : marine;
  const windTime = last ? forecastTimes.format(last) : "";
  const active = local && marine;
  el("wind-compare").hidden = !!lead || !wind || !marine;
  el("wind-compare").textContent = active ? "Use forecast" : "Use station";
  el("wind-source").textContent = !marine ? "Reference wind" :
    active ? "HMB Fortuna · ~5 m" : "Open-Meteo · 10 m";
  el("wind-source-note").textContent = !marine ? "" : lead ? "Forecast wind · future hour" :
    active ? "Observed "+windTime+" · "+Math.max(0, Math.floor((Date.now()-wind.observed)/60000))+" min ago" :
    wind ? "Station override off · observed "+windTime :
    last ? "Station expired · last reading "+windTime :
    checking ? "Checking HMB Fortuna…" : "Station unavailable · using forecast";
  el("wind-source-note").classList.toggle("wind-fallback", !!marine && !lead && !wind && !checking);
  el("wind-alternative").hidden = !marine || !!lead || !wind;
  if (marine && wind && !lead) {
    const alt = active ? marine : wind;
    el("wind-alternative").textContent = (active ? "Forecast" : "HMB Fortuna")+" · "+
      (alt.speed ? alt.direction+"° · "+alt.speed+" m/s" : "Calm");
  }
  const issues = [];
  if (!current) {
    driftWeather.current_mps = p?.current?.speed ?? beforeLive.current_mps;
    driftWeather.current_to = p?.current?.to ?? beforeLive.current_to;
  }
  if (!level) seaState.level = p?.level ?? beforeLive.level;
  const label = liveSourceLabel(state);
  el("live-lead").value = lead;
  el("live-lead").setAttribute("aria-valuetext", lead ? lead+" hours ahead" : "Current hour");
  for (const b of el("live-steps").children)
    b.setAttribute("aria-pressed",String(Number(b.dataset.lead)===lead));
  el("live-time").textContent = (lead ? "+"+lead+" h" : "Now")+" · "+forecastTimes.format(target)+" Akumal";
  el("live-refresh").disabled = loading || checking;
  el("live-refresh").textContent = loading || checking ? "Fetching…" : "Refresh";
  el("live-status").textContent = fetched
    ? "Forecast fetched "+forecastTimes.format(fetched)+" · 15 min checks"
    : loading ? "Fetching wind and marine forecasts…" : "No forecast received.";
  el("live-restore").hidden = !(current || level);
  el("live-values").hidden = !p;
  if (!p) {
    issues.push((loading ? "Waiting for weather." : failed ? (fetched ? "Forecast expired. Refresh failed." : "Open-Meteo unavailable.") :
      "Hour missing or beyond the model range.")+" Showing reference inputs only.");
  } else {
    const show = (n, suffix) => n === null ? "—" : n+suffix;
    el("live-wind").textContent = (p.speed ? p.direction+"° · "+p.speed+" m/s" : "Calm · 0 m/s")+
      " · gust "+show(p.gust," m/s");
    el("live-waves").textContent = p.raw+"° · "+p.height+" m · "+p.period+" s";
    el("live-swell").textContent = [show(p.swellFrom,"°"),show(p.swell," m"),show(p.swellPeriod," s")].join(" · ");
    el("live-current").textContent = Math.round(driftWeather.current_to)+"° · "+
      driftWeather.current_mps.toFixed(2)+" m/s · "+(current || !p.current ? "manual" : "offshore");
    el("live-level").textContent = (seaState.level>0?"+":"")+seaState.level.toFixed(3)+
      " m · "+(level || p.level===null ? "manual" : "relative");
    if (failed) issues.push("Refresh failed. Using a cached forecast for this hour.");
    if (p.clipped) issues.push("Wave bearing approximated at "+p.from+"° for the bay solver.");
    if (!current && !p.current) issues.push("No usable offshore current. Using the prior setting.");
    if (!level && p.level===null) issues.push("No usable level change. Using the prior offset.");
  }
  el("live-alert").textContent = issues.join(" ");
  el("flow-open").textContent = (lead && label.startsWith("+") ? "Live " : "")+label+
    (current || level ? " + manual" : "") + (issues.length && !loading ? " ⚠" : "");
  el("flow-open").dataset.feed = issues.length ? "warn" : "ok";
  el("flow-open").title = "Conditions · "+el("live-time").textContent+" · "+
    el("wind-source").textContent+" · "+issues.join(" ");
  return p || beforeLive;
}
function bindForecast(changed) {
  const select = n => {
    liveSettings.lead = n;
    changed();
  };
  el("live-lead").oninput = e => select(+e.target.value);
  for (const b of el("live-steps").children) b.onclick = () => select(+b.dataset.lead);
  el("live-refresh").onclick = () => refreshWeather(true);
  el("wind-compare").onclick = () => {
    liveSettings.modelWind = !liveSettings.modelWind;
    changed();
  };
  el("live-restore").onclick = () => {
    liveSettings.current = liveSettings.level = false;
    changed();
  };
  document.addEventListener("visibilitychange",()=>{
    if (!document.hidden && waveMode==="live" && sargassum) {
      forecastRevision++;
      changed();
      refreshWeather();
    }
  });
}
function stopHours() {
  cancelAnimationFrame(hourTimer);
  hourTimer = null;
  el("hour-play").textContent = "Play hours";
}
function changeMode(mode) {
  stopHours();
  if (waveMode === "manual" && !seaState.drone) {
    manualPeriod = seaState.period;
    manualFrom = seaState.from;
  }
  seaState.drone = 0;
  if (waveMode === "live" && mode !== "live") endForecast();
  waveMode = mode;
  if (mode === "live") startForecast();
  if (mode === "manual") Object.assign(seaState,{period:manualPeriod,from:manualFrom});
  el("hour-error").textContent = "";
}
function waveControls() {
  const linkedLive = waveMode === "live";
  el("wave-mode").value = waveMode;
  el("live-panel").hidden = !linkedLive;
  if (!linkedLive) {
    el("flow-open").textContent = "Conditions";
    el("flow-open").title = "Set wind, waves, current and sargassum";
    delete el("flow-open").dataset.feed;
  }
  el("automatic").hidden = waveMode !== "auto";
  el("historical").hidden = waveMode !== "history";
  el("custom-swell").hidden = !tuning.custom;
  el("swell-kind").value = tuning.custom ? "custom" : "archive";
  el("wind-trend").value = tuning.trend;
  for (const [id,key,unit] of [["wind-duration","duration"," h"],["sw-height","swell"," m"],
    ["sw-period","seconds"," s"],["sw-from","bearing","°"]]) {
    el(id).value = tuning[key];
    el(id+"-now").textContent = tuning[key]+unit;
  }
  if (waveMode==="history" && query.has("hour") && !windArchive.valid(requestedHour)
      && !flowed && hour===stormHour)
    el("hour-error").textContent = "Requested hour unavailable. Showing the June peak instead.";
  el("weather-hour").value = hourStamp(hour);
  el("weather-event").value = hourStamp(hour);
  if (el("weather-event").selectedIndex<0) el("weather-event").value = "";
  const automatic = waveMode==="auto", history = waveMode==="history";
  const { wind_mps, wind_from } = driftWeather;
  estimate = linkedLive ? showForecast() : automatic ? windArchive.estimate(wind_mps,wind_from,tuning) :
    history ? windArchive.read(hour) : null;
  if (estimate) {
    if (history || linkedLive) Object.assign(driftWeather,{wind_mps:estimate.speed,wind_from:estimate.direction});
    Object.assign(seaState,{period:estimate.period,from:estimate.from});
  }
  const height = seaState.drone ? archive.marine.hours[seaState.drone-1].wave_height :
    estimate?.height ?? Number(catalog[preset].height);
  run.wave.amplitude_m = height/2;
  el("sea-estimate").textContent = "Hs "+height.toFixed(2)+" m · "+seaState.period+" s · "+
    (seaState.from ? "from "+seaState.from+"°" : "shoreward");
  el("estimate-detail").textContent = linkedLive
    ? "Each hour is a separate scenario. The Now setting uses fresh station wind when available."
    : automatic
    ? "Middle 80% of 100 similar hours, "+estimate.low.toFixed(2)+"–"+estimate.high.toFixed(2)+
      " m. Offshore estimate only. Choose a height above for manual control."
    : history ? hourStamp(hour).replace("T"," ")+" UTC · Modeled wind and waves. Changing wind switches to Automatic."
    : seaState.drone ? "Regional April preset. Adjust wind or waves to leave this preset."
    : "Choose a height above and adjust direction and period under Waves in the bay.";
  el("estimate-warning").textContent = [
    estimate?.weak ? "Poor wind match. Use measured waves or Manual for extremes." : "",
    estimate?.clipped ? "Wave bearing limited to the 87–167° sector." : "",
  ].filter(Boolean).join(" ");
  el("wave-credit").hidden = !estimate || linkedLive;
  for(const id of ["sea-from","sea-period"]) el(id).closest("label").hidden = !!estimate;
  syncWaveMenu();
}
function stepHour(next) {
  if (!windArchive.valid(next)) {
    stopHours();
    el("hour-error").textContent = Number.isInteger(next) && next>=0 && next<windArchive.count
      ? "That direction is outside 87–167°. Choose another hour. Previous weather retained."
      : "Choose a whole UTC hour in 2024 or 2025. Previous weather retained.";
    el("weather-hour").value = hourStamp(hour);
    return;
  }
  el("hour-error").textContent = "";
  hour = next;
  paint();
}
function bindWaves(changed) {
  bindForecast(changed);
  el("wave-mode").onchange = e => { changeMode(e.target.value); changed(); };
  for(const [id,key] of [["wind-duration","duration"],["sw-height","swell"],
    ["sw-period","seconds"],["sw-from","bearing"]]) {
    el(id).oninput = e => { tuning[key] = +e.target.value; changed(); };
  }
  el("wind-trend").onchange = e => { tuning.trend = e.target.value; changed(); };
  el("swell-kind").onchange = e => { tuning.custom = e.target.value==="custom"; changed(); };
  for (const id of ["weather-event","weather-hour"]) el(id).onchange = e => {
    stopHours();
    if (e.target.value) stepHour(hourIndex(e.target.value));
  };
  el("hour-back").onclick = () => { stopHours(); stepHour(hour-1); };
  el("hour-next").onclick = () => { stopHours(); stepHour(hour+1); };
  el("hour-play").onclick = () => {
    if (hourTimer) return stopHours();
    el("hour-play").textContent = "Pause";
    // Hold each completed result on screen for three seconds, including
    // on phones where a solve can take longer than the playback interval.
    let readyAt = null;
    function advance(now) {
      if (busy || !loadsReady()) readyAt = null;
      else if (readyAt === null) readyAt = now;
      else if (now - readyAt >= 3000) {
        readyAt = null;
        stepHour(hour+1);
      }
      if (hourTimer !== null) hourTimer = requestAnimationFrame(advance);
    }
    hourTimer = requestAnimationFrame(advance);
  };
}
function editFlow(name) {
  if (name === "current") {
    if (waveMode === "live") liveSettings.current = true;
    return;
  }
  if (waveMode==="history" || waveMode==="live") {
    const {wind_mps,wind_from} = driftWeather;
    changeMode("auto");
    Object.assign(driftWeather,{wind_mps,wind_from});
  }
  else if (seaState.drone) changeMode("manual");
}
const bayHeight = () => 2 * run.wave.amplitude_m;
const weatherKey = () => [preset,waveMode,hour,forecastRevision,...Object.values(liveSettings),...Object.values(tuning),
  ...Object.values(driftWeather),...Object.values(seaState)].join();
let flowed = "";
function flowNote() {
  for (const id of ["current-rose", "wind-rose"]) el(id).hidden = !sargassum;
  if (!sargassum) el("flow-panel").hidden = true;
  const key = weatherKey();
  if (key === flowed) return;
  if (sargassum) waveControls();
  flowed = weatherKey();
  el("april-day").value = seaState.drone;
  el("front-pattern").value = seaState.pattern ? "april" : "uniform";
  const wave = archive.marine.hours[seaState.drone - 1];
  el("april-weather").textContent = wave
    ? "Regional wind and waves at " + wave.time.slice(11) + " local time. Bay waves " +
      wave.wave_height + " m from " + wave.wave_direction + "°. Set the current separately. " +
      "Source Open-Meteo. The replay keeps a 5 s period."
    : "The April windrows use the visible offshore patches on 26 April. Their relative weights are assumed.";
  el("north-reef").value = seaState.inferredCrest ? "photo" : "chart";
  el("stock-note").textContent = seaState.initial
    ? "Starting with " + volume(seaState.initial.reduce((s, m) => s + Math.abs(m), 0) /
      matWeight().loose_kg_m3) + " m³ on the net. Keep again to advance one more interval."
    : "Begin the next interval with the weed currently on the net. Afloat weed is excluded.";
  for (const [name, { steps, text }] of Object.entries(seaSteps)) {
    const idx = steps.indexOf(seaState[name]);
    el("sea-" + name).value = idx>=0 ? idx : steps.reduce((a,v,i) =>
      Math.abs(v-seaState[name]) < Math.abs(steps[a]-seaState[name]) ? i : a,0);
    el("sea-" + name + "-now").textContent = text(seaState[name]);
  }
  // Leave a number alone while it is being typed.
  if (document.activeElement !== el("sea-influx"))
    el("sea-influx").value = seaState.influx;
  for (const [name, f] of Object.entries(flows)) {
    const speed = driftWeather[f.speed],
      way = driftWeather[f.way];
    const shown = speed.toFixed(name === "wind" && Number.isInteger(speed) ? 0 : 2) + " m/s";
    const toward = f.word + wayName(way);
    el(name + "-rose").querySelector("b").textContent = shown;
    el(name + "-rose").querySelector("small").textContent = toward;
    el(name + "-rose").querySelector(".face").setAttribute(
      "aria-label",
      "Change the " + name + ": " + shown + " " + toward,
    );
    el(name + "-rose").classList.toggle("still", !speed);
    el(name + "-speed").value = speed;
    el(name + "-speed-now").textContent = shown;
    el(name + "-way").value = way;
    el(name + "-way-now").textContent = toward + " · " + Math.round(way) + "°";
  }
}
// The roses turn with the camera, so each arrow points the way it flows on screen.
let roseTurn = 0; // degrees that north is turned on screen
function turnRoses(turn) {
  const deg = (roseTurn = (turn * 180) / Math.PI);
  for (const [name, f] of Object.entries(flows)) {
    const rose = el(name + "-rose");
    if (rose.hidden) continue;
    const toward = driftWeather[f.way] + (name === "wind" ? 180 : 0);
    rose.querySelector(".dial").style.transform = `rotate(${deg}deg)`;
    rose.querySelector(".flow").style.transform = `rotate(${toward}deg)`;
    for (const [i, letter] of [...rose.querySelectorAll("text")].entries())
      letter.setAttribute(
        "transform",
        `rotate(${90 * i} 0 0) translate(0 -24) rotate(${-90 * i - deg})`,
      );
  }
}
// Drag round a rose to turn its arrow. The buttons under it change the speed.
function bindRose(name, f, changed) {
  const rose = el(name + "-rose"),
    face = rose.querySelector(".face");
  let from = null,
    turned = false;
  face.addEventListener("pointerdown", (e) => {
    if (!e.isPrimary || e.button) return;
    from = [e.clientX, e.clientY];
    turned = false;
    face.setPointerCapture(e.pointerId);
  });
  face.addEventListener("pointermove", (e) => {
    if (!from) return;
    if (!turned && Math.hypot(e.clientX - from[0], e.clientY - from[1]) < 6)
      return;
    turned = true;
    const box = rose.querySelector("svg").getBoundingClientRect();
    const x = e.clientX - box.x - box.width / 2,
      y = e.clientY - box.y - box.height / 2;
    if (Math.hypot(x, y) < 5) return;
    // The arrow follows the finger. Wind is named by where it comes from.
    const toward =
      (Math.atan2(x, -y) * 180) / Math.PI - roseTurn - (name === "wind" ? 180 : 0);
    editFlow(name);
    driftWeather[f.way] = (((5 * Math.round(toward / 5)) % 360) + 360) % 360;
    changed();
  });
  for (const end of ["pointerup", "pointercancel"])
    face.addEventListener(end, () => (from = null));
  // A drag must not also open the panel.
  face.addEventListener(
    "click",
    (e) => {
      if (turned) e.stopImmediatePropagation();
      turned = false;
    },
    true,
  );
  for (const button of rose.querySelectorAll("[data-nudge]"))
    button.onclick = () => {
      editFlow(name);
      const next = driftWeather[f.speed] + button.dataset.nudge * f.step;
      driftWeather[f.speed] = +clamp(next, 0, f.most).toFixed(2);
      changed();
    };
}
function bindFlow() {
  const panel = el("flow-panel");
  const toggle = (open) => {
    panel.hidden = !open;
    if (!open) stopHours();
    for (const b of document.querySelectorAll("[data-flow]"))
      b.setAttribute("aria-expanded", String(open));
  };
  for (const b of document.querySelectorAll("[data-flow]"))
    b.onclick = () => toggle(panel.hidden);
  el("close-flow").onclick = () => toggle(false);
  const changed = () => {
    if (busy || !sargassum) return;
    paint();
  };
  bindWaves(changed);
  for (const [name, f] of Object.entries(flows))
    for (const [part, key] of [
      ["speed", f.speed],
      ["way", f.way],
    ])
      el(name + "-" + part).oninput = (e) => {
        editFlow(name);
        driftWeather[key] = +e.target.value;
        changed();
      };
  for (const [name, { steps }] of Object.entries(seaSteps)) {
    const input = el("sea-" + name);
    input.max = steps.length - 1;
    input.oninput = () => {
      if ((name === "period" || name === "from") && seaState.drone) changeMode("manual");
      if (name === "level" && waveMode === "live") liveSettings.level = true;
      seaState[name] = steps[+input.value];
      changed();
    };
  }
  el("april-day").onchange = (e) => {
    changeMode("manual");
    useDrone(+e.target.value);
    changed();
  };
  el("front-pattern").onchange = (e) => {
    seaState.pattern = e.target.value === "april";
    changed();
  };
  el("north-reef").onchange = (e) => {
    seaState.inferredCrest = e.target.value === "photo";
    changed();
  };
  el("clear-stock").onclick = () => {
    seaState.initial = null;
    changed();
  };
  el("keep-stock").onclick = () => {
    if (!loadsReady() || !approach?.build) return;
    seaState.initial = approach.build.inventory.map(m => +m.toFixed(3));
    changed();
  };
  const influx = el("sea-influx");
  influx.max = mostInflux;
  let typing;
  const typed = () => {
    clearTimeout(typing);
    if (!(influx.valueAsNumber >= 0)) return;
    seaState.influx = Math.min(mostInflux, influx.valueAsNumber);
    changed();
  };
  influx.oninput = () => {
    clearTimeout(typing);
    typing = setTimeout(typed, 500);
  };
  influx.onchange = typed;
  influx.onblur = () => (influx.value = seaState.influx);
  influx.onkeydown = (e) => {
    if (e.key === "Enter") influx.blur();
  };
  for (const [name, f] of Object.entries(flows)) bindRose(name, f, changed);
  el("usual-flow").onclick = () => {
    changeMode(openingMode === "manual" ? "manual" : "auto");
    Object.assign(tuning,defaultWaves);
    hour = stormHour;
    Object.assign(driftWeather, usualWeather);
    Object.assign(seaState, usualSea);
    changed();
  };
  el("storm-flow").onclick = () => {
    if (busy || !sargassum) return;
    changeMode("manual");
    stormFlow();
    changed();
  };
}
function bindDrift() {
  const button = el("drift-rate");
  const label = () =>
    (button.textContent =
      driftRate === 1 ? "Real speed" : driftRate + "× faster");
  el("drift-toggle").onclick = () => {
    if (busy) return;
    if (!layers.hidden.delete("rafts")) layers.hidden.add("rafts");
    syncLayers();
    paint();
  };
  button.onclick = () => {
    driftRate =
      driftRates[(driftRates.indexOf(driftRate) + 1) % driftRates.length];
    label();
  };
  label();
}
// Degrees from the main barrier. A shared link carries it.
let extensionAngle = query.has("ext") ? Number(query.get("ext")) : NaN;
const savedMoorings = JSON.parse(el("moorings").textContent);
let shownKey = "", // conditions the panels were last written for
  solvedKey = "", // conditions of the loads on screen
  shownGrip = null,
  solving = false,
  approach = null; // where the present drift meets the net
const percent = (share) =>
  share > 0 && share < 0.005 ? "<1%" : Math.round(100 * share) + "%";
const shareText = (share) => (share === null ? "–" : percent(share));
const signed = (deg) =>
  (deg < 0 ? "−" : deg > 0 ? "+" : "") + Math.abs(deg) + "°";
const tonnes = (t) =>
  t >= 10 || !t ? Math.round(t).toLocaleString("en") : t.toFixed(1);
// Everything the live loads depend on besides the wave and tension, which come with the case.
function conditions() {
  const barrier = !layers.hidden.has("barrier"),
    on = barrier && !layers.hidden.has("extension");
  const angle = extension.limit(
    Number.isFinite(extensionAngle) ? extensionAngle : mappedAngle,
  );
  const flow = [bayHeight(), ...Object.values(driftWeather), seaState.period, seaState.level, seaState.inferredCrest, seaState.from, seaState.windage, seaState.pattern, seaState.drone].join(),
    sea = Object.values(seaState).join();
  return { barrier, on, angle, flow, key: [barrier && on && angle, flow, sea, barrier].join("|") };
}
const loadsReady = () =>
  !extension ||
  (!solving && !watering && bay.key() === waterKey() && conditions().key === solvedKey);
// The bay's waves and currents depend only on the current, the wind and the wave.
let watering = null;
const waterKey = () =>
  [...Object.values(driftWeather), bayHeight(), seaState.period, seaState.level, seaState.inferredCrest, seaState.from, seaState.drone, run.wave.k_rad_m].join();
function settleWater() {
  // A tension change can reuse the flow. A solve with no await would clear
  // watering before the assignment below and leave a finished job in its place.
  if (!extension || bay.key() === waterKey()) return Promise.resolve();
  return (watering ??= (async () => {
    try {
      while (extension && bay.key() !== waterKey()) {
        const key = waterKey(),
          { wave } = run;
        el("app").classList.add("solving");
        const { current, wind } = localFlow(scenery.north);
        const flow = await bay.solve({
          current,
          wind,
          line: extension.line,
          level: seaState.level,
          inferredCrest: seaState.inferredCrest,
          wave: {
            height: bayHeight(),
            period: seaState.period,
            drawn: run.assumptions.period_s, // the crests on screen keep the barrier's own
            number: wave.k_rad_m,
            toward: seaState.from
              ? reachAxes(bearing(seaState.from + 180), scenery.north)
              : [0, 1],
          },
        });
        if (extension && key === waterKey()) bay.install(flow, key, wave);
      }
    } finally {
      watering = null;
      if (!solving) el("app").classList.remove("solving");
    }
  })());
}
// Bring the panels in step with the controls, then ask for new loads.
function syncExtension() {
  el("extension").hidden = el("arrivals").hidden = !extension;
  if (!extension) return;
  // The mats need the water's own answer first.
  if (bay.key() !== waterKey()) {
    if (!busy && !watering)
      settleWater().then(() => {
        if (!busy) paint();
      });
    return;
  }
  const now = conditions();
  if (now.key !== shownKey) {
    const flowChanged = now.flow !== shownKey.split("|")[1];
    shownKey = now.key;
    if (flowChanged || seaState.grip !== shownGrip) sargassum.weather(bay.flow());
    shownGrip = seaState.grip;
    const mode = now.on ? "both" : now.barrier ? "main" : "none";
    for (const b of el("barrier-mode").children)
      b.setAttribute("aria-pressed", String(b.dataset.barrier === mode));
    el("extension-turn").hidden = !now.on;
    el("extension-angle").value = now.angle;
    el("extension-degrees").textContent = signed(now.angle);
    el("keep-stock").hidden = el("stock-note").hidden = !now.barrier;
    el("clear-stock").hidden = !now.barrier || !seaState.initial;
    approach = shares(
      now,
      now.on ? extension.obstacle(now.angle, scenery.surveyed) : null,
    );
  }
  if (!busy && !solving && now.key !== solvedKey) refresh();
}
// Fill in what enters the bay with the net in its present shape.
function shares(now, obstacle) {
  const met = sargassum.share(obstacle, !now.barrier);
  const main = now.on || !now.barrier ? sargassum.share(null) : met;
  el("share-main").textContent = shareText(main.share);
  const share = shareText(met.share);
  const none = share === "–";
  el("bay-share").innerHTML = none
    ? (met.balance.entered > 0 ? "No baseline" : sargassum.front() && seaState.influx ? "No entry yet" : "None heads in")
    : share.replace("<", "&lt;") + " enters<span> bay</span>";
  el("share-open").textContent = none ? el("bay-share").textContent : "100%";
  el("share-row").hidden = !now.on;
  el("share-name").textContent =
    "Main barrier and extension at " + signed(now.angle);
  el("share-both").textContent = share;
  const { balance } = met;
  const clearance = obstacle && obstacle.tipDepth - run.assumptions.draft_m;
  el("tip-depth").textContent = !obstacle ? "" :
    "Tip depth " + obstacle.tipDepth.toFixed(2) + " m. " +
    (clearance <= 0 ? "Possible bed contact." : "Still-water clearance " + clearance.toFixed(2) + " m.") +
    " Survey reference uncertain by about 0.2 m.";
  const m3 = balance.beach / matWeight().loose_kg_m3;
  el("influx-note").textContent = influxNote(balance.entered);
  bay.point(sargassum.current);
  const parts = balance.parts;
  const onRocks = balance.rocks / matWeight().loose_kg_m3;
  el("landed-rocks").textContent =
    onRocks >= 0.5
      ? "About " + volume(onRocks) + " m³ in " + seaState.hours +
        " h ends on the rocky headlands, where the surf breaks it up."
      : "";
  el("landed-where").textContent = met.landed.length
    ? "On the bay's beach: " +
      parts.map((n, i) => stretches[i] + " " + percent(n / balance.beach)).join(", ") + "."
    : "";
  el("landed").innerHTML =
    (m3 > 0 && m3 < 1 ? "&lt;1" : "≈ " + volume(m3)) +
    " m³ <span>lands </span>in " + seaState.hours + " h";
  el("landed").hidden = (!m3 && none) || !seaState.hours;
  const amount = (kg) => volume(kg / matWeight().loose_kg_m3);
  el("mass-budget").textContent = "Over " + seaState.hours + " h, " + amount(balance.supplied) +
    " m³ supplied across the full front, " + amount(balance.initial) + " m³ initially held. " +
    amount(balance.held) + " held, " + amount(balance.afloat) + " afloat, " +
    amount(balance.beach) + " on the beach, " + amount(balance.rocks) + " on headlands, " +
    amount(balance.outside) + " outside the study area.";
  el("compare-main").textContent = now.on && !seaState.initial?.slice(75).some(Boolean)
    ? "Beach with main alone " + amount(main.balance.beach) + " m³. With extension " + amount(balance.beach) +
      " m³. " + (Math.abs(main.balance.beach - balance.beach) < 150 ? "Within 0.5 m³." :
      (main.balance.beach > balance.beach ? "Reduction " : "Increase ") +
      amount(Math.abs(main.balance.beach - balance.beach)) + " m³.")
    : now.on ? "Clear initial extension stock for a like-for-like comparison." : "";
  return met;
}
const supply = () => sargassum.supply();
const volume = (m3) => (m3 >= 100 ? +m3.toPrecision(2) : Math.round(m3)).toLocaleString("en");
function influxNote(entered) {
  const { most } = supply();
  if (!most && seaState.influx && !entered) return "This drift would carry none into the bay.";
  const limit = seaState.influx > most
    ? "This drift can supply at most " + volume(most) + " m³/day to the open bay. " : "";
  return limit + "About " + volume(entered / matWeight().loose_kg_m3) + " m³ enters in " + seaState.hours + " h.";
}
// Work out the loads for the present conditions and put them on screen. Changes made
// meanwhile are picked up when this one is done.
async function refresh() {
  const mine = extension,
    now = conditions(),
    { cover } = supply(),
    met = approach;
  if (!now.barrier) {
    // Nothing to solve. The mats only need their paths to the beach.
    solvedKey = now.key;
    sargassum.route(null, cover, true);
    sargassum.pack(null);
    sargassum.strand(met.landed, met.balance.beach / matWeight().loose_kg_m3);
    liveNote();
    if (busy) return;
    pose();
    paint();
    return;
  }
  solving = true;
  el("app").classList.add("solving");
  try {
    const apply = await mine.solve({
      on: now.on,
      angle: now.angle,
      build: met.build,
      forcing: sargassum.forcing(now.on ? now.angle : null),
      ...localFlow(scenery.north),
    });
    if (mine !== extension) return;
    if (conditions().key !== now.key) {
      requestAnimationFrame(paint);
      return;
    }
    const before = frame.lines.map((l) => l.id).join();
    apply();
    solvedKey = now.key;
    index = Math.min(index, run.frames.length - 1);
    frame = run.frames[index];
    el("time").max = run.frames.length - 1;
    if (frame.lines.map((l) => l.id).join() !== before) {
      if (!frame.lines.some((l) => l.id === chosen)) {
        chosen = "32";
        anchor = null;
      }
      const { model } = assembly;
      assembly.dispose();
      assembly = createAssembly(scene, run, model);
      anchorNames();
      stations();
    }
    const obstacle = now.on ? mine.obstacle(now.angle, scenery.surveyed) : null;
    sargassum.route(obstacle, cover, false, met);
    sargassum.pack(mine.result(), obstacle);
    sargassum.strand(met.landed, met.balance.beach / matWeight().loose_kg_m3);
    liveNote();
  } finally {
    if (mine === extension) {
      solving = false;
      el("app").classList.remove("solving");
    }
  }
  if (busy) return;
  playFrom(index);
  loadSeries();
  show(index);
}
function weatherText(closed) {
  const height = bayHeight();
  return [
    height
      ? +height.toFixed(3) + " m · " + seaState.period + " s waves"
      : "No waves",
    ...(height ? [kilowatts(bay.flow().barrier.power) + " kW/m at the barrier"] : []),
    driftWeather.current_mps.toFixed(2) + " m/s current",
    driftWeather.wind_mps + " m/s wind",
    seaState.influx.toLocaleString("en") + " m³/day influx",
    closed,
  ].join("  ·  ");
}
// Wave power at the barrier, how many waves break on it, and when that begins.
const kilowatts = (watts) => (watts / 1000).toFixed(watts < 9950 ? 1 : 0);
function powerNote() {
  const { power, height, breaking, at, first, often } = bay.flow().barrier;
  const oneIn = breaking >= 0.001 && Math.round(+(1 / breaking).toPrecision(2));
  updateBreakers();
  const place = at < -120 ? "south end" : at > 130 ? "north end" : "middle";
  el("power-now").textContent = height
    ? "Along the main alignment, " + height.toFixed(1) + " m waves, " + kilowatts(power) + " kW/m. " +
      (oneIn
        ? "About 1 wave in " + oneIn + " breaks on the " + place + ", " +
          Math.max(1, Math.round((3600 / seaState.period) * breaking)) + " an hour."
        : "Below 1 in 1,000 on the main line.")
    : "No waves.";
  const sea = (s) => s.height.toFixed(1) + " m (" + kilowatts(s.power) + " kW/m)";
  el("power-limits").textContent = first
    ? "With this period the first few break on the main line from " + sea(first) +
      (often ? ", and 1 in 100 from " + sea(often) : "") + "."
    : "";
}
function liveNote() {
  powerNote();
  const live = extension.result();
  if (layers.hidden.has("barrier")) {
    el("blocked").textContent = "No barrier";
    el("weather").textContent = weatherText("no barrier");
    el("held").textContent = "No barrier, so nothing is held.";
    el("scenario-peaks").textContent = "No barrier.";
    return;
  }
  const r = live.scenario;
  const force = (key) => (r.peaks[key].force / 1000).toFixed(1) + " kN · " + r.peaks[key].id;
  el("scenario-peaks").textContent = r.error ? "Unavailable. " + r.error : [
    "Rope at eye  " + force("tension_N"), "At bed  " + force("anchor_N"),
    "Upper bridle  " + force("bridle_upper_N"), "Lower bridle  " + force("bridle_lower_N"),
    "Combined net  " + (r.net / 1000).toFixed(1) + " kN",
    "Cycle displacement " + r.drift.toFixed(3) + " m.",
    ...(r.grounding ? ["Possible bed contact. Load model assumes free motion."] : []),
  ].join("\n");
  const [low, top] = [Math.min(...live.blocked), Math.max(...live.blocked)].map(
    (share) => Math.round(100 * share),
  );
  const closed = "net " + (low === top ? low : low + "–" + top) + "% blocked";
  el("blocked").textContent = closed;
  el("weather").textContent = weatherText(closed);
  // Loose cubic metres, as the influx is entered.
  const loose = (t) => volume((1000 * t) / matWeight().loose_kg_m3) + " m³";
  el("held").textContent =
    (live.initial_t ? loose(live.initial_t) + " initially held, " : "") +
    loose(live.arrived_t) +
    " met the net: " +
    loose(live.held_t) +
    " (" +
    tonnes(live.held_t) +
    " t) on it now, " +
    loose(live.off_t) +
    " released" +
    (live.under_t >= 0.05 ? ", " + loose(live.under_t) + " went under" : "") +
    (live.past_t >= 0.5 ? ", " + loose(live.past_t) + " got past" : "") +
    ".";
}
function bindExtension() {
  for (const b of el("barrier-mode").children)
    b.onclick = () => {
      if (busy) return;
      const mode = b.dataset.barrier;
      layers.hidden[mode === "none" ? "add" : "delete"]("barrier");
      if (mode !== "none")
        layers.hidden[mode === "main" ? "add" : "delete"]("extension");
      syncLayers();
      pose();
      paint();
    };
  el("extension-angle").oninput = (e) => {
    if (busy || !extension) return;
    extensionAngle = +e.target.value;
    paint();
  };
}
function tick(t) {
  if (!playing || busy) return;
  const next =
    (startFrame + Math.floor(((t - playStart) * speed * run.fps) / 1000)) %
    (run.frames.length - 1);
  driftS += (Math.max(0, t - lastTick) / 1000) * speed * driftRate;
  lastTick = t;
  if (next !== index && next >= 0) show(next);
  timer = requestAnimationFrame(tick);
}
function play(on) {
  cancelAnimationFrame(timer);
  playing = !!on && !busy;
  el("play-path").setAttribute(
    "d",
    playing ? "M5 4h5v16H5zM14 4h5v16h-5z" : "M6 4v16l13-8z",
  );
  el("play").setAttribute(
    "aria-label",
    playing ? "Pause simulation" : "Play simulation",
  );
  el("play").title = playing ? "Pause (Space)" : "Play (Space)";
  if (playing) {
    lastTick = performance.now();
    playFrom(index);
    timer = requestAnimationFrame(tick);
  }
}
function playFrom(i) {
  playStart = performance.now();
  startFrame = i;
}
function jump(i) {
  if (!run || busy) return;
  play(false);
  show(i);
}
function fallbackLink(id) {
  if (id === "swan-d-rig") return "barrier.html#t=6";
  if (id.startsWith("release-")) return "limits.html#release";
  const pair = /^(.*)-(below|above)$/.exec(id);
  return pair
    ? "crossings/" + pair[1] + ".html#" + pair[2]
    : "replay.html#" + id;
}
function pickCase(id) {
  if (!Object.hasOwn(catalog, id)) return;
  stopHours();
  preset = id;
  const fallback =
    id === "swan-d-rig"
      ? "Play the cutaway in the film"
      : id.startsWith("release-")
        ? "See the release sequence"
        : "Open the Canvas replay";
  el("loading").querySelector("a").textContent = fallback + " ↗";
  el("canvas-link").textContent = fallback;
  el("case").value = id;
  syncWaveMenu();
  el("canvas-link").href = el("loading").querySelector("a").href =
    fallbackLink(id);
  busy = true;
  play(false);
  el("breaker-map").hidden = true;
  el("loading").hidden = false;
  el("loading").querySelector("span").textContent = "Loading the 3D model…";
  el("loading").querySelector("a").hidden = true;
  const script = document.createElement("script");
  script.src = "assets/cases/" + id + ".js";
  script.onerror = () => {
    if (id === preset)
      errorMessage(
        "The simulation file could not be opened. Keep the assets folder beside this page.",
      );
    script.remove();
  };
  script.onload = () => script.remove();
  document.body.append(script);
}
function stations() {
  const list = el("station");
  list.replaceChildren();
  const legMeta = new Map((run.route?.legs || []).map((l) => [l.id, l]));
  for (const l of frame.lines) {
    const meta = legMeta.get(l.id);
    const name = meta
      ? place(meta)
      : (isInshore(l) ? "Inshore " : "Offshore ") + l.bridle_upper[0][0] + " m";
    list.add(new Option(l.id + " · " + name, l.id));
  }
  list.value = chosen;
}
// Where a whole-barrier mooring is, such as "Offshore 425 m".
function place(meta) {
  const side = meta.side === "inshore" ? "Inshore " : "Offshore ";
  return meta.part === "extension"
    ? "Ext. " + side.toLowerCase() + meta.station_m + " m"
    : side + Math.round(meta.chainage_m) + " m";
}
async function acceptBarrierCase(id, data) {
  if (id !== preset) return;
  try {
    const binary = Uint8Array.from(atob(data), (c) => c.charCodeAt(0));
    const stream = new Blob([binary])
      .stream()
      .pipeThrough(new DecompressionStream("deflate"));
    const [next, model, ground] = await Promise.all([
      new Response(stream).json(),
      (blender ??= loadBlenderModel()),
      (site ??= loadSite()),
    ]);
    scenery ??= createSite(scene, ground, rippleMap());
    bay ??= createBay(scene, scenery);
    if (id !== preset) return;
    if (!next.assumptions?.bridle || !next.frames?.[0]?.lines[0]?.bridle_upper)
      throw new Error("This run has no bridle geometry.");
    assembly?.dispose();
    barrier?.dispose();
    sargassum?.dispose();
    extension?.dispose();
    extension = sargassum = null;
    shownKey = solvedKey = "";
    solving = false;
    el("app").classList.remove("solving");
    sea?.dispose();
    sea = null;
    run = next;
    reachSpan = drift();
    if (!customLoad) stress = Boolean(next.failure);
    el("station").replaceChildren();
    frame = run.frames[0];
    if (run.route) {
      extension = createLive(scene, run, savedMoorings);
      sargassum = createSargassum(scene, run, scenery, extension);
      el("extension-angle").min = extension.least;
      el("extension-angle").max = extension.most;
      // The file holds a saved storm. Replace it before anything is shown.
      el("loading").querySelector("span").textContent = "Working out the currents…";
      if (waveMode === "live") {
        el("loading").querySelector("span").textContent = "Checking HMB Fortuna and Open-Meteo…";
        await startForecast();
        if (id !== preset) return;
      }
      flowed = "";
      flowNote();
      await settleWater();
      if (id !== preset) return;
      syncExtension();
      el("loading").querySelector("span").textContent = "Working out the loads…";
      assembly = createAssembly(scene, run, model);
      await refresh();
      if (id !== preset) return;
      frame = run.frames[0];
    } else bay.install(null, "", run.wave);
    const ids = frame.lines.map((l) => l.id);
    const suggested =
      (initializing && query.get("leg")) || run.peak_240hz_line || chosen;
    const offshore = frame.lines
      .filter((l) => !isInshore(l))
      .sort(
        (a, b) =>
          Math.abs(a.bridle_upper[0][0] - 50) -
          Math.abs(b.bridle_upper[0][0] - 50),
      );
    chosen = ids.includes(suggested)
      ? suggested
      : ids.includes("O3")
        ? "O3"
        : offshore[0]?.id || ids[0];
    stations();
    el("time").max = run.frames.length - 1;
    const wave = run.wave;
    const describe = wave.components
      ? "Hs " + wave.hs_m.toFixed(2) + " m"
      : wave.amplitude_m
        ? +(2 * wave.amplitude_m).toFixed(3) +
          " m · " +
          run.assumptions.period_s.toFixed(2).replace(/\.?0+$/, "") +
          " s"
        : "No waves";
    if (!run.route)
      el("weather").textContent =
        describe +
      "  ·  " +
      +run.current_mps.toFixed(3) +
      " m/s current  ·  " +
      Math.round(100 * run.blocked_fraction) +
      "% blocked";
    if (!run.route) assembly = createAssembly(scene, run, model);
    barrier = run.route ? createRoute(scene, run) : null;
    // Whole-route legs rest on the surveyed bed, so the drawn bed keeps its shape.
    if (!(initializing && query.has("level"))) levelled = !run.route;
    el("level").checked = levelled;
    colourLoads(stress);
    anchor = null;
    measuring = false;
    eventControls();
    anchorNames();
    const q = initializing ? query : new URLSearchParams();
    index = 0;
    selectedMetric(
      Object.hasOwn(metrics, q.get("metric"))
        ? q.get("metric")
        : run.failure
          ? "anchor"
          : metric,
    );
    const preserved = keepCamera;
    keepCamera = null;
    const asked = Number(q.get("frame"));
    const hero =
      id === "case1"
        ? 89
        : run.peak_240hz_line
          ? Math.round((run.peak_240hz_time_s - run.excerpt_start_s) * run.fps)
          : run.failure
            ? 0
            : peak;
    show(q.has("frame") && Number.isInteger(asked) ? asked : hero);
    // Size the camera after the weather row and event controls finish layout.
    resize();
    setView(
      Object.hasOwn(positions, q.get("view"))
        ? q.get("view")
        : run.failure
          ? "reach"
          : run.route && initializing
            ? "bay"
            : view,
      !preserved,
      q.get("measure") === "1",
    );
    if (preserved) {
      camera.position.copy(preserved.pos);
      controls.target.copy(preserved.target);
      controls.update();
      water = preserved.water;
      labels = preserved.labels;
    }
    if (q.has("water") && waterNames[+q.get("water")]) water = +q.get("water");
    if (q.has("labels")) labels = q.get("labels") === "1";
    const state = (q.get("camera") || "").split(",").map(Number);
    if (
      state.length === 6 &&
      state.every((n) => Number.isFinite(n) && Math.abs(n) < 9000)
    ) {
      const pos = new THREE.Vector3(...state.slice(0, 3)),
        target = new THREE.Vector3(...state.slice(3));
      if (pos.distanceTo(target) > 0.25) {
        camera.position.copy(pos);
        controls.target.copy(target);
        controls.update();
        if (q.get("fit") === "eyes") fitEyes();
      }
    }
    busy = false;
    syncLayers();
    el("loading").hidden = true;
    paint();
    plot();
    if (q.get("event") === "1" && eventPoint) inspectEvent();
    else
      play(
        preserved
          ? preserved.playing
          : !q.has("frame") &&
              !run.peak_240hz_line &&
              !matchMedia("(prefers-reduced-motion: reduce)").matches,
      );
    initializing = false;
  } catch (err) {
    console.error(err);
    errorMessage(
      "Could not load this run in Three.js. Try a browser with WebGL 2 and compressed-stream support.",
    );
  }
}
function cameraSettings() {
  return {
    case: preset,
    leg: chosen,
    frame: index,
    water,
    hide: [...layers.hidden],
    solo: +layers.solo,
    aspect: +camera.aspect.toFixed(5),
    camera: [...camera.position.toArray(), ...controls.target.toArray()].map(
      (n) => +n.toFixed(5),
    ),
  };
}
function viewLink() {
  const url = new URL(location.href);
  url.hash = "";
  url.search = "";
  for (const [k, v] of Object.entries({
    ...cameraSettings(),
    view,
    metric,
    measure: +measuring,
    drag: canvas.dataset.drag,
    labels: +labels,
    colored: +layers.colored,
    show: optional.filter((id) => !layers.hidden.has(id)),
    level: +levelled,
    load: +stress,
    ...(driftRate > 1 && { drift: driftRate }),
    ...(extension && { ext: conditions().angle }),
    ...(sargassum && waveMode==="live" && liveSettings.current && {
      current: driftWeather.current_mps+","+driftWeather.current_to,
    }),
    ...(sargassum && waveMode!=="live" &&
      Object.values(driftWeather).join() !==
        Object.values(usualWeather).join() &&
      Object.fromEntries(
        Object.entries(flows).map(([name, f]) => [
          name,
          driftWeather[f.speed] + "," + driftWeather[f.way],
        ]),
      )),
    ...(sargassum && { waves:waveMode }),
    ...(sargassum && waveMode==="live" && {
      ahead: liveSettings.lead,
      ...(liveSettings.modelWind && { modelWind:1 }),
      ...(liveSettings.current && { localCurrent:1 }),
      ...(liveSettings.level && { localLevel:1 }),
    }),
    ...(sargassum && waveMode==="history" && { hour:hourStamp(hour) }),
    ...(sargassum && waveMode==="auto" && {
      growth:[tuning.duration,tuning.trend,+tuning.custom,tuning.swell,tuning.seconds,tuning.bearing].join(),
    }),
    ...(sargassum && !seaState.inferredCrest && { reef: "chart" }),
    ...(sargassum && seaState.drone && { april: seaState.drone }),
    ...(sargassum && seaState.pattern && { rows: "april" }),
    ...(sargassum && seaState.initial && { stock: seaState.initial.join() }),
    ...(sargassum && seaState.influx !== usualSea.influx && { influx: seaState.influx }),
    ...(sargassum &&
      Object.keys(seaSteps).some((k) => seaState[k] !== usualSea[k]) && {
        sea: Object.keys(seaSteps).map((k) => waveMode==="live" &&
          (k==="period" || k==="from" || (k==="level" && !liveSettings.level))
          ? usualSea[k] : seaState[k]).join(),
      }),
    ...(Object.keys(limits).some((k) => limits[k] !== usual[k]) && {
      ref: Object.values(limits).map((n) => +(n / 1000).toFixed(4)),
    }),
  }))
    url.searchParams.set(k, v);
  return url.href;
}

function bindNavigation() {
  const choices = [...document.querySelectorAll("button[data-drag]")];
  const coarse = matchMedia("(pointer:coarse)");
  function describe() {
    const pan = canvas.dataset.drag === "pan";
    el("gesture").textContent = coarse.matches
      ? (pan
          ? "Drag to move · Tap Orbit to rotate"
          : "Drag to orbit · Two fingers to pan") + " · Pinch to zoom"
      : (pan
          ? "Drag to pan · WASD to move"
          : "Drag to orbit · Shift-drag to pan") + " · Scroll to zoom";
  }
  function drag(mode) {
    const pan = mode === "pan";
    canvas.dataset.drag = mode;
    controls.mouseButtons.LEFT = pan ? THREE.MOUSE.PAN : THREE.MOUSE.ROTATE;
    controls.touches.ONE = pan ? THREE.TOUCH.PAN : THREE.TOUCH.ROTATE;
    for (const button of choices)
      button.setAttribute("aria-pressed", String(button.dataset.drag === mode));
    describe();
  }
  for (const button of choices)
    button.onclick = () => drag(button.dataset.drag);
  drag(query.get("drag") === "pan" ? "pan" : "orbit");
  coarse.addEventListener("change", describe);
  function zoom(closer) {
    if (busy) return;
    if (closer) controls.dollyIn(0.8);
    else controls.dollyOut(0.8);
  }
  function reset() {
    if (!busy) setView(view, false, measuring);
  }
  el("zoom-in").onclick = () => zoom(true);
  el("zoom-out").onclick = () => zoom(false);
  el("reset").onclick = reset;
  function clean(on) {
    if (on) layerPanel(false);
    el("app").classList.toggle("clean", on);
    const label = on ? "Show controls" : "Hide controls";
    el("clean").querySelector("span").textContent = label;
    el("clean").setAttribute("aria-label", label);
    el("clean").title = on
      ? "Bring back the controls and readings (H)"
      : "Show only the model and its main controls (H)";
  }
  const isClean = () => el("app").classList.contains("clean");
  el("clean").onclick = () => clean(!isClean());
  canvas.addEventListener("dblclick", (e) => {
    if (busy) return;
    controls.pan(
      canvas.clientWidth / 2 - e.offsetX,
      canvas.clientHeight / 2 - e.offsetY,
    );
  });
  const arrows = {
    ArrowUp: "KeyW",
    ArrowDown: "KeyS",
    ArrowLeft: "KeyA",
    ArrowRight: "KeyD",
  };
  const moves = { KeyW: [0, 1], KeyS: [0, -1], KeyA: [1, 0], KeyD: [-1, 0] };
  document.addEventListener("keydown", (e) => {
    if (
      busy ||
      e.altKey ||
      e.ctrlKey ||
      e.metaKey ||
      e.target.matches("input,select,textarea,[contenteditable]") ||
      document.querySelector("dialog[open]")
    )
      return;
    const code = e.shiftKey && arrows[e.code] ? arrows[e.code] : e.code;
    if (moves[code]) {
      const [x, y] = moves[code];
      const step = Math.max(
        16,
        Math.min(canvas.clientWidth, canvas.clientHeight) * 0.06,
      );
      controls.pan(x * step, y * step);
    } else if (code === "KeyP") drag("pan");
    else if (code === "KeyO") drag("orbit");
    else if (code === "KeyH") clean(!isClean());
    else if (code === "Escape" && isClean()) clean(false);
    else if (code === "Home" || code === "KeyR") reset();
    else if (["Equal", "NumpadAdd"].includes(code)) zoom(true);
    else if (["Minus", "NumpadSubtract"].includes(code)) zoom(false);
    else return;
    e.preventDefault();
  });
}
function bindStills() {
  const port = Number(
    document.querySelector('meta[name="cycles-port"]').content,
  );
  const remote =
    location.protocol === "http:" &&
    Number.isInteger(port) &&
    port >= 49152 &&
    port <= 65535;
  const button = el("render-view"),
    dialog = el("still"),
    status = el("still-status");
  const image = el("still-image"),
    save = el("save-still"),
    compare = el("still-source");
  const label = button.querySelector("span");
  if (remote) {
    button.title = "Render this frame in Blender";
    button.setAttribute("aria-label", button.title);
    label.textContent = "Blender still";
  }
  let pending = false,
    rendered = null,
    preview = null,
    stem,
    last;
  function display(cycles) {
    image.src = save.href = cycles ? rendered : preview;
    save.download = stem + (cycles ? "-blender" : "-three") + ".png";
    compare.textContent = cycles ? "Show 3D preview" : "Show Blender render";
    compare.hidden = !rendered;
  }
  compare.onclick = () => display(image.src !== rendered);
  el("close-still").onclick = () => dialog.close();
  button.onclick = async () => {
    if (busy) return;
    play(false);
    const pose = cameraSettings();
    pose.hide = pose.hide.filter((id) => !scenic.has(id));
    const data = JSON.stringify(pose);
    if (pending || (rendered && last === data)) {
      dialog.showModal();
      return;
    }
    paint();
    preview = canvas.toDataURL("image/png");
    if (rendered) URL.revokeObjectURL(rendered);
    rendered = null;
    last = data;
    stem = "half-moon-bay-" + preset + "-" + chosen + "-" + index;
    el("still-title").textContent =
      (measuring ? "Station " + frame.boom[eventPoint.n][0] + " m" : chosen) +
      " · " +
      clock(frame.t_s) +
      " · " +
      catalog[preset].title;
    display(false);
    dialog.showModal();
    if (!remote) {
      status.textContent =
        "Three.js still. Use Share view with the local render-view command for a Blender render.";
      return;
    }
    pending = true;
    const start = performance.now();
    const processing = () =>
      (status.textContent =
        "Rendering in Blender · " +
        Math.round((performance.now() - start) / 1000) +
        " s. The live preview is shown while you wait.");
    status.classList.add("working");
    label.textContent = "Rendering…";
    processing();
    const interval = setInterval(processing, 1000);
    try {
      const result = await fetch(
        "http://" + location.hostname + ":" + port + "/render",
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: data,
          credentials: "omit",
          redirect: "error",
          signal: AbortSignal.timeout(320000),
        },
      );
      if (result.status === 429) {
        status.textContent =
          "Blender is rendering another view. Close this preview and try again shortly.";
        return;
      }
      if (!result.ok || result.headers.get("Content-Type") !== "image/png")
        throw new Error("No rendered image");
      rendered = URL.createObjectURL(await result.blob());
      display(true);
      status.textContent =
        "Blender Cycles · Natural line colours. Labels, illustrative bed fittings and the surrounding bay are omitted.";
    } catch {
      status.textContent =
        "Blender could not complete this still. The 3D preview is available to save. Close and try again.";
    } finally {
      clearInterval(interval);
      pending = false;
      status.classList.remove("working");
      label.textContent = "Blender still";
    }
  };
}

function canShowRafts() {
  // The drifting mats replace the still rafts along the whole barrier.
  return Boolean(
    !sargassum &&
    run?.blocked_fraction > 0 &&
    !run.assumptions.heave &&
    !measuring &&
    sea?.elevation,
  );
}

function syncLayers() {
  el("solo-leg").textContent = chosen;
  el("solo").checked = layers.solo;
  el("colored").checked = layers.colored;
  el("surface-water").checked = water !== 2;
  el("level").checked = levelled;
  el("loads").checked = stress;
  el("limit-rows").hidden = !stress;
  for (const input of document.querySelectorAll("[data-limit]"))
    input.value = limits[input.dataset.limit]
      ? +(limits[input.dataset.limit] / 1000).toFixed(2)
      : "";
  for (const input of layerInputs) {
    const id = input.dataset.part;
    input.disabled =
      (["barrier", "extension"].includes(id) && !extension) ||
      (id === "rafts" && !sargassum && (!canShowRafts() || water !== 1));
    input.checked = !input.disabled && !layers.hidden.has(id);
  }
  el("layers").classList.toggle(
    "filtered",
    layers.solo ||
      layers.hidden.size !== optional.length ||
      optional.some((id) => !layers.hidden.has(id)),
  );
}
function layerPanel(open) {
  el("layers-panel").hidden = !open;
  el("layers").setAttribute("aria-expanded", String(open));
  if (open) syncLayers();
}

function bindLayers() {
  el("layers").onclick = () => layerPanel(el("layers-panel").hidden);
  el("close-layers").onclick = () => {
    layerPanel(false);
    el("layers").focus();
  };
  document.addEventListener("keydown", (e) => {
    if (
      e.key === "Escape" &&
      !document.querySelector("dialog[open]") &&
      !el("layers-panel").hidden
    )
      el("close-layers").click();
  });
  function apply() {
    syncLayers();
    if (!busy) {
      pose();
      paint();
    }
  }
  el("layer-checks").onchange = (e) => {
    const { id, checked, dataset, value } = e.target;
    if (dataset.limit) {
      limits[dataset.limit] = value > 0 ? 1000 * value : null;
      updateLoadAlerts();
      plot();
    } else if (id === "loads") {
      colourLoads(checked);
      customLoad = true;
      plot();
    } else if (id === "solo") layers.solo = checked;
    else if (id === "colored") {
      layers.colored = checked;
      customColor = true;
    } else if (id === "surface-water") {
      water = checked ? 1 : 2;
      customWater = true;
    } else if (id === "level") levelled = checked;
    else if (checked) layers.hidden.delete(dataset.part);
    else layers.hidden.add(dataset.part);
    apply();
  };
  el("restore").onclick = () => {
    layers.hidden = new Set(optional);
    levelled = !run.route;
    layers.solo = false;
    customWater = false;
    water = 1;
    apply();
  };
}
function bind() {
  bindBreakers();
  bindLayers();
  bindStills();
  bindProbe();
  bindDrift();
  bindFlow();
  bindExtension();
  const groups = new Map();
  for (const [id, { title, group }] of Object.entries(catalog)) {
    if (!groups.has(group)) {
      const g = document.createElement("optgroup");
      g.label = group;
      groups.set(group, g);
      el("case").append(g);
    }
    groups.get(group).append(new Option(title, id));
  }
  el("case").onchange = (e) => {
    changeMode("manual");
    pickCase(e.target.value);
  };
  function switchRouteVariant(mode, h) {
    const targetId = tensionWaveCases[mode]?.[h];
    if (!targetId || !Object.hasOwn(catalog, targetId) || targetId === preset)
      return;
    if (run?.route && camera && controls)
      keepCamera = {
        pos: camera.position.clone(),
        target: controls.target.clone(),
        water,
        labels,
        playing,
      };
    pickCase(targetId);
  }
  if (el("wave-height"))
    el("wave-height").onchange = (e) => {
      const mode = el("tension-mode")?.value || "optimized";
      const height = e.target.value;
      changeMode(height ? "manual" : "auto");
      if (!height || tensionWaveCases[mode]?.[height]===preset) {
        syncWaveMenu();
        paint();
      } else switchRouteVariant(mode, height);
    };
  if (el("tension-mode"))
    el("tension-mode").onchange = (e) => {
      const h = catalog[preset]?.height ?? "2";
      switchRouteVariant(e.target.value, h);
    };
  syncWaveMenu();
  el("station").onchange = (e) => {
    if (busy) return;
    chosen = e.target.value;
    loadSeries();
    anchor = null;
    const keep = labels;
    setView(view, false);
    labels = keep;
    show(index);
  };
  for (const btn of byView)
    btn.onclick = () => {
      if (!busy) setView(btn.dataset.view);
    };

  el("labels").onclick = () => {
    labels = !labels;
    paint();
  };
  el("water").onclick = () => {
    water = (water + 1) % 3;
    customWater = true;
    syncLayers();
    paint();
  };
  el("time").oninput = (e) => jump(+e.target.value);
  el("peak").onclick = () => jump(peak);
  el("goto").onclick = inspectEvent;
  for (const btn of document.querySelectorAll("[data-metric]"))
    btn.onclick = () => {
      if (!busy) selectedMetric(btn.dataset.metric);
    };
  el("next").onclick = () => jump(index + 1);
  el("prev").onclick = () => jump(index - 1);
  el("play").onclick = () => play(!playing);
  el("slower").onclick = () => {
    speed = speedModes[(speedModes.indexOf(speed) + 1) % speedModes.length];
    el("slower").textContent = speed + "×";
    play(playing);
  };
  el("help").onclick = () => {
    play(false);
    el("about").showModal();
  };
  el("expand").hidden = !document.fullscreenEnabled;
  el("expand").onclick = async () => {
    if (document.fullscreenElement) await document.exitFullscreen();
    else await el("app").requestFullscreen();
  };
  el("share").onclick = async () => {
    if (busy) return;
    play(false);
    const href = viewLink();
    try {
      await navigator.clipboard.writeText(href);
      el("share").querySelector("span").textContent = "Copied";
      setTimeout(
        () => (el("share").querySelector("span").textContent = "Share view"),
        1600,
      );
    } catch {
      el("copy").value = href;
      el("link-dialog").showModal();
      el("copy").select();
    }
  };
  document.addEventListener("keydown", (e) => {
    if (
      e.defaultPrevented ||
      e.shiftKey ||
      e.altKey ||
      e.ctrlKey ||
      e.metaKey ||
      e.target.matches("input,select,button") ||
      document.querySelector("dialog[open]")
    )
      return;
    if (e.code === "Space") {
      e.preventDefault();
      play(!playing);
    } else if (e.code === "ArrowLeft" || e.code === "ArrowRight") {
      e.preventDefault();
      jump(index + (e.code === "ArrowLeft" ? -1 : 1));
    }
  });
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) { stopHours(); play(false); }
  });
}
try {
  bind();
  const id = Object.hasOwn(catalog, query.get("case"))
    ? query.get("case")
    : Object.hasOwn(catalog, "route-case1-h1")
      ? "route-case1-h1"
      : "case1";
  el("loading").querySelector("a").href = fallbackLink(id);
  look();
  pickCase(id);
} catch (err) {
  console.error(err);
  errorMessage(
    "Three.js needs WebGL 2. You can still inspect the same saved motion in the Canvas replay.",
  );
}
