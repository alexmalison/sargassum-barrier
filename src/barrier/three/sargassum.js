/* global THREE */

// Illustrative surface drift past the whole barrier. It feeds no load calculation.
// A north-to-south current plus the push of a south-east wind sets one steady drift.
// Mats that meet the barrier slide along its offshore side and leave at the south end.
// Mats north of it pass through the open gap and strand on the bay's beach.
const driftWeather = {
  current_mps: 0.2, // flowing towards the south
  wind_mps: 8, // blowing from the south-east
  windage: 0.03, // share of the wind speed passed to the mats, waves included
};

// Metres per second in reach axes [along, shoreward].
function driftVelocity(north) {
  const { current_mps, wind_mps, windage } = driftWeather;
  const push = windage * wind_mps * Math.SQRT1_2;
  const northward = push - current_mps,
    eastward = -push;
  // `north` is a scene direction, whose third axis points offshore.
  const n = [north.x, -north.z],
    e = [-north.z, -north.x];
  return [0, 1].map((i) => northward * n[i] + eastward * e[i]);
}

// Where one mat goes, as distances and times along its own path.
function driftPath(start, radius, slack, v, line, shoal) {
  const speed = Math.hypot(...v);
  const south = line.x(0),
    north = line.x(line.count - 1);
  // The held band widens down the barrier as more mats join it.
  const gap = (x) =>
    0.3 + radius + slack * (1 + (8 * (north - x)) / (north - south));
  const step = 4 / speed;
  const path = { start, hit: Infinity, exit: Infinity, land: Infinity };
  let [x, y] = start,
    t = 0;
  const limit = 1700 / speed;
  while (t < limit) {
    const offshore = y < line.y(x);
    const before = y - line.y(x) + gap(x);
    x += v[0] * step;
    y += v[1] * step;
    t += step;
    if (
      path.hit === Infinity &&
      offshore &&
      x > south &&
      x < north &&
      y >= line.y(x) - gap(x)
    ) {
      // Step back to the moment the mat first touches the held band.
      const after = y - line.y(x) + gap(x);
      const back = step * Math.min(1, after / (after - before));
      path.hit = t - back;
      path.hitX = Math.min(north, x - v[0] * back);
      path.exit = path.hit + (path.hitX - south) / -v[0];
      path.leave = [south, line.y(south) - gap(south)];
      [x, y] = path.leave;
      t = path.exit;
      continue;
    }
    if (shoal(x, y)) {
      path.land = t;
      path.beach = [x, y];
      break;
    }
  }
  path.gap = gap;
  path.end = Math.min(t, path.land) + 2600;
  return path;
}

