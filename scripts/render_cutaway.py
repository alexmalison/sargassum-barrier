"""Render one Case 1 period, exposing the two moorings on the 50 m net post.

Run with Blender in background mode, factory settings and -t 2.
CUTAWAY_PREVIEW=1 writes three representative stills instead of the film.
"""

import json
import math
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_blender as art  # noqa: E402
from custom_waterline import validate_connections, validate_custom  # noqa: E402

bpy, Vector = art.bpy, art.Vector
OUT = art.ROOT / "build/motion-cutaway"
CASE = json.loads((art.ROOT / "data/derived/sim/case1.json").read_text())
SPEC = CASE["assumptions"]
RIG = SPEC["bridle"]
FOOT, TOP = -SPEC["draft_m"], SPEC["freeboard_m"]
POST = 50
SUPPORTS = 8
WIDTH, HEIGHT = 1280, 720
SPAN = 4.5
FPS = 24
COUNT = 120


def cycle():
    validate_custom(CASE)
    validate_connections(CASE)
    if CASE["case"] != "case1" or not math.isclose(
        2 * math.pi / CASE["wave"]["omega_rad_s"], COUNT / FPS
    ):
        raise ValueError("Expected the 5 s regular Case 1 simulation")
    rows = CASE["frames"][-COUNT - 1 : -1]
    if len(rows) != COUNT:
        raise ValueError("Need one complete sampled period excluding its repeated endpoint")
    for row in rows:
        x, y, z = row["boom"][POST]
        if x != 50:
            raise ValueError("The post at 50 m is missing")
        for line in pair(row):
            for part, end in (("bridle_upper", TOP), ("bridle_lower", FOOT)):
                if math.dist(line[part][0], (x, y, z + end)) > 0.0001:
                    raise ValueError(f"{line['id']} {part} detached from post at {row['t_s']} s")
    return rows


def pair(row):
    lines = {line["id"]: line for line in row["lines"]}
    return lines["I1"], lines["O3"]


def set_path(obj, xyz):
    for point, pos in zip(obj.data.splines[0].points, xyz, strict=True):
        point.co = (*pos, 1)


def artwork(scene, stage):
    """Camera coordinates in pixels, using a dark backdrop in place of opaque water."""
    scale = SPAN / WIDTH
    ivory = art.material("Ink", art.WHITE, flat=True)
    mint = art.material("Seafoam", art.MINT, flat=True)
    gold = art.material("Gold key", "ffbd4c", flat=True)
    muted = art.material("Mist", "bcdae6", flat=True)

    def place(obj, x, y, depth=2):
        obj.parent = scene.camera
        obj.location = ((x - WIDTH / 2) * scale, (HEIGHT / 2 - y) * scale, -depth)
        obj.scale = (scale,) * 3
        obj.visible_diffuse = obj.visible_glossy = obj.visible_shadow = False

    def text(x, y, body, size, color=ivory, alignment="LEFT"):
        font = bpy.data.curves.new(body, "FONT")
        font.body, font.size, font.align_x = body, size, alignment
        place(art.attach(stage, body, font, m=color), x, y)

    def rule(x, y, length, radius, color):
        obj = art.curve(stage, "Rule", [[(0, 0, 0), (length, 0, 0)]], color, radius)
        place(obj, x, y)

    bg = art.material("Deep water", art.NAVY, flat=True)
    coord = art.node(bg, "TexCoord").outputs["Generated"]
    vertical = art.node(bg, "SeparateXYZ", Vector=coord).outputs["Y"]
    ramp = art.node(bg, "ValToRGB", Fac=vertical)
    stops = ramp.color_ramp.elements
    stops[0].color = art.rgb("04192e")
    stops[1].color = art.rgb("082136")
    stops.new(0.53).color = art.rgb("085369")
    ramp.color_ramp.interpolation = "EASE"
    art.connect(bg, ramp.outputs[0], bg.node_tree.nodes["Emission"].inputs["Color"])
    backdrop = art.mesh(
        "Gradient", [(-2, 2, 0), (-2, -722, 0), (1282, -722, 0), (1282, 2, 0)], [(0, 1, 2, 3)]
    )
    place(art.attach(stage, "Backdrop", backdrop, m=bg), 0, 0, 40)
    panel = art.mesh(
        "Key", [(-2, 0, 0), (-2, -86, 0), (1282, -86, 0), (1282, 0, 0)], [(0, 1, 2, 3)]
    )
    place(
        art.attach(stage, "Key", panel, m=art.material("Key panel", "04192e", flat=True)), 0, 640, 3
    )
    rule(0, 640, WIDTH, 0.7, art.material("Key rule", "2d5265", flat=True))
    text(44, 49, "H A L F   M O O N   B A Y    /    C A S E   1", 18, mint)
    text(41, 100, "Paired moorings", 50)
    text(44, 137, "Simulation at the 50 m post", 22, muted)
    rule(43, 676, 43, 3.2, gold)
    text(101, 683, "Bridles", 24)
    rule(216, 676, 43, 3.2, ivory)
    text(274, 683, "Mooring ropes", 24)
    text(
        1236,
        683,
        "Straight bridle lines show the attachments, even when slack.",
        22,
        muted,
        "RIGHT",
    )


