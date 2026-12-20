"""Pose a single frame on the authored Blender waterline rig."""

import numpy as np


def pose_rig(scene, arm, frame):
    arm.animation_data_clear()
    for bone, (x, y, z) in zip(arm.pose.bones, frame["boom"], strict=True):
        bone.location = (x - bone.bone.head_local.x, y, z)

    for leg in frame["lines"]:
        prefix = leg["id"] + " • "
        nodes, cut = leg["nodes"], leg["chain_end"]
        eye = scene.objects[prefix + "eye"]
        eye.animation_data_clear()
        eye.location = nodes[-1]
        sections = {
            "chain": nodes[: cut + 1],
            "rope": nodes[cut:],
            "bridle_lower": leg["bridle_lower"],
            "bridle_upper": leg["bridle_upper"],
        }
        for part, coords in sections.items():
            curve = scene.objects[prefix + part]
            curve.animation_data_clear()
            curve.data.animation_data_clear()
            if part.startswith("bridle_"):
                curve["tension_N"] = leg[part + "_N"]
            for point, xyz in zip(curve.data.splines[0].points, coords, strict=True):
                point.co = (*xyz, 1)


def surface(wave, t, x, y):
    """Evaluate a rectangular grid by separating the phases of the SWAN bins."""
    if "components" not in wave:
        z = wave["amplitude_m"] * np.cos(wave["k_rad_m"] * y - wave["omega_rad_s"] * t)
        return np.broadcast_to(z[:, None], (len(y), len(x)))
    a, kx, ky, omega, phase = np.asarray(wave["components"]).T
    along = (x[:, None] - wave["origin_x_m"]) * kx + phase - omega * t
    return (np.exp(1j * y[:, None] * ky) @ (a * np.exp(1j * along)).T).real


def extended_axis(start, end, steps):
    rim = np.cumsum(np.geomspace(0.2, 6, 128))
    return np.r_[start - rim[::-1], np.linspace(start, end, steps + 1), end + rim]


def ocean(scene, run, t):
    import bpy

    water = next(o for o in scene.objects if o.name.startswith("Water •"))
    material = water.active_material
    x = extended_axis(-8, 108, 580) if "components" in run["wave"] else np.linspace(-240, 340, 30)
    y = extended_axis(-32, 32, 640)
    z = surface(run["wave"], t, x, y)
    coords = np.empty((*z.shape, 3), dtype=np.float32)
    coords[:, :, 0], coords[:, :, 1], coords[:, :, 2] = x, y[:, None], z
    bpy.ops.mesh.primitive_grid_add(
        x_subdivisions=len(x) - 1, y_subdivisions=len(y) - 1, calc_uvs=False
    )
    grid = bpy.context.object
    mesh = grid.data
    mesh.vertices.foreach_set("co", coords.ravel())
    mesh.polygons.foreach_set("use_smooth", np.ones(len(mesh.polygons), dtype=bool))
    mesh.update()
    mesh.materials.append(material)
    water.data = mesh
    water["grid_shape"] = z.shape
    bpy.data.objects.remove(grid, do_unlink=True)

    tree = material.node_tree
    tree.animation_data_clear()
    strength = 0.4 * min(1, abs(run["wind_mps"]) / 15)
    for node in tree.nodes:
        if node.type == "TEX_NOISE":
            node.inputs["W"].default_value = 0.85 * t
        elif node.type == "BUMP":
            node.inputs["Strength"].default_value = strength * (
                0.23 if "heave" in run["assumptions"] else 1
            )
    return x, y, z


def drift(arm, rafts, initial_y, t, grid):
    """Recover each illustrative sprig's offset from the original first pose."""
    x, y, z = grid
    stations = np.arange(len(initial_y))
    current_y = [b.head.y for b in arm.pose.bones]
    for obj, first in rafts:
        phase = obj.rotation_euler.z
        station = first.x - 0.018 * np.cos(phase)
        offset = first.y - np.interp(station, stations, initial_y) - 0.018 * np.sin(phase)
        u = station + 0.018 * np.cos(1.1 * t + phase)
        v = np.interp(station, stations, current_y) + offset + 0.018 * np.sin(2 * t + phase)
        j = np.searchsorted(y, v)
        level = np.interp(v, y[j - 1 : j + 1], [np.interp(u, x, row) for row in z[j - 1 : j + 1]])
        obj.animation_data_clear()
        obj.location = (u, v, level + 0.004)


def pose(scene, run, index, native, water, show_rafts):
    import bpy

    arm = next(o for o in scene.objects if o.type == "ARMATURE")
    if show_rafts:
        scene.frame_set(1)
        initial_y = [b.head.y for b in arm.pose.bones]
        rafts = [(o, o.location.copy()) for o in scene.objects if o.name.startswith("Raft •")]

    frame = run["frames"][index]
    scene.frame_end = len(run["frames"])
    scene.frame_set(index + 1)
    if not native:
        pose_rig(scene, arm, frame)
    bottom = scene.objects["Schematic bottom"].data
    for vertex in bottom.vertices:
        vertex.co = (
            50 + np.sign(vertex.co.x - 50) * 290,
            np.sign(vertex.co.y) * 260,
            -run["depth_m"],
        )
    bottom.update()
    bpy.context.view_layer.update()
    if water:
        grid = ocean(scene, run, frame["t_s"])
        if show_rafts:
            drift(arm, rafts, initial_y, frame["t_s"], grid)
    bpy.context.view_layer.update()
