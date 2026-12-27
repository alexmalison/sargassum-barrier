// Exercise the distributed page and WebGL controls with real browser input.
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { pathToFileURL } = require("node:url");
const { chromium } = require(
  process.env.PLAYWRIGHT_DRIVER || "playwright-core",
);

const url =
  pathToFileURL("reports/three.html").href +
  "?case=case1&frame=89&view=surface&leg=O3&drag=pan";
const pan = "button[data-drag=pan]";
const orbit = "button[data-drag=orbit]";
const delta = (a, b) => a.map((x, i) => x - b[i]);
const norm = (v) => Math.hypot(...v);

// Whole-barrier loads are worked out in the page after every change.
const ready = (page) => page.waitForFunction(() => !busy && loadsReady());
const peakRopes = (page) =>
  page.evaluate(() =>
    Object.fromEntries(
      frame.lines.map((l, i) => [
        l.id,
        Math.max(...run.frames.map((f) => f.lines[i].tension_N)),
      ]),
    ),
  );

async function open(page, link = url) {
  await page.goto(link);
  await page.waitForFunction(
    () =>
      document.getElementById("loading").hidden ||
      !document.querySelector("#loading a").hidden,
  );
  assert(
    await page.locator("#loading").isHidden(),
    await page.innerText("#loading"),
  );
  await ready(page);
}

async function pose(page) {
  return page.evaluate(() => ({
    eye: camera.position.toArray(),
    target: controls.target.toArray(),
    frame: document.getElementById("time").value,
    link: viewLink(),
  }));
}

function translated(a, b) {
  const move = delta(b.eye, a.eye);
  assert(norm(move) > 0.01, "The drag did not move the camera");
  assert(
    norm(delta(move, delta(b.target, a.target))) < 1e-6,
    "Panning rotated or zoomed the camera",
  );
  assert.equal(b.frame, a.frame, "Panning changed the selected sample");
}

async function desktop(page) {
  await open(page);
  const start = await pose(page);
  const r = await page.locator("#viewport").boundingBox();
  const drag = async () => {
    const x = r.x + r.width / 2,
      y = r.y + r.height / 2;
    await page.mouse.move(x, y);
    await page.mouse.down();
    await page.mouse.move(x + 60, y + 30, { steps: 2 });
    await page.mouse.up();
  };
  await drag();
  const moved = await pose(page);
  translated(start, moved);
  await open(page, moved.link);
  const shared = await pose(page);
  assert(norm(delta(shared.eye, moved.eye)) < 1e-5);
  assert(norm(delta(shared.target, moved.target)) < 1e-5);
  assert.equal(await page.getAttribute(pan, "aria-pressed"), "true");
  await page.keyboard.press("Shift+ArrowLeft");
  translated(shared, await pose(page));
  await page.click("#zoom-in");
  const close = await pose(page);
  assert(
    norm(delta(close.eye, close.target)) < norm(delta(start.eye, start.target)),
  );
  await page.click("#reset");
  assert(norm(delta(start.eye, (await pose(page)).eye)) < 1e-6);
  await page.click(orbit);
  await drag();
  const turned = await pose(page);
  assert(norm(delta(start.eye, turned.eye)) > 0.1);
  assert(norm(delta(start.target, turned.target)) < 1e-6);

  await page.click("#layers");
  await page.check("#solo");
  await page.uncheck("[data-part=buoys]");
  await page.click("#close-layers");
  const stripped = await pose(page);
  await open(page, stripped.link);
  assert(await page.isChecked("#solo"));
  assert(!(await page.isChecked("[data-part=buoys]")));
  assert(await page.isChecked("[data-part=hardware]"));
  console.log(
    "Verified Pan, Orbit, Zoom, Recenter, keyboard, layers and shared camera.",
  );
}

async function bay(page) {
  await page.click('[data-view="bay"]');
  await page.click("#layers");
  await page.check("[data-part=contours]");
  await page.uncheck("#level");
  await page.click("#close-layers");
  const r = await page.locator("#viewport").boundingBox();
  await page.mouse.click(r.x + r.width * 0.45, r.y + r.height * 0.5);
  const reading = await page.innerText("#probe");
  assert.match(reading, /m (deep|above the sea)/);
  assert.match(reading, /° N/);
  await open(page, (await pose(page)).link);
  assert.equal(
    await page.getAttribute('[data-view="bay"]', "aria-pressed"),
    "true",
  );
  assert(await page.isChecked("[data-part=contours]"));
  assert(!(await page.isChecked("[data-part=soundings]")));
  assert(!(await page.isChecked("#level")));
  const bed = () =>
    page.evaluate(() => [
      scenery.shown(50, 0),
      scenery.surveyed(50, 0),
      -run.depth_m - 0.045,
    ]);
  let [shown, surveyed, level] = await bed();
  assert.equal(shown, surveyed);
  // The 2025 survey puts the reach about 0.5 m below the model bed.
  assert(Math.abs(surveyed - level) < 1, "The reach left the surveyed depth");
  await page.click("#layers");
  await page.check("#level");
  [shown, , level] = await bed();
  assert(Math.abs(shown - level) < 1e-6);
  console.log("Verified the bay view, depth reading and levelled bed.");
}

// The net must show against the water, in the detailed section and the rest of the route.
async function net(page) {
  await open(page, url.replace("case=case1", "case=route-case1"));
  const gains = await page.evaluate(() => {
    const gl = renderer.getContext();
    const start = run.route.section_first_node;
    const boom = frame.route.boom;
    const out = [];
    for (const n of [start + 40, start - 12]) {
      const at = point(boom[n].map((v, i) => (v + boom[n + 1][i]) / 2));
      at.y += 0.35;
      for (const away of [6, 25]) {
        controls.target.copy(at);
        camera.position.copy(at).add(new THREE.Vector3(0, away * 0.5, away));
        controls.update();
        const light = () => {
          paint();
          const px = new Uint8Array(4 * 25);
          gl.readPixels(
            Math.round(gl.drawingBufferWidth / 2) - 2,
            Math.round(gl.drawingBufferHeight / 2) - 2,
            5, 5, gl.RGBA, gl.UNSIGNED_BYTE, px,
          );
          return px.reduce((sum, v, i) => sum + (i % 4 === 0 ? v / 25 : 0), 0);
        };
        const shown = light();
        layers.hidden.add("net");
        pose();
        const bare = light();
        layers.hidden.delete("net");
        pose();
        out.push(shown - bare);
      }
    }
    return out;
  });
  assert(
    gains.every((g) => g > 40),
    "The net fades into the water: " + gains.map(Math.round),
  );
  console.log("The net stands out from the water by", gains.map(Math.round));
}