function createSargassum(scene, run, scenery) {
  const T = THREE;
  const boom = run.frames[0].route.boom;
  const v = driftVelocity(scenery.north);
  const speed = Math.hypot(...v);
  const heading = v.map((c) => c / speed);
  const across = [heading[1], -heading[0]];
  // Barrier position by distance along the reach, averaged over the saved clip.
  const count = boom.length;
  const mean = new Float64Array(count);
  const sampled = run.frames.filter((_, i) => i % 12 === 0);
  for (const f of sampled)
    f.route.boom.forEach((p, i) => (mean[i] += p[1] / sampled.length));
  const x0 = boom[0][0],
    x1 = boom[count - 1][0];
  function along(read, x) {
    const u = T.MathUtils.clamp(
      ((x - x0) / (x1 - x0)) * (count - 1),
      0,
      count - 1.001,
    );
    const i = Math.floor(u);
    return read(i) + (read(i + 1) - read(i)) * (u - i);
  }
  const line = {
    count,
    x: (i) => boom[i][0],
    y: (x) => along((i) => mean[i], x),
  };

  let seed = 20261221;
  const random = () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let r = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    r = (r + Math.imul(r ^ (r >>> 7), 61 | r)) ^ r;
    return ((r ^ (r >>> 14)) >>> 0) / 4294967296;
  };
  const bell = () => random() + random() + random() - 1.5;
  // Windrows run along the wind, from the south-east.
  const n = [scenery.north.x, -scenery.north.z];
  const wind = [n[0] - n[1], n[1] + n[0]].map((c) => c * Math.SQRT1_2);
  const mats = [];
  const cycle = 11500;
  for (let row = 0; row < 420; row++) {
    const s = -380 + 1000 * random(),
      phase = cycle * random(),
      length = 25 + 45 * random();
    for (let k = 0; k < 18; k++) {
      const l = length * bell(),
        w = 2.6 * bell();
      const off = [l * wind[0] - w * wind[1], l * wind[1] + w * wind[0]];
      const side = s + off[0] * across[0] + off[1] * across[1];
      const ahead = off[0] * heading[0] + off[1] * heading[1];
      const radius = 0.5 + 2.1 * random() ** 1.8;
      const start = [0, 1].map((i) => side * across[i] - 650 * heading[i]);
      const shallow = 0.25 + 0.7 * random();
      const path = driftPath(
        start,
        radius,
        random() ** 1.4,
        v,
        line,
        (x, y) => scenery.surveyed(x, y) > -shallow,
      );
      mats.push({ path, radius, phase: phase + ahead / speed });
    }
  }

  const geometry = new T.InstancedBufferGeometry();
  const quad = new T.PlaneGeometry(2, 2, 4, 4);
  geometry.setIndex(quad.index);
  geometry.setAttribute("position", quad.getAttribute("position"));
  const placed = new T.InstancedBufferAttribute(
    new Float32Array(4 * mats.length),
    4,
  ).setUsage(T.DynamicDrawUsage);
  geometry.setAttribute("placed", placed);
  mats.forEach((_, i) => placed.setW(i, random()));
  const wave = run.wave;
  const uniforms = {
    bedMap: { value: scenery.depthMap },
    bedBox: { value: scenery.depthBox },
    swell: {
      value: new T.Vector3(wave.amplitude_m, wave.k_rad_m, wave.omega_rad_s),
    },
    centre: { value: new T.Vector2(50, 0) },
    clockS: { value: 0 },
  };
  const material = new T.ShaderMaterial({
    uniforms,
    side: T.DoubleSide,
    transparent: true,
    depthWrite: false,
    toneMapped: false,
    // Same surface as sea.js: the saved wave near the rig, then depth-limited swell.
    vertexShader: `
      attribute vec4 placed;
      uniform sampler2D bedMap;
      uniform vec4 bedBox;
      uniform vec3 swell;
      uniform vec2 centre;
      uniform float clockS;
      varying vec2 local, weave;
      varying float key, dist, above;
      void main(){
        key = placed.w;
        local = position.xy;
        // Small mats keep a couple of pixels so the drift reads across the whole bay.
        float far = distance(cameraPosition,vec3(placed.x,0.,-placed.y));
        float size = placed.z*max(1.,.0019*far/max(placed.z,.45));
        weave = local*size + 97.*vec2(key, fract(key*57.31));
        float a = 6.2832*fract(key*13.7);
        vec2 p = placed.xy + size*mat2(cos(a),sin(a),-sin(a),cos(a))*(local*vec2(1.25,.8));
        float least = texture2D(bedMap,(p-bedBox.xy)*bedBox.zw).g*25.5;
        float limit = min(1.,.39*least/max(swell.x,.001));
        limit *= 1.-smoothstep(700.,950.,max(abs(p.x-50.),abs(p.y)));
        vec2 rim = 1.-smoothstep(vec2(150.),vec2(205.),abs(p-centre));
        float h = swell.x*mix(limit,1.,rim.x*rim.y)*cos(swell.y*p.y-swell.z*clockS);
        above = step(h,cameraPosition.y);
        vec3 world = vec3(p.x,h+.06*above-.03,-p.y);
        vec3 eye = cameraPosition-world;
        dist = length(eye);
        // Clear the coarser sea mesh, by more where it is farther away.
        world += eye/dist*min(.4*dist,.02+.004*dist);
        gl_Position = projectionMatrix*viewMatrix*vec4(world,1.);
      }`,
    fragmentShader: `
      varying vec2 local, weave;
      varying float key, dist, above;
      float hash(vec2 p){p=fract(p*vec2(.1031,.1030));p+=dot(p,p.yx+33.33);return fract((p.x+p.y)*p.x);}
      float noise(vec2 p){
        vec2 i=floor(p),f=fract(p);
        f=f*f*(3.-2.*f);
        return mix(mix(hash(i),hash(i+vec2(1.,0.)),f.x),mix(hash(i+vec2(0.,1.)),hash(i+1.),f.x),f.y);
      }
      void main(){
        float px = max(length(dFdx(weave)),length(dFdy(weave)));
        // Each octave fades to its average once it is finer than a pixel.
        float clump = noise(weave*2.1);
        float tuft = mix(noise(weave*7.),.5,smoothstep(.06,.16,px));
        float frond = mix(noise(weave*mat2(26.,9.,-9.,26.)),.5,smoothstep(.015,.04,px));
        float body = .46*clump+.3*tuft+.24*frond+.36-.62*dot(local,local);
        float soft = .035+.12*smoothstep(.05,.6,px);
        float cover = smoothstep(.4-soft,.4+soft,body);
        if (cover < .02) discard;
        vec3 color = mix(vec3(.27,.19,.055),vec3(.80,.60,.21),clamp(.15+.45*tuft+.75*(frond-.2)+.25*(key-.5),0.,1.));
        color *= mix(.38,1.,above);
        color = mix(color,vec3(.66,.83,.88),.55*smoothstep(500.,4500.,dist));
        gl_FragColor = vec4(color,.95*cover);
      }`,
  });
  const mesh = new T.Mesh(geometry, material);
  mesh.name = "Drifting sargassum";
  mesh.frustumCulled = false;
  scene.add(mesh);

  const smooth = T.MathUtils.smoothstep;
  // A mat's place at `time` seconds of drift, or null while it is out of the scene.
  function locate(mat, time, live) {
    const { path } = mat;
    const t = (((time + mat.phase) % cycle) + cycle) % cycle;
    if (t > path.end) return null;
    let x, y;
    const held = t >= path.hit && t < path.exit;
    if (t >= path.land) [x, y] = path.beach;
    else if (held) {
      x = path.hitX + v[0] * (t - path.hit);
      y = line.y(x) - path.gap(x);
    } else {
      const [from, since] =
        t < path.hit ? [path.start, t] : [path.leave, t - path.exit];
      x = from[0] + v[0] * since;
      y = from[1] + v[1] * since;
    }
    // Follow the barrier's own sway when close to its offshore side.
    if (live && t < path.exit && x > x0 && x < x1) {
      const away = line.y(x) - path.gap(x) - y;
      y += (live(x) - line.y(x)) * Math.exp(-Math.max(0, away) / 8);
    }
    const size =
      smooth(speed * t, 0, 70) * (1 - smooth(t, path.end - 500, path.end));
    return { x, y, size, held, beached: t >= path.land };
  }

  return {
    mesh,
    mats,
    speed,
    locate,
    update(frame, time, { show, wet, centre }) {
      mesh.visible = show;
      if (!show) return;
      // Without water the first net pass must still draw over the mats behind it.
      mesh.renderOrder = wet ? 2.5 : -2;
      uniforms.clockS.value = frame.t_s;
      uniforms.centre.value.set(...centre);
      const now = frame.route.boom;
      const live = (x) => along((i) => now[i][1], x);
      mats.forEach((mat, i) => {
        const at = locate(mat, time, live);
        if (at) placed.setXYZ(i, at.x, at.y, mat.radius * at.size);
        else placed.setXYZ(i, 0, 0, 0);
      });
      placed.needsUpdate = true;
    },
    dispose() {
      scene.remove(mesh);
      geometry.dispose();
      quad.dispose();
      material.dispose();
    },
  };
}
