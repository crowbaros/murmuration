import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import studio as st

scene = bpy.context.scene
assert scene.frame_current == scene.frame_start == scene.frame_end == 1030
assert scene.camera.name.startswith("03")
assert scene.camera.data.dof.focus_object.name == "05   Eye focus"
assert (scene.render.resolution_x, scene.render.resolution_y) == (3000, 4290)
assert not scene.render.use_motion_blur
assert len([i for i in bpy.data.images if i.packed_file]) == 7
assert all(p.startswith("//drafts/") for p in bpy.utils.blend_paths(packed=True) if p)
assert len(bpy.data.collections["12   Turning flock"].objects) == 8
assert not bpy.data.libraries
assert len(bpy.data.texts) == 1 and not bpy.data.texts[0].use_module
assert (
    len([o for o in scene.objects if o.vertex_groups.get("Cyan  •  right secondary")])
    == 1
)
st.gpu()
target = Path(bpy.path.abspath(scene.render.filepath))
assert target.name == "witness-in-flight.png"
target.parent.mkdir(exist_ok=True, parents=True)
part = target.with_suffix(".part.png")
scene.render.filepath = str(part)
if "FINISHED" not in bpy.ops.render.render(write_still=True):
    raise RuntimeError("Portrait render cancelled")
part.replace(target)
