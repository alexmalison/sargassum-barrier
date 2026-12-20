import json
import math
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

site = json.loads(Path("build/site.json").read_text())
metric, overview, detail, simulation = bpy.data.scenes
assert metric == bpy.context.scene
print(list((o.name, len(o.objects), o.hide_viewport) for o in bpy.data.collections))
assert tuple(metric["origin_m"]) == tuple(site["origin_m"])
assert metric.unit_settings.system == "METRIC" and metric.unit_settings.scale_length == 1
assert all(o.camera for o in (metric, overview, detail))
assert bpy.data.images["sentinel.png"].packed_files[0].filepath == "//sentinel.png"
print("satellite", bpy.data.images["sentinel.png"].size[:])
assert bpy.data.images["sentinel.png"].size[:] == (282, 255)


def layer(prefix):
    return next(c.objects for c in metric.collection.children if c.name.startswith(prefix + "  /"))


bed = layer("01")[0]
assert bed.scale.z == 1 and next(i for i in overview.objects if i.data == bed.data).scale.z == 8
assert len(bed.data.vertices) == sum(z is not None for r in site["terrain"]["z"] for z in r)
pts = [
    (x, y, z)
    for y, row in zip(site["terrain"]["y"], site["terrain"]["z"])
    for x, z in zip(site["terrain"]["x"], row)
    if z is not None
]
assert max((v.co - Vector(p)).length for v, p in zip(bed.data.vertices, pts, strict=True)) < 0.001
for row in site["alignments"]:
    o = layer("02")[row["name"]]
    assert abs(o.data.splines[0].calc_length() - row["length_m"]) < 0.001
    assert all(v.co.z == 0 for v in o.data.splines[0].points)
print(len(bed.data.vertices), len(bed.data.polygons))
assert len(layer("03")) == 68 and len(layer("05")) == 6
for row in site["anchors"]:
    o = next(i for i in layer("03") if i["label"] == row["label"])
    assert (o.location - Vector((*row["xy"], 0))).length < 0.001
assert len(layer("06")[0].data.vertices) == 233
assert len(layer("08")[0].data.vertices) == 821
assert len(layer("09")) == 45
print(bpy.data.texts.keys())
for o in bpy.data.objects:
    if o.name in ["Main • screen", "Extension • screen"]:
        print(o.name, o.dimensions[:])
        assert o.dimensions.z == 1.5


assert bpy.data.texts.get("START HERE")
assert not bpy.utils.blend_paths()


def near(actual, expected):
    delta = (Vector(actual) - Vector(expected)).length
    assert delta < 0.0001, (bpy.context.scene.frame_current, actual, expected, delta)


def check_path(scene, name, points):
    obj = scene.objects[name]
    assert not obj.hide_render and len(obj.data.splines) == 1
    for p, expected in zip(obj.data.splines[0].points, points, strict=True):
        near(obj.matrix_world @ p.co.xyz, expected)
    return obj


def check_buoy(scene, prefix, eye_xyz, centre, spec):
    eye = scene.objects[prefix + " • eye"]
    assert not eye.hide_render and eye.type == "MESH"
    near(eye.matrix_world.translation, eye_xyz)
    near(eye_xyz + Vector((0, 0, spec["eye_below_center_m"])), centre)
    assert abs(eye["assumed_combined_volume_L"] - 1000 * spec["float_volume_m3"]) < 1e-4
    top_xyz = centre + Vector((0, 0, spec["eye_above_center_m"]))
    assert top_xyz.z > centre.z > eye_xyz.z
    for part, expected in (
        ("eye", eye_xyz),
        ("lower pin", eye_xyz),
        ("upper eye", top_xyz),
        ("upper pin", top_xyz),
    ):
        obj = scene.objects[prefix + " • " + part]
        assert obj.type == "MESH" and not obj.hide_render
        assert obj == eye or obj.parent == eye
        low, high = Vector(obj.bound_box[0]), Vector(obj.bound_box[6])
        near(obj.matrix_world @ ((low + high) / 2), expected)
    for part in ("lower ring", "upper ring", "stem", "cap"):
        obj = scene.objects[prefix + " • " + part]
        assert obj.parent == eye and not obj.hide_render
        low, high = Vector(obj.bound_box[0]), Vector(obj.bound_box[6])
        if part.endswith("ring"):
            diameter = spec["float_diameter_m"]
            height = spec["float_height_m"]
            near(high - low, (diameter, diameter, height))
            midpoint = obj.matrix_world @ ((low + high) / 2)
            offset = height / 2 + 0.002
            near(midpoint, centre + Vector((0, 0, offset if part == "upper ring" else -offset)))
        elif part == "stem":
            assert low.z < 0.04 and high.z > top_xyz.z - eye_xyz.z - 0.04
        else:
            assert centre.z - eye_xyz.z + spec["float_height_m"] < low.z < top_xyz.z - eye_xyz.z


