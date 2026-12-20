/* global THREE, createAssembly, loadBlenderModel, ocean */
"use strict";
const el = (id) => document.getElementById(id);
const catalog = JSON.parse(el("catalog").textContent);
const byView = [...document.querySelectorAll("[data-view]")];
const canvas = el("viewport");
const query = new URLSearchParams(location.search);
const layerInputs = [...document.querySelectorAll("[data-part]")];
const hiddenAtStart = (query.get("hide") || "").split(",");
const layers = {
  hidden: new Set(
    layerInputs
      .map((o) => o.dataset.part)
      .filter((id) => hiddenAtStart.includes(id)),
  ),
  solo: query.get("solo") === "1",
  colored: query.has("colored")
    ? query.get("colored") === "1"
    : query.get("view") !== "surface",
};
let customColor = query.has("colored");
let customWater = query.has("water");
const clamp = (a, lo, hi) => Math.max(lo, Math.min(a, hi));
const kN = (f) => (f / 1000).toFixed(2);
let scene,
  renderer,
  camera,
  controls,
  assembly,
  blender,
  sea,
  floor,
  run,
  preset,
  frame,
  anchor;
let view = "rig",
  water = 0,
  chosen = "O3",
  labels = true,
  initializing = true,
  busy = true;
let index = 0,
  peak = 0,
  playing = false,
  speed = 1,
  playStart = 0,
  startFrame = 0;
const waterNames = ["Cutaway", "Water on", "Water off"];
const speedModes = [1, 0.5, 0.25, 2];
const positions = {
  rig: [-3.55, 1.15, 1.85],
  surface: [-1.95, 3.8, 3.15],
  dive: [-2.25, -0.82, 1.85],
  reach: [-28, 62, 79],
};
const point = ([x, y, z]) => new THREE.Vector3(x, z, -y);
const clock = (s) => s.toFixed(2) + " s";
const current = () => frame.lines.find((l) => l.id === chosen);
const metrics = {
  upper: ["bridle_upper_N", "Upper bridle"],
  lower: ["bridle_lower_N", "Lower bridle"],
  anchor: ["anchor_N", "Anchor pull"],
  rope: ["tension_N", "Rope tension"],
};
let metric = "rope",
  eventPoint = null,
  measuring = false;
