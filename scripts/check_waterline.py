"""Confirm the baked rig and line meshes reproduce the exported simulation."""

import json
import os
import sys
from pathlib import Path

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from custom_waterline import (  # noqa: E402
    central_levels,
    clearance_frame,
    custom_input,
    display_name,
    free_heave,
    peak_frame,
    validate_connections,
    validate_custom,
    vulnerable_sample,
)


def wave_errors(water, t, components, origin_x, rng):
    """Sample both vertices and points inside actual evaluated Blender triangles."""
    data = water.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    triangles = data.loop_triangles
    indices = rng.integers(0, len(triangles), size=32)
    xyz = np.array(
        [[data.vertices[i].co[:] for i in triangles[int(tri)].vertices] for tri in indices]
    )
    barycentric = rng.dirichlet(np.ones(3), size=len(xyz))
    interior = (xyz * barycentric[:, :, None]).sum(axis=1)
    x, y, z = np.vstack((xyz.reshape((-1, 3)), interior)).T
    amp, kx, ky, omega, phase = components
    expected = np.cos((x[:, None] - origin_x) * kx + y[:, None] * ky - omega * t + phase) @ amp
    delta = z - expected
    return delta[: -len(indices)], delta[-len(indices) :]


STATIONS = {"O1": 0, "O2": 1, "O3": 2, "O4": 3, "O5": 4, "I1": 2}


def check_path(scene, name, nodes, diameter):
    obj = scene.objects[name]
    assert not obj.hide_render and len(obj.data.splines) == 1
    assert abs(obj.data.bevel_depth * 2 - diameter) < 1e-6
    points = obj.data.splines[0].points
    for p, expected in zip(points, nodes, strict=True):
        assert (obj.matrix_world @ p.co.xyz - Vector(expected)).length < 1e-4, (
            scene.frame_current,
            name,
        )
    return obj


def check_screen(scene, row):
    """Check the skinned geometry itself, including the interpolated bays between posts."""
    deps = bpy.context.evaluated_depsgraph_get()

    def coordinates(name, shape):
        obj = scene.objects[name].evaluated_get(deps)
        assert not obj.hide_render
        vertices = obj.data.vertices
        points = np.empty(len(vertices) * 3, dtype="f")
        vertices.foreach_get("co", points)
        world = np.asarray(obj.matrix_world)
        return points.reshape(*shape, 3) @ world[:3, :3].T + world[:3, 3]

    def coincident(a, b, what):
        assert np.max(np.abs(a - b)) < 1e-4, (scene.frame_current, what)

    posts = coordinates("Supports", (101, 2, 24))
    ends = posts.mean(axis=2)
    bottom, top = ends[:, 0, :], ends[:, 1, :]
    # All 101 support axes must span the nominal height at the simulated stations.
    reference = np.asarray(row["boom"])
    fractions = np.linspace(0, 100, len(reference))
    xyz = np.array([np.interp(np.arange(101), fractions, col) for col in reference.T]).T
    coincident(bottom, xyz - (0, 0, 1), "post feet")
    coincident(top, xyz + (0, 0, 0.5), "post heads")
    cloth = coordinates("Okean-Net • 18 mm mesh", (1001, 16))
    coincident(cloth[::10, :, :2], top[:, None, :2], "post-to-net seam")
    upper = coordinates("Upper cable", (1001, 12))
    lower = coordinates("Lower cable", (1001, 12))
    lead = coordinates("Leadline", (1001, 12))
    coincident(cloth[:, -1], upper.mean(axis=1), "net to upper rope")
    coincident(cloth[:, 0], lower.mean(axis=1), "net to lower rope")
    coincident(upper[::10, 3], top, "upper rope crown")
    coincident(lead[::10, 9], bottom, "leadline bottom")
    assert np.all(lower[:, 9, 2] <= lead[:, 3, 2]), "Gap below lower rope"


