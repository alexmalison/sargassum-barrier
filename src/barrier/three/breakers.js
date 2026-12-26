// Wave breaking is a local probability. Component warnings compare independent
// 240 Hz scenario peaks with the configured reference forces, never with kW/m.
"use strict";

const waveBands = ["Below threshold", "Occasional", "Frequent"];
const waveInk = ["#81adba", "#ffe062", "#ff902f"];

// Group adjacent 10 m bins of the same class, always splitting at the hinge.
// Use every solver station, including the last tip. Keep the worst station's
// local values together, rather than mixing a depth and a power from two cells.
function breakingZones(flow, posts, main, step) {
  const { x0, y0, nx, ny, over, depth, power, hrms } = flow;
  const zones = [];
  for (const [begin, end] of [[0, main - 1], [main - 1, posts.length - 1]]) {
    const ext = begin > 0;
    const stride = Math.round(flow.step / step);
    for (let i = begin; i < end; i += stride) {
      const next = Math.min(i + stride, end);
      const last = next === end ? end : next - 1;
      let share = 0, cell, at;
      for (let j = i; j <= last; j++) {
        const [x, y] = posts[j];
        const col = Math.floor((x - x0) / flow.step), row = Math.floor((y - y0) / flow.step);
        if (col < 0 || col >= nx || row < 0 || row >= ny) continue;
        const n = row * nx + col;
        if (depth[n] > 0 && over[n] > share) {
          share = over[n];
          cell = n;
          at = (j - begin) * step;
        }
      }
      if (share < 0.001) continue;
      const band = share >= Math.fround(0.01) ? 2 : 1;
      const start = (i - begin) * step;
      let z = zones.at(-1);
      if (!z || z.ext !== ext || z.end !== start || z.band !== band) {
        z = { ext, band, start, share: 0 };
        zones.push(z);
      }
      z.end = (next - begin) * step;
      if (share > z.share) Object.assign(z, {
        at, share, depth: depth[cell], height: Math.SQRT2 * hrms[cell], power: power[cell],
      });
    }
  }
  return zones.sort((a, b) => b.share - a.share);
}

function comparisonAlerts(scenario, legs, refs, main, step) {
  const alerts = [];
  if (!scenario || scenario.error) return alerts;
  const compare = (metric, name, force, limit, node, id) => {
    if (!(limit > 0 && force >= limit)) return;
    const ext = node > main - 1;
    const at = (node - (ext ? main - 1 : 0)) * step;
    alerts.push({ metric, name, force, limit, ext, at, id });
  };
  const p = scenario.byLeg;
  legs.forEach(({ node, id }, i) => {
    compare("anchor", "Anchor at bed", p.anchor_N[i], refs.anchor, node, id);
    compare("rope", "Rope at eye", p.tension_N[i], refs.rope, node, id);
    compare("upper", "Upper bridle", p.bridle_upper_N[i], refs.tie, node, id);
    compare("lower", "Lower bridle", p.bridle_lower_N[i], refs.tie, node, id);
  });
  compare("net", "Combined net", scenario.net, refs.net, scenario.peakSpan + 0.5);
  return alerts.sort((a, b) => b.force / b.limit - a.force / a.limit);
}

let waveZones = [], loadAlerts = [], markedZone = null;
const zoneName = (z) => z.ext ? "Extension" : "Main";
const zoneDistance = (z) => zoneName(z) + " · " + z.start + "–" + z.end + " m";
const zoneLine = (z) => z.ext ? frame.route.arm : frame.route.boom;
function nearbyLegs(z) {
  const legs = run.route.legs.filter(l => (l.part === "extension") === z.ext);
  const distance = l => Math.abs((z.ext ? l.station_m : l.chainage_m) - z.at);
  const nearest = Math.min(...legs.map(distance));
  return legs.filter(l => distance(l) === nearest).map(l => l.id);
}