// Sargassum drifts west, slides down the barrier and enters only by the north gap.
async function drift(page) {
  await page.click("[data-barrier=main]");
  await ready(page);
  const seen = await page.evaluate(() => {
    const boom = frame.route.boom;
    const north = boom.at(-1),
      south = boom[0];
    const { mats, locate } = sargassum;
    const speed = sargassum.speed(),
      cycle = sargassum.cycle();
    const live = (x) => {
      const u = ((x - south[0]) / (north[0] - south[0])) * (boom.length - 1);
      const i = Math.min(boom.length - 2, Math.floor(u));
      return boom[i][1] + (boom[i + 1][1] - boom[i][1]) * (u - i);
    };
    const out = { crossed: 0, entered: 0, held: 0, spilled: 0, wrong: 0 };
    for (const mat of mats) {
      let last = null,
        side = null,
        by = null;
      for (let t = 0; t < cycle; t += 40) {
        const at = locate({ ...mat, phase: 0 }, t, live);
        if (!at) break;
        // Down the barrier is towards smaller stations.
        // Behind the barrier the bay's own currents take over.
        const outside = last && at.y < 0 && last.y < 0;
        if (outside && at.x > last.x + 1e-6) out.wrong++;
        if (at.held) by = "held";
        if (at.x > south[0] && at.x < north[0]) {
          const now = at.y < live(at.x) ? "sea" : "bay";
          if (side === "sea" && now === "bay") out.crossed++;
          side = now;
        } else side = null; // round an end, from where the current may carry it in
        last = at;
      }
      if (by) out.held++;
      if (by && last.x < south[0]) out.spilled++;
      if (side === "bay") out.entered++;
    }
    const before = driftS;
    const clock = performance.now();
    for (let i = 0; i < 20; i++)
      sargassum.update(frame, i, { show: true, wet: true, centre: [50, 0] });
    out.ms = (performance.now() - clock) / 20;
    const [e, n] = [
      [-scenery.north.z, -scenery.north.x],
      [scenery.north.x, -scenery.north.z],
    ].map((axis) => {
      const v = driftVelocity(scenery.north);
      return v[0] * axis[0] + v[1] * axis[1];
    });
    return { ...out, speed, east: e, northward: n, before };
  });
  assert.equal(seen.crossed, 0, "Sargassum passed through the net");
  assert.equal(seen.wrong, 0, "Sargassum moved north");
  assert(seen.held > 500 && seen.entered > 100, JSON.stringify(seen));
  // 0.2 m/s to the south and 3% of an 8 m/s south-east wind.
  assert(Math.abs(seen.east + 0.17) < 0.01 && Math.abs(seen.northward + 0.03) < 0.01);
  assert(await page.isVisible("#drift"));
  const start = await page.evaluate(() => (play(true), driftS));
  // Real speed by default: the drift clock keeps pace with the wall clock.
  const pace = await page.evaluate(async () => {
    const wait = (ms) => new Promise((done) => setTimeout(done, ms));
    await wait(500);
    // A busy software renderer can miss the entire wall-clock window.
    // Sample distinct animation ticks even when a frame takes several seconds.
    await new Promise(requestAnimationFrame);
    const [a, t] = [driftS, lastTick];
    await wait(3000);
    await new Promise(requestAnimationFrame);
    return (driftS - a) / ((lastTick - t) / 1000);
  });
  assert(Math.abs(pace - 1) < 0.01, "Sargassum pace " + pace);
  const { slide, due } = await page.evaluate(() => {
    for (const mat of sargassum.mats) {
      const part = mat.path.parts.find(p => p.kind === "main" && Math.abs(p.speed) > 0.04 &&
        p.until - p.since > 10 && p.until < mat.path.end);
      if (!part) continue;
      const [a, b] = [1, 9].map(t => sargassum.locate({ ...mat, phase: 0 }, part.since + t));
      const { x0, x1 } = sargassum.survey();
      const cell = approach.grid[Math.floor(75 * ((a.x + b.x) / 2 - x0) / (x1 - x0))];
      return { slide: Math.abs(b.x - a.x) / 8,
        due: (Math.abs(cell.along) - seaState.grip * Math.abs(cell.press)) *
          (x1 - x0) / (75 * cell.length) };
    }
  });
  assert(due > 0.04 && Math.abs(slide / due - 1) < 1e-5, "Speed along the net " + slide + ", due " + due);
  console.log("Real-speed drift:", pace, "× clock,", slide, "m/s along the net");
  await page.click("#drift-rate");
  await page.click("#drift-rate");
  assert.match(await page.innerText("#drift-rate"), /60× faster/);
  assert.match(await page.evaluate(() => viewLink()), /drift=60/);
  await page.waitForFunction((from) => driftS > from + 60, start);
  await page.evaluate(() => play(false));
  await page.click("#layers");
  await page.uncheck("[data-part=rafts]");
  assert(await page.evaluate(() => !sargassum.mesh.visible));
  assert.equal(await page.innerText("#drift-toggle"), "Sargassum: off");
  assert(await page.isHidden("#drift-rate"));
  await page.click("#close-layers");
  const off = await page.evaluate(() => viewLink());
  await page.click("#drift-toggle");
  assert(await page.evaluate(() => sargassum.mesh.visible));
  assert(await page.isChecked("[data-part=rafts]"));
  await page.click("#drift-toggle");
  assert(await page.evaluate(() => !sargassum.mesh.visible));
  assert.match(off, /hide=[^&]*rafts/);
  await page.click("#drift-toggle");
  console.log("Sargassum follows the barrier and the north gap:", seen);
}

// The roses on the main screen set the direction by dragging and the speed by buttons.
async function roses(page) {
  const now = () => page.evaluate(() => ({ ...driftWeather, solvedKey }));
  const before = await now();
  const box = await page.locator("#current-rose svg").boundingBox();
  const [x, y] = [box.x + box.width / 2, box.y + box.height / 2];
  // Pull the arrow to the right of the screen.
  await page.mouse.move(x, y - 15);
  await page.mouse.down();
  await page.mouse.move(x + 15, y - 10, { steps: 3 });
  await page.mouse.move(x + 25, y, { steps: 3 });
  await page.mouse.up();
  assert(await page.isHidden("#flow-panel"), "Turning a rose opened the panel");
  await page.click('#wind-rose [data-nudge="1"]');
  await page.click('#current-rose [data-nudge="1"]');
  await page.click('#current-rose [data-nudge="1"]');
  await ready(page);
  const after = await now();
  assert(Math.abs(after.current_mps - before.current_mps - 0.2) < 1e-9 && after.wind_mps === before.wind_mps + 1);
  assert(after.current_to !== before.current_to && after.current_to % 5 === 0);
  assert.notEqual(after.solvedKey, before.solvedKey);
  const shown = await page.evaluate(() => {
    const a = el("current-rose").querySelector(".flow").getScreenCTM();
    return Math.atan2(-a.c, -a.d) * (180 / Math.PI);
  });
  assert(Math.abs(Math.abs(shown) - 90) < 3, "The arrow points " + shown);
  await page.evaluate(() => {
    Object.assign(driftWeather, usualWeather);
    paint();
  });
  await ready(page);
  console.log("The roses set the current and wind from the main screen.");
}

// The panels over the model stay clear of each other on common screens.
async function clearPanels(page) {
  await open(
    page,
    url.replace("case=case1", "case=route-case1").replace("surface", "bay"),
  );
  await ready(page);
  assert(await page.isVisible("#current-rose"));
  for (const [width, height] of [
    [390, 844],
    [390, 664],
    [375, 553],
    [320, 590],
    [844, 390],
    [568, 320],
    [900, 720],
    [1024, 780],
    [1220, 770],
    [1280, 640],
    [1440, 800],
  ]) {
    await page.setViewportSize({ width, height });
    const overlaps = () =>
      page.evaluate(() => {
      const boxes = [
        ...document.querySelectorAll(
          ".rose, #extension, .tools, .tabs, #navigation, #water-tools, #end-tensions, aside, footer",
        ),
      ]
        .filter((e) => e.checkVisibility())
        .map((e) => [e.id || e.className || e.tagName, e.getBoundingClientRect()]);
      return boxes.flatMap(([a, p], i) =>
        boxes
          .slice(i + 1)
          .filter(
            ([, q]) =>
              p.left < q.right - 1 &&
              q.left < p.right - 1 &&
              p.top < q.bottom - 1 &&
              q.top < p.bottom - 1,
          )
          .map(([b]) => a + " over " + b),
      );
    });
    // The loads box moves with the next drawn frame.
    let clashes = await overlaps();
    for (let i = 0; i < 40 && clashes.length; i++) {
      await page.waitForTimeout(250);
      clashes = await overlaps();
    }
    // On a computer the chosen mooring's label stays clear of the controls too.
    if (width > 840 && height > 620)
      await page.waitForFunction(() => {
        const tag = el("leg-tension").getBoundingClientRect();
        return ["current-rose", "extension", "wind-rose", "end-tensions"].every((id) => {
          const box = el(id).getBoundingClientRect();
          return (
            tag.left >= box.right ||
            tag.right <= box.left ||
            tag.top >= box.bottom ||
            tag.bottom <= box.top
          );
        });
      });
    assert.deepEqual(clashes, [], width + " × " + height);
  }
  await page.setViewportSize({ width: 390, height: 844 });
  console.log("The panels stay clear of each other.");
}

