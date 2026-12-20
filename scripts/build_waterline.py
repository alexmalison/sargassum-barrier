"""Render a regular or directional waterline with a self-contained, baked Cycles replay."""

import json
import os
import random
import sys
import tempfile
from math import cos, pi, radians, sin, tau
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_blender as art  # noqa: E402
from custom_waterline import custom_input, display_name, peak_frame, validate_custom  # noqa: E402

CUSTOM = custom_input()
ROOT = art.ROOT
IRREGULAR = CUSTOM is None and os.environ.get("BARRIER_WAVES", "case1") == "irregular"
SOURCE = "data/derived/irregular/replay.json" if IRREGULAR else "data/derived/sim/case1.json"
DEFAULT_HERO = 48
node, connect, mesh, attach, rgb = art.node, art.connect, art.mesh, art.attach, art.rgb


def fabric(name, color, rough=0.25):
    m = art.material(name, color)
    p = m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Roughness"].default_value = rough
    p.inputs["Specular IOR Level"].default_value = 0.5
    p.inputs["Coat Weight"].default_value = 0.14
    uv = node(m, "TexCoord")
    speck = node(m, "TexNoise", Vector=uv.outputs["Generated"], Scale=240, Detail=3)
    bump = node(m, "Bump", Height=speck.outputs["Fac"], Strength=0.22, Distance=0.00035)
    connect(m, bump.outputs[0], p.inputs["Normal"])
    return m


def rig(c, frames):
    arm = bpy.data.armatures.new("MoorDyn • screen stations")
    obj = attach(c, arm.name, arm)
    obj.hide_render = True
    obj.show_in_front = True
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    for station in frames[0]["boom"]:
        x = station[0]
        b = arm.edit_bones.new(f"{x:06.2f} m")
        b.head = (x, 0, 0)
        b.tail = (x, 1, 0)
    bpy.ops.object.mode_set(mode="OBJECT")
    for t, f in enumerate(frames, 1):
        for i, (b, v) in enumerate(zip(obj.pose.bones, f["boom"], strict=True)):
            b.location = (v[0] - frames[0]["boom"][i][0], v[1], v[2])
            b.keyframe_insert(data_path="location", frame=t, group=b.name)
    return obj


def bind(o, arm, xs):
    groups = [o.vertex_groups.new(name=b.name) for b in arm.pose.bones]
    buckets = {}
    for j, x in enumerate(xs):
        u = max(0, min(len(groups) - 1, x / arm.data.bones[1].head_local.x))
        i = int(u)
        buckets.setdefault((i, 1 - (u - i)), []).append(j)
        if u > i:
            buckets.setdefault((i + 1, u - i), []).append(j)
    for (index, w), indices in buckets.items():
        groups[index].add(indices, w, "REPLACE")
    o.modifiers.new("Linear interpolation", "ARMATURE").object = arm


def turned(c, arm, name, offset, profile, m, sides=24):
    pts = []
    faces = []
    xs = []
    for x in range(101):
        for j, (z, r) in enumerate(profile):
            start = len(pts)
            for i in range(sides):
                a = i * tau / sides
                pts.append((x + r * cos(a), offset + r * sin(a), z))
                xs.append(x)
                if j:
                    a0 = start + i
                    a1 = start + (i + 1) % sides
                    faces.append((a0 - sides, a1 - sides, a1, a0))
    data = mesh(name, pts, faces)
    data.polygons.foreach_set("use_smooth", [True] * len(faces))
    obj = attach(c, name, data, m=m)
    bind(obj, arm, xs)