def net(stage):
    orange = art.material("HDPE", "ff4617")
    orange.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.23
    black = art.material("Sleeves", "252a34")
    steel = bpy.data.materials["Marine hardware • satin"]
    posts = []
    for j in range(SUPPORTS):
        label = f"Post {POST + j}"
        pole = art.curve(
            stage, label, [[(0, 0, FOOT), (0, 0, TOP)]], orange, 0.025 if j == 0 else 0.022, 4
        )
        art.floats(stage, label, [(0, 0)], orange)
        stage.objects[label + " • stacked floats"].parent = pole
        for zs, radius, m in [
            ((-0.84, -0.51, -0.24, 0.27, 0.43), 0.008, black),
            ((FOOT, TOP), 0.022, steel),
        ]:
            paths = [[(0, 0, z - radius), (0, 0, z + radius)] for z in zs]
            art.curve(
                stage, label + " • fitting", paths, m, 0.037 if m == steel else 0.027, 4
            ).parent = pole
        posts.append(pole)
    edges = []
    for label, z, radius in art.screen_edges(FOOT, TOP):
        finish = black if label == "leadline" else orange
        obj = art.curve(stage, label, [[(j, 0, z) for j in range(SUPPORTS)]], finish, radius, 3)
        edges.append((obj, z))
    verts = [(j, 0, z) for j in range(SUPPORTS) for z in (FOOT, TOP)]
    data = art.mesh("Net", verts, [(k, k + 2, k + 3, k + 1) for k in range(0, len(verts) - 2, 2)])
    uv = data.uv_layers.new()
    for loop, tex in zip(data.loops, uv.data, strict=True):
        x, _, z = verts[loop.vertex_index]
        tex.uv = (x, z)
    weave = art.netting()
    shader = weave.node_tree.nodes["Principled BSDF"]
    mask = shader.inputs["Alpha"].links[0].from_socket
    mix = art.node(weave, "MixShader", Fac=mask)
    art.connect(weave, art.node(weave, "BsdfTransparent").outputs[0], mix.inputs[1])
    art.connect(
        weave, art.node(weave, "Emission", Color=art.rgb("a0c2cc")).outputs[0], mix.inputs[2]
    )
    art.connect(weave, mix.outputs[0], weave.node_tree.nodes["Material Output"].inputs["Surface"])
    weave.node_tree.nodes.remove(shader)
    art.attach(stage, "Attached mesh", data, m=weave).visible_shadow = False

    def update(boom):
        centres = boom[POST : POST + SUPPORTS]
        for j, (pole, (x, y, z)) in enumerate(zip(posts, centres, strict=True)):
            pole.location = (x, y, z)
            for k, dz in enumerate((FOOT, TOP)):
                data.vertices[2 * j + k].co = (x, y, z + dz)
        data.update()
        for obj, dz in edges:
            set_path(obj, [(x, y, z + dz) for x, y, z in centres])

    return update


def rigging(stage, initial):
    parts = art.buoy_parts(RIG)
    gold = art.material("Bridles", "ffb034")
    ivory = art.material("Rope", "f4e5c7")
    hardware = {}
    for line in pair(initial):
        name = line["id"]
        eye = art.buoy(stage, name, parts, math.pi / 2)
        curves = {}
        for key in ("bridle_upper", "bridle_lower", "nodes"):
            rope = key == "nodes"
            radius = (SPEC["rope"] if rope else RIG)["diameter_m"] / 2
            curves[key] = art.curve(
                stage, name + " • " + key, [line[key]], ivory if rope else gold, radius, 4
            )
        hardware[name] = (eye, curves)

    def update(row):
        for line in pair(row):
            eye, curves = hardware[line["id"]]
            eye.location = line["nodes"][-1]
            for key, obj in curves.items():
                set_path(obj, line[key])

    return update