// The reader sets the current and wind. Mats follow them past either face of the net.
async function flow(page) {
  assert.match(await page.innerText("#current-rose"), /0\.00 m\/s\s+to S\b/);
  assert.match(await page.innerText("#wind-rose"), /8 m\/s\s+from SE/);
  assert.doesNotMatch(await page.evaluate(() => viewLink()), /[?&](wind|current)=/);
  await roses(page);
  await page.click("#wind-rose .face");
  assert(await page.isVisible("#flow-panel"));
  const usual = await page.innerText("#bay-share");
  const calm = await peakRopes(page);
  assert.match(await page.innerText("#held"), /m³ met the net: .* t\) on it now/);
  const slide = (values) =>
    page.evaluate((values) => {
      for (const [id, value] of Object.entries(values)) {
        el(id).value = value;
        el(id).dispatchEvent(new Event("input"));
      }
    }, values);
  // First with nothing escaping, so no mat may cross the net.
  await page.evaluate(() => (seaState.escape = 0));
  // A current out to sea with no wind to push them in brings no mats.
  await slide({ "wind-speed": 0, "current-speed": 0.2, "current-way": 100 });
  await ready(page);
  assert.equal(await page.innerText("#bay-share"), "None heads in");
  const seen = [];
  for (const [current, to, wind, from] of [
    [0.5, 0, 8, 135],
    [0.5, 90, 5, 270],
    [0.2, 180, 8, 180],
    [0, 0, 10, 20],
    [0.3, 200, 6, 60],
  ]) {
    await slide({
      "current-speed": current,
      "current-way": to,
      "wind-speed": wind,
      "wind-way": from,
    });
    await ready(page);
    seen.push(
      await page.evaluate(() => {
        const line = frame.route.boom;
        const [south, north] = [line[0], line.at(-1)];
        const at = (x) => {
          const u = ((x - south[0]) / (north[0] - south[0])) * (line.length - 1);
          const i = Math.max(0, Math.min(line.length - 2, Math.floor(u)));
          return line[i][1] + (line[i + 1][1] - line[i][1]) * (u - i);
        };
        const out = { crossed: 0, jumped: 0, held: 0, seen: 0 };
        const step = 6 / sargassum.speed();
        // Nothing in the bay moves faster than its quickest water and the wind together.
        const { u, v, pushX, pushY } = bay.flow();
        const quick = u.reduce((m, _, n) =>
          Math.max(m, Math.hypot(u[n] + pushX[n], v[n] + pushY[n])), 0);
        const far = 6 + step * (quick + 0.1 + 0.03 * driftWeather.wind_mps);
        for (const mat of sargassum.mats.filter((_, i) => i % 4 === 0)) {
          let last = null;
          for (let t = 0; t < sargassum.cycle(); t += step) {
            const p = sargassum.locate({ ...mat, phase: 0 }, t, at);
            if (!p) break;
            out.seen++;
            out.held += p.held;
            if (last) {
              if (Math.hypot(p.x - last.x, p.y - last.y) > far) out.jumped++;
              const inside = [p.x, last.x].every(
                (x) => x > south[0] + 8 && x < north[0] - 8,
              );
              if (inside && (p.y - at(p.x)) * (last.y - at(last.x)) < 0)
                out.crossed++;
            }
            last = p;
          }
        }
        return { ...out, share: el("bay-share").textContent };
      }),
    );
  }
  console.table(seen);
  for (const s of seen) {
    // A drift out to sea brings nothing at all.
    const some = s.seen > 0 || s.share === "None heads in";
    assert(s.crossed === 0 && s.jumped === 0 && some, JSON.stringify(s));
  }
  assert(seen.some((s) => s.held > 0));
  await currents(page);
  const link = await page.evaluate(() => viewLink());
  assert.match(link, /current=0\.3%2C200/);
  assert.match(link, /wind=6%2C60/);
  await stormy(page);
  await page.click("#usual-flow");
  await ready(page);
  const again = await peakRopes(page);
  for (const id of Object.keys(calm))
    assert(Math.abs(again[id] - calm[id]) < 50, "Reset changed the loads at " + id);
  assert.equal(await page.innerText("#bay-share"), usual);
  await piles(page, calm);
  await escapes(page);
  await influx(page);
  await page.click("#close-flow");
  assert(await page.isHidden("#flow-panel"));
}

// Exposure, the source of the crest estimate and stock between intervals.
async function field(page) {
  await open(page, wholeBay);
  await page.click("#wind-rose .face");
  await page.selectOption("#april-day", "4");
  await page.selectOption("#front-pattern", "april");
  await ready(page);
  assert.match(await page.innerText("#april-weather"), /0.7 m from 124°/);
  assert.match(await page.innerText("#scenario-peaks"), /Upper bridle/);
  const held = await page.evaluate(() => approach.balance.held);
  assert(held > 0);
  await page.click("#keep-stock");
  await ready(page);
  assert(Math.abs(await page.evaluate(() => approach.balance.initial) - held) < 0.05);
  assert.match(await page.evaluate(() => viewLink()), /april=4&rows=april&stock=/);
  await page.evaluate(() => {
    el("sea-level").value = seaSteps.level.steps.indexOf(0.15);
    el("sea-level").dispatchEvent(new Event("input"));
  });
  await ready(page);
  assert.equal(await page.textContent("#sea-level-now"), "+0.15 m");
  await page.selectOption("#north-reef", "chart");
  await ready(page);
  assert.match(await page.evaluate(() => viewLink()), /reef=chart/);
  assert(await page.evaluate(() => !seaState.inferredCrest && extension.result().scenario.net > 0));
  await page.click("#clear-stock");
  await ready(page);
  assert.equal(await page.evaluate(() => approach.balance.initial), 0);
  await page.click("#usual-flow");
  await ready(page);
  assert.equal(await page.inputValue("#north-reef"), "photo");
  console.log("Verified April forcing, held stock, level, crest and load comparison.");
}

// The current set is the one at the barrier. Behind it water comes in over the shallow ends
// and leaves through the deeper middle, and more waves break on the reefs than there.
async function currents(page) {
  await page.evaluate(() => {
    Object.assign(driftWeather, { current_mps: 0.2, current_to: 217, wind_mps: 4, wind_from: 85 });
    paint();
  });
  await ready(page);
  const seen = await page.evaluate(() => {
    const at = (x0, x1, y, pick) => {
      let sum = 0, n = 0;
      for (let x = x0; x <= x1; x += 10) (sum += pick(x, y)), n++;
      return sum / n;
    };
    const out = [0, 0, 0, 0];
    const white = (x, y) => (surf.read(out, x, y), out[2]);
    return {
      barrier: sargassum.current(50, 0),
      set: localFlow(scenery.north).current,
      south: at(-280, -200, 200, (x, y) => sargassum.current(x, y)[1]),
      middle: at(0, 80, 260, (x, y) => sargassum.current(x, y)[1]),
      north: at(380, 420, 250, (x, y) => sargassum.current(x, y)[1]),
      reefs: [[-300, -200, 130], [260, 420, 195]].map(([x0, x1, y0]) =>
        [0, 10, 20, 30].reduce((sum, y) => sum + at(x0, x1, y0 + y, white) / 4, 0)),
      deep: at(-40, 100, 260, white),
      arrows: scene.getObjectByName("Bay currents").visible,
      leak: bay.flow().leak,
    };
  });
  console.log("Bay currents:", seen);
  assert.deepEqual(seen.barrier, seen.set);
  assert(seen.south > 0.03 && seen.north > 0.03 && seen.middle < -0.03);
  assert(Math.min(...seen.reefs) > 2 * seen.deep);
  assert(seen.leak < 0.01);
  await page.evaluate(() => {
    Object.assign(driftWeather, { current_mps: 0.3, current_to: 200, wind_mps: 6, wind_from: 60 });
    paint();
  });
  await ready(page);
}