def check_buoy(scene, line, boom, spec, view):
    name = line["id"]
    eye = scene.objects[f"{name} • eye"]
    assert not eye.hide_render and eye.type == "MESH"
    origin = eye.matrix_world.translation
    assert (origin - Vector(line["nodes"][-1])).length < 1e-4
    center = Vector(line["buoy_center"])
    settings = spec["bridle"]
    assert (center - origin - Vector((0, 0, settings["eye_below_center_m"]))).length < 1e-4
    upper = center + Vector((0, 0, settings["float_height_m"] + 0.06))
    for name_ in ("upper eye", "upper pin"):
        assert f"{name} • {name_}" not in scene.objects, (name, name_)
    for part, target in (("eye", origin), ("lower pin", origin)):
        obj = scene.objects[f"{name} • {part}"]
        assert obj.type == "MESH" and not obj.hide_render
        assert obj == eye or obj.parent == eye
        a, b = (obj.matrix_world @ Vector(obj.bound_box[i]) for i in (0, 6))
        assert ((a + b) * 0.5 - target).length < 1e-4, (scene.frame_current, name, part)
        if part.endswith("pin"):
            assert a.x < target.x - 0.032 and b.x > target.x + 0.032
            assert a.z < target.z - 0.01 and b.z > target.z + 0.01
        else:
            assert a.z < target.z - 0.035 and b.z > target.z + 0.035
    height = settings["float_height_m"]
    for part in ("lower ring", "upper ring", "stem", "cap"):
        obj = scene.objects[f"{name} • {part}"]
        assert obj.parent == eye and not obj.hide_render
        a, b = (obj.matrix_world @ Vector(obj.bound_box[i]) for i in (0, 6))
        middle = (a + b) * 0.5
        assert (middle.xy - center.xy).length < 1e-4
        if part == "stem":
            assert a.z < origin.z + 0.035 and b.z > upper.z - 0.035
        elif part == "cap":
            assert a.z > center.z + height
        else:
            assert abs(b.x - a.x - settings["float_diameter_m"]) < 1e-4
            assert abs(b.z - a.z - height) < 1e-4
            dz = (height / 2 + 0.002) * (1 if part == "upper ring" else -1)
            assert abs(middle.z - center.z - dz) < 1e-4
    post = Vector(boom[STATIONS[name] * (len(boom) - 1) // 4])
    assert (origin.y - post.y) * (1 if name == "I1" else -1) > 0
    for branch, dz in (("bridle_upper", spec["freeboard_m"]), ("bridle_lower", -spec["draft_m"])):
        start, end = line[branch]
        assert (post + Vector((0, 0, dz)) - Vector(start)).length < 1e-4
        # Both branches share the eye that also holds the mooring rope.
        assert (Vector(end) - origin).length < 1e-4
        obj = check_path(scene, f"{name} • {branch}", line[branch], settings["diameter_m"])
        assert abs(obj["tension_N"] - line[branch + "_N"]) < 0.01
    if name in ("O3", "I1"):
        uv = world_to_camera_view(scene, view, center)
        assert uv.z > 0 and 0 < uv.x < 1 and 0 < uv.y < 1, (scene.frame_current, name, uv)


def check_heave(scene, sim, row, water, station):
    for key, val in zip(
        ("central_top_z_m", "central_incident_z_m", "central_clearance_m"),
        central_levels(sim, row),
        strict=True,
    ):
        assert abs(scene[key] - val) < 1e-5, (scene.frame_current, key)
    deps = bpy.context.evaluated_depsgraph_get()
    cable = scene.objects["Upper cable"].evaluated_get(deps)
    surface = water.evaluated_get(deps)
    ny, nx = water["grid_shape"]
    rows = surface.data.vertices
    first = rows[0].co.y
    dy = (rows[(ny - 1) * nx].co.y - first) / (ny - 1)
    for post, incident in zip(row["boom"], row["incident_z_m"], strict=True):
        # Vertex 3 of each 12-sided cable section is the crown at z + 0.5 m.
        idx = round(post[0] * 10) * 12 + 3
        actual = cable.matrix_world @ cable.data.vertices[idx].co
        expected = Vector(post) + Vector((0, 0, sim["assumptions"]["freeboard_m"]))
        assert (actual - expected).length < 1e-4, (scene.frame_current, post)
        y = (post[1] - first) / dy
        j = int(y)
        assert 0 <= j < ny - 1
        z = rows[j * nx].co.z * (1 - (y - j)) + rows[(j + 1) * nx].co.z * (y - j)
        # Allow independent rounding of the archived positions and the wave-grid interpolation.
        assert abs(z - incident) < 0.00025, (scene.frame_current, post, z, incident)
    post = Vector(row["boom"][station])
    top = post + Vector((0, 0, sim["assumptions"]["freeboard_m"]))
    level = Vector((post.x, post.y, row["incident_z_m"][station]))
    span = scene.objects["Top edge to incident surface"]
    for point, end in zip(span.data.splines[0].points, (top, level), strict=True):
        assert (span.matrix_world @ point.co.xyz - end).length < 1e-4
    assert abs(scene["inspection_clearance_m"] - (top.z - level.z)) < 1e-5
    uv = world_to_camera_view(scene, scene.camera, post + Vector((0, 0, 0.24)))
    assert uv.z > 0 and 0.45 < uv.x < 0.55 and 0.45 < uv.y < 0.55


custom = custom_input()
irregular = custom is None and os.environ.get("BARRIER_WAVES") == "irregular"
source = "data/derived/irregular/replay.json" if irregular else "data/derived/sim/case1.json"
sim = json.loads((custom or Path(source)).read_text())
validate_connections(sim)
scene = bpy.context.scene
spec = sim["assumptions"]
with_buoys = "bridle" in spec
assert with_buoys or custom
assert sum(obj.name.endswith(" • eye") for obj in scene.objects) == (6 if with_buoys else 0)
assert scene.render.fps == sim["fps"] and scene.frame_end == len(sim["frames"])
arm = next(o for o in scene.objects if o.type == "ARMATURE")
assert not bpy.data.libraries
assert scene.unit_settings.scale_length == 1
center_view = scene.camera
heave = bool(custom and free_heave(sim))
if custom:
    validate_custom(sim)
    assert scene["case"] == display_name(sim)
    assert scene.render.filepath == "//waterline.png"
    assert scene["peak_frame"] == peak_frame(sim)
    if heave:
        hero, station = vulnerable_sample(sim)
        assert scene.frame_current == scene["min_clearance_frame"] == hero
        assert scene["inspection_station_m"] == sim["frames"][0]["boom"][station][0]
        assert scene["min_central_clearance_frame"] == clearance_frame(sim)
        assert (
            abs(
                scene["min_central_clearance_m"]
                - min(central_levels(sim, row)[2] for row in sim["frames"])
            )
            < 1e-5
        )
        assert (
            abs(scene["min_reach_clearance_m"] - sim["frames"][hero - 1]["min_freeboard_m"]) < 1e-5
        )
        center_view = scene.objects["Centre post • 50 m"]
        assert center_view != scene.camera
    else:
        assert scene["peak_frame"] == scene.frame_current
    assert not bpy.utils.blend_paths()
    assert bool(bpy.data.collections.get("Rafts • illustrative")) == (
        not heave and sim["blocked_fraction"] > 0
    )
    water = scene.objects["Water • regular wave"]
    wave = sim["wave"]
    components = np.array([[wave["amplitude_m"], 0, wave["k_rad_m"], wave["omega_rad_s"], 0]]).T
    origin_x = 0
elif irregular:
    assert scene["replay"] == source and scene["seed"] == sim["seed"]
    assert scene["excerpt_start_s"] == sim["excerpt_start_s"]
    assert scene["full_duration_s"] == sim["full_duration_s"]
    water = scene.objects["Water • directional spectrum"]
    components = np.asarray(sim["wave"]["components"]).T
    origin_x = sim["wave"]["origin_x_m"]
if custom or irregular:
    rng = np.random.default_rng(2026)
    errors = []
for index, frame in enumerate(sim["frames"], 1):
    scene.frame_set(index)
    check_screen(scene, frame)
    if heave:
        check_heave(scene, sim, frame, water, station)
    if custom or irregular:
        errors.append(wave_errors(water, frame["t_s"], components, origin_x, rng))
    for bone, expected in zip(arm.pose.bones, frame["boom"], strict=True):
        assert (arm.matrix_world @ bone.head - Vector(expected)).length < 1e-4
    assert len(frame["lines"]) == 6 and {r["id"] for r in frame["lines"]} == set(STATIONS)
    for line in frame["lines"]:
        if with_buoys:
            check_buoy(scene, line, frame["boom"], spec, center_view)
        cut = line["chain_end"]
        for name, nodes in [("chain", line["nodes"][: cut + 1]), ("rope", line["nodes"][cut:])]:
            check_path(scene, f"{line['id']} • {name}", nodes, spec[name]["diameter_m"])
if with_buoys:
    print(
        f"Verified six shared eyes, twelve ring floats and twelve bridle branches in {scene.frame_end} frames."
    )
print(f"Verified all 101 post seams, edge ropes and mooring positions in {scene.frame_end} frames.")
if custom or irregular:
    for label, values, tol in zip(
        ("vertex", "interior"), zip(*errors, strict=True), (0.00005, 0.005), strict=True
    ):
        delta = np.asarray(values)
        maximum = np.max(np.abs(delta))
        rms = np.sqrt(np.mean(delta**2))
        print(
            f"{label} • {delta.size} wave errors, RMS {1000 * rms:.5f} mm, max {1000 * maximum:.5f} mm"
        )
        if custom and label == "interior":
            # Linear interpolation error on one grid row is bounded by max |z''| times dy²/8.
            dy = water.dimensions.y / (water["grid_shape"][0] - 1)
            tol = wave["amplitude_m"] * (dy * wave["k_rad_m"]) ** 2 / 8 + 0.00005
        assert maximum < tol
