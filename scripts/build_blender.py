"""Build the metric Half Moon Bay model and two presentation scenes in Blender."""

import itertools
import json
from math import ceil, cos, radians, sin, tau
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
SITE = json.loads((ROOT / "build/site.json").read_text())
NAVY = "072037"
WHITE = "fffbef"
MINT = "75efdc"
ORANGE = "ff591b"
GOLD = "ffcc2c"
EXAGGERATION = 8
WIDTH = 1320


def rgb(hex_color):
    return tuple((b / 255) ** 2.2 for b in bytes.fromhex(hex_color)) + (1,)


def node(m, kind, **inputs):
    n = m.node_tree.nodes.new("ShaderNode" + kind)
    for k, v in inputs.items():
        socket = n.inputs[k.replace("_", " ")]
        if isinstance(v, bpy.types.NodeSocket):
            m.node_tree.links.new(v, socket)
        else:
            socket.default_value = v
    return n


def material(name, color, *, flat=False):
    m = bpy.data.materials.new(name)
    m.diffuse_color = rgb(color)

    m.node_tree.nodes.clear()
    if flat:
        shader = node(m, "Emission", Color=rgb(color))
    else:
        shader = node(
            m,
            "BsdfPrincipled",
            Base_Color=rgb(color),
            Roughness=0.58,
            Specular_IOR_Level=0.18,
        )
    node(m, "OutputMaterial", Surface=shader.outputs[0])
    return m


def connect(m, source, target):
    m.node_tree.links.new(source, target)


def collection(scene, name, hidden=False):
    c = bpy.data.collections.new(name)
    scene.collection.children.link(c)
    c.hide_render = c.hide_viewport = hidden
    return c


def attach(c, name, data, location=(0, 0, 0), m=None):
    o = bpy.data.objects.new(name, data)
    c.objects.link(o)
    o.location = location
    if m:
        data.materials.append(m)
    return o


def mesh(name, points, faces):
    data = bpy.data.meshes.new(name)
    data.from_pydata(points, [], faces)
    data.update()
    return data


def curve(c, name, paths, m, r, resolution=2):
    data = bpy.data.curves.new(name, "CURVE")
    data.dimensions = "3D"
    data.bevel_depth = r
    data.bevel_resolution = resolution
    data.use_fill_caps = True
    for path in paths:
        spl = data.splines.new("POLY")
        spl.points.add(len(path) - 1)
        for p, co in zip(spl.points, path, strict=True):
            p.co = (*co, 1)
    return attach(c, name, data, m=m)


def terrain(c):
    grid = SITE["terrain"]
    pts = []
    faces = []
    indices = {}
    for j, y in enumerate(grid["y"]):
        for i, x in enumerate(grid["x"]):
            z = grid["z"][j][i]
            if z is None:
                continue
            indices[i, j] = len(pts)
            pts.append((x, y, z))
            corners = ((i - 1, j), (i, j), (i, j - 1), (i - 1, j - 1))
            if all(k in indices for k in corners):
                faces.append(tuple(indices[k] for k in corners))
    data = mesh("ArrecifeSAM • 4 m centres", pts, faces)
    for f in data.polygons:
        f.use_smooth = True
    m = material("Bathymetry • depth in metres", "169dab")
    depth = node(m, "SeparateXYZ", Vector=node(m, "TexCoord").outputs["Object"]).outputs["Z"]
    scaled = node(m, "Math")
    scaled.operation = "DIVIDE"
    scaled.inputs[1].default_value = -17
    connect(m, depth, scaled.inputs[0])
    ramp = node(m, "ValToRGB", Fac=scaled.outputs[0])
    levels = [
        (0, "ffeeaf"),
        (1.8, "86e7ce"),
        (4, "20c5bc"),
        (7, "078da8"),
        (11, "125985"),
        (17, "102c54"),
    ]
    colors = ramp.color_ramp.elements
    colors.remove(colors[1])
    for value, col in levels:
        e = colors.new(value / 17) if value else colors[0]
        e.color = rgb(col)
    connect(
        m,
        ramp.outputs[0],
        m.node_tree.nodes.get("Principled BSDF").inputs["Base Color"],
    )
    attr = data.color_attributes.new("Seabed depth", "BYTE_COLOR", "POINT")
    for vertex, color in zip(data.vertices, attr.data, strict=True):
        color.color = ramp.color_ramp.evaluate(-vertex.co.z / 17)
    o = attach(c, "Seabed • native samples", data, m=m)
    o["source"] = "Cerdeira-Estrada et al. (2022) • CONABIO • ArrecifeSAM"
    o["spacing_m"] = 4.0
    return o