// Case 1's own conditions must bring back the loads that MoorDyn saved for it.
async function stormy(page) {
  await page.click("#storm-flow");
  assert.equal(await page.evaluate(() => conditions().on), false);
  await ready(page);
  const live = await peakRopes(page);
  const rows = readFileSync("data/derived/route/case1-legs.csv", "utf8")
    .trim()
    .split("\n")
    .map((row) => row.split(","));
  const column = rows[0].indexOf("tension_N");
  const errors = rows
    .slice(1)
    .map((row) => [row[0], Math.abs(live[row[0]] - Number(row[column]))])
    .sort((a, b) => b[1] - a[1]);
  assert.equal(errors.length, Object.keys(live).length);
  assert(errors[0][1] < 1500, "Live loads left MoorDyn at " + errors[0]);
  assert.match(await page.innerText("#weather"), /1\.50 m\/s .*net 20% blocked/);
  console.log("Live storm loads: worst rope", errors[0].join(" "), "N from MoorDyn");
}

// The reader enters the daily influx. With no barrier the drawn mats, at the weight the
// solver uses, would bring that much into the bay.
async function influx(page) {
  const read = () =>
    page.evaluate(() => {
      const kg = sargassum.mats
        .filter((mat) => mat.radius)
        .filter(
          (mat) => sargassum.follow(mat, sargassum.mats.indexOf(mat), null, null).entered,
        )
        .reduce((sum, mat) => sum + (Math.PI * mat.radius ** 2 * supply().weight) / 1.7, 0);
      return {
        entered: (kg / sargassum.cycle()) * (86400 / 300),
        mats: sargassum.mats.filter((mat) => mat.radius).length,
        met: extension.result().arrived_t,
        packed: sargassum.packed(),
        note: el("influx-note").textContent,
      };
    });
  const enter = async (volume) => {
    await page.fill("#sea-influx", String(volume));
    await page.press("#sea-influx", "Enter");
    await ready(page);
    return { volume, ...(await read()) };
  };
  // With a current along the net some weed slides off, so the band has room to grow.
  await page.evaluate(() => {
    Object.assign(driftWeather, { current_mps: 0.2, current_to: 180 });
    paint();
  });
  await ready(page);
  const rows = [];
  for (const volume of [0, 200, 1000, 2000, 10000]) rows.push(await enter(volume));
  console.table(rows);
  const [none, few, usual, twice, many] = rows;
  assert(none.mats === 0 && none.met === 0 && none.packed === 0);
  // The mats come in clusters, so they match the rate only roughly.
  for (const row of [few, usual, twice, many])
    assert(Math.abs(row.entered / row.volume - 1) < 0.15, JSON.stringify(row));
  // The sea looks the same at every influx, and the net does not.
  assert(few.mats === many.mats && few.packed < many.packed);
  assert(Math.abs(many.met / usual.met - 10) < 0.5);
  assert.match(await page.evaluate(() => viewLink()), /influx=10000/);
  // Another drift keeps the influx. One away from the bay brings none.
  const drift = async (values) => {
    await page.evaluate((v) => (Object.assign(driftWeather, v), paint()), values);
    await ready(page);
    return read();
  };
  await enter(1000);
  const faster = await drift({ current_mps: 0.5, current_to: 270 });
  assert(Math.abs(faster.entered / 1000 - 1) < 0.25, JSON.stringify(faster));
  const away = await drift({ current_mps: 0.5, current_to: 100, wind_mps: 0 });
  assert.match(away.note, /none into the bay/);
  await page.click("#usual-flow");
  await ready(page);
  assert.equal(await page.inputValue("#sea-influx"), "100");
}

// Above the limit mats go under the net, reach the bay and load the net no more.
async function escapes(page) {
  const rows = [];
  for (const [current, escape] of [[0.3, 0.35], [0.5, 0], [0.5, 0.35]]) {
    await page.evaluate(([current_mps, escape]) => {
      Object.assign(driftWeather, { current_mps, current_to: 305, wind_mps: 10, wind_from: 125 });
      Object.assign(seaState, { influx: 1000, escape });
      paint();
    }, [current, escape]);
    await ready(page);
    const pull = Object.values(await peakRopes(page)).reduce((a, b) => a + b, 0);
    rows.push({ current, escape, pull, ...(await page.evaluate(() => {
      const { arrived_t, held_t, off_t, under_t, past_t } = extension.result();
      return { met: arrived_t, rest: held_t + off_t + under_t + past_t, under: under_t,
        held: held_t, share: approach.share, ashore: approach.ashore, landed: approach.balance.beach / matWeight().loose_kg_m3 };
    })) });
  }
  console.table(rows);
  const [slow, never, fast] = rows;
  for (const row of rows) {
    assert(Math.abs(row.met - row.rest) < 1e-6 * (1 + row.met));
    assert(Math.abs(row.landed - 1000 * row.ashore) < 1);
  }
  assert(slow.under > 0 && slow.under < slow.met && never.under === 0 && never.share < 0.2);
  assert(never.share < slow.share && slow.share < fast.share);
  assert(fast.under > 0.99 * fast.met && fast.share > 0.95 && fast.held === 0);
  assert(fast.pull < never.pull);
  await page.click("#usual-flow");
  await ready(page);
}

// Sargassum that cannot slide off builds up, blocks the net and adds load.
async function piles(page, calm) {
  const set = (values) =>
    page.evaluate((values) => {
      Object.assign(driftWeather, { current_mps: 0.4, current_to: 305, wind_mps: 10,
        wind_from: 125 });
      Object.assign(seaState, values);
      paint();
    }, values);
  const state = () =>
    page.evaluate(() => {
      const r = extension.result();
      return {
        met: r.arrived_t,
        rest: r.held_t + r.off_t + r.under_t + r.past_t,
        held: r.held_t,
        packed: sargassum.packed(),
        blocked: Math.max(...r.blocked),
      };
    });
  const pull = async () =>
    Object.values(await peakRopes(page)).reduce((a, b) => a + b, 0);
  const results = [];
  for (const hours of [0, 3, 48]) {
    await set({ influx: 9000, hours, escape: 0 });
    await ready(page);
    results.push({ hours, pull: await pull(), ...(await state()) });
  }
  console.table(results);
  const [none, some, most] = results;
  assert(none.held === 0 && none.packed === 0);
  assert(some.held > 10 && most.held > some.held && most.packed > 1000);
  assert(some.pull > none.pull && most.pull > some.pull);
  for (const r of results) assert(Math.abs(r.met - r.rest) < 1e-6 * (1 + r.met));
  assert.match(await page.evaluate(() => viewLink()), /influx=9000&sea=1%2C48%2C0\.5%2C20/);
  // Longer waves break harder on the north reef, and leave the loads' own waves alone.
  const reef = () => page.evaluate(() => {
    const f = bay.flow(), n = Math.floor((215 - f.y0) / f.step) * f.nx + Math.floor((330 - f.x0) / f.step);
    const r = extension.result().scenario;
    return { white: f.white[n], period: run.assumptions.period_s, scenario: r.period, net: r.net };
  });
  const short = await reef();
  await page.evaluate(() => {
    el("sea-period").value = seaSteps.period.steps.indexOf(8);
    el("sea-period").dispatchEvent(new Event("input"));
  });
  await ready(page);
  const long = await reef();
  assert.equal(await page.textContent("#sea-period-now"), "8 s");
  assert(long.white > short.white + 0.02 && long.period === short.period);
  assert(long.scenario === 8 && long.net > 0 && short.net > 0 && short.net !== long.net);
  await page.click("#usual-flow");
  await ready(page);
  assert(Object.keys(calm).length === Object.keys(await peakRopes(page)).length);
}

