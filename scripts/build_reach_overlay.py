"""Append the MoorDyn replay to an existing metric survey and render its locator."""

import json
import sys
from math import ceil, cos, radians, sin
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_blender as art  # noqa: E402

NAME = "04 • Case 1 reach"
CASE = json.loads((art.ROOT / "data/derived/sim/case1.json").read_text())
FRAMES = CASE["frames"]
REACH = CASE["reach"]
ORIGIN = Vector(
    [a - b for a, b in zip(REACH["origin_utm16n_m"], art.SITE["origin_m"], strict=True)] + [0]
)
BEARING = radians(REACH["grid_bearing_deg"])
X = Vector((sin(BEARING), cos(BEARING), 0))
Y = Vector((-cos(BEARING), sin(BEARING), 0))
WIDTH = 183
PEAK, _, PEAK_FRAME, PEAK_LEG = max(
    (line["tension_N"], -i, i, line["id"])
    for i, frame in enumerate(FRAMES, 1)
    for line in frame["lines"]
)
LIMIT = 3000 * max(1, ceil(PEAK / 3000))
SCALE = ("56ecdc", "fbda75", "ff659b")
SPEC = CASE["assumptions"]


def world(x, y, z=0):
    return ORIGIN + X * x + Y * y + Vector((0, 0, z))


def flat(name, color):
    return art.material(name, color, flat=True)


def path(c, name, points, m, radius):
    return art.curve(c, name, [points], m, radius)