def boom(c, arm):
    orange = fabric("HDPE • poppy", "ff450c", 0.195)
    coral = fabric("HDPE • vermilion", "ff3607", 0.24)
    cap = fabric("Fittings • ivory", "eff4ea", 0.27)
    black = fabric("Bindings • graphite", "1c1b20", 0.41)
    cable = fabric("Braided rope", "f53806", 0.48)
    for name, z, r, h, m in [
        ("Lower float", -0.001, 0.14, 0.08, coral),
        ("Upper float", 0.145, 0.108, 0.066, orange),
    ]:
        profile = []
        for j in range(21):
            angle = (j - 10) * pi / 20
            profile.append((z + h * sin(angle), r * max(cos(angle), 0) ** 0.70))
        turned(c, arm, name, -0.138, profile, m, 32)
        turned(
            c,
            arm,
            name + " • seam",
            -0.138,
            [(z - 0.002, r - 0.001), (z, r + 0.001), (z + 0.002, r - 0.001)],
            m,
            32,
        )
    turned(c, arm, "Supports", -0.138, [(-0.967, 0.02), (0.462, 0.02)], orange)
    turned(
        c,
        arm,
        "Collar",
        -0.138,
        [(0.205, 0.032), (0.207, 0.037), (0.21, 0.036), (0.213, 0.022)],
        orange,
    )
    turned(c, arm, "Caps", -0.138, [(0.436, 0.022), (0.477, 0.022), (0.48, 0.019), (0.481, 0)], cap)
    for z in [-0.74, -0.48, -0.23, 0.286, 0.42]:
        turned(
            c,
            arm,
            f"Band {z:+.2f}",
            -0.138,
            [(z - 0.005, 0.019), (z - 0.004, 0.022), (z + 0.004, 0.022), (z + 0.005, 0.019)],
            black,
            16,
        )
    for name, z, r, m in [
        ("Upper cable", 0.49, 0.01, cable),
        ("Lower cable", -0.955, 0.01, cable),
        ("Leadline", -0.984, 0.016, black),
    ]:
        pts = []
        faces = []
        xs = []
        for j in range(1001):
            x = j / 10
            for i in range(12):
                a = i * tau / 12
                pts.append((x, cos(a) * r, z + sin(a) * r))
                xs.append(x)
                if j:
                    k = j * 12 + i
                    nxt = j * 12 + (i + 1) % 12
                    faces.append((k - 12, nxt - 12, nxt, k))
        data = mesh(name, pts, faces)
        data.polygons.foreach_set("use_smooth", [True] * len(faces))
        bind(attach(c, name, data, m=m), arm, xs)
    stitches = []
    for i in range(450):
        x = 39 + i * 0.05
        stitches.append(
            [
                (x + 0.004 * sin(a), 0.011 * cos(a), 0.49 + 0.011 * sin(a))
                for a in np.linspace(0, tau, 12)
            ]
        )
    lace = art.curve(c, "Top lacing", stitches, cap, 0.002, 1)
    bpy.context.view_layer.objects.active = lace
    lace.select_set(True)
    bpy.ops.object.convert(target="MESH")
    lace.select_set(False)
    bind(lace, arm, [round(v.co.x * 20) / 20 for v in lace.data.vertices])
    for z in [0.47, -0.956]:
        paths = [
            [(x, -0.138, z - 0.018), (x, -0.138, z), (x, -0.009, z + 0.015), (x, 0.006, z + 0.015)]
            for x in range(101)
        ]
        bar = art.curve(c, "Cross head", paths, orange, 0.015, 3)
        bpy.context.view_layer.objects.active = bar
        bar.select_set(True)
        bpy.ops.object.convert(target="MESH")
        bar.select_set(False)
        bind(bar, arm, [round(v.co.x) for v in bar.data.vertices])
    pts = []
    faces = []
    uv = []
    for i in range(1001):
        x = i / 10
        for j in range(16):
            f = j / 15
            z = -0.97 + f * 1.46
            y = 0.066 * sin(pi * f) * sin(pi * (x % 1)) + 0.005 * cos(5 * x) * sin(tau * f)
            pts.append((x, y, z))
            uv.append((x, z))
            if i and j:
                k = len(pts) - 1
                faces.append((k - 17, k - 1, k, k - 16))
    data = mesh("Okean-Net • 18 mm mesh", pts, faces)
    tex = data.uv_layers.new()
    for loop, u in zip(data.loops, tex.data, strict=True):
        u.uv = uv[loop.vertex_index]
    weave = art.netting()
    bsdf = weave.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Emission Strength"].default_value = 0.08
    for n in weave.node_tree.nodes:
        if n.type == "MATH" and n.operation == "LESS_THAN":
            n.inputs[1].default_value = 0.123
    bind(attach(c, data.name, data, m=weave), arm, [p[0] for p in pts])