// The extension turns with its moorings, changes the loads and keeps sargassum out.
async function extends200(page) {
  assert(await page.isVisible("[data-barrier=both][aria-pressed=true]"));
  const seen = await page.evaluate(async () => {
    const out = [];
    const wait = (ms) => new Promise((done) => setTimeout(done, ms));
    // Isolate geometric crossings from physical leakage in the reef current.
    seaState.escape = 0;
    for (const deg of [extension.least, -40, -25, -12, 0, 8, extension.most]) {
      el("extension-angle").value = deg;
      el("extension-angle").dispatchEvent(new Event("input"));
      while (!loadsReady()) await wait(20);
      const obstacle = extension.obstacle(deg, scenery.surveyed);
      const { end, dir, normal, length } = obstacle;
      // No mat may cross the extension between its hinge and its outer end.
      const place = (mat, t) => {
        const at = sargassum.locate({ ...mat, phase: 0 }, t);
        if (!at) return null;
        const p = [at.x - end[0], at.y - end[1]];
        return {
          s: p[0] * dir[0] + p[1] * dir[1],
          d: p[0] * normal[0] + p[1] * normal[1],
        };
      };
      const cuts = (last, now) => {
        if (!last || !now || last.d >= 0 || now.d <= 0) return false;
        const cut = last.s + ((now.s - last.s) * last.d) / (last.d - now.d);
        // Mats rounding the end may clip its last few centimetres between samples.
        return cut > 0.2 && cut < length - 0.2;
      };
      let crossed = 0;
      for (const mat of sargassum.mats.filter((_, i) => i % 3 === 0)) {
        let last = null;
        for (let t = 0; t < sargassum.cycle(); t += 40) {
          const now = place(mat, t);
          if (!now) break;
          // A 40 s chord can cut a corner that the mat goes round, so look closer.
          if (cuts(last, now))
            for (let u = t - 39; u <= t; u++)
              if (cuts(place(mat, u - 1), place(mat, u))) crossed++;
          last = now;
        }
      }
      const legs = run.route.legs.filter((l) => l.part === "extension");
      const lines = legs.map((l) => frame.lines.find((k) => k.id === l.id));
      const hinge = frame.route.boom.at(-1);
      const tip = lines.find((l) => l.id === "40").bridle_upper[0];
      const turn = Math.atan2(tip[1] - end[1], tip[0] - end[0]);
      const straight = Math.atan2(dir[1], dir[0]) + (deg * Math.PI) / 180;
      const beds = lines.map((l) => {
        const [x, y, z] = l.nodes[0];
        return scenery.surveyed(x, y) - z;
      });
      out.push({
        deg: extension.angle(), length,
        shown: ((straight - turn) * 180) / Math.PI,
        reach: Math.hypot(tip[0] - hinge[0], tip[1] - hinge[1]),
        crossed,
        share: sargassum.share(obstacle).share,
        legs: lines.length,
        bed: Math.max(...beds.map(Math.abs)),
        finite: lines.every((l) => l.tension_N >= 0 && l.anchor_N >= 0),
        end: Math.max(
          ...run.frames.map((f) => f.lines.find((l) => l.id === "32").tension_N),
        ),
      });
    }
    return out;
  });
  console.table(seen);
  for (const s of seen) {
    assert.equal(s.crossed, 0, "Sargassum crossed the extension at " + s.deg);
    assert(Math.abs(s.shown - s.deg) < 1.5, "Drawn at " + s.shown);
    // The net bows between its 25 m joints, which draws the outer end in a few metres.
    assert(Math.abs(s.reach - 200) < 5 && s.legs === 12 && s.finite);
    // Near the beach a buried anchor is taken to lie at least 1 m down.
    assert(s.bed < 1, "Extension anchors left the bed by " + s.bed);
  }
  assert(seen.every(s => s.length === 200 && s.share >= 0));
  assert(seen.slice(1).every(s => s.share < 0.05));
  assert(seen[0].share > 0, "The shallow end must not seal the gap to shore");
  await page.evaluate(() => { seaState.escape = usualSea.escape; paint(); });
  await ready(page);
  // An east wind finds the gap that opens as the extension swings out to sea.
  const gap = await page.evaluate(async () => {
    const wait = (ms) => new Promise((done) => setTimeout(done, ms));
    const usual = { ...driftWeather }, shares = [];
    Object.assign(driftWeather, { current_to: 217, wind_mps: 4, wind_from: 85 });
    paint();
    while (!loadsReady()) await wait(20);
    for (const deg of [-25, 0, extension.most])
      shares.push(sargassum.share(extension.obstacle(deg, scenery.surveyed)).share);
    Object.assign(driftWeather, usual);
    paint();
    while (!loadsReady()) await wait(20);
    return shares;
  });
  console.log("Shares in an east wind at −25°, 0° and +20°:", gap);
  assert(gap[0] < 0.05 && gap[1] > gap[0] + 0.05 && gap[2] > gap[1] + 0.05);
  assert(new Set(seen.map((s) => Math.round(s.end))).size > 4);
  assert.match(await page.evaluate(() => viewLink()), /ext=20/);
  // At the mapped angle the outer end stays in view at any window size.
  await page.evaluate(() => {
    el("extension-angle").value = -25;
    el("extension-angle").dispatchEvent(new Event("input"));
  });
  await ready(page);
  await page.selectOption("#station", "67");
  assert.match(await page.innerText("#leg-tension"), /67 · Ext\. inshore 200 m/);
  await page.click("[data-barrier=main]");
  await ready(page);
  const off = await page.evaluate(() => ({
    legs: frame.lines.length,
    chosen,
    share: el("bay-share").textContent,
    listed: el("station").options.length,
  }));
  assert(off.legs === 45 && off.listed === 45 && off.chosen === "32");
  assert.match(off.share, /^1\d% enters bay$/);
  assert(await page.isHidden("#extension-turn"));
  await page.click("[data-barrier=both]");
  await ready(page);
  assert.equal(await page.evaluate(() => frame.lines.length), 57);
  await gone(page);
}

// With the barrier out, some weed is still in transit and the rest is accounted for.
async function gone(page) {
  const read = () =>
    page.evaluate(() => ({
      drawn: [assembly.root, barrier.root, scene.getObjectByName("Extension")].map(
        (part) => part.visible,
      ),
      stranded: sargassum.stranded(),
      packed: sargassum.packed(),
      met: sargassum.mats.filter((mat) => mat.path.parts.some((p) => p.kind !== "free")).length,
      share: el("bay-share").textContent,
      landed: el("landed").textContent,
    }));
  const before = await read();
  await page.click("[data-barrier=none]");
  await ready(page);
  const none = await read();
  assert.deepEqual(none.drawn, [false, false, false]);
  assert(none.met === 0 && none.packed === 0 && none.stranded > 10 * before.stranded);
  assert.equal(none.share, "100% enters bay");
  const budget = await page.evaluate(() => {
    const { beach, afloat, rocks, outside, supplied } = approach.balance;
    return { volume: beach / matWeight().loose_kg_m3, afloat, supplied,
      error: beach + afloat + rocks + outside - supplied };
  });
  assert(budget.volume > 0 && budget.volume < 100 && budget.afloat > 0);
  assert(Math.abs(budget.error) < 1e-7 * budget.supplied);
  assert.equal(none.landed, "≈ " + Math.round(budget.volume) + " m³ lands in 24 h");
  for (const id of ["#end-tensions", "#leg-tension", "#station"])
    assert(await page.isHidden(id), id + " still shows with no barrier");
  assert(await page.isVisible("#bare-note"));
  assert(await page.isDisabled("[data-view=dive]"));
  assert.match(await page.evaluate(() => viewLink()), /hide=[^&]*barrier/);
  await page.click("[data-barrier=both]");
  await ready(page);
  // The count of drawn mats follows the net's last shape, so it may differ slightly.
  const { packed, ...back } = await read();
  assert(Math.abs(packed / before.packed - 1) < 0.02, packed + " mats came back");
  assert.deepEqual({ ...back, packed: before.packed }, before);
  assert(await page.isVisible("#end-tensions"));
  console.log("No barrier:", none);
}