function updateBreakers() {
  const flow = bay.flow(), { barrier, on, angle } = conditions();
  const live = extension.result();
  waveZones = barrier ? breakingZones(flow, extension.layout(on ? angle : null).posts,
    live.main, savedMoorings.step_m) : [];
  markedZone = null;
  const level = waveZones[0]?.band || 0;
  const button = el("wave-power");
  button.dataset.band = level;
  button.textContent = kilowatts(flow.barrier.power) + " kW/m" + (level ? " · " + waveBands[level] : "");
  button.title = "Main barrier average power. Open wave breaking and component comparisons.";
  button.setAttribute("aria-label", button.textContent + ". Show wave breaking zones and component comparisons");
  updateLoadAlerts();
}

function updateLoadAlerts() {
  const live = extension?.result();
  loadAlerts = live && !layers.hidden.has("barrier")
    ? comparisonAlerts(live.scenario, live.legs, limits, live.main, savedMoorings.step_m) : [];
  el("load-alert").hidden = !loadAlerts.length;
  el("load-alert").textContent = "Load ≥ ref · " + loadAlerts.length;
  el("load-alert").title = "Component peaks at or above comparison loads";
}

// A screen-space overlay stays legible at bay scale. Project the moving posts
// after the camera has rendered. Positions are in metres along each part.
function drawBreakers() {
  const layer = el("breaker-map");
  const visible = extension && wide() && loadsReady() && !layers.hidden.has("barrier") &&
    (loadAlerts.length || (waveZones.length && el("show-breakers").checked));
  layer.hidden = !visible;
  if (!visible) return;
  const w = canvas.clientWidth, h = canvas.clientHeight, dpr = renderer.getPixelRatio();
  if (layer.width !== canvas.width || layer.height !== canvas.height) {
    layer.width = canvas.width;
    layer.height = canvas.height;
  }
  const ctx = layer.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w + 1, h + 1);
  const project = (line, m) => {
    const p = point(line[Math.round(m)]).project(camera);
    return p.z < -1 || p.z > 1 ? null : [(1 + p.x) * w / 2, (1 - p.y) * h / 2];
  };
  const dot = (z, color, radius) => {
    const pos = project(zoneLine(z), z.at);
    if (!pos) return;
    ctx.beginPath();
    ctx.arc(...pos, radius, 0, 2 * Math.PI);
    ctx.fillStyle = color;
    ctx.fill();
    ctx.lineWidth = 1.5;
    ctx.strokeStyle = "#fff";
    ctx.stroke();
  };
  ctx.lineCap = ctx.lineJoin = "round";
  if (el("show-breakers").checked) {
    for (let i = waveZones.length - 1; i >= 0; i--) {
      const z = waveZones[i], line = zoneLine(z);
      ctx.beginPath();
      let connected = false;
      for (let m = z.start; m <= z.end; m += 2) {
        const pos = project(line, m);
        if (pos) connected ? ctx.lineTo(...pos) : ctx.moveTo(...pos);
        connected = Boolean(pos);
      }
      ctx.lineWidth = z === markedZone ? 9 : 6;
      ctx.strokeStyle = z === markedZone ? "white" : "#051e2dba";
      ctx.stroke();
      ctx.lineWidth = z === markedZone ? 6 : 3.5;
      ctx.strokeStyle = waveInk[z.band];
      ctx.stroke();
    }
    if (markedZone?.band) dot(markedZone, waveInk[markedZone.band], 5);
  }
  for (const a of loadAlerts) dot(a, "#ed273c", a === markedZone ? 7 : 4);
}

function inspectZone(z) {
  el("breaker-dialog").close();
  if (!loadsReady() || busy) return;
  if (z.band) el("show-breakers").checked = true;
  chosen = z.id || nearbyLegs(z)[0] || chosen;
  el("station").value = chosen;
  if (z.metric) selectedMetric(z.metric);
  else loadSeries();
  setView("bay");
  markedZone = z;
  labels = false;
  const target = point(zoneLine(z)[Math.round(z.at)]);
  const range = Math.max(65, Math.min(200, z.end - z.start || 0) * 1.15 / camera.aspect);
  controls.target.copy(target);
  camera.position.copy(target).add(new THREE.Vector3(0, range, 0.55 * range));
  controls.update();
  show(index);
  // Keep the selected point between the readings above and the navigation below.
  const bottom = el("navigation").offsetTop;
  const top = Math.max(...["extension", "end-tensions", "load-key"].map(id => {
    const item = el(id);
    return item.offsetTop + item.offsetHeight;
  }));
  controls.pan(0, (Math.min(top, bottom - 30) + bottom - canvas.clientHeight) / 2);
}

