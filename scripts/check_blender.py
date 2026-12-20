import json
from pathlib import Path

import bpy
from mathutils import Vector

site = json.loads(Path("build/site.json").read_text())
metric, overview, detail = bpy.data.scenes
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
print("File reopened. All checks passed.")
