"""Render the bay fly-in from the survey model without modifying the .blend file.

blender -b models/half-moon-bay.blend -t 4 --python-exit-code 1 --python scripts/film_site.py
Append -- --cuda for Cycles CUDA. Append -- --preview for three stills in a fresh folder.
Run the same command to resume an interrupted render with the same inputs and styling.
"""

import argparse
import json
import sys
import tempfile
from math import cos, radians, sin, tau
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_blender as art  # noqa: E402

N = 144
RELIEF = 4
MAX_DEPTH_COLOR_M = 17
OUTPUT = art.ROOT / "build/film-site"
REACH = json.loads((art.ROOT / "data/derived/sim/case1.json").read_text())["reach"]
START = REACH["start_chainage_m"]
MID = Vector((1320, 540))
NAVY = "072037"


def color(h):
    def linear(v):
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4

    return tuple(linear(v / 255) for v in bytes.fromhex(h)) + (1,)


def ramp(m, source, levels):
    node = art.node(m, "ValToRGB", Fac=source)
    r = node.color_ramp
    r.elements.remove(r.elements[1])
    for i, (position, h) in enumerate(levels):
        e = r.elements.new(position) if i else r.elements[0]
        e.position = position
        e.color = color(h)
    return node


def material(name, levels, terrain=False):
    m = art.material(name, levels[-1][1], flat=True)
    surface = m.node_tree.nodes["Emission"]
    geometry = art.node(m, "NewGeometry")
    if terrain:
        z = art.node(m, "SeparateXYZ", Vector=geometry.outputs["Position"]).outputs["Z"]
        source = art.calculation(m, "DIVIDE", z, -RELIEF * MAX_DEPTH_COLOR_M)
    else:
        dot = art.node(m, "VectorMath")
        dot.operation = "DOT_PRODUCT"
        for i, key in enumerate(("Normal", "Incoming")):
            art.connect(m, geometry.outputs[key], dot.inputs[i])
        source = dot.outputs["Value"]
    palette = ramp(m, source, levels)
    pigment = palette.outputs[0]
    if terrain:
        palette.color_ramp.interpolation = "EASE"
        # Keep metre contours legible across slopes and zoom levels.
        axis = art.node(m, "SeparateXYZ", Vector=geometry.outputs["True Normal"]).outputs["Z"]
        gradient = art.calculation(
            m,
            "SQRT",
            art.calculation(m, "SUBTRACT", 1, art.calculation(m, "MULTIPLY", axis, axis)),
            0,
        )
        metres = art.node(m, "Value")
        metres.name = "Map resolution"
        halfwidth = art.calculation(m, "MULTIPLY", gradient, metres.outputs[0])
        distance = art.calculation(m, "PINGPONG", art.calculation(m, "ABSOLUTE", z, 0), RELIEF / 2)
        line = art.node(m, "MapRange", Value=distance, From_Max=halfwidth, To_Min=0.17, To_Max=0)
        line.interpolation_type = "SMOOTHSTEP"
        pigment = art.node(
            m, "MixRGB", Fac=line.outputs[0], Color1=pigment, Color2=color("95f3e7")
        ).outputs[0]
    x = art.node(m, "SeparateXYZ", Vector=art.node(m, "TexCoord").outputs["Window"]).outputs["X"]
    mask = art.node(m, "MapRange", Value=x, From_Min=0.28, From_Max=0.46)
    mask.interpolation_type = "SMOOTHSTEP"
    tint = art.node(m, "MixRGB", Fac=mask.outputs["Result"], Color1=color(NAVY), Color2=pigment)
    art.connect(m, tint.outputs[0], surface.inputs["Color"])
    if terrain:
        surface.inputs["Strength"].default_value = 0.71
        diffuse = art.node(m, "BsdfDiffuse", Color=tint.outputs[0])
        add = art.node(m, "AddShader")
        art.connect(m, surface.outputs[0], add.inputs[0])
        art.connect(m, diffuse.outputs[0], add.inputs[1])
        art.connect(m, add.outputs[0], m.node_tree.nodes["Material Output"].inputs["Surface"])
    return m