def regular_modes(w, coords, times):
    parts = [(w["amplitude_m"], w["k_rad_m"], 0, w["omega_rad_s"])]
    rng = np.random.default_rng(53)
    for amplitude, length, angle in [
        (0.023, 1.48, -0.64),
        (0.014, 0.82, 1.24),
        (0.013, 0.67, 0.27),
        (0.006, 0.42, -1.1),
    ]:
        k = tau / length
        parts.append((amplitude, k, angle, (9.81 * k) ** 0.5))
    for i, (amp, k, angle, omega) in enumerate(parts):
        if CUSTOM and i:
            break
        phase = k * (coords[:, 0] * sin(angle) + coords[:, 1] * cos(angle))
        spectrum = amp * np.exp(1j * phase)
        if i:
            spectrum *= 0.53
            for extra in range(8):
                a = angle + rng.normal(0, 0.85)
                phase = k * (coords[:, 0] * sin(a) + coords[:, 1] * cos(a)) + rng.uniform(0, tau)
                spectrum += amp * 0.31 * np.exp(1j * phase)
        yield f"Wave {i} • cos", spectrum.real, np.cos(omega * times)
        yield f"Wave {i} • sin", spectrum.imag, np.sin(omega * times)


def directional_modes(w, x, y, times):
    """Compress the time dependence of all bins before evaluating the spatial grid."""
    amp, kx, ky, omega, phase = np.asarray(w["components"], dtype=float).T
    time = times[:, None] * omega
    signals = np.hstack((amp * np.cos(time), amp * np.sin(time)))
    weights, singular, vectors = np.linalg.svd(signals, full_matrices=False)
    cumulative = np.cumsum(singular**2)
    rank = 1 + np.searchsorted(cumulative, (1 - 1e-12) * cumulative[-1])
    mix = singular[:rank, None] * vectors[:rank]
    print(f"Baking {len(amp)} directional components into {rank} shape keys")

    # cos(k·x + phase - omega*t) separates into a sum of two products.
    along = np.exp(1j * ((x[:, None] - w["origin_x_m"]) * kx + phase))
    shoreward = np.exp(1j * y[:, None] * ky)
    surfaces = np.empty((rank, len(y), len(x)), dtype="f")
    for j in range(0, len(y), 12):
        block = surfaces[:, j : j + 12]
        field = (shoreward[j : j + 12, None, :] * along).reshape(-1, len(amp))
        block[:] = (mix @ np.hstack((field.real, field.imag)).T).reshape(block.shape)
    for i, surface in enumerate(surfaces):
        yield f"SWAN • {i + 1:02d}", surface.ravel(), weights[:, i]


