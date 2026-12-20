"""Render the baked waterline animation to numbered lossless frames."""

import os
from pathlib import Path

import bpy

scene = bpy.context.scene
source = scene.get("replay")
if source not in {"data/derived/sim/case1.json", "data/derived/irregular/replay.json"}:
    raise ValueError("Expected a saved waterline scene")
irregular = source == "data/derived/irregular/replay.json"
out = Path("build/movie-irregular" if irregular else "build/movie").resolve()
out.mkdir(parents=True, exist_ok=True)
scene.render.filepath = str(out / "####")
scene.render.resolution_percentage = int(os.getenv("RENDER_PERCENT", "60" if irregular else "70"))
scene.cycles.samples = int(os.getenv("RENDER_SAMPLES", "14" if irregular else "16"))
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.image_settings.color_depth = "8"
scene.render.image_settings.compression = 10
scene.render.use_overwrite = os.getenv("RESUME") != "1"
scene.render.use_placeholder = False
scene.frame_end -= 1
if (
    scene.render.fps != 24
    or scene.frame_start != 1
    or scene.frame_end != (480 if irregular else 240)
):
    raise ValueError("Unexpected frame count or rate for this 24 fps scene")
bpy.ops.render.render(animation=True)