def check_edges(scene, name, stations):
    bottom, top = -site["sketch"]["draft_m"], site["sketch"]["freeboard_m"]
    rope = site["sketch"]["tension_rope_diameter_mm"] / 2000
    for label, z, radius in (
        ("top", top - rope, rope),
        ("foot", bottom + 0.04, rope),
        ("leadline", bottom + 0.016, 0.016),
    ):
        path = [station + Vector((0, 0, z)) for station in stations]
        cable = check_path(scene, name + " • " + label, path)
        assert abs(cable.data.bevel_depth - radius) < 1e-6


def check_screen(scene, name, start, end, shared_post=None):
    """At every support the mesh and cables must intersect the vertical post axis."""
    screen = scene.objects[name + " • screen"]
    vertices = [screen.matrix_world @ vertex.co for vertex in screen.data.vertices]
    pairs = list(zip(vertices[::2], vertices[1::2], strict=True))
    assert len(screen.data.polygons) == len(pairs) - 1
    battens = scene.objects[name + " • battens"]
    posts = [
        [battens.matrix_world @ p.co.xyz for p in spline.points] for spline in battens.data.splines
    ]
    if shared_post is not None:
        posts.insert(0, shared_post)
    for (foot, top), (bottom_end, top_end) in zip(pairs, posts, strict=True):
        near(foot, bottom_end)
        near(top, top_end)
        near(foot, (*top.xy, -site["sketch"]["draft_m"]))
        assert abs(top.z - site["sketch"]["freeboard_m"]) < 1e-6
    stations = [Vector((*foot.xy, 0)) for foot, _ in pairs]
    near(stations[0].xy, start)
    near(stations[-1].xy, end)
    for a, b in zip(stations, stations[1:]):
        assert 0 < (a - b).length <= site["sketch"]["support_spacing_m"] + 0.0001
    check_edges(scene, name, stations)
    return posts[-1]


def image_sample(name):
    image = bpy.data.images.load(str(Path(f"reports/{name}.png").resolve()))
    try:
        w, h = image.size
        assert (w, h) == (detail.render.resolution_x, detail.render.resolution_y)
        pixels = np.empty(w * h * 4, dtype=np.float32)
        image.pixels.foreach_get(pixels)
        return pixels.reshape(h, w, 4)[::20, ::20, :3].copy()
    finally:
        bpy.data.images.remove(image)


# In background mode the two camera markers can be valid even if the same shot was exported twice.
assert np.abs(image_sample("cutaway") - image_sample("detail")).mean() > 0.01, (
    "Duplicate detail renders"
)
shared = None
for route in site["alignments"]:
    xy = route["xy"]
    shared = check_screen(metric, route["name"], xy[0], xy[-1], shared)
assert "origin_m" not in detail and "crs" not in detail
assert sum(o.name.endswith(" • eye") for o in detail.objects) == 2
bpy.context.window.scene = detail
for frame_index, shot in ((1, "oblique"), (2, "end-on")):
    detail.frame_set(frame_index)
    assert detail.camera.name == "Detail • " + shot
    assert all(
        o.hide_render == (frame_index == 1)
        for o in bpy.data.collections["Section • cross-section notes"].objects
    )
    assert all(
        o.hide_render == (frame_index == 2)
        for o in bpy.data.collections["Detail • illustrative water"].objects
    )
config = json.loads(Path("data/illustrative-reach.json").read_text())
rig = config["bridle"]
top_z, foot_z = site["sketch"]["freeboard_m"], -site["sketch"]["draft_m"]
post = check_path(detail, "Section • net post", [(0, 0, foot_z), (0, 0, top_z)])
check_screen(
    detail,
    "Section",
    (0, 0),
    (5, 0),
    [post.matrix_world @ p.co.xyz for p in post.data.splines[0].points],
)
midpoint = (top_z + foot_z) / 2
half_span = (rig["eye_above_center_m"] + rig["eye_below_center_m"]) / 2
reach = math.sqrt(rig["length_m"] ** 2 - (top_z - (midpoint + half_span)) ** 2)
for name, side in (("I1", 1), ("O3", -1)):
    prefix = "Section • " + name
    lower = Vector((0, side * reach, midpoint - half_span))
    upper = Vector((0, side * reach, midpoint + half_span))
    centre = lower + Vector((0, 0, rig["eye_below_center_m"]))
    check_buoy(detail, prefix, lower, centre, rig)
    for branch, z, fitting in (("bridle_upper", top_z, upper), ("bridle_lower", foot_z, lower)):
        obj = check_path(detail, prefix + " • " + branch, [(0, 0, z), fitting])
        assert abs(obj.data.splines[0].calc_length() - rig["length_m"]) < 1e-5
    rope = detail.objects[prefix + " • mooring rope"]
    near(rope.matrix_world @ rope.data.splines[0].points[-1].co.xyz, lower)
    assert rope.data.splines[0].points[0].co.y * side > reach