def satellite(c):
    (w, s), (e, n) = SITE["satellite_extent"]
    data = mesh(
        "Sentinel footprint",
        [(w, s, 0), (e, s, 0), (e, n, 0), (w, n, 0)],
        [(0, 1, 2, 3)],
    )
    uv = data.uv_layers.new()
    for uv_loop, coord in zip(uv.data, [(0, 0), (1, 0), (1, 1), (0, 1)], strict=True):
        uv_loop.uv = coord
    m = material("Sentinel-2 • true colour", WHITE, flat=True)
    tex = node(m, "TexImage")
    img = bpy.data.images.load(str(ROOT / "build/sentinel.png"))
    img.pack()
    # Blender serializes the entire path buffers, including bytes beyond the NUL.
    img.filepath_raw = img.packed_files[0].filepath = "/" * 128
    img.filepath_raw = img.packed_files[0].filepath = "//sentinel.png"
    tex.image = img
    m.node_tree.nodes.active = tex
    connect(m, tex.outputs[0], m.node_tree.nodes.get("Emission").inputs["Color"])
    o = attach(c, "Sentinel-2 • 21 Nov 2026", data, m=m)
    o["source"] = "Contains modified Copernicus Sentinel data (2026)"


def gps(c, overview):
    for role, color in (
        ("candidate", WHITE),
        ("station", "ffc331"),
        ("unclassified", "db81ff"),
    ):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=1)
        temp = bpy.context.object
        data = temp.data
        bpy.data.objects.remove(temp, do_unlink=True)
        data.name = f"GPS glyph • {role}"
        data.materials.append(material(role, color))
        for row in SITE["anchors"]:
            if row["role"] != role:
                continue
            o = attach(c, f"GPS {row['label']} • {role}", data, (*row["xy"], 0))
            for k, v in row.items():
                if k != "xy" and v is not None:
                    o[k] = v
            display = attach(overview, "Symbol • " + o.name, data, o.location)
            display.scale = ((6.6 if role != "candidate" else 5),) * 3
            o.scale = (3.5,) * 3


def point_layer(c, name, rows, z, color):
    data = mesh(name, [(*row["xy"], row[z]) for row in rows], [])
    if "confidence" in rows[0]:
        for key, kind in [("confidence", "FLOAT"), ("pass_date", "STRING")]:
            attr = data.attributes.new(key, kind, "POINT")
            for item, row in zip(attr.data, rows, strict=True):
                item.value = row[key].encode() if kind == "STRING" else row[key]
    o = attach(c, name, data, m=material(name, color))
    o.show_in_front = True
    group = bpy.data.node_groups.new(name, "GeometryNodeTree")
    group.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    group.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    source = group.nodes.new("NodeGroupInput")
    source.location.x = -250
    points = group.nodes.new("GeometryNodeMeshToPoints")
    points.inputs["Radius"].default_value = 1.6
    output = group.nodes.new("NodeGroupOutput")
    output.location.x = 250
    group.links.new(source.outputs[0], points.inputs[0])
    group.links.new(points.outputs[0], output.inputs[0])
    o.modifiers.new("Point symbols", "NODES").node_group = group


