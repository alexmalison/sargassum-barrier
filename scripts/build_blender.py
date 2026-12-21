"""Build the metric Half Moon Bay model and two presentation scenes in Blender."""

import itertools
import json
import sys
from math import atan2, ceil, cos, degrees, radians, sin, sqrt, tau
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


def screen_edges(bottom, top):
    rope = SITE["sketch"]["tension_rope_diameter_mm"] / 2000
    return (
        ("top", top - rope, rope),
        ("foot", bottom + 0.04, rope),
        ("leadline", bottom + 0.016, 0.016),
    )


def screen(c, line, net, edge, post, *, first_batten=True):
    name = line["name"]
    spec = SITE["sketch"]
    top, bottom = spec["freeboard_m"], -spec["draft_m"]
    path = [Vector(xy) for xy in line["xy"]]
    centres = [path[0]]
    dist = [0.0]
    for a, b in itertools.pairwise(path):
        length = (a - b).length
        count = ceil(length / spec["support_spacing_m"])
        for j in range(1, count + 1):
            centres.append(a.lerp(b, j / count))
            dist.append(dist[-1] + length / count)

    # The mesh, cable centrelines and battens share each XY station, including corners.
    stations = centres if first_batten else centres[1:]
    posts = [[(*xy, bottom), (*xy, top)] for xy in stations]
    collars = [
        [(*xy, z - 0.006), (*xy, z + 0.006)]
        for xy in stations
        for z in (top - 0.08, 0.27, -0.12, -0.45, -0.8)
    ]
    curve(c, name + " • battens", posts, edge, 0.022, 3)
    curve(c, name + " • collars", collars, post, 0.024, 2)
    floats(c, name, stations, edge)
    pts = [(*xy, z) for xy in centres for z in (bottom, top)]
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
    for label, z, radius in screen_edges(bottom, top):
        mat = post if label == "leadline" else edge
        curve(c, name + " • " + label, [[(*xy, z) for xy in centres]], mat, radius, 3)


def buoy_parts(spec):
    # Load the waterline builder only after the common modelling functions are ready.
    sys.path.insert(0, str(ROOT / "scripts"))
    from build_waterline import buoy_parts as parts

    return parts(spec)


def buoy(c, prefix, parts, azimuth):
    eye = attach(c, prefix + " • eye", parts["eye"])
    eye.rotation_euler.z = azimuth
    for part, data in parts.items():
        if part != "eye":
            attach(c, prefix + " • " + part, data).parent = eye
    return eye


def neutral_eye(bridle):
    """Symmetric, unstretched branches meeting at one eye level with mid-post."""
    top, foot = SITE["sketch"]["freeboard_m"], -SITE["sketch"]["draft_m"]
    rise = (top - foot) / 2
    reach = sqrt(bridle["length_m"] ** 2 - rise**2)
    return reach, foot + rise


def connection(detail, net, edge, post):
    spec = json.loads((ROOT / "data/illustrative-reach.json").read_text())
    bridle = spec["bridle"]
    parts = buoy_parts(bridle)
    top, foot = SITE["sketch"]["freeboard_m"], -SITE["sketch"]["draft_m"]
    reach, lower = neutral_eye(bridle)
    c = collection(detail, "Section • net and post")
    screen(c, {"xy": [(0, 0), (5, 0)], "name": "Section"}, net, edge, post, first_batten=False)
    curve(c, "Section • net post", [[(0, 0, foot), (0, 0, top)]], edge, 0.025, 5)
    floats(c, "Post", [(0, 0)], edge)
    curve(
        c,
        "Section • collars",
        [[(0, 0, z - 0.009), (0, 0, z + 0.009)] for z in (-0.89, -0.59, -0.29, 0.26, 0.41)],
        post,
        0.028,
        4,
    )
    steel = parts["eye"].materials[0]
    for z in (top, foot):
        curve(
            c, "Section • post ferrule", [[(0, 0, z - 0.024), (0, 0, z + 0.024)]], steel, 0.037, 5
        )
    rope = material("Mooring • braided polyester", "f1e2b9")
    gold = material("Bridle • marigold", "ffb034")
    for name, side in (("I1", 1), ("O3", -1)):
        c = collection(detail, f"Section • {name} separate buoy")
        prefix = f"Section • {name}"
        eye = buoy(c, prefix, parts, radians(90))
        eye.location = (0, side * reach, lower)
        eye["assumed_combined_volume_L"] = 1000 * bridle["float_volume_m3"]
        eye["centre_above_eye_m"] = bridle["eye_below_center_m"]
        # Both branches and the long rope share the one eye below the floats.
        for branch, start_z in (("bridle_upper", top), ("bridle_lower", foot)):
            curve(
                c,
                prefix + " • " + branch,
                [[(0, 0, start_z), (0, side * reach, lower)]],
                gold,
                bridle["diameter_m"] / 2,
                4,
            )
        curve(
            c,
            prefix + " • mooring rope",
            [[(0, side * 5, -2.25), eye.location]],
            rope,
            spec["rope"]["diameter_m"] / 2,
            4,
        )
    detail["interpretation"] = (
        "Neutral, symmetric layout in metres. The top and bottom branches and the long rope "
        "share one eye below each buoy's floats. The full post lies in the net. "
        "Assumed dimensions. No GPS or surveyed mooring assignments."
    )
    return bridle