async function whole(page) {
  await open(
    page,
    url.replace("case=case1", "case=route-case1").replace("surface", "bay") +
      "&current=0.2,180&wind=8,135&sea=1,24,0.5,20,0.35,5&ext=-25",
  );
  const state = await page.evaluate(() => {
    const leg = frame.lines.find((l) => l.id === "O3") || frame.lines[0];
    const [x, y, z] = leg.nodes[0];
    const first = run.route.section_first_node;
    return {
      drawn: Boolean(barrier),
      legs: run.route.legs.length,
      detailed: frame.lines.length,
      others: frame.route.lines.length,
      bed: scenery.shown(x, y) - z,
      seam: frame.boom[0].map((v, i) => v - frame.route.boom[first][i]),
    };
  });
  assert(state.drawn && state.legs === state.others + state.detailed);
  assert(
    !(await page.isChecked("#level")),
    "Whole-route legs need the surveyed bed",
  );
  assert(Math.abs(state.bed) < 0.3, "The section anchor left the drawn bed");
  assert(
    state.seam.every((v) => Math.abs(v) < 0.011),
    "The section left the route",
  );
  await page.click("#layers");
  await page.check("#loads");
  assert.match(
    await page.locator("#load-worst").textContent(),
    /^([A-Za-z0-9.]+ (leg|anchor) · \d+% of 58\.84 kN|Net ropes · \d+% of 156\.91 kN)$/,
  );
  await page.uncheck("#loads");
  await page.click("#close-layers");
  await extends200(page);
  await page.selectOption("#case", "case1");
  await page.waitForFunction(() => run.case === "case1" && !barrier);
  assert(await page.isChecked("#level"));
  console.log("Verified the whole-route case, its bed and the section seam.");
}

async function liveForecast(page) {
  const { feed } = require("./check_forecast.cjs");
  let failed = false, calls = 0, stationCalls = 0, age = 0;
  await page.route("https://raw.githubusercontent.com/**/fortuna-wind/wind.json*", route => {
    stationCalls++;
    return route.fulfill({
      headers: {"access-control-allow-origin":"*"},
      json: {observed_ms:Date.now()-age, speed_mps:2.51, from_deg:128, gust_mps:4.3},
    });
  });
  await page.route("https://*.open-meteo.com/**", route => {
    calls++;
    return route.fulfill({
      headers: {"access-control-allow-origin":"*"},
      status: failed ? 503 : 200,
      json: failed ? {} : feed(route.request().url(), Date.now()),
    });
  });
  const base = url.split("?")[0]+"?view=bay&ext=-25";
  await open(page,base);
  assert.equal(calls,0);
  assert.equal(stationCalls,0);
  await page.click("#flow-open");
  await page.selectOption("#wave-mode","live");
  await page.waitForFunction(()=>estimate?.observed && el("flow-open").textContent==="Live");
  await ready(page);
  assert.equal(stationCalls,1);
  assert.match(await page.innerText("#wind-source"),/HMB Fortuna/);
  assert.deepEqual(await page.evaluate(()=>[driftWeather.wind_mps,driftWeather.wind_from,
    estimate.gust,bayHeight()]),[2.51,128,4.3,1.2]);
  await page.click("#wind-compare");
  await ready(page);
  assert.match(await page.evaluate(()=>viewLink()),/modelWind=1/);
  assert.deepEqual(await page.evaluate(()=>[bayHeight(),driftWeather.wind_mps,
    driftWeather.current_to,seaState.level,seaState.period]),[1.2,7,27,0.08,7]);
  await page.click("#wind-compare");
  await ready(page);
  assert.equal(await page.evaluate(()=>driftWeather.wind_mps),2.51);
  const power = await page.evaluate(()=>bay.flow().barrier.power);
  await page.click("[data-lead='72']");
  await ready(page);
  assert.equal(await page.evaluate(()=>bayHeight()),1.8);
  assert.equal(await page.evaluate(()=>driftWeather.wind_mps),7);
  assert(await page.isHidden("#wind-compare"));
  assert.equal(stationCalls,1);
  assert.notEqual(await page.evaluate(()=>bay.flow().barrier.power),power);
  assert.equal(calls,2);
  await page.locator("#current-speed").press("ArrowRight");
  await ready(page);
  const link = await page.evaluate(()=>viewLink());
  assert.match(link,/ahead=72/);
  assert.match(link,/localCurrent=1/);
  const speed = await page.evaluate(()=>driftWeather.current_mps);
  await open(page,link);
  assert.equal(await page.evaluate(()=>driftWeather.current_mps),speed);
  await page.click("#flow-open");
  await page.click("#live-restore");
  await ready(page);
  assert.match(await page.innerText("#live-current"),/0.20 m\/s · offshore/);
  failed = true;
  await page.click("#live-refresh");
  await page.waitForFunction(()=>el("flow-open").textContent.includes("Cached"));
  assert.equal(await page.evaluate(()=>bayHeight()),1.8);
  age = 16*60000;
  await open(page,base+"&waves=live");
  assert.match(await page.innerText("#flow-open"),/No feed/);
  assert(await page.isHidden("#live-values"));
  failed = false;
  await page.click("#flow-open");
  await page.click("#live-refresh");
  await page.waitForFunction(()=>el("flow-open").textContent==="Live");
  await ready(page);
  assert.match(await page.innerText("#wind-source-note"),/expired/);
  assert.equal(await page.evaluate(()=>driftWeather.wind_mps),7);
  age = 0;
  await page.click("#live-refresh");
  await page.waitForFunction(()=>driftWeather.wind_mps===2.51);
  await ready(page);
  await page.selectOption("#wave-mode","manual");
  await ready(page);
  assert(await page.isHidden("#live-panel"));
  assert.equal(await page.innerText("#flow-open"),"Conditions");
  console.log("Live forecast, override sharing, unavailable feed and recovery passed");
}

async function coupling(page) {
  await open(page, url.split("?")[0]);
  const reading = () => page.evaluate(()=>({
    mode: waveMode, height: bayHeight(), wind: driftWeather.wind_mps, from: seaState.from,
    period: seaState.period, watts: bay.flow().barrier.power,
    peak: extension.result().scenario.net, link: viewLink(),
  }));
  const start = await reading();
  assert.equal(start.mode,"auto");
  assert.equal(start.height,1.35);
  await page.click("#wind-rose [data-nudge='1']");
  await ready(page);
  const stronger = await reading();
  assert(stronger.height>start.height && stronger.watts>start.watts && stronger.peak!==start.peak);
  await page.click("#flow-open");
  await page.selectOption("#wind-trend","rising");
  await ready(page);
  assert.notEqual((await reading()).height,stronger.height);
  await page.selectOption("#swell-kind","custom");
  await ready(page);
  const custom = await reading();
  assert.notEqual(custom.height,stronger.height);
  await open(page,custom.link);
  const shared = await reading();
  for(const k of ["height","wind","from","period","mode","watts"]) assert.equal(shared[k],custom[k]);
  await page.click("#flow-open");
  await page.selectOption("#wave-mode","history");
  await ready(page);
  const june = await reading();
  assert.deepEqual([june.height,june.wind,june.from,june.period],[2.6,11.2,125,7.75]);
  await page.click("#hour-play");
  await page.waitForFunction(() => hour > stormHour);
  await page.click("#hour-play");
  await ready(page);
  assert.match((await reading()).link,/hour=2024-06-18T04%3A00/);
  await page.click("#hour-back");
  await ready(page);
  assert.equal((await reading()).height, june.height);
  await page.click("#hour-next");
  await ready(page);
  assert.match((await reading()).link,/hour=2024-06-18T04%3A00/);
  await page.selectOption("#weather-event","2024-06-19T03:00");
  await ready(page);
  assert.equal((await reading()).height,1.68);
  await page.click("#close-flow");
  await page.selectOption("#wave-height","1");
  await ready(page);
  await page.click("#wind-rose [data-nudge='1']");
  await ready(page);
  const manual = await reading();
  assert.equal(manual.mode,"manual");
  assert.equal(manual.height,1);
  console.log("Automatic, historical, manual and shared weather",start.height,stronger.height,custom.height,june.height,manual.height);
}