def survey(scene):
    c = collection(scene, "05  /  Other My Maps lines", True)
    m = material("Reference lines", "d372ff")
    for line in SITE["auxiliary"]:
        o = curve(c, line["name"], [[(*p, 0) for p in line["xy"]]], m, 0.4)
        o["layer"] = line["layer"]
    c = collection(scene, "06  /  Echo soundings • 2013", True)
    point_layer(c, "Echo soundings • 2013", SITE["soundings"], "sounding_z_m", "ff804f")
    c = collection(scene, "08  /  ICESat-2 • overpass-relative", True)
    point_layer(c, "ICESat-2 • relative to pass surface", SITE["laser"], "z_m", "71ffd5")
    c = collection(scene, "09  /  July 2023 positions • historical", True)
    for row in SITE["historical"]:
        o = attach(c, f"2023 • {row['anchor_id']} • {row['role']}", None, (*row["xy"], 0))
        o.empty_display_type = "CIRCLE"
        o.empty_display_size = 4
        o.color = rgb("ff7da2")
        o["anchor_id"] = row["anchor_id"]
        o["role"] = row["role"]
    satellite(collection(scene, "07  /  Sentinel-2 • switch to Material Preview", True))


def calculation(m, op, a, b):
    n = node(m, "Math")
    n.operation = op
    for i, value in enumerate((a, b)):
        if isinstance(value, (int, float)):
            n.inputs[i].default_value = value
        else:
            connect(m, value, n.inputs[i])
    return n.outputs[0]


def netting():
    m = material("Okean-Net • diamond weave", WHITE)
    uv = node(m, "SeparateXYZ", Vector=node(m, "TexCoord").outputs["UV"])
    pitch = SITE["sketch"]["mesh_mm"] / 1000
    x = calculation(m, "MULTIPLY", uv.outputs["X"], 1 / pitch)
    y = calculation(m, "MULTIPLY", uv.outputs["Y"], 0.65 / pitch)

    def strand(op):
        phase = calculation(m, op, x, y)
        return calculation(m, "LESS_THAN", calculation(m, "FRACT", phase, 0), 0.16)

    alpha = calculation(m, "MAXIMUM", strand("ADD"), strand("SUBTRACT"))
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    connect(m, alpha, bsdf.inputs["Alpha"])
    bsdf.inputs["Emission Color"].default_value = rgb("b9e3eb")
    bsdf.inputs["Emission Strength"].default_value = 0.28
    return m


def floats(c, name, centres, m):
    pts = []
    faces = []
    sides = 24
    for x, y in centres:
        for base, r, h in ((0, 0.126, 0.073), (0.133, 0.098, 0.06)):
            start = len(pts)
            for j in range(11):
                phi = tau * (j - 5) / 20
                radius = r * cos(phi) ** 0.68
                z = base + h * sin(phi)
                for k in range(sides):
                    theta = k * tau / sides
                    pts.append((x + radius * cos(theta), y + radius * sin(theta), z))
                    if j:
                        a = start + j * sides + k
                        b = start + j * sides + (k + 1) % sides
                        faces.append((a - sides, b - sides, b, a))
    data = mesh(name + " • HDPE floats", pts, faces)
    data.polygons.foreach_set("use_smooth", [True] * len(faces))
    attach(c, name + " • stacked floats", data, m=m)