assert simulation.camera and simulation.name == "04 • Case 1 reach"
bpy.context.window.scene = simulation
data = json.loads(Path("data/derived/sim/case1.json").read_text())
spec = data["assumptions"]
assert simulation.frame_end == len(data["frames"])
assert simulation.render.fps == data["fps"]
assert sum(o.name.endswith(" • eye") for o in simulation.objects) == 6
angle = math.radians(data["reach"]["grid_bearing_deg"])
east, north = (
    a - b for a, b in zip(data["reach"]["origin_utm16n_m"], site["origin_m"], strict=True)
)


def to_site(point):
    x, y, z = point
    return Vector(
        (
            east + x * math.sin(angle) - y * math.cos(angle),
            north + x * math.cos(angle) + y * math.sin(angle),
            z,
        )
    )


stations = {"O1": 0, "O2": 25, "O3": 50, "O4": 75, "O5": 100, "I1": 50}
surface_fixes = {row["label"]: (*row["xy"], 0) for row in site["anchors"]}
markers = [o for o in simulation.objects if o.name.startswith("Survey • ")]
assert markers
for marker in markers:
    near(marker.location, surface_fixes[marker["label"]])
    assert not marker.parent and not marker.animation_data
screen = simulation.objects["Case 1 • screen"]
symbols = bpy.data.collections["Reach • enlarged lines for locator"]
assert symbols.hide_viewport and not symbols.hide_render
# Include the render-only chart curves in the viewport dependency graph too.
symbols.hide_viewport = False
for index, frame in enumerate(data["frames"], 1):
    simulation.frame_set(index)
    boom = [to_site(p) for p in frame["boom"]]
    check_path(simulation, "Case 1 • boom", boom)
    check_path(simulation, "Symbol • Case 1 • boom", boom)
    mesh = screen.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    assert len(mesh.vertices) == 2 * len(boom)
    check_edges(simulation, "Case 1", boom)
    for j, point in enumerate(boom):
        ends = [point + Vector((0, 0, dz)) for dz in (-spec["draft_m"], spec["freeboard_m"])]
        post = check_path(simulation, f"Net post • {j}", ends)
        near(post.matrix_world.translation, point)
        for k, expected in enumerate(ends):
            near(screen.matrix_world @ mesh.vertices[2 * j + k].co, expected)
    assert {line["id"] for line in frame["lines"]} == stations.keys()
    for line in frame["lines"]:
        name = line["id"]
        prefix = "Case 1 • " + name
        path = [to_site(p) for p in line["nodes"]]
        near(simulation.objects["Assumed • " + name].location, path[0])
        leg = check_path(simulation, prefix, path)
        check_path(simulation, "Symbol • " + prefix, path)
        assert abs(leg["tension_N"] - line["tension_N"]) < 0.01
        centre = to_site(line["buoy_center"])
        check_buoy(simulation, prefix, path[-1], centre, spec["bridle"])
        upper = centre + Vector((0, 0, spec["bridle"]["eye_above_center_m"]))
        j = stations[name]
        assert (line["nodes"][-1][1] - frame["boom"][j][1]) * (1 if name == "I1" else -1) > 0
        for branch, dz, fitting in (
            ("bridle_upper", spec["freeboard_m"], upper),
            ("bridle_lower", -spec["draft_m"], path[-1]),
        ):
            points = [to_site(p) for p in line[branch]]
            near(points[0], boom[j] + Vector((0, 0, dz)))
            near(points[1], fitting)
            obj = check_path(simulation, prefix + " • " + branch, points)
            assert abs(obj["tension_N"] - line[branch + "_N"]) < 0.01
print(
    f"Verified both detail cameras and all {simulation.frame_end} georeferenced frames, including all post and cable connections, six separate buoys, 12 eye fittings and 12 bridle branches."
)