async function opening(page) {
  // Legacy manual links retain the 1 m reference wave.
  await open(page, url.split("?")[0]+"?case=route-case1-h1");
  const start = await page.evaluate(() => ({
    preset, height: 2 * run.wave.amplitude_m, ...driftWeather, period: seaState.period,
    extension: !layers.hidden.has("extension"), landed: approach.ashore,
  }));
  console.log("Opens with", start);
  assert.equal([start.height, start.period, start.wind_mps, start.wind_from,
    start.current_mps, start.current_to].join(), "1,6.5,8,135,0,180");
  assert(!start.extension);
  const power = () => page.evaluate(() => ({
    shown: el("wave-power").textContent, note: el("power-now").textContent,
    limits: el("power-limits").textContent, watts: bay.flow().barrier.power,
  }));
  const calm = await power();
  console.log(calm);
  assert.match(calm.shown, /^3\.\d kW\/m$/);
  assert.match(calm.note, /Below 1 in 1,000 on the main line/);
  await page.click("#wave-power");
  assert.match(await page.innerText("#break-zones"), /Below 1 in 1,000/);
  await page.keyboard.press("Escape");
  assert.match(calm.limits, /from 1\.\d m .* 1 in 100 from 2\.\d m/);
  const heights = () => page.locator("#wave-height option:enabled").evaluateAll(
    opts => opts.filter(o => o.value).map(o => Number(o.value)),
  );
  const steps = Array.from({ length: 11 }, (_, i) => i / 2);
  assert.deepEqual(await heights(), steps);
  await page.selectOption("#wave-height", "1.5");
  await ready(page);
  assert.equal(await page.evaluate(() => bayHeight()), 1.5);
  assert((await power()).watts > calm.watts);
  await page.selectOption("#tension-mode", "high");
  await ready(page);
  assert.deepEqual(await heights(), steps);
  assert.equal(await page.inputValue("#wave-height"), "1.5");
  assert.equal(await page.evaluate(() => run.route.tension_profile), "high");
  assert.equal(await page.evaluate(() => run.wave.amplitude_m), 0.75);
  assert.equal(new URL((await pose(page)).link).searchParams.get("case"), "route-case1-high-h1p5");
  await page.selectOption("#wave-height", "2.5");
  await ready(page);
  assert.equal(await page.evaluate(() => bayHeight()), 2.5);
  assert.equal(await page.evaluate(() => run.route.tension_profile), "high");
  await open(page, url.split("?")[0] + "?case=route-case1-h3&view=bay");
  const rough = await power();
  console.log(rough);
  assert.match(rough.shown, /Frequent/);
  assert.match(rough.note, /breaks on the south end/);
  assert(rough.watts > 6 * calm.watts);
  await page.click("#wave-power");
  assert(await page.isVisible("#break-zones button"));
  assert.equal(await page.locator("#break-loads button").count(), 0);
  await page.click("#break-zones button:first-child");
  assert(await page.isHidden("#breaker-dialog"));
  assert(await page.isVisible("#breaker-map"));
  assert(await page.evaluate(() => markedZone.band === 2 && !markedZone.ext));
}

const wholeBay = url.replace("case=case1", "case=route-case1").replace("surface", "bay");
async function drifting(page) {
  // With a current along the net the mats slide down it.
  await open(page, wholeBay + "&current=0.2,180");
  await drift(page);
}
async function flowing(page) {
  await open(page, wholeBay);
  await flow(page);
}

async function touch(page) {
  await open(page);
  const before = await pose(page);
  const client = await page.context().newCDPSession(page);
  const box = await page.locator("#viewport").boundingBox();
  const point = {
    x: Math.round(box.width / 2),
    y: Math.round(box.y + box.height / 2),
    id: 1,
  };
  await client.send("Input.dispatchTouchEvent", {
    type: "touchStart",
    touchPoints: [point],
  });
  for (const dx of [24, 48])
    await client.send("Input.dispatchTouchEvent", {
      type: "touchMove",
      touchPoints: [{ ...point, x: point.x + dx }],
    });
  await client.send("Input.dispatchTouchEvent", {
    type: "touchEnd",
    touchPoints: [],
  });
  translated(before, await pose(page));
  console.log("Verified one-finger translation.");
}

async function closeup(page) {
  await page.goto(new URL("rigging.html#buoy", url).href);
  await page.click("#body-switch");
  await page.click("#matched");
  await page.waitForURL(/three\.html\?/, { waitUntil: "load" });
  await page.waitForFunction(() => document.getElementById("loading").hidden);
  assert(!(await page.isChecked("[data-part=buoys]")));
  assert(await page.isChecked("[data-part=hardware]"));
  const clear = await page.evaluate(() => {
    const leg = current();
    const r = canvas.getBoundingClientRect();
    // The post top and the shared eye that holds both bridles and the rope.
    return [leg.bridle_upper[0], leg.bridle_lower[1]].every((p) => {
      const v = point(p).project(camera);
      return (
        document.elementFromPoint(
          r.x + ((1 + v.x) * r.width) / 2,
          r.y + ((1 - v.y) * r.height) / 2,
        ) === canvas
      );
    });
  });
  assert(clear, "A buoy fitting is hidden behind the controls");
  console.log("Verified the gallery link, the post top and the exposed shared eye.");
}

async function reach(page) {
  for (const [width, height] of [
    [390, 844],
    [320, 590],
    [568, 320],
    [810, 375],
    [1220, 770],
  ]) {
    await page.setViewportSize({ width, height });
    await page.click('[data-view="reach"]');
    // A trial click catches labels behind the navigation, water or layer controls.
    const stations = page.locator("#anchors button");
    assert.equal(await stations.count(), 6);
    for (const station of await stations.all())
      await station.click({ trial: true, timeout: 8000 });
    assert(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    );
    console.log("Six selectable moorings at", width, "×", height);
  }
}