def section(points):
    length = 0.0
    out = []
    for a, b in zip(points, points[1:]):
        d = (b - a).length
        lo = max(length, START)
        hi = min(length + d, START + 100)
        if hi > lo:
            if not out:
                out.append(a.lerp(b, (lo - length) / d))
            out.append(a.lerp(b, (hi - length) / d))
        length += d
    assert abs(sum((a - b).length for a, b in zip(out, out[1:])) - 100) < 0.002
    origin = Vector(
        [p - q for p, q in zip(REACH["origin_utm16n_m"], art.SITE["origin_m"], strict=True)] + [0]
    )
    assert (out[0] - origin).length < 0.005
    bearing = radians(REACH["grid_bearing_deg"])
    chord = (out[-1] - out[0]).normalized()
    assert (chord - Vector((sin(bearing), cos(bearing), 0))).length < 0.0001
    return out


def map_objects(scene):
    c = art.collection(scene, "Site • survey")
    bed = bpy.data.objects["Seabed • native samples"]
    terrain = art.attach(c, "Site • terrain", bed.data.copy())
    terrain.scale.z = RELIEF
    terrain.data.materials[0] = material(
        "Relief",
        [
            (z / MAX_DEPTH_COLOR_M, col)
            for z, col in [
                (0, "ebe6b7"),
                (1.9, "76d9c3"),
                (4, "18b8b1"),
                (6, "0995a7"),
                (8.5, "08719b"),
                (12, "104973"),
                (MAX_DEPTH_COLOR_M, "0a2547"),
            ]
        ],
        True,
    )
    sun = bpy.data.lights.new("Raking light", "SUN")
    sun.energy = 1.05
    sun.angle = radians(4)
    light = art.attach(c, "Site • light", sun)
    light.rotation_euler = Vector((0.55, -0.18, -1)).to_track_quat("-Z", "Y").to_euler()
    route = []
    for name, levels in [
        ("Main", [(0, "af4b19"), (0.55, "ff8421"), (1, "ffa32b")]),
        ("Extension", [(0, "c35017"), (0.55, "ffb22c"), (1, "ffdc62")]),
    ]:
        points = [v.co.xyz for v in bpy.data.objects[name].data.splines[0].points]
        route.append(art.curve(c, "Site • " + name, [points], material(name, levels), 4, 4))
        if name == "Main":
            test = section(points)
    reach = art.curve(
        c,
        "Site • 100 m",
        [test],
        material(
            "Selected reach", [(0, "c33919"), (0.65, "ff5424"), (0.73, "fff6cd"), (1, "fff6cd")]
        ),
        7,
        5,
    )
    discs = []
    for p in (test[0], test[-1]):
        pts = [(cos(tau * i / 80), sin(tau * i / 80), 0) for i in range(80)]
        layers = []
        for h, size in [(NAVY, 1), ("fff6cd", 0.84), ("ff5c1e", 0.6), ("fff6cd", 0.36)]:
            data = art.mesh("Circle", pts, [tuple(range(80))])
            layers.append(
                (art.attach(c, "Reach endpoint", data, p, art.material("Ring", h, flat=True)), size)
            )
        discs.append((p, layers))
    markers = []
    fixes = bpy.data.collections["03  /  GPS surface fixes"].objects
    for role, base, top in [
        ("candidate", "a1c9d2", "fffbf1"),
        ("station", "f39f18", "fff48b"),
        ("unclassified", "923ae0", "f3b0ff"),
    ]:
        data = bpy.data.meshes[f"GPS glyph • {role}"].copy()
        data.materials[0] = material(role, [(0, base), (0.95, top)])
        for source in fixes:
            if source["role"] == role:
                o = art.attach(c, "Survey • " + source["label"], data, source.location)
                markers.append((o, role))
    assert len(markers) == 68
    return (
        route,
        reach,
        test,
        discs,
        markers,
        terrain.data.materials[0].node_tree.nodes["Map resolution"].outputs[0],
    )