def water(c):
    p = Vector((0, 0, 0))
    along = Vector((0, -1, 0))
    out = Vector((along.y, -along.x, 0))
    cut = -0.34  # Leave the whole pair of buoys in front of the cut face.
    data = mesh(
        "Water surface",
        [p + x * along + y * out for x, y in [(-35, cut), (35, cut), (35, -40), (-35, -40)]],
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
            for x, y in [(-35, 6), (35, 6), (35, -40), (-35, -40)]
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
            p + x * along + cut * out + Vector((0, 0, z))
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
    label(81, 177, "Half Moon Bay" if overview else "Paired moorings", 78)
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
        label(85, 222, "Okean-Net 18/150   /   Mesh attached along each post", 30)
        label(
            85,
            1127,
            "0.5 m freeboard    /    1.0 m draft    /    18 mm mesh    /    Schematic cutaway",
            27,
        )


SECTION_WIDTH_M = 6.4
PX = 2000 / SECTION_WIDTH_M


def cross_section(scene, cam, bridle):
    """An end-on plate at PX pixels per metre, with local +Y toward shore."""
    c = collection(scene, "Section • cross-section notes")
    ink = material("Section • ink", WHITE, flat=True)
    mint = material("Section • aqua", MINT, flat=True)
    muted = material("Section • pale blue", "b3d5df", flat=True)
    gold = material("Section • gold", "ffcf7c", flat=True)

    def place(obj, x, y, depth=2):
        obj.parent = cam
        obj.location = ((x - 1000) / PX, (600 - y) / PX, -depth)
        obj.scale = (1 / PX,) * 3
        obj.visible_glossy = obj.visible_diffuse = obj.visible_shadow = False
        return obj

    def label(x, y, txt, size=30, m=ink, align="LEFT", angle=0):
        data = bpy.data.curves.new(txt, "FONT")
        data.body, data.size, data.align_x = txt, size, align
        obj = place(attach(c, txt, data, m=m), x, y)
        obj.rotation_euler.z = radians(angle)

    def leader(*points, m=muted, width=1.4, depth=2):
        place(curve(c, "Section • guide", [[(x, -y, 0) for x, y in points]], m, width), 0, 0, depth)

    def panel(y1, y2, top, bottom):
        m = material("Section • background", top, flat=True)
        z = node(m, "SeparateXYZ", Vector=node(m, "TexCoord").outputs["Generated"]).outputs["Y"]
        mix = node(m, "MixRGB", Fac=z, Color1=rgb(bottom), Color2=rgb(top))
        connect(m, mix.outputs[0], m.node_tree.nodes["Emission"].inputs["Color"])
        pts = [(-10, -y1, 0), (-10, -y2, 0), (2010, -y2, 0), (2010, -y1, 0)]
        obj = attach(c, "Section • backdrop", mesh("Panel", pts, [(0, 1, 2, 3)]), m=m)
        place(obj, 0, 0, 15.55)

    def y_at(z):
        # The end-on camera centres on mid-post, 0.25 m below the waterline.
        return 600 - (z + 0.25) * PX

    sea = y_at(0)
    panel(-10, sea, NAVY, "123951")
    panel(sea, 1050, "07536a", NAVY)
    panel(1050, 1210, NAVY, NAVY)
    leader((65, 198), (1935, 198), m=material("Rule", "47677a", flat=True), width=0.8)
    leader((0, sea), (2000, sea), m=mint, width=1.2, depth=15.45)
    label(65, 65, "H A L F   M O O N   B A Y     /     A K U M A L", 24, mint)
    label(61, 148, "Two buoys, one net post", 72)
    label(1935, 87, "Okean-Net   18/150", 36, ink, "RIGHT")
    label(
        1935, 139, "Illustrative cross-section   /   Looking along the barrier", 28, muted, "RIGHT"
    )
    reach, lower = neutral_eye(bridle)
    left, right = 1000 - PX * reach, 1000 + PX * reach
    top, foot = SITE["sketch"]["freeboard_m"], -SITE["sketch"]["draft_m"]
    top_y, foot_y, eye_y = y_at(top), y_at(foot), y_at(lower)
    angle = degrees(atan2(top - lower, reach))
    label(65, 273, "I1    /    SHOREWARD", 25, mint)
    label(65, 327, "Inner buoy", 46)
    label(1935, 273, "O3    /    SEAWARD", 25, mint, "RIGHT")
    label(1935, 327, "Outer buoy", 46, ink, "RIGHT")
    label(1000, top_y - 42, f"Net post top   +{top:.2f} m", 28, ink, "CENTER")
    label(1000, foot_y + 54, f"Post foot   −{abs(foot):.2f} m", 28, ink, "CENTER")
    label(1000 - 0.53 * PX, sea - 19, "Waterline   0 m", 27, muted, "CENTER")
    label(65, eye_y + 40, "Shared eye", 36)
    label(65, eye_y + 82, f"{lower:+.2f} m".replace("-", "−"), 30, muted)
    leader((290, eye_y + 31), (left - 80, eye_y + 31), (left - 20, eye_y + 4))
    ring_y = y_at(lower + bridle["eye_below_center_m"])
    ring_edge = right + bridle["float_diameter_m"] / 2 * PX
    # The label sits right beside the outer rings, so it needs no leader.
    label(ring_edge + 24, ring_y + 12, "Two ring floats", 32, ink)
    label(1935, eye_y + 300, "Mooring rope", 36, ink, "RIGHT")
    leader((1685, eye_y + 290), (right + 61, eye_y + 290), (right + 61, eye_y + 50))
    mid = (left + 1000) / 2
    label(mid, (top_y + eye_y) / 2 - 19, "Upper bridle", 31, gold, "CENTER", angle)
    label(mid, (foot_y + eye_y) / 2 + 37, "Lower bridle", 31, gold, "CENTER", -angle)
    label(1000 + 0.28 * PX, y_at(-0.2225), "Post floats", 30)
    leader(
        (1000 + 0.245 * PX, y_at(-0.1975)),
        (1000 + 0.2075 * PX, y_at(-0.1975)),
        (1000 + 0.2075 * PX, y_at(0.0575)),
        (1000 + 0.1425 * PX, y_at(0.0575)),
    )
    for a, b in ((left, 1000), (1000, right)):
        leader((a, 985), (a, 1005), (b, 1005), (b, 985), m=mint)
        label((a + b) / 2, 986, f"{reach:.2f} m", 28, mint, "CENTER")
    label(65, 1104, "Each eye joins both bridles and the mooring rope.", 35)
    height = bridle["float_height_m"]
    diameter = bridle["float_diameter_m"]
    litres = 1000 * bridle["float_volume_m3"]
    label(
        65,
        1158,
        f"Neutral layout   /   {bridle['length_m']:.2f} m per branch   /   One eye per buoy   /   Each ring {diameter:.2f} m across × {height:.2f} m high",
        28,
        muted,
    )
    label(1935, 1104, f"{litres:.0f} L per buoy", 36, mint, "RIGHT")
    label(1935, 1158, "Assumed combined volume", 28, muted, "RIGHT")
    return c


def detail_cameras(scene, rig, bridle):
    oblique = camera(rig, "Detail • oblique", (0.4, 0, -0.16), 15, -57, 15, 4.9)
    section = camera(rig, "Detail • end-on", (0, 0, -0.25), 15, -90, 0, SECTION_WIDTH_M)
    scene.camera = oblique
    scene.frame_end = 2
    scene.timeline_markers.new("Oblique", frame=1).camera = oblique
    scene.timeline_markers.new("End-on", frame=2).camera = section
    sea = collection(scene, "Detail • illustrative water")
    water(sea)
    labels(scene, False)
    notes = cross_section(scene, section, bridle)
    # The two orthographic shots share the physical assembly and have distinct backdrops.
    for items, visible in [(sea, 1), (notes, 2)]:
        for obj in items.objects:
            for frame in (1, 2):
                obj.hide_render = obj.hide_viewport = frame != visible
                obj.keyframe_insert(data_path="hide_render", frame=frame)
                obj.keyframe_insert(data_path="hide_viewport", frame=frame)
    scene.frame_set(1)


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    metric = bpy.context.scene
    metric.name = "01 • Metric survey"
    overview = bpy.data.scenes.new("02 • Bay overview")
    detail = bpy.data.scenes.new("03 • Screen detail")
    for scene in [metric, overview, detail]:
        rig = setup(scene)
        if scene == detail:
            detail_rig = rig
            del scene["origin_m"], scene["crs"]
        else:
            scene.camera = camera(rig, "Bay", (10, 80, 0), 1900, 32, 35, WIDTH)
    bed = terrain(collection(metric, "01  /  Bathymetry"))
    display = attach(collection(overview, "Chart • exaggerated relief"), "Seabed • 8× Z", bed.data)
    display.scale.z = EXAGGERATION
    paths = collection(metric, "02  /  Mapped alignments")
    glyphs = collection(overview, "Chart • enlarged symbols")
    gps(collection(metric, "03  /  GPS surface fixes"), glyphs)
    screens = collection(metric, "04  /  Provisional screen")
    net = netting()
    post = material("Bindings", "272a39")
    edge = material("HDPE • vermilion", "ff4617")
    edge.node_tree.nodes.get("Principled BSDF").inputs["Roughness"].default_value = 0.23
    bridle = connection(detail, net, edge, post)
    previous_end = None
    for line, color in zip(SITE["alignments"], (ORANGE, GOLD), strict=True):
        name = line["name"]
        m = material(name, color)
        path = [[(*p, 0) for p in line["xy"]]]
        o = curve(paths, name, path, m, 1.4)
        o["length_m"] = line["length_m"]
        o["layer"] = line["layer"]
        curve(glyphs, name + " • symbol", path, m, 4.6)
        screen(screens, line, net, edge, post, first_batten=line["xy"][0] != previous_end)
        previous_end = line["xy"][-1]
    survey(metric)
    labels(overview, True)
    detail_cameras(detail, detail_rig, bridle)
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
Frame 1 is oblique. Frame 2 is the annotated end-on section. F12 renders
the selected view. The section uses local coordinates. +X runs along the
barrier and +Y points shoreward. These are assumed connections, independent
of the GPS fixes. Outer O3 and inner I1 use separate two-ring buoys, each
with one eye below the floats. Upper branches run from the post top and
bottom branches from the post foot to that same eye, where the long
ropes also terminate. The long ropes are truncated here. The
net, edge cables and post axes share the same support locations.
The symmetric pose assumes unstretched ties and upright buoys. No
equilibrium, hardware clearances, fitting dimensions or capacities have
been verified. Small post floats are separate from the mooring buoys.
Okean-Net 18/150 catalogue dimensions are 0.5 m freeboard, 1 m draft, 18 mm
mesh, 20 mm tension ropes and 2 kg/m ballast. Colours and weave are schematic.

04   CASE 1 REACH
Six two-eye buoys, twelve bridle branches, the net and its attached posts
follow the saved Case 1 samples. Select a bridle or long line to inspect tension_N. The chart
enlarges symbols for readability. GPS positions indicate surface fixes only.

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
    for scene, frame, name, shot in (
        (detail, 2, "cutaway", "Detail • end-on"),
        (detail, 1, "detail", "Detail • oblique"),
        (overview, 1, "overview", overview.camera.name),
    ):
        # Timeline camera bindings only update on the active scene in background mode.
        bpy.context.window.scene = scene
        scene.frame_set(frame)
        if scene.camera.name != shot:
            raise RuntimeError(f"{scene.name} frame {frame} did not activate {shot}")
        scene.render.filepath = f"//../reports/{name}.png"
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