def overlay(scene):
    c = art.collection(scene, "Reach • annotations")
    ink = flat("Paper", art.WHITE)
    mint = flat("Aqua", art.MINT)
    muted = flat("Pale slate", "add1e2")
    navy = flat("Deep blue", art.NAVY)
    rule = flat("Divider", "30546a")

    def place(o, x, y, depth=2):
        scale = WIDTH / 2000
        o.parent = scene.camera
        o.location = ((x - 1000) * scale, (600 - y) * scale, -depth)
        o.scale = (scale,) * 3
        o.visible_glossy = o.visible_diffuse = o.visible_shadow = False
        return o

    def rect(x, y, w, h, m, depth=2):
        data = art.mesh("Key", [(0, 0, 0), (w, 0, 0), (w, -h, 0), (0, -h, 0)], [(0, 1, 2, 3)])
        return place(art.attach(c, "Key", data, m=m), x, y, depth)

    def text(x, y, body, size, m=ink):
        data = bpy.data.curves.new(body, "FONT")
        data.body = body
        data.size = size
        return place(art.attach(c, body, data, m=m), x, y)

    rect(1490, -10, 520, 1220, navy, 8)
    rect(-10, -10, 1500, 179, navy, 8)
    rect(-10, 1030, 1500, 180, navy, 8)
    rect(1490, 50, 2, 1100, rule)
    text(
        65,
        61,
        "A K U M A L    /    H A L F   M O O N   B A Y                                      C A S E   1",
        23,
        mint,
    )
    text(61, 134, "Main barrier   /   100 m test reach", 62)
    start = REACH["start_chainage_m"]
    text(1075, 80, f"Chainage   {start:.2f} – {start + 100:.2f} m", 27)
    text(1075, 123, f"Grid bearing   {REACH['grid_bearing_deg']:06.2f}°", 25, muted)
    for x, body, col in [
        (65, "Mapped route", art.ORANGE),
        (385, "Simulated boom", "ffffff"),
        (755, "GPS surface fixes", "ffffff"),
        (1120, "Model endpoints", "b58cf8"),
    ]:
        if x == 755:
            text(x, 1095, "•", 58)
        elif x == 1120:
            rect(x, 1073, 19, 19, flat("Endpoint key", col))
        else:
            rect(x, 1079, 56, 9, flat(body + " key", col))
        text(x + (76 if x < 700 else 42), 1094, body, 29)
    text(
        65,
        1152,
        f"10 m grid at {CASE['depth_m']:.1f} m depth    /    Translucent satellite terrain may cross simulated lines    /    Symbols enlarged",
        24,
        muted,
    )
    text(1550, 84, "M A I N   A L I G N M E N T", 23, mint)
    text(1550, 135, f"{art.SITE['alignments'][0]['length_m']:.2f} m", 41)
    points = art.SITE["alignments"][0]["xy"]

    def locator(x, y):
        return ((x - points[0][0]) * 0.56, (y - points[0][1]) * 0.56, 0)

    place(
        path(c, "Locator", [locator(*p) for p in points], flat("Locator base", "587990"), 4),
        1645,
        465,
        4,
    )
    place(
        path(
            c,
            "Selected 100 m",
            [locator(*world(x, 0).xy) for x in (0, 100)],
            flat("Reach highlight", art.ORANGE),
            10,
        ),
        1645,
        465,
    )
    text(1550, 300, "Test reach", 25)
    rect(1550, 313, 195, 2, muted)
    text(1550, 500, "South", 23, muted)
    text(1845, 135, "North", 23, muted)
    rect(1550, 540, 390, 2, rule)
    text(1550, 610, "Mooring tension", 42)
    text(1550, 654, "At each lower eye   /   kN", 26, muted)
    for j in range(4):
        x = 1620 + 100 * j
        text(x - 8, 724, str((LIMIT // 3000) * j), 24, muted)
        rect(x, 743, 1.5, 321, rule)
    text(
        1550,
        1124,
        f"Peak   {PEAK_LEG}   /   {PEAK / 1000:.2f} kN   /   {FRAMES[PEAK_FRAME - 1]['t_s']:.2f} s",
        25,
        mint,
    )
    return rect, text


def animate(c, label, points, material, r):
    o = path(c, label, points[0], material, r)
    for frame, row in enumerate(points, 1):
        for p, xyz in zip(o.data.splines[0].points, row, strict=True):
            p.co = (*xyz, 1)
            p.keyframe_insert(data_path="co", frame=frame)
    return o


def chart_symbol(symbols, source, radius):
    """Share the metric centreline animation while widening it in the locator render."""
    curve = source.data.copy()
    curve.bevel_depth = radius
    art.attach(symbols, "Symbol • " + source.name, curve)


def curtain(scene, c, boom):
    lower, upper = -SPEC["draft_m"], SPEC["freeboard_m"]
    geometry = [
        [world(x, y, z + dz) for x, y, z in frame["boom"] for dz in (lower, upper)]
        for frame in FRAMES
    ]
    first = geometry[0]
    data = art.mesh(
        "Reach • skirt",
        first,
        [(i, i + 2, i + 3, i + 1) for i in range(0, len(first) - 2, 2)],
    )
    uv = data.uv_layers.new()
    for i, loop in enumerate(data.loops):
        j = loop.vertex_index
        uv.data[i].uv = (FRAMES[0]["boom"][j // 2][0], (lower, upper)[j % 2])
    panel = art.attach(c, "Case 1 • screen", data, m=art.netting())
    panel.shape_key_add(name="Basis")
    keys = data.shape_keys
    keys.use_relative = False
    for t, points in enumerate(geometry, 1):
        if t > 1:
            key = panel.shape_key_add(name=f"Frame {t}", from_mix=False)
            for v, p in zip(key.data, points, strict=True):
                v.co = p
        keys.eval_time = (t - 1) * 10
        keys.keyframe_insert(data_path="eval_time", frame=t)

    material = art.material("Reach • post flotation", "ff4b19")
    ballast = art.material("Reach • ballast sleeve", "272a39")
    for label, z, radius in art.screen_edges(lower, upper):
        cable = boom.data.copy()
        cable.materials.clear()
        cable.bevel_depth = radius
        finish = ballast if label == "leadline" else material
        art.attach(c, "Case 1 • " + label, cable, (0, 0, z), finish)
    supports = art.collection(scene, "Reach • posts and small floats")
    post = path(supports, "Net post • 0", [(0, 0, lower), (0, 0, upper)], material, 0.023)
    art.floats(supports, "Net post • 0", [(0, 0)], material)
    floats = supports.objects["Net post • 0 • stacked floats"]
    for j in range(len(first) // 2):
        station = post if j == 0 else art.attach(supports, f"Net post • {j}", post.data)
        pair = floats if j == 0 else art.attach(supports, f"Post floats • {j}", floats.data)
        pair.parent = station
        for t, frame in enumerate(FRAMES, 1):
            station.location = world(*frame["boom"][j])
            station.keyframe_insert(data_path="location", frame=t)


def rigging(c, parts, records, finish):
    spec = SPEC["bridle"]
    prefix = "Case 1 • " + records[0]["id"]
    eye = art.buoy(c, prefix, parts, radians(180) - BEARING)
    eye["assumed_combined_volume_L"] = 1000 * spec["float_volume_m3"]
    for t, row in enumerate(records, 1):
        eye.location = world(*row["nodes"][-1])
        centre = world(*row["buoy_center"])
        for branch, dz in (
            ("bridle_upper", spec["eye_above_center_m"]),
            ("bridle_lower", -spec["eye_below_center_m"]),
        ):
            fitting = centre + Vector((0, 0, dz))
            if (fitting - world(*row[branch][1])).length > 0.0001:
                raise ValueError(f"{prefix} frame {t}: {branch} misses the buoy fitting")
        if (eye.location - world(*row["bridle_lower"][1])).length > 0.0001:
            raise ValueError(f"{prefix} frame {t}: mooring rope misses the lower eye")
        eye.keyframe_insert(data_path="location", frame=t)
    for branch in ("bridle_upper", "bridle_lower"):
        points = [[world(*p) for p in r[branch]] for r in records]
        obj = animate(c, prefix + " • " + branch, points, finish, spec["diameter_m"] / 2)
        for t, row in enumerate(records, 1):
            obj["tension_N"] = row[branch + "_N"]
            obj.keyframe_insert(data_path='["tension_N"]', frame=t)


def simulation(scene, rect, text):
    c = art.collection(scene, "Reach • simulated geometry")
    symbols = art.collection(scene, "Reach • enlarged lines for locator")
    symbols.hide_viewport = True
    boom = animate(
        c,
        "Case 1 • boom",
        [[world(*p) for p in f["boom"]] for f in FRAMES],
        flat("Boom symbol", art.WHITE),
        0.01,
    )
    curtain(scene, c, boom)
    chart_symbol(symbols, boom, 0.20)
    parts = art.buoy_parts(SPEC["bridle"])
    gold = art.material("Reach • bridle", "ffb034")
    cube = art.mesh(
        "Schematic endpoint",
        [(x, y, z) for z in (-0.68, 0.68) for y in (-0.8, 0.8) for x in (-0.8, 0.8)],
        [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)],
    )
    cube.materials.append(flat("Assumed endpoints", "b58cf8"))
    for i, base in enumerate(FRAMES[0]["lines"]):
        name = base["id"]
        records = [row["lines"][i] for row in FRAMES]
        if any(r["id"] != name for r in records):
            raise ValueError("Mooring order changed within Case 1")
        rigging(c, parts, records, gold)
        m = flat("Tension • " + name, SCALE[0])
        o = animate(
            c,
            "Case 1 • " + name,
            [[world(*p) for p in r["nodes"]] for r in records],
            m,
            SPEC["rope"]["diameter_m"] / 2,
        )
        chart_symbol(symbols, o, 0.20)
        end = world(*base["nodes"][0])
        art.attach(c, "Assumed • " + name, cube, end)
        pos = scene.camera.rotation_euler.to_matrix().transposed() @ (end - scene.camera.location)
        px, py = 1000 + pos.x * 2000 / WIDTH, 600 - pos.y * 2000 / WIDTH
        text(px + (26 if i < 5 else -58), py + 7, name, 28)
        y = 754 + 55 * i
        text(1550, y + 23, name, 28)
        bar = rect(1620, y, 300, 23, m, 1.5)
        maximum = max(row["tension_N"] for row in records)
        if maximum < LIMIT / 100:
            text(1644, y + 20, f"Peak   {maximum / 1000:.3f} kN", 22)
        color = m.node_tree.nodes.get("Emission").inputs["Color"]
        for frame, row in enumerate(records, 1):
            value = row["tension_N"]
            u = value / LIMIT
            if not 0 <= u <= 1:
                raise ValueError("Increase the tension chart range")
            o["tension_N"] = value
            o.keyframe_insert(data_path='["tension_N"]', frame=frame)
            bar.scale.x = u * WIDTH / 2000
            bar.keyframe_insert(data_path="scale", index=0, frame=frame)
            j = int(u > 0.5)
            a, b = [Vector(art.rgb(h)) for h in SCALE[j : j + 2]]
            color.default_value = m.diffuse_color = a.lerp(b, 2 * u - j)
            color.keyframe_insert(data_path="default_value", frame=frame)
            m.keyframe_insert(data_path="diffuse_color", frame=frame)


def reference(scene, text):
    c = art.collection(scene, "Reach • terrain and reference")
    data = bpy.data.objects["Seabed • native samples"].data
    bed = art.attach(c, "Reach terrain • native Z", data)
    m = data.materials[0].copy()
    m.name = "Terrain • ghosted"
    bed.material_slots[0].link = "OBJECT"
    bed.material_slots[0].material = m
    shader = m.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Alpha"].default_value = 0.43
    m.diffuse_color = art.rgb("145073")
    bed.visible_shadow = False
    grid = []
    floor = -CASE["depth_m"]
    for x in range(0, 101, 10):
        grid.append([world(x, y, floor) for y in (-20, 20)])
    for y in range(-20, 21, 10):
        grid.append([world(x, y, floor) for x in (0, 100)])
    art.curve(c, "Flat floor • 10 m mesh", grid, flat("Grid", "5397a6"), 0.055)
    path(
        c,
        "Main • mapped",
        [(*p, 0) for p in art.SITE["alignments"][0]["xy"]],
        flat("Map orange", art.ORANGE),
        0.32,
    )
    for row in art.SITE["anchors"]:
        p = Vector((*row["xy"], 0))
        if 0 < (p - ORIGIN).dot(X) < 100 and abs((p - ORIGIN).dot(Y)) < 50:
            marker = art.attach(
                c, "Survey • " + row["label"], bpy.data.meshes["GPS glyph • candidate"], p
            )
            marker.scale = (0.85,) * 3
            marker["label"] = row["label"]
            pos = scene.camera.rotation_euler.to_matrix().transposed() @ (p - scene.camera.location)
            text(1020 + pos.x * 2000 / WIDTH, 608 - pos.y * 2000 / WIDTH, row["label"], 22)
    text(64, 233, "S H O R E W A R D", 21)
    text(64, 982, "S E A W A R D", 21)
    text(1000, 974, "Six buoys   /   Two eyes per buoy", 25)


def main():
    metric = bpy.data.scenes["01 • Metric survey"]
    bpy.context.window.scene = metric
    old = bpy.data.scenes.get(NAME)
    if old:
        bpy.data.scenes.remove(old)
        bpy.data.orphans_purge(do_recursive=True)
    scene = bpy.data.scenes.new(NAME)
    scene.render.fps = CASE["fps"]
    scene.frame_end = len(FRAMES)
    rig = art.setup(scene)
    scene["source"] = "data/derived/sim/case1.json"
    scene["grid_bearing_deg"] = REACH["grid_bearing_deg"]
    scene["reach_origin_utm16n_m"] = REACH["origin_utm16n_m"]
    scene["model_depth_m"] = CASE["depth_m"]
    scene["interpretation"] = (
        "Illustrative 100 m reach. Six buoys, each with its own upper and lower eye. "
        "The mooring rope and lower bridle share the lower eye. Each post sits in the net. "
        "Simulated legs use a flat floor. GPS markers remain independent at nominal Z = 0."
    )
    scene.cycles.device = "CPU"
    scene.cycles.samples = 16
    camera = art.camera(rig, "Reach • oblique", world(50, 0, -3), 300, 42.545, 40, WIDTH)
    camera.location += camera.rotation_euler.to_matrix() @ Vector((WIDTH * 0.13, 0, 0))
    scene.camera = camera
    rect, text = overlay(scene)
    reference(scene, text)
    simulation(scene, rect, text)
    bpy.context.window.scene = scene
    scene.frame_set(PEAK_FRAME)
    bpy.context.window.scene = metric
    scene.render.filepath = "//../reports/reach.png"
    out = art.ROOT / "build/reach"
    out.mkdir(parents=True, exist_ok=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(
        filepath=str(out / "half-moon-bay.blend"), compress=True, relative_remap=False
    )
    bpy.context.window.scene = scene
    scene.frame_set(PEAK_FRAME)
    scene.render.filepath = "//../../reports/reach.png"
    bpy.ops.render.render(scene=scene.name, write_still=True)


if __name__ == "__main__":
    main()
