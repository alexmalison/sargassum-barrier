"""Render the baked waterline animation to numbered lossless frames."""

import os
from pathlib import Path

import bpy

scene = bpy.context.scene
out = Path("build/movie").resolve()
out.mkdir(parents=True, exist_ok=True)
scene.render.filepath = str(out / "####")
scene.render.resolution_percentage = int(os.getenv("RENDER_PERCENT", "70"))
scene.cycles.samples = int(os.getenv("RENDER_SAMPLES", "12"))
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.image_settings.color_depth = "8"
scene.render.image_settings.compression = 10
scene.render.use_overwrite = os.getenv("RESUME") != "1"
scene.render.use_placeholder = False
scene.frame_end -= 1
if scene.render.fps != 24 or scene.frame_start != 1 or scene.frame_end != 240:
    raise ValueError("Expected 241 inclusive samples at 24 fps")
bpy.ops.render.render(animation=True)
