import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

s = bpy.context.scene
print("Shot", s.name, s.frame_start, s.frame_end, s.render.fps)
assert (s.frame_start, s.frame_end, s.render.fps) == (1, 1152, 30)
assert s.frame_current == 565
assert s.camera.name.startswith("01")
assert len(s.timeline_markers) == 11
assert len(bpy.data.cameras) == 5
assert s.render.engine == "CYCLES"
assert s.render.resolution_x == 3840 and s.render.resolution_y == 2160
assert s.view_settings.view_transform == "AgX"
assert not bpy.data.libraries
assert len(bpy.data.texts) == 1 and not bpy.data.texts[0].use_module
assert len(bpy.data.collections["06   Weather"].objects) == 24
assert len(bpy.data.collections["03   Coast"].objects) == 11
assert len(bpy.data.collections["09   The Witness"].objects) == 6
assert len(bpy.data.objects["01   Flight rig"].data.bones) == 11
assert {
    o.name
    for o in s.objects
    if o.type == "MESH" and o.vertex_groups.get("Cyan  •  right secondary")
} == {"Right wing"}
images = [im for im in bpy.data.images if im.source == "FILE"]
assert len(images) == 7
assert all(p.startswith("//drafts/") for p in bpy.utils.blend_paths(packed=True) if p)


