import argparse
import sys
import time
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import coast
import foreshore
import forest
import murder
import runoff
import studio as st
import weather
import witness

p = argparse.ArgumentParser()
p.add_argument("--name", default="proof")
p.add_argument("--samples", default=12, type=int)
p.add_argument("--height", default=720, type=int)
p.add_argument("--wide", action="store_true")
p.add_argument("--hero", action="store_true")
p.add_argument("--detail", action="store_true")
p.add_argument("--flock", action="store_true")
p.add_argument("--clear", action="store_true")
p.add_argument("--bare", action="store_true")
p.add_argument("--denoise", action="store_true")
p.add_argument("--save")
p.add_argument("--only-save", action="store_true")
p.add_argument("--at", nargs="+", type=float, default=[18.8])
a = p.parse_args(sys.argv[sys.argv.index("--") + 1 :])
t0 = time.time()
st.setup()
s = st.SC
fixed, dolly = st.cameras(st.group("01   Cameras", color=4))
coast.sky(st.group("02   Light", color=3))
coast.land(st.group("03   Coast", color=5))
water = st.group("04   Water", color=6)
coast.lake(water)
runoff.run(st.group("04   Hanging river", water))
library = st.group("90   Instance library", color=8)
if not a.bare:
    foreshore.shore(st.group("07   Strand", color=5))
    forest.build(st.group("05   Spruce", color=4), library)
if not a.clear:
    weather.fog(st.group("06   Weather", color=7))
if a.flock:
    birds = murder.build(
        st.group("08   Murmuration", color=2), library, a.hero or a.detail
    )
if a.hero or a.detail:
    hero = st.group("09   The Witness", color=1)
    bird, detail = witness.build(hero, fixed.users_collection[0])
    witness.lighting(hero, st.group("10   Reflected light", color=3))
    if a.detail:
        s.camera = detail
s.frame_set(st.frame(18.8))
print("Build time", round(time.time() - t0, 2), flush=True)
if a.save:
    if a.flock and a.hero and not a.bare and not a.clear:
        notes = bpy.data.texts.new("Read me  •  The Fjord.txt")
        notes.write((st.ROOT / "source" / "ReadMe.txt").read_text())
        notes.cursor_set(0)
        notes.use_fake_user = True
        bpy.context.view_layer.objects.active = birds
        birds.select_set(True)
        for area in bpy.context.screen.areas:
            if area.type == "PROPERTIES":
                area.spaces.active.context = "MODIFIER"
        s["Director notes"] = notes.name
        s["Project"] = "https://github.com/crowbaros/murmuration"
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "TEXT_EDITOR" and "notes" in globals():
                area.spaces.active.text = notes
            if area.type != "VIEW_3D":
                continue
            space = area.spaces.active
            space.overlay.show_overlays = False
            space.shading.type = "SOLID"
            space.shading.color_type = "MATERIAL"
            space.shading.light = "STUDIO"
            space.shading.background_type = "VIEWPORT"
            space.shading.background_color = (0.525, 0.654, 0.813)
            space.shading.show_object_outline = False
            space.clip_start = 0.1
            space.clip_end = 50000
            space.region_3d.view_perspective = "CAMERA"
            space.region_3d.view_camera_zoom = 19.0
            space.region_3d.view_location = (0, 530, 65)
            space.region_3d.view_distance = 540
            space.region_3d.view_rotation = fixed.rotation_euler.to_quaternion()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.file.pack_all()
    for img in bpy.data.images:
        if img.packed_file:
            path = "//drafts/" + Path(img.filepath).name
            for part in img.packed_files:
                part.filepath = path
            img.filepath_raw = path
    bpy.ops.wm.save_as_mainfile(
        filepath=str(st.ROOT / a.save), compress=True, relative_remap=False
    )
if not a.only_save:
    st.gpu()
    s.render.resolution_y = a.height
    s.render.resolution_x = round(a.height * (32 if a.wide else 16) / 9)
    s.render.image_settings.color_depth = "8"
    s.cycles.samples = a.samples
    s.cycles.use_denoising = a.denoise
    (st.ROOT / "proofs").mkdir(exist_ok=True)
    for sec in a.at:
        t = time.time()
        s.frame_set(st.frame(sec))
        name = a.name + (f"-{sec:05.2f}" if len(a.at) > 1 else "")
        s.render.filepath = str(st.ROOT / "proofs" / (name + ".png"))
        bpy.ops.render.render(write_still=True)
        print("Rendered", sec, round(time.time() - t, 2), flush=True)