const selection = () =>
  run.frames.map(
    (f) => f.lines.find((l) => l.id === chosen)[metrics[metric][0]],
  );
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
function findEvent() {
  const e = run.crossing;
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
function eventControls() {
  eventPoint = findEvent();
  el("event").hidden = !eventPoint;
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
    setView("rig");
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
  const { top, bottom } = clearFrame();
  function projected() {
    camera.updateMatrixWorld();
    return [leg.bridle_upper[1], leg.bridle_lower[1]]
      .map((p) => ((1 - point(p).project(camera).y) * canvas.clientHeight) / 2)
      .sort((a, b) => a - b);
  }
  let [upper, lower] = projected();
  if (upper >= top && lower <= bottom) return;
  const scale = (bottom - top) / (lower - upper);
  if (scale < 1) {
    controls.dollyOut(Math.max(0.1, scale));
    [upper, lower] = projected();
  }
  controls.pan(0, (top + bottom - upper - lower) / 2);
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
  for (const x of [0, 100])
    for (const z of [-22, 22])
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
    powerPreference: "high-performance",
  });
  renderer.setPixelRatio(Math.min(1.65, window.devicePixelRatio || 1));
  renderer.outputColorSpace = T.SRGBColorSpace;
  renderer.toneMapping = T.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.02;
  camera = new T.PerspectiveCamera(38, 1, 0.025, 560);
  controls = new T.OrbitControls(camera, canvas);
  controls.minDistance = 0.32;
  controls.maxDistance = 198;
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
  const sky = new T.Mesh(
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
  const floorMaterial = new T.ShaderMaterial({
    side: T.DoubleSide,
    vertexShader: `varying vec3 v;void main(){vec4 w=modelMatrix*vec4(position,1.);v=w.xyz;gl_Position=projectionMatrix*viewMatrix*w;}`,
    fragmentShader: `varying vec3 v;
   float hash(vec2 a){vec3 p=fract(a.xyx*vec3(.1031,.103,.0973));p+=dot(p,p.yzx+33.33);return fract((p.x+p.y)*p.z);}
   float noise(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+1.),f.x),f.y);}
   void main(){
     vec2 q=v.xz;
     float r=length(cameraPosition-v);
     float a=noise(q*.45)*.52+noise(q*1.16)*.29+noise(q*4.1)*.14+noise(q*21.)*.05;
     float crest=abs(sin(a*22.+q.x*2.+1.1*sin(q.y*3.)));
     vec3 rock=mix(vec3(.015,.22,.215),vec3(.155,.51,.425),a);
     rock+=vec3(.03,.06,.04)*pow(1.-crest,2.)*(1.-smoothstep(12.,25.,r));
     vec3 color=mix(rock,vec3(.005,.119,.168),smoothstep(4.,23.,r));
     float sand=noise(q*.07)*.55+noise(q*.19)*.28+noise(q*.61)*.13+noise(q*.013)*.04;
     vec3 bed=mix(vec3(.013,.15,.21),vec3(.073,.42,.43),smoothstep(.1,.93,sand));
     color=mix(color,bed,smoothstep(30.,145.,r));
     gl_FragColor=vec4(color,1.);
     #include <tonemapping_fragment>
     #include <colorspace_fragment>
   }`,
  });
  floor = new T.Mesh(new T.PlaneGeometry(1500, 1500), floorMaterial);
  floor.rotation.x = -Math.PI / 2;
  floor.position.set(50, -7.12, 0);
  scene.add(floor);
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
  if (view === "reach") return new THREE.Vector3(50, -2, 0);
  if (view === "dive")
    return point(leg.bridle_lower[1])
      .lerp(point(leg.bridle_lower[0]), 0.32)
      .add(new THREE.Vector3(0, 0.27, 0));
  const target = point(leg.bridle_lower[0]).lerp(
    point(leg.bridle_upper[0]),
    0.5,
  );
  if (view === "surface") target.y += 0.19;
  if (leg.id !== "O3" && leg.id !== "I1")
    target.lerp(point(leg.buoy_center), 0.4);
  return target;
}
function setView(next, resetWater = true, measure = false) {
  measuring = Boolean(measure && eventPoint?.dip);
  view = next;
  anchor = focus();
  if (resetWater && (!customWater || measure))
    water = view === "rig" ? 0 : view === "reach" ? 2 : 1;
  if (!customColor) layers.colored = view !== "surface";
  assembly.update(frame, chosen, layers);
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
  if (chosen === "I1" && view === "dive") offset.z *= -1;
  if (current().bridle_upper[0][0] > 80 && view !== "reach") offset.x *= -1;
  if (view !== "reach") offset.multiplyScalar(Math.max(1, 1.27 / aspect));
  controls.maxDistance = Math.max(195, offset.length() * 1.15);
  camera.position.copy(target).add(offset);
  controls.target.copy(target);
  camera.far = Math.max(500, offset.length() * 3.5);
  camera.updateProjectionMatrix();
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
    controls.maxDistance = Math.max(195, offset.length() * 1.15);
    camera.far = Math.max(500, offset.length() * 3.5);
    camera.position.copy(controls.target).add(offset);
  }
  camera.updateProjectionMatrix();
  if (run && !busy) {
    controls.update();
    paint();
    plot();
  }
}
function paint() {
  if (!renderer || !run || !frame || !sea || busy) return;
  const leg = current();
  sea.update(frame.t_s, water, point(leg.bridle_lower[0]));
  floor.visible = !layers.hidden.has("bed");
  assembly.rafts(
    frame,
    sea,
    water === 1 && canShowRafts() && !layers.hidden.has("rafts"),
  );
  scene.fog.density = view === "reach" ? 0.0025 : 0.012;
  renderer.render(scene, camera);
  el("water").querySelector("span").textContent = waterNames[water];
  el("water").setAttribute(
    "aria-label",
    waterNames[water] + " · Change water display",
  );
  el("labels").setAttribute("aria-pressed", String(labels));
  el("labels").title =
    view === "reach" ? "Label moorings" : "Label buoy fittings";
  el("labels").setAttribute("aria-label", el("labels").title);
  const legend = el("anchors");
  legend.hidden = !labels || view !== "reach" || layers.hidden.has("anchors");
  if (!legend.hidden)
    frame.lines.forEach((l, i) => {
      const p = point(l.nodes[0]).project(camera);
      const btn = legend.children[i];
      btn.style.left = (1 + p.x) * 50 + "%";
      btn.style.top = (1 - p.y) * 50 + "%";
      btn.setAttribute("aria-pressed", String(l.id === chosen));
      btn.hidden =
        (layers.solo && l.id !== chosen) ||
        Math.abs(p.x) > 0.95 ||
        Math.abs(p.y) > 0.93 ||
        p.z > 1;
    });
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
  pins.hidden =
    !labels || view === "reach" || measuring || layers.hidden.has("hardware");
  if (!pins.hidden) {
    const base = point(leg.bridle_upper[0]).project(camera);
    let lastY = -Infinity;
    for (const [id, p] of [
      ["top-pin", leg.bridle_upper[1]],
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
let series = [],
  high = 0;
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
  const x = (i) => 3 + ((width - 6) * i) / (series.length - 1);
  const y = (i) => height - 4 - ((height - 9) * series[i]) / Math.max(high, 1);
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
function show(i) {
  index = clamp(i, 0, run.frames.length - 1);
  frame = run.frames[index];
  assembly.update(frame, chosen, layers);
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
  el("upper").textContent = kN(leg.bridle_upper_N);
  el("lower").textContent = kN(leg.bridle_lower_N);
  el("anchor").textContent = kN(leg.anchor_N);
  el("rope").textContent = kN(leg.tension_N);
  el("timeText").textContent = kN(series[index]) + " kN";
  if (!busy) {
    controls.update();
    paint();
    plot();
  }
}
let timer = 0;
function tick(t) {
  if (!playing || busy) return;
  const next =
    (startFrame + Math.floor(((t - playStart) * speed * run.fps) / 1000)) %
    (run.frames.length - 1);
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
    playStart = performance.now();
    startFrame = index;
    timer = requestAnimationFrame(tick);
  }
}
function jump(i) {
  if (!run || busy) return;
  play(false);
  show(i);
}
function fallbackLink(id) {
  if (id === "swan-d-rig") return "barrier.html#t=6";
  const pair = /^(.*)-(below|above)$/.exec(id);
  return pair
    ? "crossings/" + pair[1] + ".html#" + pair[2]
    : "replay.html#" + id;
}
function pickCase(id) {
  if (!Object.hasOwn(catalog, id)) return;
  preset = id;
  const fallback =
    id === "swan-d-rig"
      ? "Play the cutaway in the film"
      : "Open the Canvas replay";
  el("loading").querySelector("a").textContent = fallback + " ↗";
  el("canvas-link").textContent = fallback;
  el("case").value = id;
  el("canvas-link").href = el("loading").querySelector("a").href =
    fallbackLink(id);
  busy = true;
  play(false);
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
async function acceptBarrierCase(id, data) {
  if (id !== preset) return;
  try {
    const binary = Uint8Array.from(atob(data), (c) => c.charCodeAt(0));
    const stream = new Blob([binary])
      .stream()
      .pipeThrough(new DecompressionStream("deflate"));
    const [next, model] = await Promise.all([
      new Response(stream).json(),
      (blender ??= loadBlenderModel()),
    ]);
    if (id !== preset) return;
    if (!next.assumptions?.bridle || !next.frames?.[0]?.lines[0]?.bridle_upper)
      throw new Error("This run has no bridle geometry.");
    assembly?.dispose();
    sea?.dispose();
    sea = null;
    run = next;
    floor.position.y = -run.depth_m - 0.045;
    el("station").replaceChildren();
    frame = run.frames[0];
    const ids = frame.lines.map((l) => l.id);
    const suggested =
      (initializing && query.get("leg")) || run.peak_240hz_line || chosen;
    chosen = ids.includes(suggested)
      ? suggested
      : ids.includes("O3")
        ? "O3"
        : ids[0];
    for (const l of frame.lines) {
      const name =
        l.id +
        " · " +
        (l.id.startsWith("I") ? "Inshore" : "Offshore") +
        " " +
        l.bridle_upper[0][0] +
        " m";
      el("station").add(new Option(name, l.id));
    }
    el("station").value = chosen;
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
    el("weather").textContent =
      describe +
      "  ·  " +
      +run.current_mps.toFixed(3) +
      " m/s current  ·  " +
      Math.round(100 * run.blocked_fraction) +
      "% blocked";
    assembly = createAssembly(scene, run, model);
    anchor = null;
    measuring = false;
    eventControls();
    anchorNames();
    const q = initializing ? query : new URLSearchParams();
    index = 0;
    selectedMetric(
      Object.hasOwn(metrics, q.get("metric")) ? q.get("metric") : metric,
    );
    const asked = Number(q.get("frame"));
    const hero =
      id === "case1"
        ? 89
        : run.peak_240hz_line
          ? Math.round((run.peak_240hz_time_s - run.excerpt_start_s) * run.fps)
          : peak;
    show(q.has("frame") && Number.isInteger(asked) ? asked : hero);
    // Size the camera after the weather row and event controls finish layout.
    resize();
    setView(
      Object.hasOwn(positions, q.get("view")) ? q.get("view") : view,
      true,
      q.get("measure") === "1",
    );
    if (q.has("water") && waterNames[+q.get("water")]) water = +q.get("water");
    if (q.has("labels")) labels = q.get("labels") === "1";
    const state = (q.get("camera") || "").split(",").map(Number);
    if (
      state.length === 6 &&
      state.every((n) => Number.isFinite(n) && Math.abs(n) < 500)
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
        !q.has("frame") &&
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
        "Blender Cycles · Natural line colours. Labels and illustrative bed fittings are omitted.";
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
  return Boolean(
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
  for (const input of layerInputs) {
    const id = input.dataset.part;
    input.disabled = id === "rafts" && (!canShowRafts() || water !== 1);
    input.checked = !input.disabled && !layers.hidden.has(id);
  }
  el("layers").classList.toggle(
    "filtered",
    layers.hidden.size > 0 || layers.solo,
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
      assembly.update(frame, chosen, layers);
      paint();
    }
  }
  el("layer-checks").onchange = (e) => {
    const { id, checked, dataset } = e.target;
    if (id === "solo") layers.solo = checked;
    else if (id === "colored") {
      layers.colored = checked;
      customColor = true;
    } else if (id === "surface-water") {
      water = checked ? 1 : 2;
      customWater = true;
    } else if (checked) layers.hidden.delete(dataset.part);
    else layers.hidden.add(dataset.part);
    apply();
  };
  el("restore").onclick = () => {
    layers.hidden.clear();
    layers.solo = false;
    customWater = false;
    water = 1;
    apply();
  };
}
function bind() {
  bindLayers();
  bindStills();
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
  el("case").onchange = (e) => pickCase(e.target.value);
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
    if (document.hidden) play(false);
  });
}
try {
  bind();
  const id = Object.hasOwn(catalog, query.get("case"))
    ? query.get("case")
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
