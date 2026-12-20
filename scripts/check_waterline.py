"""Confirm the baked rig and line meshes reproduce the exported simulation."""

import json
import os
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from custom_waterline import custom_input, display_name, peak_frame, validate_custom  # noqa: E402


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


custom = custom_input()
irregular = custom is None and os.environ.get("BARRIER_WAVES") == "irregular"
source = "data/derived/irregular/replay.json" if irregular else "data/derived/sim/case1.json"
sim = json.loads((custom or Path(source)).read_text())
scene = bpy.context.scene
assert scene.render.fps == sim["fps"] and scene.frame_end == len(sim["frames"])
arm = next(o for o in scene.objects if o.type == "ARMATURE")
assert not bpy.data.libraries
assert scene.unit_settings.scale_length == 1
if custom:
    validate_custom(sim)
    assert scene["case"] == display_name(sim)
    assert scene.render.filepath == "//waterline.png"
    assert scene["peak_frame"] == scene.frame_current == peak_frame(sim)
    assert not bpy.utils.blend_paths()
    assert bool(bpy.data.collections.get("Rafts • illustrative")) == (sim["blocked_fraction"] > 0)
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
    if custom or irregular:
        errors.append(wave_errors(water, frame["t_s"], components, origin_x, rng))
    for bone, expected in zip(arm.pose.bones, frame["boom"], strict=True):
        assert (arm.matrix_world @ bone.head - Vector(expected)).length < 1e-4
    for line in frame["lines"]:
        cut = line["chain_end"]
        for name, nodes in [("chain", line["nodes"][: cut + 1]), ("rope", line["nodes"][cut:])]:
            o = scene.objects[f"{line['id']} • {name}"]
            for p, expected in zip(o.data.splines[0].points, nodes, strict=True):
                assert (o.matrix_world @ p.co.xyz - Vector(expected)).length < 1e-4
print(f"Verified boom and mooring positions in {scene.frame_end} frames.")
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
