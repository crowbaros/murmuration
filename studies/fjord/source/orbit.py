import math
import sys
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import studio as st


def backdrop(world):
    g = world.node_tree
    output = next(n for n in g.nodes if n.type == "OUTPUT_WORLD")
    opening = output.inputs[0].links[0].from_socket
    pos = g.nodes.new("ShaderNodeTexCoord")
    sep = g.nodes.new("ShaderNodeSeparateXYZ")
    g.links.new(pos.outputs["Window"], sep.inputs[0])
    ramp = g.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.065, 0.105, 0.184, 1)
    ramp.color_ramp.elements[1].color = (0.289, 0.358, 0.501, 1)
    g.links.new(sep.outputs[1], ramp.inputs[0])
    bg = g.nodes.new("ShaderNodeBackground")
    g.links.new(ramp.outputs[0], bg.inputs[0])
    path = g.nodes.new("ShaderNodeLightPath")
    mix = g.nodes.new("ShaderNodeMixShader")
    for socket, origin in zip(
        mix.inputs, [path.outputs["Is Camera Ray"], opening, bg.outputs[0]], strict=True
    ):
        g.links.new(origin, socket)
    g.links.new(mix.outputs[0], output.inputs[0])


def fill(ob, centre, offset, power, size):
    sky = ob.copy()
    sky.data = ob.data.copy()
    ob.users_collection[0].objects.link(sky)
    sky.location = centre + Vector(offset)
    sky.rotation_euler = (centre - sky.location).to_track_quat("-Z", "Y").to_euler()
    sky.data.energy = power
    sky.data.shape = "DISK"
    sky.data.size = size
    return sky


s = bpy.context.scene
assert s.name == "The Fjord  •  One Beat"
s.frame_set(1030)
for group in s.collection.children:
    group.hide_render = group.name[:2] not in {"01", "02", "09", "10"}
bpy.context.view_layer.update()
skull = bpy.data.objects["01   Flight rig"]
bone = skull.pose.bones["Head"]
head = skull.matrix_world @ bone.matrix @ bone.bone.matrix_local.inverted()
centre = head @ Vector((0.299, 0, 0.044))
cam = next(c for c in s.objects if c.type == "CAMERA" and c.name.startswith("05"))
cam.constraints.clear()
cam.animation_data_clear()
cam.data.dof.use_dof = False
cam.data.sensor_height = 7.0
cam.data.shift_x = 0
s.camera = cam
backdrop(s.world)
fill(bpy.data.objects["Gap in cloud"], centre, (3, 4.5, 2.85), 168, 3.7)
fill(bpy.data.objects["Gap in cloud"], centre, (-2.1, 2.45, 1.88), 67, 1.83)
check = "--check" in sys.argv
if not check:
    st.gpu()
s.render.use_motion_blur = False
s.cycles.samples = 124
s.cycles.adaptive_threshold = 0.008
s.render.image_settings.color_depth = "8"
s.render.resolution_x = 1710
s.render.resolution_y = 1008
path = st.DRAFTS / "orbit"
path.mkdir(parents=True, exist_ok=True)
for step in range(121):
    a = math.radians(step * 1.5)
    v = head.to_quaternion() @ Vector((math.sin(a), -math.cos(a), 0.081))
    cam.location = centre + v.normalized() * 3.98
    cam.rotation_euler = (centre - cam.location).to_track_quat("-Z", "Y").to_euler()
    s.frame_set(1030)
    view = world_to_camera_view(s, cam, centre)
    assert max(abs(view.x - 0.5), abs(view.y - 0.5), abs(view.z - 3.98)) < 0.0001, (
        step,
        tuple(view),
    )
    if check:
        continue
    tmp = path / f"{step:03d}.part.png"
    s.render.filepath = str(tmp)
    if "FINISHED" not in bpy.ops.render.render(write_still=True):
        raise RuntimeError("View interrupted")
    tmp.replace(path / f"{step:03d}.png")
