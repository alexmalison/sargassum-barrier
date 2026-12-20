"""Confirm the baked rig and line meshes reproduce the exported simulation."""

import json
import os
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector


def wave_errors(water, t, components, rng):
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
    expected = (
        np.cos((x[:, None] - sim["wave"]["origin_x_m"]) * kx + y[:, None] * ky - omega * t + phase)
        @ amp
    )
    delta = z - expected
    return delta[: -len(indices)], delta[-len(indices) :]


irregular = os.environ.get("BARRIER_WAVES") == "irregular"
source = "data/derived/irregular/replay.json" if irregular else "data/derived/sim/case1.json"
sim = json.loads(Path(source).read_text())
scene = bpy.context.scene
assert scene.render.fps == sim["fps"] and scene.frame_end == len(sim["frames"])
arm = next(o for o in scene.objects if o.type == "ARMATURE")
assert not bpy.data.libraries
assert scene.unit_settings.scale_length == 1
if irregular:
    assert scene["replay"] == source and scene["seed"] == sim["seed"]
    assert scene["excerpt_start_s"] == sim["excerpt_start_s"]
    assert scene["full_duration_s"] == sim["full_duration_s"]
    water = scene.objects["Water • directional spectrum"]
    rng = np.random.default_rng(2026)
    components = np.asarray(sim["wave"]["components"]).T
    errors = []
for index, frame in enumerate(sim["frames"], 1):
    scene.frame_set(index)
    if irregular:
        errors.append(wave_errors(water, frame["t_s"], components, rng))
    for bone, expected in zip(arm.pose.bones, frame["boom"], strict=True):
        assert (arm.matrix_world @ bone.head - Vector(expected)).length < 1e-4
    for line in frame["lines"]:
        cut = line["chain_end"]
        for name, nodes in [("chain", line["nodes"][: cut + 1]), ("rope", line["nodes"][cut:])]:
            o = scene.objects[f"{line['id']} • {name}"]
            for p, expected in zip(o.data.splines[0].points, nodes, strict=True):
                assert (o.matrix_world @ p.co.xyz - Vector(expected)).length < 1e-4
print(f"Verified boom and mooring positions in {scene.frame_end} frames.")
if irregular:
    for label, values, tol in zip(
        ("vertex", "interior"), zip(*errors, strict=True), (0.00005, 0.005), strict=True
    ):
        delta = np.asarray(values)
        maximum = np.max(np.abs(delta))
        rms = np.sqrt(np.mean(delta**2))
        print(
            f"{label} • {delta.size} wave errors, RMS {1000 * rms:.5f} mm, max {1000 * maximum:.5f} mm"
        )
        assert maximum < tol
