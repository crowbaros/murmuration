import argparse
import math
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from choreography import FPS, SECONDS
from plumage import BONES, SIZE, TITLES, pose, read_mesh, weights


def settings():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01
    scene.frame_start = 1
    scene.frame_end = 1 + FPS * SECONDS
    scene.render.fps = FPS


def add(name, data):
    ob = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def material(name, color):
    value = bpy.data.materials.get(name)
    if value:
        return value
    value = bpy.data.materials.new(name)
    value.diffuse_color = (*color, 1)
    value.use_nodes = True
    bsdf = value.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Roughness"].default_value = {
        "Eye": 0.09,
        "Bill": 0.31,
        "Stone": 0.63,
    }.get(name, 0.47)
    return value


def geometry(name, points, faces, normal, slots, indices, uvs, colour):
    mesh = bpy.data.meshes.new(name)
    mesh.vertices.add(len(points))
    mesh.vertices.foreach_set("co", np.ascontiguousarray(points, "f4").ravel())
    mesh.loops.add(faces.size)
    ids = faces.astype("i4").ravel()
    mesh.loops.foreach_set("vertex_index", ids)
    mesh.polygons.add(len(faces))
    mesh.polygons.foreach_set("loop_start", np.arange(0, faces.size, 3, dtype="i4"))
    mesh.update(calc_edges=True)
    if mesh.validate(verbose=False):
        raise ValueError(f"{name} has invalid faces")
    for m in slots:
        mesh.materials.append(m)
    mesh.polygons.foreach_set("material_index", indices.astype("i4"))
    mesh.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))
    for key, uv in uvs.items():
        layer = mesh.uv_layers.new(name=key, do_init=False)
        coords = (uv[ids] if uv.ndim == 2 else uv.reshape(len(ids), 2)).astype("f4")
        coords[:, 1] = 1 - coords[:, 1]
        layer.uv.foreach_set("vector", coords.ravel())
    mesh.uv_layers.active_index = 0
    attr = mesh.color_attributes.new(name="Plumage", type="FLOAT_COLOR", domain="POINT")
    attr.data.foreach_set("color", colour.astype("f4").ravel())
    mesh.color_attributes.active_color = attr
    if normal is not None:
        mesh.normals_split_custom_set_from_vertices(normal.tolist())
    mesh.update()
    return add(name, mesh)


def sculpt(root, key):
    points, faces, normals, indices, uv, finish, paint, data = read_mesh(root, key)
    colors = [
        (0.022, 0.031, 0.049),
        (0.025, 0.04, 0.061),
        (0.018, 0.022, 0.033),
        (0.003, 0.003, 0.004),
        (0.035, 0.043, 0.052),
        (0.022, 0.023, 0.028),
        (0.018, 0.41, 0.61),
        (0.061, 0.069, 0.078),
    ]
    used, ix = np.unique(indices, return_inverse=True)
    mats = [material(TITLES[k], colors[k]) for k in used]
    print(
        key,
        points.shape,
        faces.shape,
        [(TITLES[i], int((indices == i).sum())) for i in used],
        flush=True,
    )
    if key == "roost":
        bill = np.isin(finish[:, 0], [11, 13])
        finish[bill, 1] = (points[bill, 2] - 32) / 11.0 + np.abs(
            points[bill, 1]
        ) * 0.016
    bird = geometry(
        key.title(),
        points,
        faces,
        normals,
        mats,
        ix,
        {"Barbs": uv, "Finish": finish},
        paint,
    )
    return bird, data


def skeleton(ob, points):
    arm = bpy.data.armatures.new("Vigil")
    rig = add("Armature", arm)
    rig.show_in_front = True
    rig.data.display_type = "STICK"
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for name, (pivot, parent) in BONES.items():
        bone = arm.edit_bones.new(name)
        bone.head = pivot * SIZE
        bone.tail = pivot * SIZE + (0.0, 3.0, 0.0)
        if parent:
            bone.parent = arm.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    groups = weights(points)
    if not np.allclose(sum(groups.values()), 1):
        raise ValueError("Invalid weights")
    for name, w in groups.items():
        group = ob.vertex_groups.new(name=name)
        index = np.rint(127 * w).astype(int)
        for i in np.unique(index):
            if i > 0:
                group.add(np.flatnonzero(index == i).tolist(), i / 127, "REPLACE")
    ob.parent = rig
    ob.modifiers.new("Vigil", "ARMATURE").object = rig
    for frame in range(1, FPS * SECONDS + 2, 2):
        for name, (angles, offset) in pose((frame - 1) / FPS).items():
            b = rig.pose.bones[name]
            b.rotation_mode = "XYZ"
            b.rotation_euler = [math.radians(a) for a in angles]
            b.location = offset
            for channel in ("location", "rotation_euler"):
                b.keyframe_insert(channel, frame=frame, group=name)
    rig.animation_data.action.name = "Listen"
    bpy.context.scene.frame_set(1)
    return rig


def export(path, objects, animated):
    if path.exists():
        raise FileExistsError(path.name)
    bpy.ops.object.select_all(action="DESELECT")
    for ob in objects:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    status = bpy.ops.export_scene.fbx(
        filepath=str(path),
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        use_mesh_modifiers=False,
        use_triangles=True,
        use_tspace=path.stem == "Banks",
        mesh_smooth_type="FACE",
        colors_type="LINEAR",
        prioritize_active_color=True,
        add_leaf_bones=False,
        use_armature_deform_only=True,
        bake_anim=animated,
        bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False,
        bake_anim_simplify_factor=0.0,
        bake_anim_step=1,
        axis_forward="-Y",
        axis_up="Z",
        use_metadata=False,
    )
    if "FINISHED" not in status:
        raise RuntimeError(path)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("river", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    settings()
    args.output.mkdir(parents=True)
    bird, p = sculpt(args.river, "roost")
    rig = skeleton(bird, p)
    ledge, _ = sculpt(args.river, "ledge")
    export(args.output / "Stone.fbx", [ledge], False)
    export(args.output / "Witness.fbx", [rig, bird], True)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type != "VIEW_3D":
                continue
            space = area.spaces.active
            space.overlay.show_overlays = False
            space.shading.color_type = "MATERIAL"
            space.region_3d.view_location = (-2.0, 0.0, 18.0)
            space.region_3d.view_distance = 61.0
            space.region_3d.view_rotation = (0.70710678, 0.70710678, 0.0, 0.0)
    bpy.ops.wm.save_as_mainfile(
        filepath=str(args.output / "Vigil.blend"), compress=True
    )


if __name__ == "__main__":
    main()