// A distance scale remains readable even if one end lies outside the 3D view.
function zoneStrips(on) {
  const strips = el("break-strips");
  strips.replaceChildren();
  for (const ext of on ? [false, true] : [false]) {
    const length = ext ? 200 : 750;
    const row = document.createElement("div");
    const bar = document.createElement("span");
    row.append(ext ? "Extension" : "Main", bar, length + " m");
    for (const z of waveZones.filter(z => z.ext === ext)) {
      const mark = document.createElement("i");
      mark.style.left = (100 * z.start / length) + "%";
      mark.style.width = (100 * (z.end - z.start) / length) + "%";
      mark.style.background = waveInk[z.band];
      bar.append(mark);
    }
    strips.append(row);
  }
}

function showBreakers(loadsFirst) {
  if (!extension || busy || !loadsReady()) return;
  const { barrier, on, angle } = conditions();
  const r = extension.result()?.scenario;
  const power = bay.flow().barrier.power;
  el("break-summary").textContent = kilowatts(power) + " kW/m · " +
    (barrier ? "main average" : "main alignment, barrier off") +
    (on ? " · extension " + signed(angle) : "");
  el("break-sea").textContent = bayHeight() + " m offshore · " + seaState.period +
    " s · water level " + (seaState.level > 0 ? "+" : "") + seaState.level + " m";
  const add = (list, z, heading, value, info) => {
    const button = document.createElement("button");
    button.style.setProperty("--ink", z.band ? waveInk[z.band] : "#ff6973");
    for (const [tag, text] of [["b", heading], ["strong", value], ["small", info]]) {
      const item = document.createElement(tag);
      item.textContent = text;
      button.append(item);
    }
    button.onclick = () => inspectZone(z);
    list.append(button);
  };
  const waves = el("break-zones"), alerts = el("break-loads");
  zoneStrips(on);
  el("break-strips").hidden = !barrier;
  waves.textContent = waveZones.length ? "" : barrier
    ? "Below 1 in 1,000 along all active sections." : "No barrier in the water.";
  for (const z of waveZones) {
    const odds = "1 in " + Math.round(1 / z.share);
    const count = 3600 * z.share / seaState.period;
    add(waves, z, zoneDistance(z), waveBands[z.band] + " · " + odds,
      "Near " + nearbyLegs(z).join(" / ") + " · " + z.depth.toFixed(1) + " m deep · " +
      z.height.toFixed(1) + " m waves · " + kilowatts(z.power) + " kW/m · ≈ " +
      count.toFixed(count < 10 ? 1 : 0) + " per hour");
  }
  alerts.textContent = loadAlerts.length ? "" : !barrier ? "No loads with barrier off." :
    r?.error ? "Unavailable. " + r.error :
    Object.values(limits).some(v => v > 0) ? "No configured comparison reached." : "No comparisons set.";
  for (const z of loadAlerts)
    add(alerts, z, z.name + (z.id ? " · " + z.id : ""), Math.round(100 * z.force / z.limit) + "% of reference",
      zoneName(z) + " · near " + Math.round(z.at) + " m · " + kN(z.force) + " kN peak vs " +
      kN(z.limit) + " kN reference");
  el("break-references").textContent = [["Anchor", "anchor"], ["Net", "net"], ["Rope", "rope"], ["Bridles", "tie"]]
    .map(([label, k]) => label + " " + (limits[k] ? kN(limits[k]) + " kN" : "unset")).join(" · ");
  const dialog = el("breaker-dialog");
  dialog.showModal();
  dialog.scrollTop = 0;
  if (loadsFirst) el("break-load-heading").scrollIntoView({ block: "start" });
}

function bindBreakers() {
  el("wave-power").onclick = () => showBreakers(false);
  el("load-alert").onclick = () => showBreakers(true);
  el("show-breakers").onchange = paint;
}