def studio(material, camera):
    """Deterministic normal-based studio lighting avoids denoising away the fine weave."""
    material.node_tree.nodes.clear()
    normal = art.node(material, "NewGeometry").outputs["Normal"]
    light = Vector((-0.4, -0.58, 0.82)).normalized()
    half = (light + camera.normalized()).normalized()

    def cosine(direction):
        dot = art.node(material, "VectorMath")
        dot.operation = "DOT_PRODUCT"
        art.connect(material, normal, dot.inputs[0])
        dot.inputs[1].default_value = direction
        return art.calculation(material, "MAXIMUM", dot.outputs["Value"], 0)

    def tinted(a, b, factor):
        return art.node(material, "MixRGB", Fac=factor, Color1=a, Color2=b).outputs[0]

    rgb = material.diffuse_color
    base = tinted((rgb[0] * 0.38, rgb[1] * 0.46, rgb[2] * 0.64, 1), rgb, cosine(light))
    shine = art.calculation(
        material, "POWER", cosine(half), 68 if "hardware" in material.name else 105
    )
    rim = art.calculation(
        material, "POWER", art.calculation(material, "SUBTRACT", 1, cosine(camera.normalized())), 3
    )
    base = tinted(base, art.rgb("c3eff4"), art.calculation(material, "MULTIPLY", rim, 0.22))
    color = tinted(base, art.rgb("fff8eb"), art.calculation(material, "MULTIPLY", shine, 0.75))
    art.node(
        material, "OutputMaterial", Surface=art.node(material, "Emission", Color=color).outputs[0]
    )


def verify_pose(stage, row):
    """Compare evaluated post, mesh and pin coordinates before rendering."""

    def close(a, b):
        if not math.dist(a, b) < 0.0001:
            raise ValueError(f"Connection mismatch at {row['t_s']} s: {tuple(a)} vs {tuple(b)}")

    bpy.context.view_layer.update()
    net = stage.objects["Attached mesh"]
    for j in range(SUPPORTS):
        pole = stage.objects[f"Post {POST + j}"]
        for k, p in enumerate(pole.data.splines[0].points):
            close(pole.matrix_world @ p.co.xyz, net.matrix_world @ net.data.vertices[2 * j + k].co)
    for line in pair(row):
        prefix = line["id"] + " • "
        for key, fitting in (
            ("bridle_upper", "upper pin"),
            ("bridle_lower", "lower pin"),
            ("nodes", "lower pin"),
        ):
            pin = stage.objects[prefix + fitting]
            midpoint = (Vector(pin.bound_box[0]) + Vector(pin.bound_box[6])) / 2
            cord = stage.objects[prefix + key]
            points = cord.data.splines[0].points
            close(pin.matrix_world @ midpoint, cord.matrix_world @ points[-1].co.xyz)
            for p, reference in zip(points, line[key], strict=True):
                close(cord.matrix_world @ p.co.xyz, reference)


def render(rows, preview):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    stage = art.setup(scene)
    scene.cycles.device = "CPU"
    scene.cycles.samples = 20
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_min_samples = 4
    scene.cycles.adaptive_threshold = 0.025
    scene.cycles.use_denoising = False
    scene.cycles.denoising_use_gpu = False
    scene.cycles.max_bounces = 0
    scene.cycles.use_animated_seed = False
    render = scene.render
    render.threads_mode = "FIXED"
    render.threads = 2
    render.use_persistent_data = True
    render.resolution_x, render.resolution_y = WIDTH, HEIGHT
    render.resolution_percentage = 100
    render.image_settings.file_format = "PNG"
    render.image_settings.color_mode = "RGB"
    render.image_settings.compression = 10
    cam = art.camera(stage, "Cutaway", (0, 0, 0), 20, -48, 18, SPAN)
    scene.camera = cam
    offset = cam.location.copy()
    centre_y = sum(f["boom"][POST][1] for f in rows) / len(rows)
    pose = rigging(stage, rows[0])
    curtain = net(stage)
    for m in bpy.data.materials:
        if m.node_tree and m.node_tree.nodes.get("Principled BSDF"):
            studio(m, offset)
    artwork(scene, stage)
    folder = OUT / ("preview" if preview else "frames")
    folder.mkdir(parents=True, exist_ok=True)
    for i in (0, 48, 84) if preview else range(COUNT):
        frame = rows[i]
        x, y, z = frame["boom"][POST]
        cam.location = offset + Vector((x, centre_y + 0.8 * (y - centre_y), z * 0.88 - 0.23))
        pose(frame)
        curtain(frame["boom"])
        verify_pose(stage, frame)
        render.filepath = str(folder / f"{i:04d}.png")
        bpy.ops.render.render(write_still=True)
    if not preview:
        subprocess.run(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-y",
                "-threads",
                "2",
                "-filter_threads",
                "1",
                "-framerate",
                str(FPS),
                "-i",
                str(folder / "%04d.png"),
                "-frames:v",
                str(COUNT),
                "-c:v",
                "libx264",
                "-threads",
                "2",
                "-crf",
                "15",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                str(OUT / "cutaway.mp4"),
            ],
            check=True,
        )


if __name__ == "__main__":
    render(cycle(), os.environ.get("CUTAWAY_PREVIEW") == "1")
