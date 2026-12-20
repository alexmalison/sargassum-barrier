"""Confirm the baked rig and line meshes reproduce the exported simulation."""

import json
from pathlib import Path

import bpy
from mathutils import Vector

sim = json.loads(Path("data/derived/sim/case1.json").read_text())
scene = bpy.context.scene
assert scene.render.fps == sim["fps"] and scene.frame_end == len(sim["frames"])
arm = next(o for o in scene.objects if o.type == "ARMATURE")
assert not bpy.data.libraries
assert scene.unit_settings.scale_length == 1
for index, frame in enumerate(sim["frames"], 1):
    scene.frame_set(index)
    for bone, expected in zip(arm.pose.bones, frame["boom"], strict=True):
        assert (arm.matrix_world @ bone.head - Vector(expected)).length < 1e-4
    for line in frame["lines"]:
        cut = line["chain_end"]
        for name, nodes in [("chain", line["nodes"][: cut + 1]), ("rope", line["nodes"][cut:])]:
            o = scene.objects[f"{line['id']} • {name}"]
            for p, expected in zip(o.data.splines[0].points, nodes, strict=True):
                assert (o.matrix_world @ p.co.xyz - Vector(expected)).length < 1e-4
print(f"Verified boom and mooring positions in {scene.frame_end} frames.")
