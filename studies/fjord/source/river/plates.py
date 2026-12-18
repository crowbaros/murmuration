import argparse
import sys
from pathlib import Path

import bpy

here = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(here))
import studio as st

p = argparse.ArgumentParser()
p.add_argument("--test", action="store_true")
p.add_argument("--cpu", action="store_true")
a = p.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else [])
s = bpy.context.scene
if a.cpu:
    s.cycles.device = "CPU"
else:
    st.gpu()
out = st.DRAFTS / ("signals" if a.test else "horizon")
out.mkdir(parents=True, exist_ok=True)
s.frame_set(565)
for col in s.collection.children:
    if col.name[:2] in {"06", "08", "09", "10"}:
        col.hide_render = True
s.render.use_motion_blur = False
s.render.use_persistent_data = False
s.cycles.adaptive_threshold = 0.009
s.cycles.use_denoising = False
s.render.resolution_percentage = 25 if a.test else 100
cam = s.camera
layer = bpy.context.view_layer


def view(name, width, height, px, centre, samples):
    s.render.resolution_x = width
    s.render.resolution_y = height
    cam.data.lens = 24 * 2.85 * px / height
    cam.data.shift_y = (0.786 - centre) * px / height
    s.cycles.samples = samples if not a.test else min(6, samples)
    s.render.filepath = str(out / name)
    print(name, cam.data.lens, cam.data.shift_y, flush=True)
    if "FINISHED" not in bpy.ops.render.render(write_still=True):
        raise RuntimeError(name)


def mask(mat, name):
    aov = mat.node_tree.nodes.new("ShaderNodeOutputAOV")
    aov.aov_name = name
    aov.inputs["Value"].default_value = 1.0


spruce = bpy.data.collections["05   Spruce"]
strand = bpy.data.collections["07   Strand"]
near, grove, distant = sorted(spruce.children, key=lambda item: item.name)
shore = bpy.data.objects["01   Black head"]
for obj in (near, grove, strand, shore):
    obj.hide_render = True

coast = bpy.data.collections["03   Coast"]
lower = {"East cape", "Blue spur", "Rain coast"}
middle = [ob for ob in coast.objects if ob.name[5:] in lower]
middle.extend(ob for ob in distant.objects if ob.name in lower)
assert len(middle) == 6
for obj in middle:
    obj.hide_render = True
lake = bpy.data.collections["04   Water"]
river = bpy.data.collections["04   Hanging river"]
for name, col in [("Inlet", lake), ("Cascade", river)]:
    item = layer.aovs.add()
    item.type = "VALUE"
    item.name = name
    mats = {
        ob.active_material
        for ob in col.objects
        if ob.type == "MESH" and "ledges" not in ob.name
    }
    for mat in mats:
        mask(mat, name)
layer.use_pass_z = True
s.render.film_transparent = True
s.render.image_settings.media_type = "MULTI_LAYER_IMAGE"
s.render.image_settings.use_exr_interleave = True
s.render.image_settings.color_mode = "RGBA"
s.render.image_settings.color_depth = "16"
s.render.image_settings.exr_codec = "ZIP"
view("stone.exr", 12288, 2448, 2160, 0.5, 144)


def positive(path, transparent=False):
    s.render.image_settings.media_type = "IMAGE"
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
    s.render.image_settings.compression = 18
    bpy.data.images["Render Result"].save_render(str(out / (path + ".png")), scene=s)


positive("stone", True)
layer.use_pass_z = False
s.render.film_transparent = False
for ob in lake.objects:
    ob.hide_render = True
cam.location.z = -st.HEIGHT
view("mirror.png", 7680, 792, 1350, 0.786 - 252 / 1350, 84)
cam.location.z = st.HEIGHT
for ob in lake.objects:
    ob.hide_render = False
    ob.is_holdout = True
for ob in (*coast.objects, *distant.objects):
    ob.hide_render = ob not in middle
river.hide_render = True
s.render.image_settings.color_mode = "RGBA"
s.render.film_transparent = True
view("spur.png", 8064, 1008, 1392, 0.54, 144)
for ob in coast.objects:
    ob.hide_render = ob != shore
for obj in (near, grove, strand):
    obj.hide_render = False
distant.hide_render = True
cam.data.shift_x = -2304 / 2592
view("cape.png", 4608, 2592, 2160, 0.36, 168)
cam.data.shift_x = 0.0
s.render.image_settings.color_mode = "RGB"
s.render.film_transparent = False
for col in s.collection.children:
    if not col.name.startswith("02"):
        col.hide_render = True
view("heavens.png", 8192, 1792, 1200, 0.384, 16)
