import argparse
import math
import sys
import time
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import studio as st

p = argparse.ArgumentParser()
p.add_argument("output", type=Path)
p.add_argument("--camera", type=int, choices=range(1, 6), default=1)
p.add_argument("--width", type=int, default=3840)
p.add_argument("--height", type=int, default=2160)
p.add_argument("--samples", type=int, default=72)
p.add_argument("--depth", choices=["8", "16"], default="8")
p.add_argument("--fps", choices=[24, 30, 60], type=int, default=60)
p.add_argument("--first", type=int, default=0)
p.add_argument("--stop", type=int)
p.add_argument("--every", type=int, default=1)
p.add_argument("--at", type=float)
p.add_argument("--region", type=int, nargs=4, metavar=("X", "Y", "WIDTH", "HEIGHT"))
p.add_argument("--empty", action="store_true")
p.add_argument("--no-blur", action="store_true")
p.add_argument("--resume", action="store_true")
p.add_argument("--cpu", action="store_true")
p.add_argument("--fixed-samples", action="store_true")
o = p.parse_args(sys.argv[sys.argv.index("--") + 1 :])
s = bpy.context.scene
if not o.cpu:
    st.gpu()
else:
    s.cycles.device = "CPU"
s.camera = next(
    c for c in s.objects if c.type == "CAMERA" and c.name.startswith(f"{o.camera:02d}")
)
s.render.resolution_x = o.width
s.render.resolution_y = o.height
s.render.resolution_percentage = 100
s.render.image_settings.color_depth = o.depth
s.render.image_settings.compression = 19 if o.at is None else 54
s.cycles.samples = o.samples
s.cycles.use_adaptive_sampling = not o.fixed_samples
if o.region:
    left, top, width, height = o.region
    assert 0 <= left < left + width <= o.width and 0 <= top < top + height <= o.height
    s.render.use_border = True
    s.render.use_crop_to_border = True
    s.render.border_min_x = (left + 0.01) / o.width
    s.render.border_max_x = min((left + width + 0.01) / o.width, 1)
    s.render.border_min_y = (o.height - top - height + 0.01) / o.height
    s.render.border_max_y = min((o.height - top + 0.01) / o.height, 1)
if o.empty:
    for number in ["08", "09", "10"]:
        for c in s.collection.children:
            if c.name.startswith(number):
                c.hide_render = True
if o.no_blur:
    s.render.use_motion_blur = False


def render(path, t):
    out = path.resolve()
    if o.resume and out.is_file():
        return
    out.parent.mkdir(parents=True, exist_ok=True)
    temp = out.with_suffix(".part.png")
    start = time.perf_counter()
    f = t * s.render.fps + 1
    nearest = round(f)
    if abs(nearest - f) < 1e-6:
        f = nearest
    s.frame_set(math.floor(f), subframe=f % 1.0)
    s.render.filepath = str(temp)
    if "FINISHED" not in bpy.ops.render.render(write_still=True):
        raise RuntimeError(f"Render cancelled for {path}")
    temp.replace(out)
    print(
        f"{path.name} at {t:.5f}s, frame {s.frame_current_final:.4f} in {time.perf_counter() - start:.2f}s",
        flush=True,
    )


if o.at is not None:
    assert o.output.suffix == ".png" and 0 <= o.at < st.DURATION
    render(o.output, o.at)
else:
    limit = round(st.DURATION * o.fps)
    stop = o.stop or limit
    assert 0 <= o.first < stop <= limit and o.every >= 1
    for frame in range(o.first, stop, o.every):
        render(o.output / f"{frame:05d}.png", frame / o.fps)
