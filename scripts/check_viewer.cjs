// Exercise the distributed page and WebGL controls with real browser input.
const assert = require("node:assert/strict");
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
  await page.click("#extension-toggle");
  await page.waitForTimeout(300);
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
        // Inside the bay only the wind moves the mats.
        const outside = last && !inBay(last.x, last.y) && !inBay(at.x, at.y);
        if (outside && at.x > last.x + 1e-6) out.wrong++;
        if (at.held) by = "held";
        if (at.x > south[0] && at.x < north[0]) {
          const now = at.y < live(at.x) ? "sea" : "bay";
          if (side === "sea" && now === "bay") out.crossed++;
          side = now;
        }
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
  assert(seen.held > 500 && seen.entered > 300, JSON.stringify(seen));
  assert.equal(seen.spilled, seen.held);
  assert(seen.east < -0.1 && Math.abs(seen.northward) < 0.1);
  assert(await page.isVisible("#drift"));
  const start = await page.evaluate(() => (play(true), driftS));
  // Real speed by default: the drift clock keeps pace with the wall clock.
  const pace = await page.evaluate(async () => {
    const wait = (ms) => new Promise((done) => setTimeout(done, ms));
    await wait(500);
    const [a, t] = [driftS, lastTick];
    await wait(3000);
    return (driftS - a) / ((lastTick - t) / 1000);
  });
  assert(Math.abs(pace - 1) < 0.01, "Sargassum pace " + pace);
  const slide = await page.evaluate(() => {
    const mat = sargassum.mats.find((m) => m.path.exit - m.path.hit > 200);
    const [a, b] = [10, 110].map((t) =>
      sargassum.locate({ ...mat, phase: 0 }, mat.path.hit + t),
    );
    return Math.hypot(b.x - a.x, b.y - a.y) / 100;
  });
  assert(slide > 0.1 && slide < 0.2, "Speed along the net " + slide);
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

// The reader sets the current and wind. Mats follow them past either face of the net.
async function flow(page) {
  assert.match(await page.innerText("#current-rose"), /0\.20 m\/s\s+to S/);
  assert.match(await page.innerText("#wind-rose"), /8 m\/s\s+from SE/);
  assert.doesNotMatch(await page.evaluate(() => viewLink()), /[?&](wind|current)=/);
  await page.click("#wind-rose");
  assert(await page.isVisible("#flow-panel"));
  const usual = await page.innerText("#bay-share");
  const loads = await page.innerText("#end-tensions");
  const slide = (values) =>
    page.evaluate((values) => {
      for (const [id, value] of Object.entries(values)) {
        el(id).value = value;
        el(id).dispatchEvent(new Event("input"));
      }
    }, values);
  // Without wind nothing carries the mats past the bay's mouth.
  await slide({ "wind-speed": 0 });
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
    await page.waitForTimeout(500);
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
        const inner = Math.hypot(...driftVelocity(scenery.north, false));
        const far = 6 * Math.max(1, inner / sargassum.speed()) + 6;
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
  // The current stops at the mouth and the wind does not.
  const [outer, inner] = await page.evaluate(() =>
    [true, false].map((o) => driftVelocity(scenery.north, o)),
  );
  assert(Math.hypot(outer[0] - inner[0], outer[1] - inner[1]) > 0.29);
  assert(Math.abs(Math.hypot(...inner) - 0.18) < 1e-6);
  const link = await page.evaluate(() => viewLink());
  assert.match(link, /current=0\.3%2C200/);
  assert.match(link, /wind=6%2C60/);
  assert.equal(await page.innerText("#end-tensions"), loads);
  await page.click("#usual-flow");
  assert.equal(await page.innerText("#bay-share"), usual);
  await page.click("#close-flow");
  assert(await page.isHidden("#flow-panel"));
}

// The extension turns with its moorings, changes the loads and keeps sargassum out.
async function extends200(page) {
  assert.equal(await page.innerText("#extension-toggle"), "Extension: on");
  const seen = await page.evaluate(() => {
    const out = [];
    for (const deg of [extension.least, -40, -25, -12, 0, 8, extension.most]) {
      el("extension-angle").value = deg;
      el("extension-angle").dispatchEvent(new Event("input"));
      const obstacle = extension.obstacle(scenery.surveyed);
      sargassum.route(obstacle);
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
        deg: extension.angle(),
        shown: ((straight - turn) * 180) / Math.PI,
        reach: Math.hypot(tip[0] - hinge[0], tip[1] - hinge[1]),
        crossed,
        share: sargassum.share(obstacle),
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
  assert(seen[0].share < 0.01 && seen.at(-1).share > seen[4].share);
  assert(new Set(seen.map((s) => Math.round(s.end))).size > 4);
  assert.match(await page.evaluate(() => viewLink()), /ext=20/);
  // At the mapped angle the outer end stays in view at any window size.
  await page.evaluate(() => {
    el("extension-angle").value = -25;
    el("extension-angle").dispatchEvent(new Event("input"));
  });
  await page.selectOption("#station", "67");
  assert.match(await page.innerText("#leg-tension"), /67 · Ext\. inshore 200 m/);
  await page.click("#extension-toggle");
  const off = await page.evaluate(() => ({
    legs: frame.lines.length,
    chosen,
    share: el("bay-share").textContent,
    listed: el("station").options.length,
  }));
  assert(off.legs === 45 && off.listed === 45 && off.chosen === "32");
  assert.match(off.share, /^(2|3)\d% enters bay$/);
  assert(await page.isHidden("#extension-turn"));
  await page.click("#extension-toggle");
  assert.equal(await page.evaluate(() => frame.lines.length), 57);
}

async function whole(page) {
  await open(
    page,
    url.replace("case=case1", "case=route-case1").replace("surface", "bay"),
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
  await drift(page);
  await flow(page);
  await page.selectOption("#case", "case1");
  await page.waitForFunction(() => run.case === "case1" && !barrier);
  assert(await page.isChecked("#level"));
  console.log("Verified the whole-route case, its bed and the section seam.");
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

async function main() {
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
    for (const mobile of [false, true]) {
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
      if (mobile) {
        await touch(page);
        await closeup(page);
        await open(page);
        await reach(page);
        await clean(page);
      } else {
        await desktop(page);
        await bay(page);
        await whole(page);
        await net(page);
        await release(page);
      }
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