def ocean(c, replay, center):
    x, y = center
    w = replay["wave"]
    nx, ny = (320, 320) if IRREGULAR else (288, 396)
    first, last = y - 9, y + 28
    if CUSTOM:
        trace = [row["boom"][len(row["boom"]) // 2][1] for row in replay["frames"]]
        first, last = min(trace) - 9, max(trace) + 28
    xx, yy = np.meshgrid(np.linspace(x - 15, x + 23, nx), np.linspace(first, last, ny))
    coords = np.column_stack([xx.ravel(), yy.ravel(), np.zeros(nx * ny)]).astype("f")
    faces = [(i, i + 1, i + nx + 1, i + nx) for i in range(nx * (ny - 1)) if i % nx != nx - 1]
    data = mesh("Surface grid", coords.tolist(), faces)
    data.polygons.foreach_set("use_smooth", [True] * len(faces))
    m = art.material("Caribbean water", "119696")
    glass = node(m, "BsdfGlass", IOR=1.333, Roughness=0.015, Color=rgb("adedef"))
    contact = node(m, "AmbientOcclusion", Distance=0.27)
    contact.samples = 3
    edge = node(m, "MixRGB", Fac=contact.outputs["AO"], Color1=rgb("134954"), Color2=rgb("adedef"))
    connect(m, edge.outputs[0], glass.inputs["Color"])
    pos = node(m, "TexCoord").outputs["Object"]
    ripples = node(m, "TexNoise", Vector=pos, Scale=8, Detail=4, Roughness=0.58)
    ripples.noise_dimensions = "4D"
    for i, f in enumerate(replay["frames"], 1):
        ripples.inputs["W"].default_value = 0.85 * f["t_s"]
        ripples.inputs["W"].keyframe_insert(data_path="default_value", frame=i)
    bump = node(m, "Bump", Height=ripples.outputs[0], Strength=0.4, Distance=0.038)
    if CUSTOM:
        bump.inputs["Strength"].default_value *= min(1, abs(replay["wind_mps"]) / 15)
    connect(m, bump.outputs[0], glass.inputs["Normal"])
    connect(m, glass.outputs[0], m.node_tree.nodes.get("Material Output").inputs["Surface"])
    name = "Water • directional spectrum" if IRREGULAR else "Water • incident wave + wind ripples"
    if CUSTOM:
        name = "Water • regular wave"
    water = attach(c, name, data, m=m)
    if IRREGULAR or CUSTOM:
        water["grid_shape"] = (ny, nx)
    water.visible_shadow = False
    water.shape_key_add(name="Mean surface")
    times = np.array([f["t_s"] for f in replay["frames"]])
    if IRREGULAR:
        modes = directional_modes(w, xx[0], yy[:, 0], times)
    else:
        modes = regular_modes(w, coords, times)
    waves = []
    for name, basis, weights in modes:
        key = water.shape_key_add(name=name, from_mix=False)
        key.slider_min = -1
        coords[:, 2] = basis
        key.data.foreach_set("co", coords.ravel())
        factors = []
        for frame, value in enumerate(weights, 1):
            key.value = value
            key.keyframe_insert(data_path="value", frame=frame)
            factors.append(key.value)
        waves.append((basis.reshape((ny, nx)), np.array(factors)))

    def elevation(u, v):
        a = (u - xx[0, 0]) / (xx[0, 1] - xx[0, 0])
        b = (v - yy[0, 0]) / (yy[1, 0] - yy[0, 0])
        i, j = a.astype(int), b.astype(int)
        s, t = a - i, b - j
        return sum(
            (
                field[j, i] * (1 - s) * (1 - t)
                + field[j + 1, i] * (1 - s) * t
                + field[j, i + 1] * s * (1 - t)
                + field[j + 1, i + 1] * s * t
            )
            * factor
            for field, factor in waves
        )

    bottom = art.material("Sand and seagrass", "31afaf", flat=True)
    uv = node(bottom, "TexCoord").outputs["Object"]
    reefs = node(bottom, "TexNoise", Vector=uv, Scale=0.38, Detail=6, Roughness=0.69)
    colors = node(bottom, "ValToRGB", Fac=reefs.outputs[0]).color_ramp
    colors.elements[0].position = 0.3
    colors.elements[0].color = rgb("001627")
    colors.elements[1].position = 0.7
    colors.elements[1].color = rgb("0d998e")
    warp = node(bottom, "TexNoise", Vector=uv, Scale=1.1, Detail=2)
    distort = node(bottom, "VectorMath")
    distort.operation = "ADD"
    connect(bottom, uv, distort.inputs[0])
    connect(bottom, warp.outputs["Color"], distort.inputs[1])
    light = node(bottom, "TexVoronoi", Vector=distort.outputs[0], Scale=2.35)
    light.feature = "DISTANCE_TO_EDGE"
    stripes = node(bottom, "ValToRGB", Fac=light.outputs[0])
    stripes.color_ramp.elements[0].color = rgb("7fffe7")
    stripes.color_ramp.elements[1].position = 0.06
    stripes.color_ramp.elements[1].color = rgb("042734")
    mix = node(
        bottom,
        "MixRGB",
        Fac=0.24,
        Color1=bottom.node_tree.nodes.get("Color Ramp").outputs[0],
        Color2=stripes.outputs[0],
    )
    connect(bottom, mix.outputs[0], bottom.node_tree.nodes.get("Emission").inputs["Color"])
    bottom.node_tree.nodes.get("Emission").inputs["Strength"].default_value = 1.15
    bed = mesh(
        "Schematic bottom",
        [(a, b, -replay["depth_m"]) for a, b in [(-60, -40), (140, -40), (140, 140), (-60, 140)]],
        [(0, 1, 2, 3)],
    )
    attach(c, "Schematic bottom", bed, m=bottom)

    return elevation


def sprig(id, materials, rng):
    pts = []
    faces = []
    colors = []
    for _ in range(19):
        angle = rng.uniform(0, tau)
        root = Vector((rng.gauss(0, 0.022), rng.gauss(0, 0.027), rng.uniform(-0.024, 0.012)))
        along = Vector((cos(angle), sin(angle), rng.uniform(-0.25, 0.28)))
        perp = Vector((-sin(angle), cos(angle), rng.uniform(-0.2, 0.2)))
        for j in range(8):
            stem = root + along * j * 0.009
            leaf = stem + perp * rng.uniform(0.012, 0.026) * (-1) ** j + along * 0.012
            leaf.z += rng.uniform(-0.015, 0.012)
            middle = (leaf + stem) / 2
            middle.z += 0.005
            width = along * 0.004
            k = len(pts)
            pts.extend([stem, middle + width, leaf, middle - width])
            faces.extend([(k, k + 1, k + 2), (k, k + 2, k + 3)])
            colors.extend([rng.randrange(4)] * 2)
            if rng.random() < 0.27:
                k = len(pts)
                pts.extend(
                    [
                        leaf + Vector(axis) * 0.0035
                        for axis in (
                            (1, 0, 0),
                            (0, 1, 0),
                            (-1, 0, 0),
                            (0, -1, 0),
                            (0, 0, 1),
                            (0, 0, -1),
                        )
                    ]
                )
                for h in range(4):
                    faces.extend([(k + h, k + (h + 1) % 4, k + 4), (k + (h + 1) % 4, k + h, k + 5)])
                    colors.extend([3, 2])
    data = mesh(f"Sargassum • sprig {id}", pts, faces)
    for m in materials:
        data.materials.append(m)
    data.polygons.foreach_set("material_index", colors)
    return data


def drift(c, replay, elevation):
    rng = random.Random(56)
    palette = [
        fabric(f"Fronds • {col}", col, 0.39) for col in ("673203", "905309", "bd6e0c", "d89e28")
    ]
    library = [sprig(i, palette, rng) for i in range(8)]
    boom = np.asarray([f["boom"] for f in replay["frames"]])
    ts = np.asarray([f["t_s"] for f in replay["frames"]])
    for x, size, extent in [
        (48.58, 35, 0.2),
        (49.23, 5, 0.08),
        (50.73, 62, 0.35),
        (51.27, 21, 0.19),
        (52.34, 11, 0.12),
        (53.45, 51, 0.28),
        (55.22, 12, 0.19),
    ]:
        for _ in range(size):
            p = x + rng.gauss(0, extent)
            u = p / boom[0, 1, 0]
            i = int(u)
            a = boom[:, i, :] * (1 - (u - i)) + boom[:, i + 1, :] * (u - i)
            offset = 0.075 + abs(rng.gauss(0, extent * 0.84))
            if rng.random() < 0.11:
                offset += rng.uniform(0.18, 0.96)
            if abs(round(p) - p) < 0.2:
                offset += 0.22
            phase = rng.uniform(0, tau)
            xx = a[:, 0] + 0.018 * np.cos(1.1 * ts + phase)
            yy = a[:, 1] - offset + 0.018 * np.sin(2 * ts + phase)
            zz = elevation(xx, yy) + rng.uniform(-0.006, 0.013)
            o = attach(c, "Raft • illustrative", rng.choice(library))
            o.rotation_euler.z = phase
            o.scale = (rng.uniform(0.65, 1.4),) * 3
            locations = np.column_stack([xx, yy, zz])
            for frame, loc in enumerate(locations, 1):
                o.location = loc
                o.keyframe_insert(data_path="location", frame=frame)


def moorings(c, replay):
    spec = replay["assumptions"]
    for part, col in (("rope", "af9567"), ("chain", "393637")):
        finish = fabric(part, col, 0.63)
        radius = spec[part]["diameter_m"] / 2
        for i, base in enumerate(replay["frames"][0]["lines"]):
            cut = base["chain_end"]
            section = slice(0, cut + 1) if part == "chain" else slice(cut, None)
            o = art.curve(c, f"{base['id']} • {part}", [base["nodes"][section]], finish, radius)
            points = o.data.splines[0].points
            for frame, row in enumerate(replay["frames"], 1):
                segment = row["lines"][i]["nodes"][section]
                for point, p in zip(points, segment, strict=True):
                    point.co = (*p, 1)
                    point.keyframe_insert(data_path="co", frame=frame)


def shot(scene, c, replay):
    world = bpy.data.worlds.new("Coastal daylight")
    scene.world = world
    sky = node(world, "TexSky")
    sky.sun_elevation = radians(37)
    sky.sun_rotation = radians(129)
    sky.sun_disc = False
    sky.sun_size = radians(1.1)
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Strength"].default_value = 0.22
    connect(world, sky.outputs[0], bg.inputs[0])
    sun = bpy.data.lights.new("Afternoon sun", "SUN")
    sun.energy = 4.4
    sun.angle = radians(0.74)
    light = attach(c, sun.name, sun)
    light.rotation_euler = Vector((-3.9, -3.15, -5.25)).to_track_quat("-Z", "Y").to_euler()
    fill = bpy.data.lights.new("Bright sky", "SUN")
    fill.energy = 1.95
    fill.angle = radians(24)
    side = attach(c, fill.name, fill)
    side.rotation_euler = Vector((-0.3, 3, -4)).to_track_quat("-Z", "Y").to_euler()
    camera = bpy.data.cameras.new("Waterline • 45 mm")
    camera.lens = 45
    camera.dof.use_dof = True
    camera.dof.aperture_fstop = 5.6
    view = attach(c, camera.name, camera)
    scene.camera = view
    offset = Vector((-3.95, -3.65, 2.85))
    view.rotation_euler = (-offset).to_track_quat("-Z", "Y").to_euler()
    camera.dof.focus_distance = offset.length - 0.55
    target = np.asarray([row["boom"][len(row["boom"]) // 2] for row in replay["frames"]])
    center = target.mean(axis=0)
    for i, position in enumerate(target, 1):
        focus = center + (position - center) * (0.75, 0.52, 0.74)
        if CUSTOM:
            focus = position + np.clip(focus - position, -0.45, 0.45)
        view.location = Vector(focus) + offset
        view.keyframe_insert(data_path="location", frame=i)


def build(replay):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = "Half Moon Bay • SWAN D" if IRREGULAR else "Half Moon Bay • Case 1"
    if CUSTOM:
        scene.name = f"Half Moon Bay • {display_name(replay)}"
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 36
    scene.render.use_persistent_data = True
    scene.cycles.max_bounces = 6
    scene.cycles.use_denoising = True
    scene.cycles.sample_clamp_indirect = 6
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1200
    scene.render.fps = replay["fps"]
    scene.view_settings.look = "AgX - High Contrast"
    scene.frame_end = len(replay["frames"])
    scene.unit_settings.system = "METRIC"
    arm = rig(art.collection(scene, "Motion"), replay["frames"])
    boom(art.collection(scene, "Okean-Net 18/150"), arm)
    center = np.mean([f["boom"][len(f["boom"]) // 2][:2] for f in replay["frames"]], axis=0)
    height = ocean(art.collection(scene, "Sea"), replay, center)
    if not CUSTOM or replay["blocked_fraction"] > 0:
        drift(art.collection(scene, "Rafts • illustrative"), replay, height)
    moorings(art.collection(scene, "MoorDyn • six legs"), replay)
    shot(scene, art.collection(scene, "Camera"), replay)
    hero = peak_frame(replay) if CUSTOM or IRREGULAR else DEFAULT_HERO
    scene.frame_set(hero)
    return scene


def workspace(scene, replay):
    scene["replay"] = "Custom regular wave" if CUSTOM else SOURCE
    scene["origin_utm16n_m"] = replay["reach"]["origin_utm16n_m"]
    scene["grid_bearing_deg"] = replay["reach"]["grid_bearing_deg"]
    scene["depth_m"] = replay["depth_m"]
    if CUSTOM:
        scene["wave"] = {
            key: float(replay["wave"][key]) for key in ("amplitude_m", "k_rad_m", "omega_rad_s")
        }
        for key in ("current_mps", "wind_mps", "blocked_fraction"):
            scene[key] = float(replay[key])
        scene["peak_frame"] = scene.frame_current
        scene["case"] = display_name(replay)
    else:
        scene["wave"] = {key: value for key, value in replay["wave"].items() if key != "components"}
    if IRREGULAR:
        scene["seed"] = replay["seed"]
        scene["excerpt_start_s"] = replay["excerpt_start_s"]
        scene["component_count"] = len(replay["wave"]["components"])
        scene["full_duration_s"] = replay["full_duration_s"]
    scene["sample_start_s"] = replay["frames"][0]["t_s"]
    info = bpy.data.texts.new("ABOUT THIS REPLAY")
    title = "SWAN D" if IRREGULAR else "CASE 1"
    label = "directional SWAN D" if IRREGULAR else "case1"
    water = "sum over all directional SWAN bins" if IRREGULAR else "prescribed regular wave"
    if CUSTOM:
        title = f"CUSTOM    /    {display_name(replay)}"
        label = "custom regular wave"
    info.write(f"""HALF MOON BAY    /    AKUMAL     •     {title}

Play frames 1–{scene.frame_end - 1} at {scene.render.fps} fps. Frame {scene.frame_end} is the inclusive endpoint at {replay["frames"][-1]["t_s"]:g} s.
F12 renders the current frame in Cycles. Use solid shading for navigation.
The camera follows part of the central fairlead movement. The solid viewport
shows an opaque surface. Use Rendered shading to inspect the skirt through it.

This is an uncalibrated 100 m interior reach of the main alignment.
+X follows the reach. +Y points shoreward. +Z points up in metres.
The local origin, reach bearing, depth and wave parameters are scene properties.
All replay coordinates are baked into Blender. No external assets are needed.

Motion uses the sampled {label} replay. Positions at the simulated stations drive
the screen by linear interpolation. The six leg centrelines follow MoorDyn
node samples, with smooth cylinders representing rope and chain. The incident
wave is the {water} evaluated in space and time. The local
screen stays upright, with the catalogue 0.5 m freeboard and 1 m draft
relative to each support, nominal 18 mm mesh and 20 mm tension ropes.

This illustration of simulated motion cannot establish field safety.
The short wind ripples, sargassum mats, fitting shapes and seabed appearance
are visual details. Rafts follow nearby water heights with illustrative drift.
The model does not resolve turbulence, retention or individual plant forces.
No field GPS point is assigned to a simulated mooring.

Screen reference • Okeanis SP_01.1/PR_368.01 (17 July 2020)
Reach depth • Cerdeira-Estrada et al. (2022), CONABIO ArrecifeSAM
Alignment • Google My Maps GPS, April 2026
""")
    if IRREGULAR:
        info.write(f"""
Directionally spread SWAN D    /    Seed {scene["seed"]}
The {scene["full_duration_s"]:g} s run is shown here from {scene["excerpt_start_s"]:.3f} s.
Phase angles are relative to the start of the excerpt.
The surface uses a temporal SVD of {scene["component_count"]} directional components.
Wind ripples perturb the shading only. Peak fairlead tension occurs at frame {scene.frame_current}.
""")
    if CUSTOM:
        sample = replay["frames"][scene.frame_current - 1]
        peak = max(sample["lines"], key=lambda line: line["tension_N"])
        info.write(f"""
Wave height {2 * scene["wave"]["amplitude_m"]:g} m    /    Period {tau / scene["wave"]["omega_rad_s"]:g} s
Current {scene["current_mps"]:g} m/s    /    Wind {scene["wind_mps"]:g} m/s    /    Blockage {scene["blocked_fraction"]:.1%}
Peak sampled fairlead tension at {peak["id"]} reaches {peak["tension_N"] / 1000:.3f} kN
at frame {scene.frame_current} ({sample["t_s"]:g} s).
The regular surface follows the simulation. Wind ripples affect shading only.
The amount of visible sargassum is schematic. Clean runs omit the rafts.
""")
    for screen in bpy.data.screens:
        for area in screen.areas:
            for space in area.spaces:
                if space.type == "FILE_BROWSER" and space.params:
                    space.params.directory = b"/" * 128
                    space.params.directory = b"//"
                if space.type == "TEXT_EDITOR":
                    space.text = info
                if space.type == "VIEW_3D":
                    space.overlay.show_overlays = False
                    space.shading.color_type = "MATERIAL"
                    space.region_3d.view_location = replay["frames"][scene.frame_current - 1][
                        "boom"
                    ][len(replay["frames"][0]["boom"]) // 2]
                    space.region_3d.view_distance = 6
                    space.region_3d.view_perspective = "CAMERA"
                    space.region_3d.view_camera_zoom = 18
    for m in [*bpy.data.materials, scene.world]:
        if m.node_tree:
            layers = {}

            def position(n, x):
                if n in layers and layers[n] >= x:
                    return
                layers[n] = x
                for input in n.inputs:
                    for link in input.links:
                        position(link.from_node, x + 1)

            for n in m.node_tree.nodes:
                if not any(out.links for out in n.outputs):
                    position(n, 0)
            ys = {}
            for n, x in layers.items():
                n.location = (-300 * x, ys.get(x, 0))
                ys[x] = n.location[1] - (860 if n.type == "BSDF_PRINCIPLED" else 490)


def main():
    if os.environ.get("BARRIER_WAVES", "case1") not in {"case1", "irregular"}:
        raise ValueError("Set BARRIER_WAVES to case1 or irregular")
    replay = json.loads((CUSTOM or ROOT / SOURCE).read_text())
    expected = "swan-d" if IRREGULAR else "case1"
    if CUSTOM:
        validate_custom(replay)
    elif replay["case"] != expected:
        raise ValueError(f"Expected the {expected} replay")
    scene = build(replay)
    workspace(scene, replay)
    if CUSTOM:
        parent = ROOT / "build/custom-waterline"
        parent.mkdir(parents=True, exist_ok=True)
        target = Path(tempfile.mkdtemp(dir=parent, prefix="run-"))
        scene.render.filepath = "//waterline.png"
    else:
        target = ROOT / ("build/irregular-blender" if IRREGULAR else "models")
        target.mkdir(parents=True, exist_ok=True)
        scene.render.filepath = (
            "//../reports/irregular.png" if IRREGULAR else "//../reports/waterline.png"
        )
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(
        filepath=str(target / "waterline.blend"), compress=True, relative_remap=False
    )
    if IRREGULAR:
        scene.render.filepath = "//waterline.png"
    preview = os.environ.get("BARRIER_PREVIEW") if CUSTOM or IRREGULAR else None
    if preview == "1":
        scene.render.resolution_percentage = 45 if CUSTOM else 60
        scene.cycles.samples = 8 if CUSTOM else 14
    if preview != "0":
        bpy.ops.render.render(write_still=True)
    if CUSTOM:
        print(f"CUSTOM_WATERLINE={target.relative_to(ROOT)}/waterline.blend")


if __name__ == "__main__":
    main()