def motion(scene):
    route, reach, test, discs, markers, resolution = map_objects(scene)
    view = art.camera(scene.collection, "Site • track", (0, 0, 0), 2200, 20, 44, 1540)
    scene.camera = view
    metadata = []
    for frame in range(1, N + 1):
        t = (frame - 1) / (N - 1)
        u = t * t * (3 - 2 * t)
        width = 1540 * (235 / 1540) ** u
        scale = width / 1920
        resolution.default_value = scale * 1.65
        resolution.keyframe_insert(data_path="default_value", frame=frame)
        a, b = radians(20 + 11 * u), radians(44 + 6 * u)
        ray = Vector((sin(a) * cos(b), -cos(a) * cos(b), sin(b)))
        q = (-ray).to_track_quat("-Z", "Y")
        focus = Vector((24, 85, 0)).lerp((test[0] + test[-1]) * 0.5, u)
        view.location = focus + ray * 2200 - q @ Vector(((MID.x - 960) * scale, 0, 0))
        view.rotation_euler = q.to_euler()
        view.data.ortho_scale = width
        view.keyframe_insert(data_path="location", frame=frame)
        view.keyframe_insert(data_path="rotation_euler", frame=frame)
        view.data.keyframe_insert(data_path="ortho_scale", frame=frame)
        for o in route:
            o.data.bevel_depth = scale * (5 + 1.5 * u)
            o.data.keyframe_insert(data_path="bevel_depth", frame=frame)
        reach.data.bevel_depth = scale * (9.5 + 3 * u)
        reach.data.keyframe_insert(data_path="bevel_depth", frame=frame)
        for p, layers in discs:
            for i, (o, size) in enumerate(layers):
                o.location = p + ray * (16 + i) * scale
                o.rotation_euler = view.rotation_euler
                o.scale = (size * (15 + 8 * u) * scale,) * 3
                for attr in ("location", "rotation_euler", "scale"):
                    o.keyframe_insert(data_path=attr, frame=frame)
        for marker, role in markers:
            r = scale * (6.6 + 4.6 * u) * (1.15 if role != "candidate" else 1)
            marker.scale = (r,) * 3
            marker.keyframe_insert(data_path="scale", frame=frame)

        def project(p):
            delta = q.inverted() @ (p - focus)
            return [round(MID.x + delta.x / scale, 3), round(MID.y - delta.y / scale, 3)]

        ends = [project(test[0]), project(test[-1])]
        assert all(780 < x < 1810 and 80 < y < 1000 for x, y in ends)
        metadata.append(dict(frame=frame, px_per_m=1 / scale, start=ends[0], end=ends[1]))
    return metadata


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cuda", action="store_true")
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else [])
    scene = bpy.data.scenes.new("Film • survey")
    bpy.context.window.scene = scene
    scene.render.engine = "CYCLES"
    if args.cuda:
        pref = bpy.context.preferences.addons["cycles"].preferences
        pref.compute_device_type = "CUDA"
        pref.refresh_devices()
        for d in pref.devices:
            d.use = d.type == "CUDA"
        if not any(d.use for d in pref.devices):
            raise RuntimeError("No CUDA device available")
        scene.cycles.device = "GPU"
    scene.cycles.samples = 32
    scene.cycles.max_bounces = 0
    scene.cycles.use_denoising = False
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.use_animated_seed = False
    scene.render.use_persistent_data = True
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.fps = 24
    scene.frame_end = N
    scene.view_settings.view_transform = "Standard"
    scene.render.dither_intensity = 0.5
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.compression = 12
    scene.world = bpy.data.worlds.new("Film • navy")
    scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = color(NAVY)
    metadata = motion(scene)
    assert not any(o.type == "FONT" for o in scene.objects)
    OUTPUT.mkdir(exist_ok=True, parents=True)
    folder = Path(tempfile.mkdtemp(prefix="preview-", dir=OUTPUT)) if args.preview else OUTPUT
    record = folder / "camera.json"
    if record.exists():
        if json.loads(record.read_text()) != metadata:
            raise ValueError("Move the previous site render before changing the camera")
    else:
        with record.open("x") as f:
            json.dump(metadata, f, indent=2)
    scene.render.filepath = str(folder / "####")
    scene.render.use_overwrite = False
    scene.render.use_placeholder = False
    frames = (1, N // 2, N) if args.preview else range(1, N + 1)
    if args.preview:
        print(metadata[0], metadata[-1], flush=True)
        for frame in frames:
            scene.frame_set(frame)
            scene.render.filepath = str(folder / f"{frame:04d}.png")
            bpy.ops.render.render(write_still=True)
    else:
        bpy.ops.render.render(animation=True)
    for frame in frames:
        path = folder / f"{frame:04d}.png"
        with path.open("rb") as f:
            header = f.read(24)
            f.seek(-12, 2)
            footer = f.read()
        if (
            header[:8] != b"\x89PNG\r\n\x1a\n"
            or int.from_bytes(header[16:20]) != 1920
            or int.from_bytes(header[20:24]) != 1080
            or footer[4:8] != b"IEND"
        ):
            raise ValueError(f"Inspect incomplete render {path}")


if __name__ == "__main__":
    main()
