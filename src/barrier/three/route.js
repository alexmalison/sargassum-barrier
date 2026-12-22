/* global THREE, netMaterial */
"use strict";
// Contiguous 750 m Okean-Net barrier outside the Blender-skinned 100 m section:
// matching 18 mm mesh weave, 1 m vertical posts, double post floats and both continuous
// 16-ton (20 mm) top and bottom longitudinal tension lines from start to end.
function createRoute(scene, run) {
  const T = THREE;
  const spec = run.assumptions;
  const rig = spec.bridle;
  const start = run.route.section_first_node;
  const end = start + run.frames[0].boom.length - 1;
  const first = run.frames[0].route;
  const nodes = first.boom.length;
  const legs = first.lines.length;
  const along = legs ? first.lines[0].nodes.length : 0;
  const outsideSeg = (i) => i < start || i >= end;
  const root = new T.Group();
  root.name = "Whole barrier";

  // Matching 18 mm Okean-Net weave from -0.96 m to +0.49 m (1.45 m panel height).
  const strip = new T.BufferGeometry();
  const ribbon = new Float32Array(nodes * 6);
  const uv = new Float32Array(nodes * 4);
  const faces = [];
  const topRim = [];
  const botRim = [];
  const segIndices = [];
  for (let i = 0; i < nodes; i++) {
    uv.set([i, 0.0, i, 1.45], i * 4);
    if (i + 1 < nodes && outsideSeg(i)) {
      const a = 2 * i;
      faces.push(a, a + 1, a + 2, a + 1, a + 3, a + 2);
      topRim.push(a, a + 2);
      botRim.push(a + 1, a + 3);
      segIndices.push(i);
    }
  }
  strip.setAttribute("position", new T.BufferAttribute(ribbon, 3));
  strip.setAttribute("uv", new T.BufferAttribute(uv, 2));
  strip.setIndex(faces);
  const screen = new T.Mesh(strip, netMaterial(false, false));
  screen.renderOrder = -1;
  // Repeated over the sea, like the net in the detailed section.
  const screenFront = new T.Mesh(strip, netMaterial(false, true));
  screenFront.renderOrder = 3;

  // Centrelines for BOTH continuous 16-ton longitudinal lines (top +0.49 m, bottom -0.96 m).
  const topEdge = new T.BufferGeometry();
  topEdge.setAttribute("position", strip.getAttribute("position"));
  topEdge.setIndex(topRim);
  const topLine = new T.LineSegments(
    topEdge,
    new T.LineBasicMaterial({ color: 0xf53806, fog: false }),
  );
  const botEdge = new T.BufferGeometry();
  botEdge.setAttribute("position", strip.getAttribute("position"));
  botEdge.setIndex(botRim);
  const botLine = new T.LineSegments(
    botEdge,
    new T.LineBasicMaterial({ color: 0x29232a, fog: false }),
  );

  // Real 3D cylindrical cables (20 mm diameter) along both top and bottom longitudinal lines.
  const cableGeo = new T.CylinderGeometry(1, 1, 1, 8);
  const topCables = new T.InstancedMesh(
    cableGeo,
    new T.MeshStandardMaterial({ color: 0xf53806, roughness: 0.62 }),
    segIndices.length,
  );
  const botCables = new T.InstancedMesh(
    cableGeo,
    new T.MeshStandardMaterial({ color: 0x29232a, roughness: 0.68 }),
    segIndices.length,
  );

  // Every 1 m post outside the Blender-skinned 100 m section gets a vertical shaft + double floats.
  const postNodes = [];
  for (let i = 0; i < nodes; i++)
    if (i < start || i > end) postNodes.push(i);
  const postHeight = spec.freeboard_m + spec.draft_m;
  const postCenterZ = (spec.freeboard_m - spec.draft_m) / 2;
  const shafts = new T.InstancedMesh(
    new T.CylinderGeometry(0.02, 0.02, postHeight, 8),
    new T.MeshStandardMaterial({ color: 0xe85a12, roughness: 0.55 }),
    postNodes.length,
  );
  // The posts at the section joints are doubled, and every mooring is tied to one.
  const step = Math.round(spec.spacing_m / (run.route.node_spacing_m ?? 1));
  const joints = [];
  for (let i = 0; i < nodes; i += step) joints.push(i);
  const doubles = new T.InstancedMesh(
    shafts.geometry,
    shafts.material,
    joints.length,
  );
  doubles.name = "Doubled joint posts";
  const floatGeo = new T.SphereGeometry(1, 10, 8);
  const lowerFloats = new T.InstancedMesh(
    floatGeo,
    new T.MeshStandardMaterial({ color: 0xf2600f, roughness: 0.55 }),
    postNodes.length,
  );
  const upperFloats = new T.InstancedMesh(
    floatGeo,
    new T.MeshStandardMaterial({ color: 0xff6a1f, roughness: 0.55 }),
    postNodes.length,
  );

  const squash = (2 * rig.float_height_m) / rig.float_diameter_m;
  const grey = new T.Color(0x50505a),
    tan = new T.Color(0xaf9567),
    load = new T.Color();
  let buoys = null,
    reach = null,
    rope = null,
    shade = null,
    lines = null,
    ties = null,
    tie = null,
    bridles = null;
  if (legs) {
    buoys = new T.InstancedMesh(
      new T.SphereGeometry(rig.float_diameter_m / 2, 14, 10),
      new T.MeshStandardMaterial({ color: 0xf2600f, roughness: 0.5 }),
      legs,
    );
    reach = new T.BufferGeometry();
    rope = new Float32Array(legs * (along - 1) * 6);
    shade = new Float32Array(rope.length);
    reach.setAttribute("position", new T.BufferAttribute(rope, 3));
    reach.setAttribute("color", new T.BufferAttribute(shade, 3));
    lines = new T.LineSegments(
      reach,
      new T.LineBasicMaterial({ vertexColors: true }),
    );
    ties = new T.BufferGeometry();
    tie = new Float32Array(legs * 12);
    ties.setAttribute("position", new T.BufferAttribute(tie, 3));
    bridles = new T.LineSegments(
      ties,
      new T.LineBasicMaterial({ color: 0xfe711b }),
    );
  }
  for (const part of [
    screen,
    screenFront,
    topLine,
    botLine,
    topCables,
    botCables,
    shafts,
    doubles,
    lowerFloats,
    upperFloats,
    buoys,
    lines,
    bridles,
  ]) {
    if (!part) continue;
    part.frustumCulled = false;
    root.add(part);
  }

  const matrix = new T.Matrix4();
  const up = new T.Vector3(0, 1, 0);
  const axis = new T.Vector3();
  const mid = new T.Vector3();
  const scale = new T.Vector3();
  const rot = new T.Quaternion();
  const put = (array, at, [x, y, z], lift = 0) => {
    array[at] = x;
    array[at + 1] = z + lift;
    array[at + 2] = -y;
  };
  function placeCable(mesh, k, a, b, lift, radius) {
    const ax = a[0],
      ay = a[2] + lift,
      az = -a[1];
    const dx = b[0] - ax,
      dy = b[2] + lift - ay,
      dz = -b[1] - az;
    axis.set(dx, dy, dz);
    const len = axis.length();
    if (len < 1e-7) return;
    rot.setFromUnitVectors(up, axis.multiplyScalar(1 / len));
    mid.set(ax + dx / 2, ay + dy / 2, az + dz / 2);
    scale.set(radius, len, radius);
    mesh.setMatrixAt(k, matrix.compose(mid, rot, scale));
  }

  function update(frame, { hidden = new Set(), solo = false, gauge } = {}) {
    const state = frame.route;
    for (let i = 0; i < nodes; i++) {
      put(ribbon, i * 6, state.boom[i], 0.49);
      put(ribbon, i * 6 + 3, state.boom[i], -0.96);
    }
    strip.getAttribute("position").needsUpdate = true;

    const netShare = gauge?.net;
    const cableRadius =
      netShare == null ? 0.012 : Math.max(0.012, gauge.width(0.012, netShare));
    const topHex = netShare == null ? 0xf53806 : gauge.color(netShare);
    const botHex = netShare == null ? 0x29232a : gauge.color(netShare);
    topLine.material.color.setHex(topHex);
    botLine.material.color.setHex(botHex);
    topCables.material.color.setHex(topHex);
    botCables.material.color.setHex(botHex);

    for (let k = 0; k < segIndices.length; k++) {
      const i = segIndices[k];
      const a = state.boom[i],
        b = state.boom[i + 1];
      placeCable(topCables, k, a, b, 0.49, cableRadius);
      placeCable(botCables, k, a, b, -0.96, cableRadius);
    }
    topCables.instanceMatrix.needsUpdate = true;
    botCables.instanceMatrix.needsUpdate = true;

    for (let k = 0; k < postNodes.length; k++) {
      const p = state.boom[postNodes[k]];
      shafts.setMatrixAt(
        k,
        matrix.makeTranslation(p[0], p[2] + postCenterZ, -p[1]),
      );
      lowerFloats.setMatrixAt(
        k,
        matrix
          .makeScale(0.14, 0.08, 0.14)
          .setPosition(p[0], p[2] - 0.001, -p[1]),
      );
      upperFloats.setMatrixAt(
        k,
        matrix
          .makeScale(0.108, 0.066, 0.108)
          .setPosition(p[0], p[2] + 0.145, -p[1]),
      );
    }
    shafts.instanceMatrix.needsUpdate = true;
    joints.forEach((i, k) => {
      const p = state.boom[i],
        n = i + 1 < nodes ? i + 1 : i - 1;
      // The second post stands 7 cm along the net from the first.
      const dx = state.boom[n][0] - p[0],
        dy = state.boom[n][1] - p[1],
        near = 0.07 / Math.hypot(dx, dy);
      doubles.setMatrixAt(
        k,
        matrix.makeTranslation(
          p[0] + near * dx,
          p[2] + postCenterZ,
          -(p[1] + near * dy),
        ),
      );
    });
    doubles.instanceMatrix.needsUpdate = true;
    lowerFloats.instanceMatrix.needsUpdate = true;
    upperFloats.instanceMatrix.needsUpdate = true;

    if (legs) {
      state.lines.forEach((leg, k) => {
        const [x, y, z] = leg.buoy;
        buoys.setMatrixAt(
          k,
          matrix.makeScale(1, squash, 1).setPosition(x, z, -y),
        );
        const share = gauge?.leg(leg);
        if (share != null) load.setHex(gauge.color(share));
        for (let j = 0; j < along - 1; j++) {
          const at = (k * (along - 1) + j) * 6;
          put(rope, at, leg.nodes[j]);
          put(rope, at + 3, leg.nodes[j + 1]);
          const c = share != null ? load : j < (along - 1) / 3 ? grey : tan;
          c.toArray(shade, at);
          c.toArray(shade, at + 3);
        }
        const head = leg.post;
        put(tie, k * 12, head);
        // Both bridles run from the post ends to the one eye below the buoy floats.
        put(tie, k * 12 + 3, leg.buoy, -rig.eye_below_center_m);
        put(tie, k * 12 + 6, head, -spec.freeboard_m - spec.draft_m);
        put(tie, k * 12 + 9, leg.buoy, -rig.eye_below_center_m);
      });
      buoys.instanceMatrix.needsUpdate = true;
      reach.getAttribute("position").needsUpdate = true;
      reach.getAttribute("color").needsUpdate = true;
      ties.getAttribute("position").needsUpdate = true;
      buoys.visible = !solo && !hidden.has("buoys");
      lines.visible = !solo && !(hidden.has("rope") && hidden.has("chain"));
      bridles.visible = !solo && !(hidden.has("upper") && hidden.has("lower"));
    }
    screen.visible = screenFront.visible = !hidden.has("net");
    topLine.visible =
      botLine.visible =
      topCables.visible =
      botCables.visible =
        !hidden.has("edge");
    shafts.visible = doubles.visible = !hidden.has("posts");
    lowerFloats.visible = upperFloats.visible = !hidden.has("floats");
  }
  function dispose() {
    scene.remove(root);
    for (const part of root.children) {
      part.geometry.dispose();
      part.material.dispose();
      if (part.isInstancedMesh) part.dispose();
    }
    root.clear();
  }
  update(run.frames[0]);
  scene.add(root);
  return { root, update, dispose };
}