def profile_check():
    rig = bpy.data.objects["01   Flight rig"]
    focus = bpy.data.objects["05   Eye focus"]
    eye_view = next(
        c for c in s.objects if c.type == "CAMERA" and c.name.startswith("05")
    )
    body = bpy.data.objects["Witness body"]
    assert focus.parent == rig and focus.parent_bone == "Head"
    assert eye_view.data.dof.focus_object == focus
    mats = {
        slot.material.name.split("•  ")[-1]: slot.material
        for slot in body.material_slots
    }
    assert {
        "Bristle",
        "Crown",
        "Hackles",
        "Orbital ring",
        "Waterline",
        "Mandible",
        "Keratin",
        "Tomium",
        "Cornea",
        "Iris",
    } <= set(mats)
    for name in ("Cornea", "Iris"):
        node = next(
            n for n in mats[name].node_tree.nodes if n.type == "BSDF_PRINCIPLED"
        )
        assert (
            node.inputs["Emission Strength"].default_value == 0
            or max(node.inputs["Emission Color"].default_value[:3]) == 0
        )
    skull = rig.pose.bones["Head"]
    h = skull.bone.matrix_local.inverted()
    eps = 0
    eye = Vector((0.274, -0.07, 0.0689))
    tip = Vector((0.4857, 0, 0.0356))
    framing = []
    turn = []
    for n in range(1989, 2121):
        s.frame_set(1 + n // 2, subframe=0.5 * (n % 2))
        pose = rig.matrix_world @ skull.matrix @ h
        eps = max(eps, (focus.matrix_world.translation - pose @ eye).length)
        centre = world_to_camera_view(s, eye_view, pose @ eye)
        edge = world_to_camera_view(s, eye_view, pose @ tip)
        assert 0.452 < centre.x < 0.46 and abs(centre.y - 0.5) < 0.002
        assert centre.x < edge.x < 0.96 and 0.12 < edge.y < 0.88
        framing.append((centre.x * 3840, centre.y * 2160))
        shore_eye = world_to_camera_view(s, s.camera, pose @ eye)
        shore_tip = world_to_camera_view(s, s.camera, pose @ tip)
        assert 0.12 < shore_eye.x < shore_tip.x < 1.74
        assert 0 < shore_eye.y < 1 and 0 < shore_tip.y < 1
        turn.append((shore_eye.x - 0.5) * 3840)
        if n == 2058:
            assert turn[-1] > 950
            detail = next(
                c for c in s.objects if c.type == "CAMERA" and c.name.startswith("03")
            )
            for pt, expected in [(eye, (2155.0, 1049.0)), (tip, (2293.0, 1092.0))]:
                projected = world_to_camera_view(s, detail, pose @ pt)
                assert np.allclose(
                    [3840 * projected.x, 2160 * (1 - projected.y)], expected, atol=2
                )
    assert eps < 0.0001
    excursion = np.ptp(framing, axis=0)
    assert max(excursion) < 0.1
    assert min(np.diff(turn)) > 0 and turn[0] < -970 < 1920 < turn[-1]
    print("Profile focus across", len(framing), "frames, peak error in metres", eps)
    print("Eye target drift in pixels", excursion, "shore offset at match", turn[69])
    s.frame_set(565)


profile_check()


def rings(prefix, position):
    centres = []
    for ob in sorted(
        bpy.data.collections["04   Hanging river"].objects, key=lambda o: o.name
    ):
        if ob.name.startswith(prefix):
            pts = np.empty(len(ob.data.vertices) * 3, "f")
            ob.data.vertices.foreach_get("co", pts)
            centre = pts.reshape(-1, 7, 3)[position, :6].mean(axis=0)
            centres.append(ob.matrix_world @ Vector(centre))
    return np.array(centres)


bpy.context.view_layer.update()
feed = rings("02   Feed", -1)
lip = rings("03   Main drop", 0)
landing = rings("03   Main drop", -1)
ledge = bpy.data.objects["01   Broken ledges"]
inlet_error = np.linalg.norm(feed[:, None] - lip[None], axis=2).min(axis=1).max()
assert inlet_error < 0.5
hit, point, _, _ = ledge.closest_point_on_mesh(
    ledge.matrix_world.inverted() @ Vector(landing[0])
)
impact_error = (ledge.matrix_world @ point - Vector(landing[0])).length
assert hit and impact_error < 0.3
print(
    "Waterfall height",
    round(lip[0, 2] - landing[0, 2], 2),
    "metres, shelf distance",
    round(impact_error, 3),
)


def camera_plane(width):
    s.render.resolution_x = width
    return np.array(
        [
            np.array(world_to_camera_view(s, s.camera, Vector(p)))[:2] * [width, 2160]
            for p in [(83, 626, 90), lip[0], landing[0], (0, 250, 0), (17, 640, 123)]
        ]
    )


plain = camera_plane(3840)
for width in [5120, 7680]:
    crop = camera_plane(width)
    assert np.allclose(plain + [0.5 * (width - 3840), 0], crop, atol=0.003)
    assert crop[0, 0] > width / 2 + 500
s.render.resolution_x = 3840
print("Fixed view verified across 3840, 5120 and 7680 pixels")
for im in images:
    assert im.packed_file and im.filepath.startswith("//drafts/") and im.size[0] > 0
    print("Packed", im.name, tuple(im.size), im.packed_file.size)
print("Geometry", sum(len(m.vertices) for m in bpy.data.meshes), "unique vertices")
print(
    "Spruce trees",
    sum(
        len(ob.data.vertices)
        for ob in bpy.data.collections["03   Forest across the water"].objects
    )
    + len(bpy.data.objects["Windfall"].data.vertices)
    + len(bpy.data.collections["01   Tall trees"].objects),
)
hero = bpy.data.collections["09   The Witness"]
print(
    "Witness",
    sum(len(o.data.vertices) for o in hero.objects if o.type == "MESH"),
    "vertices",
)
print("Camera lenses", [round(c.lens, 2) for c in bpy.data.cameras])
ob = bpy.data.collections["08   Murmuration"].objects[0]
motion = ob.modifiers[0]
g = motion.node_group
toggle = g.interface.items_tree["Near passes"].identifier
control = getattr(motion.properties.inputs, toggle)
assert control.value
assert len(ob.data.vertices) == 38170
assert (
    ob["Articulated individual"]
    == bpy.data.objects["00   The Witness  •  trajectory"]["Flock identity"]
    == 32514
)
assert int(g.nodes["The Witness"].inputs[1].default_value) == 32514


def count_instances():
    count = 0
    models = set()
    for item in bpy.context.evaluated_depsgraph_get().object_instances:
        if item.is_instance and item.parent and item.parent.original == ob:
            count += 1
            models.add(item.object.original.name)
    return count, len(models)


assert count_instances() == (38169, 98)
control.value = False
ob.update_tag()
bpy.context.view_layer.update()
assert count_instances() == (38169, 96)
control.value = True
ob.update_tag()
bpy.context.view_layer.update()
tex = g.nodes["Path  •  +0"].inputs[0].default_value
assert tex.size[:] == (4096, 4080)
channels = tex.channels
pixels = np.empty(4096 * 4080 * channels, dtype="f")
tex.pixels.foreach_get(pixels)
a = (
    pixels.reshape(10, 408, 4096, channels)
    .transpose(1, 0, 2, 3)
    .reshape(408, -1, channels)[:, :, :3]
)
assert np.isfinite(a).all() and np.min(a[:, :38172, 2]) >= 4.2499
out = next(n for n in g.nodes if n.type == "GROUP_OUTPUT")
g.links.new(g.nodes["Place each crow"].outputs[0], out.inputs[0])


def read(frame, sub):
    s.frame_set(frame, subframe=sub)
    deps = bpy.context.evaluated_depsgraph_get()
    evaluated = ob.evaluated_get(deps).data
    p = np.empty((38170, 3), "f")
    assert len(evaluated.vertices) == len(p)
    evaluated.vertices.foreach_get("co", p.ravel())
    return p


for active in [True, False]:
    control.value = active
    ob.update_tag()
    idx = np.arange(38170)
    if active:
        idx[[32696, 31914]] = [38170, 38171]
    max_error = 0.0
    for frame, sub in [
        (1, 0.0),
        (288, 0.5),
        (542, 0.0),
        (565, 0.0),
        (572, 0.5),
        (620, 0.0),
        (850, 0.0),
        (925, 0.0),
        (1030, 0.0),
        (1152, 0.5),
    ]:
        positions = read(frame, sub)
        j = 12 + (frame + sub - 1.0) / 3.0
        k = int(j)
        expected = a[k, idx] * (1 - (j - k)) + a[k + 1, idx] * (j - k)
        max_error = max(
            max_error, float(np.linalg.norm(expected - positions, axis=-1).max())
        )
        if active and frame == 850:
            assert np.allclose(positions[32696], (0, 46.5, 12.22), atol=0.012)
        if active and frame == 925:
            assert np.allclose(positions[31914], (0, 36, 8.12), atol=0.012)
    print("Near passes", active, "maximum position error in metres", max_error)
    assert max_error < 0.006
print("Scene inspection passed")