def screen(c, line, net, edge, post):
    name = line["name"]
    spec = SITE["sketch"]
    top, bottom = spec["freeboard_m"], -spec["draft_m"]
    path = [Vector((*xy, 0)) for xy in line["xy"]]
    pts = []
    posts = []
    centres = []
    collars = []
    dist = [0]
    for a, b in itertools.pairwise(path):
        length = (a - b).length
        dist.append(dist[-1] + length)
        count = ceil(length / spec["support_spacing_m"])
        out = Vector((b.y - a.y, a.x - b.x, 0)).normalized()
        for j in range(count):
            centre = a.lerp(b, j / count) + out * 0.125
            x, y = centre.xy
            centres.append((x, y))
            posts.append(
                [
                    (x - out.x * 0.125, y - out.y * 0.125, bottom + 0.045),
                    (x, y, bottom + 0.09),
                    (x, y, top - 0.045),
                    (x - out.x * 0.125, y - out.y * 0.125, top - 0.02),
                ]
            )
            for z in (top - 0.08, 0.27, -0.12, -0.45, -0.8):
                collars.append([(x, y, z - 0.006), (x, y, z + 0.006)])
    curve(c, name + " • battens", posts, edge, 0.022, 3)
    curve(c, name + " • collars", collars, post, 0.024, 2)
    floats(c, name, centres, edge)
    for p in path:
        pts.extend([(p.x, p.y, bottom), (p.x, p.y, top)])
    data = mesh(
        name + " • skirt",
        pts,
        [(i, i + 2, i + 3, i + 1) for i in range(0, len(pts) - 2, 2)],
    )
    uv = data.uv_layers.new()
    for i, loop in enumerate(data.loops):
        j = loop.vertex_index
        uv.data[i].uv = (dist[j // 2], pts[j][2])
    o = attach(c, name + " • screen", data, m=net)
    for k, v in spec.items():
        o[k] = v
    rope = spec["tension_rope_diameter_mm"] / 2000
    for label, z, r, mat in [
        ("top", top - rope, rope, edge),
        ("foot", bottom + 0.045, rope, edge),
        ("leadline", bottom + 0.017, 0.017, post),
    ]:
        curve(c, name + " • " + label, [[(*xy, z) for xy in line["xy"]]], mat, r, 3)


def water(detail):
    c = collection(detail, "Cutaway • illustrative waterline")
    p = Vector((50, -64, 0))
    along = Vector((0.607, 0.795, 0))
    out = Vector((along.y, -along.x, 0))
    data = mesh(
        "Water surface",
        [p + x * along + y * out for x, y in [(-35, 0.48), (35, 0.48), (35, -40), (-35, -40)]],
        [(0, 1, 2, 3)],
    )
    m = material("Sea • ripples", "064158")
    pos = node(m, "TexCoord").outputs["Object"]
    noise = node(m, "TexNoise", Vector=pos, Scale=3, Detail=4, Roughness=0.55)
    bump = node(m, "Bump", Height=noise.outputs["Fac"], Strength=0.52, Distance=0.056)
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = 0.055
    bsdf.inputs["IOR"].default_value = 1.333
    connect(m, bump.outputs[0], bsdf.inputs["Normal"])
    mix = node(m, "MixRGB", Fac=noise.outputs[0], Color1=rgb("010f23"), Color2=rgb("086977"))
    connect(m, mix.outputs[0], bsdf.inputs["Base Color"])
    attach(c, "Sea level • cut away", data, m=m).visible_shadow = False
    bed = material("Underwater • depth tint", "074568", flat=True)
    noise = node(
        bed,
        "TexNoise",
        Vector=node(bed, "TexCoord").outputs["Object"],
        Scale=0.7,
        Detail=5,
    )
    mix = node(bed, "MixRGB", Fac=noise.outputs[0], Color1=rgb("01162d"), Color2=rgb("054165"))
    connect(bed, mix.outputs[0], bed.node_tree.nodes.get("Emission").inputs["Color"])
    data = mesh(
        "Water column",
        [
            p + x * along + y * out + Vector((0, 0, -2))
            for x, y in [(-35, 2), (35, 2), (35, -40), (-35, -40)]
        ],
        [(0, 1, 2, 3)],
    )
    attach(c, "Subsurface backdrop • illustrative", data, m=bed)
    tint = material("Water • cut face", "04687b", flat=True)
    depth = node(tint, "SeparateXYZ", Vector=node(tint, "TexCoord").outputs["Generated"]).outputs[
        "Z"
    ]
    ramp = node(tint, "ValToRGB", Fac=depth)
    ramp.color_ramp.elements[0].color = rgb("021434")
    ramp.color_ramp.elements[1].color = rgb("109eba")
    ramp.color_ramp.interpolation = "EASE"
    em = tint.node_tree.nodes.get("Emission")
    connect(tint, ramp.outputs[0], em.inputs["Color"])
    transparent = node(tint, "BsdfTransparent", Color=rgb("c5e9ec"))
    mix = node(tint, "MixShader", Fac=0.24)
    connect(tint, transparent.outputs[0], mix.inputs[1])
    connect(tint, em.outputs[0], mix.inputs[2])
    connect(
        tint,
        mix.outputs[0],
        tint.node_tree.nodes.get("Material Output").inputs["Surface"],
    )
    data = mesh(
        "Cut face",
        [
            p + x * along + 0.48 * out + Vector((0, 0, z))
            for x, z in [(-35, -2.6), (35, -2.6), (35, 0), (-35, 0)]
        ],
        [(0, 1, 2, 3)],
    )
    attach(c, "Water column • tint", data, m=tint).visible_shadow = False


def camera(c, name, target, distance, azimuth, elevation, width):
    data = bpy.data.cameras.new(name)
    data.type = "ORTHO"
    data.ortho_scale = width
    data.clip_end = 5000
    a, b = radians(azimuth), radians(elevation)
    vec = Vector((sin(a) * cos(b), -cos(a) * cos(b), sin(b)))
    o = attach(c, name, data, Vector(target) + vec * distance)
    o.rotation_euler = (-vec).to_track_quat("-Z", "Y").to_euler()
    return o


def setup(scene):
    scene.unit_settings.system = "METRIC"
    scene["crs"] = SITE["crs"]
    scene["origin_m"] = SITE["origin_m"]
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 24
    scene.cycles.max_bounces = 2
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 2000
    scene.render.resolution_y = 1200
    scene.view_settings.view_transform = "Standard"
    world = bpy.data.worlds.new(scene.name)
    scene.world = world
    world.color = rgb(NAVY)[:3]

    bg = world.node_tree.nodes.get("Background")
    ray = node(world, "LightPath")
    mix = node(
        world,
        "MixRGB",
        Fac=ray.outputs["Is Camera Ray"],
        Color1=rgb("b1c9dd"),
        Color2=rgb(NAVY),
    )
    connect(world, mix.outputs[0], bg.inputs["Color"])
    c = collection(scene, scene.name + " • lighting and camera")
    sun = bpy.data.lights.new("Sun", "SUN")
    sun.energy = 3.1
    sun.angle = 0.14
    attach(c, "Sun", sun).rotation_euler = (0.65, -0.65, -0.2)
    return c


def labels(scene, overview):
    c = collection(scene, scene.name + " • typography")
    ink = material("Ivory", WHITE, flat=True)
    sea = material("Seafoam", MINT, flat=True)

    def place(o, x, y):
        o.parent = scene.camera
        scale = scene.camera.data.ortho_scale / 2000
        o.location = ((x - 1000) * scale, (600 - y) * scale, -2)
        o.scale = (scale,) * 3
        o.visible_shadow = o.visible_diffuse = o.visible_glossy = False

    def label(x, y, txt, size, m=ink):
        data = bpy.data.curves.new(txt, "FONT")
        data.body = txt
        data.size = size
        o = attach(c, txt, data, m=m)
        place(o, x, y)

    label(85, 93, "A K U M A L    /    M É X I C O", 24, sea)
    label(81, 177, "Half Moon Bay" if overview else "Floating screen", 78)
    if overview:
        label(85, 225, "Sargassum barrier   /   April 2026 GPS", 30)
        for y, line, col in zip((292, 337), SITE["alignments"], (ORANGE, GOLD), strict=True):
            txt = f"{line['name']}   {line['length_m']:.2f} m"
            mat = material(txt, col, flat=True)
            place(curve(c, txt, [[(0, 0, 0), (66, 0, 0)]], mat, 6), 85, y - 9)
            label(172, y, txt, 29)
        label(
            85,
            1127,
            "CONABIO   /   ArrecifeSAM   •   4 m grid   /   8× seabed relief   /   Enlarged symbols",
            25,
        )
        for x, text, color in [
            (1340, "Candidate", WHITE),
            (1540, "Station", GOLD),
            (1700, "Unclassified", "db81ff"),
        ]:
            symbol = material(text + " key", color, flat=True)
            label(x, 1127, "•", 43, symbol)
            label(x + 38, 1126, text, 28)
        place(
            curve(
                c,
                "Grid north",
                [[(0, 0, 0), (58, 53, 0)], [(29, 47, 0), (58, 53, 0), (50, 25, 0)]],
                ink,
                2,
            ),
            1385,
            158,
        )
        label(1455, 98, "N", 31)
        scale = 100 * 2000 / WIDTH
        place(
            curve(
                c,
                "100 metres",
                [[(0, 9, 0), (0, 0, 0), (scale, 0, 0), (scale, 9, 0)]],
                ink,
                2,
            ),
            1130,
            150,
        )
        label(1164, 128, "100 m", 27)
    else:
        label(85, 222, "Okean-Net 18/150   /   Main alignment", 30)
        label(
            835,
            1127,
            "0.5 m freeboard    /    1.0 m draft    /    18 mm mesh    /    Schematic cutaway",
            27,
        )


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    metric = bpy.context.scene
    metric.name = "01 • Metric survey"
    overview = bpy.data.scenes.new("02 • Bay overview")
    detail = bpy.data.scenes.new("03 • Screen detail")
    for scene in [metric, overview, detail]:
        rig = setup(scene)
        if scene == detail:
            scene.camera = camera(rig, "Close-up", (50, -64, 0), 15, 21, 16, 5.8)
        else:
            scene.camera = camera(rig, "Bay", (10, 80, 0), 1900, 32, 35, WIDTH)
    bed = terrain(collection(metric, "01  /  Bathymetry"))
    detail.collection.objects.link(bed)
    display = attach(collection(overview, "Chart • exaggerated relief"), "Seabed • 8× Z", bed.data)
    display.scale.z = EXAGGERATION
    paths = collection(metric, "02  /  Mapped alignments")
    glyphs = collection(overview, "Chart • enlarged symbols")
    gps(collection(metric, "03  /  GPS surface fixes"), glyphs)
    screens = collection(metric, "04  /  Provisional screen")
    detail.collection.children.link(screens)
    net = netting()
    post = material("Bindings", "272a39")
    edge = material("HDPE • vermilion", "ff4617")
    edge.node_tree.nodes.get("Principled BSDF").inputs["Roughness"].default_value = 0.23
    water(detail)
    for line, color in zip(SITE["alignments"], (ORANGE, GOLD), strict=True):
        name = line["name"]
        m = material(name, color)
        path = [[(*p, 0) for p in line["xy"]]]
        o = curve(paths, name, path, m, 1.4)
        o["length_m"] = line["length_m"]
        o["layer"] = line["layer"]
        curve(glyphs, name + " • symbol", path, m, 4.6)
        screen(screens, line, net, edge, post)
    survey(metric)
    labels(overview, True)
    labels(detail, False)
    return metric, overview, detail


def prepare_workspace(metric):
    bpy.context.window.scene = metric
    notes = bpy.data.texts.new("START HERE")
    notes.write("""HALF MOON BAY   /   AKUMAL, QUINTANA ROO

01   METRIC SURVEY
One unit is one metre. +X east, +Y north, +Z up. Z = 0 is nominal water level.
Add the scene origin_m to local XY for WGS 84 / UTM zone 16N (EPSG 32616).
The 4 m terrain retains negative satellite heights and gaps in coverage.
Surface marker centres retain My Maps positions at Z = 0. See custom properties
for roles, raw KML altitude and estimated depths. Glyph sizes are schematic.
The two curves follow the mapped vertices. Hide collection 02 for screen details.
The reported straight 750 m scenario is separate from these mapped alignments.
Mooring geometry and bottom anchor locations remain unresolved.

Enable optional collections via Disable in Viewports (monitor in Outliner).
05   Auxiliary My Maps features including Line 20.
06   2013 echo soundings. Edit Mode exposes the original sample vertices.
07   Sentinel-2 at Z = 0. Use Material Preview or Texture in Solid shading.
08   ICESat-2 ATL24 elevations relative to each pass surface. Inspect pass_date
     and confidence in the Spreadsheet editor with the original mesh selected.
09   July 2023 historical positions at Z = 0. No measured anchor Z assumed.
     Toggle overlays (Shift Alt Z) to see the circle empties.
Vertical references differ. Comparing bed and observations requires datum review.

02   BAY OVERVIEW
F12 renders the annotated bay. The linked seabed has 8× vertical exaggeration
in this scene alone. Lines and GPS symbols have enlarged widths. The scale bar
applies horizontally on screen. The arrow points toward projected grid north.

03   SCREEN DETAIL
F12 renders an illustrative cutaway of the main alignment. The Okean-Net
18/150 sheet gives 0.5 m freeboard, 1 m draft, 18 mm mesh, 20 mm tension ropes
and 2 kg/m ballast. Bars spaced at approximately 1 m fit each mapped span.
Mesh weave, strand widths, float and fitting shapes, colours, water surface
and cutaway tint are illustrative. This is a static, unloaded concept view.

SOURCES
GPS and alignments • Google My Maps, April 2026
Bathymetry • Cerdeira-Estrada et al. (2022), CONABIO ArrecifeSAM
Base plane • Contains modified Copernicus Sentinel data (2026)
Screen • Okeanis SP_01.1/PR_368.01, 17 July 2020
Independent observations • 2013 echo soundings and NASA ICESat-2 ATL24 v2
""")
    for screen in bpy.data.screens:
        for area in screen.areas:
            for space in area.spaces:
                if space.type == "FILE_BROWSER" and space.params:
                    space.params.directory = b"/" * 128
                    space.params.directory = b"//"
                if space.type == "TEXT_EDITOR":
                    space.text = notes
                if space.type == "OUTLINER" and space.display_mode == "VIEW_LAYER":
                    space.show_restrict_column_viewport = True
                if space.type == "VIEW_3D":
                    space.clip_end = 6000
                    space.overlay.show_overlays = False
                    space.shading.color_type = "VERTEX"
                    space.shading.light = "FLAT"
                    space.shading.background_type = "WORLD"
                    space.shading.show_cavity = False
                    region = space.region_3d
                    region.view_distance = 800
                    region.view_location = (10, 80, 0)
                    region.view_rotation = metric.camera.rotation_euler.to_quaternion()
                    region.view_perspective = "CAMERA"
                    region.view_camera_zoom = 16
    for tree in [m.node_tree for m in bpy.data.materials if m.node_tree]:
        stack = [(tree.nodes.get("Material Output"), 0)]
        seen = {}
        while stack:
            n, depth = stack.pop()
            if not n or seen.get(n, -1) >= depth:
                continue
            seen[n] = depth
            stack.extend((link.from_node, depth + 1) for inp in n.inputs for link in inp.links)
        heights = {}
        for n, level in seen.items():
            n.location = (-295 * level, heights.get(level, 0))
            heights[level] = n.location[1] - (850 if n.type == "BSDF_PRINCIPLED" else 500)


def main():
    metric, overview, detail = build()
    prepare_workspace(metric)
    bpy.context.preferences.filepaths.save_version = 0
    for scene, name in [(overview, "overview"), (detail, "detail")]:
        scene.render.filepath = f"//../reports/{name}.png"
    bpy.ops.wm.save_as_mainfile(
        filepath=str(ROOT / "models/half-moon-bay.blend"),
        compress=True,
        relative_remap=False,
    )
    for scene in (overview, detail):
        bpy.ops.render.render(scene=scene.name, write_still=True)


if __name__ == "__main__":
    main()
