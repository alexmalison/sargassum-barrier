"""Export the waterline scene's weighted screen, buoy and floating rafts for WebGL."""

import base64
import hashlib
import json
import math
import zlib
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "models/waterline.blend"
LAYERS = {
    "Okean-Net • 18 mm mesh": "net",
    "Upper cable": "edge",
    "Lower cable": "edge",
    "Leadline": "edge",
    "Top lacing": "edge",
    "Supports": "posts",
    "Collar": "posts",
    "Caps": "posts",
    "Feet": "posts",
}


def screen(scene):
    arm = next(o for o in scene.objects if o.type == "ARMATURE")
    arm.data.pose_position = "REST"
    arm.select_set(True)
    for obj in bpy.data.collections["Okean-Net 18/150"].objects:
        if obj.name.startswith("Band "):
            layer = "posts"
        elif "float" in obj.name:
            layer = "floats"
        else:
            layer = LAYERS[obj.name]
        obj["layer"] = layer
        obj["part"] = obj.name
        obj.parent = arm
        obj.select_set(True)


def marker(scene):
    # All six assemblies share these mesh datablocks. The shared eye below the floats is the origin.
    for obj in scene.objects:
        if not obj.name.startswith("O3 • ") or obj.type != "MESH":
            continue
        part = obj.name.split(" • ")[1]
        obj["part"] = part
        obj["layer"] = "hardware" if part.endswith(("eye", "pin")) else "buoys"
        obj.animation_data_clear()
        obj.location = (0, 0, 0)
        obj.select_set(True)


def rafts():
    # Preserve the layout and eight shared sprigs. Replay each against the live wave grid.
    frame = json.loads((ROOT / "data/derived/sim/case1.json").read_text())["frames"][0]
    for obj in bpy.data.collections["Rafts • illustrative"].objects:
        x, y, _ = obj.location
        spin = obj.rotation_euler.z
        station = x - 0.018 * math.cos(spin)
        i = int(station)
        y0 = frame["boom"][i][1]
        y1 = frame["boom"][i + 1][1]
        obj["layer"] = "rafts"
        obj["station"] = station
        obj["drift"] = y - (y0 + (y1 - y0) * (station - i)) - 0.018 * math.sin(spin)
        obj["phase"] = spin
        obj.animation_data_clear()
        obj.select_set(True)


def main():
    if Path(bpy.data.filepath).resolve() != SOURCE:
        raise ValueError("Open models/waterline.blend before exporting")
    scene = bpy.context.scene
    scene.frame_set(1)
    bpy.ops.object.select_all(action="DESELECT")
    screen(scene)
    marker(scene)
    rafts()
    glb = ROOT / "build/three/waterline.glb"
    glb.parent.mkdir(parents=True, exist_ok=True)
    result = bpy.ops.export_scene.gltf(
        filepath=str(glb),
        use_selection=True,
        export_format="GLB",
        export_animations=False,
        export_rest_position_armature=True,
        export_extras=True,
        export_cameras=False,
        export_lights=False,
    )
    if "FINISHED" not in result:
        raise RuntimeError(f"GLB export failed: {result}")
    # A script works locally under file:// as well as on the static site.
    payload = base64.b64encode(zlib.compress(glb.read_bytes(), 6)).decode("ascii")
    digest = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    target = ROOT / "reports/assets/waterline.glb.js"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(f'const waterlineGLB = {{source:"{digest}",data:"{payload}"}};\n')
    print(f"Saved {target.name} ({target.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