async function clean(page) {
  const seen = () =>
    page.evaluate(() =>
      [
        ...document.querySelectorAll(
          "#app > :not(main), #stage > :not(#viewport, #loading)",
        ),
      ]
        .filter((e) => e.checkVisibility())
        .map((e) => e.id || e.className || e.tagName),
    );
  for (const [width, height] of [
    [390, 844],
    [320, 590],
    [844, 390],
    [568, 320],
    [1220, 770],
  ]) {
    await page.setViewportSize({ width, height });
    await page.click('[data-view="rig"]');
    const before = await seen();
    await page.click("#clean");
    assert.deepEqual(await seen(), ["navigation"]);
    const box = await page.locator("#viewport").boundingBox();
    assert.deepEqual([box.width, box.height], [width, height]);
    await page.waitForFunction(
      () => Math.abs(camera.aspect - innerWidth / innerHeight) < 1e-3,
    );
    const start = await pose(page);
    await page.click("#zoom-in");
    const near = await pose(page);
    assert(
      norm(delta(near.eye, near.target)) < norm(delta(start.eye, start.target)),
    );
    for (const id of [orbit, pan, "#reset"]) await page.click(id);
    await page.click("#clean");
    assert.deepEqual(await seen(), before);
    console.log("Hides and restores the controls at", width, "×", height);
  }
  await page.setViewportSize({ width: 390, height: 844 });
  await page.click("#clean");
  // The reach fits the space the hidden panels leave.
  await page.evaluate(() => setView("reach", false));
  assert(
    await page.evaluate(() => {
      const floor = el("navigation").offsetTop;
      return frame.lines.every((l) => {
        const p = onScreen(point(l.anchor_site || l.nodes[0]));
        return p.visible && p.y < floor;
      });
    }),
  );
  await page.keyboard.press("Escape");
  assert(await page.isVisible("header"));
  // iOS Safari drops taps when playback inserts clickable elements.
  await open(page, url.replace("case=case1", "case=route-case1"));
  const added = await page.evaluate(async () => {
    let count = 0;
    const watch = new MutationObserver((records) => {
      for (const { addedNodes } of records)
        for (const n of addedNodes)
          if (n.matches?.("button,a") || n.querySelector?.("button,a")) count++;
    });
    watch.observe(el("app"), { childList: true, subtree: true });
    const readout = el("end-tensions").innerText;
    for (let i = 1; i < 6; i++) show(index + i);
    await Promise.resolve();
    return [count, readout !== el("end-tensions").innerText];
  });
  assert.deepEqual(added, [0, true]);
  await page.evaluate(() => play(true));
  await page.tap("#clean");
  assert(await page.isHidden("header"));
  // The current and wind stay in the top corners and still work.
  const wind = await page.evaluate(() => driftWeather.wind_mps);
  for (const name of ["current", "wind"]) {
    const box = await page.locator(`#${name}-rose`).boundingBox();
    assert(box.y < 40 && (name === "wind" ? box.x > 300 : box.x < 20));
  }
  // The extension slider and the share that enters the bay lie between them.
  await page.tap('[data-barrier="both"]');
  await ready(page);
  const [left, middle, right] = await Promise.all(
    ["#current-rose", "#extension", "#wind-rose"].map((id) =>
      page.locator(id).boundingBox(),
    ),
  );
  assert(left.x + left.width < middle.x && middle.x + middle.width < right.x);
  const track = await page.locator("#extension-angle").boundingBox();
  assert(track.width > 120, "The extension slider is " + track.width + " px");
  await page.touchscreen.tap(track.x + track.width - 12, track.y + track.height / 2);
  await ready(page);
  assert((await page.evaluate(() => extension.angle())) > 10);
  assert.match(await page.innerText("#bay-share"), /% enters bay|None heads in/);
  await page.tap('#wind-rose [data-nudge="1"]');
  assert.equal(await page.evaluate(() => driftWeather.wind_mps), wind + 1);
  await page.tap("#wind-rose .face");
  assert(await page.isVisible("#flow-panel"));
  await page.evaluate(() => (el("flow-panel").hidden = true));
  await page.tap("#clean");
  assert(await page.isVisible("header"));
  assert(await page.evaluate(() => playing));
}

async function release(page) {
  await open(
    page,
    pathToFileURL("reports/three.html").href + "?case=release-current",
  );
  const steps = page.locator("#releases button");
  assert.equal(await steps.count(), 6);
  assert.equal(await page.locator("#anchors .released").count(), 0);
  // A release replay opens with every held member coloured by its share of the comparison load.
  const key = page.locator("#load-worst");
  await page.evaluate(() => jump(releaseFrame(run.failure.releases[0])));
  assert.match(
    await key.textContent(),
    /^O3 anchor · (9\d|100)% of 58\.84 kN$/,
  );
  assert.equal(
    await page.locator('#anchors button[data-load$="%"]').count(),
    6,
  );
  const link = new URL(await page.evaluate(() => viewLink()));
  assert.equal(link.searchParams.get("load"), "1");
  assert.equal(link.searchParams.has("ref"), false);
  await page.click("#layers");
  await page.fill('[data-limit="tie"]', "30");
  await page.press('[data-limit="tie"]', "Tab");
  assert.match(await key.textContent(), /^O3 upper tie · 1\d\d% of 30\.00 kN$/);
  assert.equal(
    new URL(await page.evaluate(() => viewLink())).searchParams.get("ref"),
    "58.8399,156.9064,0,30",
  );
  await page.fill('[data-limit="tie"]', "");
  await page.press('[data-limit="tie"]', "Tab");
  await page.uncheck("#loads");
  assert.equal(await page.locator("#load-key").isHidden(), true);
  assert.equal(await page.evaluate(() => layers.gauge), null);
  await page.check("#loads");
  await page.click("#close-layers");
  // The last entry is the inshore leg, after every offshore anchor has let go.
  await steps.last().click();
  const state = await page.evaluate(() => ({
    leg: chosen,
    metric,
    loose: frame.lines.filter((l) => l.anchor_site).map((l) => l.id),
    time: frame.t_s,
    last: run.failure.releases.at(-1),
  }));
  assert.equal(state.leg, "I1");
  assert.equal(state.metric, "anchor");
  assert(state.time <= state.last.t_s && state.last.t_s - state.time < 1 / 24);
  assert.deepEqual(state.loose, ["O1", "O2", "O3", "O4", "O5"]);
  assert.equal(await page.locator("#anchors .released").count(), 5);
  assert.equal(await page.locator("#releases .done").count(), 5);
  await page.evaluate(() => jump(index + 1));
  assert.equal(await page.locator("#anchors .released").count(), 6);
  assert.equal(await page.locator("#releases .done").count(), 6);
  assert.match(
    await key.textContent(),
    /^Net ropes · \d+% of 156\.91 kN · 6 released$/,
  );
  for (const station of await page.locator("#anchors button").all())
    await station.click({ trial: true, timeout: 8000 });
  console.log(
    "Release sequence replays, colours loads and marks each bed fitting.",
  );
}

// Every part by default. Name some to run them on their own, side by side.
const parts = {
  desktop: { mobile: false, run: [desktop, bay, net, release] },
  whole: { mobile: false, run: [whole] },
  forecast: { mobile: false, run: [liveForecast] },
  weather: { mobile: false, run: [coupling] },
  conditions: { mobile: false, run: [opening, drifting] },
  flow: { mobile: false, run: [flowing] },
  field: { mobile: false, run: [field] },
  phone: { mobile: true, run: [touch, closeup, open, reach] },
  clean: { mobile: true, run: [clearPanels, open, clean] },
};

async function main() {
  const named = process.argv.slice(2);
  assert(named.every((name) => name in parts), "Parts: " + Object.keys(parts));
  const browser = await chromium.launch({
    channel: "chromium",
    args: [
      "--ozone-platform=headless",
      "--enable-unsafe-swiftshader",
      "--use-gl=angle",
      "--use-angle=swiftshader",
    ],
  });
  const errors = [];
  try {
    for (const name of named.length ? named : Object.keys(parts)) {
      const { mobile, run } = parts[name];
      const page = await browser.newPage({
        reducedMotion: "reduce",
        isMobile: mobile,
        hasTouch: mobile,
        viewport: mobile
          ? { width: 390, height: 844 }
          : { width: 1024, height: 780 },
      });
      page.setDefaultTimeout(90000);
      page.on("pageerror", (e) => errors.push(e.message));
      page.on("console", (message) => {
        if (
          message.type() === "error" &&
          message.text().startsWith("THREE.WebGLProgram: Shader Error")
        )
          errors.push(message.text());
      });
      for (const check of run) await check(page);
      await page.close();
    }
    assert.deepEqual(errors, []);
  } finally {
    await browser.close();
  }
}
main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
