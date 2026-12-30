import sys
from math import pi
from pathlib import Path

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Euler, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import birds
import murder
import studio as st


def wings(base, faces):
    for level, amplitude in enumerate((0.22, 0.47, 0.826)):
        for j in range(murder.M):
            index = level * murder.M + j
            geom = bpy.data.objects[f"Stroke  •  {index:03d}"].data
            pos = murder.pose(base, j * 2 * pi / murder.M, amplitude)
            geom.clear_geometry()
            geom.from_pydata(pos.tolist(), [], faces)
            geom.update()


def mist():
    g = st.Graph("Squall")
    direction = g.node("TexCoord", "View direction").outputs["Camera"]
    x, y, _ = g.split(g.vec("NORMALIZE", direction))
    depth = g.split(direction)[2]
    loc = g.out("CombineXYZ", "Depth", [x, y, g.math("MULTIPLY", depth, -0.0021)])
    ax = g.vec("MULTIPLY", loc, (31.2, 43.3, 0.91))
    curl = g.node(
        "TexNoise",
        "Drift",
        {"Vector": ax, "Scale": 0.54, "Detail": 3.5, "Roughness": 0.65},
    ).outputs["Color"]
    q = g.vec("MULTIPLY_ADD", curl, (1.51, 1.24, 1.12), ax)
    n = g.noise(q, 1.11, 5.4, 0.67, "Slant rain")
    slope = g.math("MULTIPLY_ADD", x, -0.14, y)
    fall = g.ramp(slope, -0.052, 0.036, 0.001, 1.0)
    col = g.mix(fall, (0.049, 0.079, 0.155), (0.237, 0.299, 0.464), title="Overcast")
    fine = g.noise(g.vec("MULTIPLY", q, (3.24, 3.62, 1.635)), 2.73, 4.6, 0.69, "Veil")
    gain = g.math(
        "MULTIPLY",
        g.ramp(n, 0.314, 0.7, 0.736, 1.25),
        g.ramp(fine, 0.29, 0.71, 0.77, 1.229),
    )
    col = g.vec("SCALE", col, None, None, gain)
    k = g.ramp(n, 0.25, 0.75, 0.0057, 0.0106)
    em = g.vec("SCALE", col, None, None, k)
    v = g.out(
        "VolumeCoefficients",
        "Sea mist",
        {
            "Absorption Coefficients": k,
            "Scatter Coefficients": (0, 0, 0),
            "Emission Coefficients": em,
        },
    )
    g.mat.cycles.emission_sampling = "NONE"
    g.mat.cycles.volume_step_rate = 0.55
    return g.end(None, v)


def spray(rotation, collection):
    rng = np.random.default_rng(202)
    vertices = []
    faces = []
    v = np.array(
        [
            (0, 0, -1.0),
            (0, 0, 1.0),
            (-1, 0, 0.0),
            (0, -1, 0.0),
            (1, 0, 0.0),
            (0, 1, 0.0),
        ]
    )
    f = np.array(
        [
            (0, 2, 3),
            (0, 3, 4),
            (0, 4, 5),
            (0, 5, 2),
            (1, 3, 2),
            (1, 4, 3),
            (1, 5, 4),
            (1, 2, 5),
        ]
    )
    for i in range(520):
        z = rng.uniform(5, 37)
        x = rng.uniform(-0.042, 0.05)
        y = rng.uniform(-0.055, 0.06)
        if 0.005 < x < 0.029 and -0.014 < y < 0.014:
            continue
        centre = np.array([x * z, y * z, -z])
        w = rng.uniform(0.0003, 0.00165)
        if i % 25 == 0:
            w *= 1.5
        p = v * np.array([w, w * rng.uniform(0.7, 1.58), w])
        p[:, 0] -= 0.51 * p[:, 1]
        faces.extend(len(vertices) + f)
        vertices.extend(p + centre)
    g = st.Graph("Drifting ice")
    v = g.out(
        "BsdfPrincipled",
        "Frost",
        {
            "Base Color": (0.64, 0.74, 0.96),
            "Roughness": 0.48,
            "Emission Color": (0.59, 0.74, 1.0),
            "Emission Strength": 0.39,
        },
    )
    obj = st.mesh("Spindrift", collection, vertices, faces, g.end(v))
    obj.rotation_euler = rotation.to_euler()
    obj.visible_shadow = False
    return obj


def companions(position, basis, base, indices):
    group = st.group("12   Turning flock", color=2)
    mat = bpy.data.materials["Corvus corone  •  at distance"]

    def side(n, fx, fy, z, roll, pitch, yaw, beat, power, scale=0.55):
        px = (fx * 3000 - 1440) * z / 39960
        py = (2076 - fy * 4290) * z / 39960
        bird = st.mesh(
            n, group, murder.pose(base, beat, power), indices.reshape(-1, 3), mat
        )
        bird.location = position + basis @ Vector((px, py, -z))
        bird.rotation_mode = "QUATERNION"
        bird.rotation_quaternion = (
            basis
            @ Euler((-pi / 2, 0, 0)).to_quaternion()
            @ Euler((roll, pitch, yaw)).to_quaternion()
        )
        bird.scale = (scale,) * 3

    side("Roll", 0.758, 0.207, 82, 0.805, -0.024, 2.34, -0.967, 0.745)
    side("Climb", 0.191, 0.786, 99, 0.82, -0.062, 2.87, 1.69, 0.91)
    side("Burst", 0.898, 0.765, 80, 0.686, -0.245, 0.586, -0.937, 0.48)
    side("Rejoin", 0.663, 0.132, 115, -0.53, 0.08, -2.55, 0.65, 0.45)
    side("Glide", 0.742, 0.877, 125, -0.82, 0.02, 2.32, 0.52, 0.52)
    side("Turn back", 0.506, 0.934, 84, -0.45, -0.155, 2.34, 0.42, 0.53)
    side("Windward", 0.196, 0.652, 98, 0.13, -0.09, 2.36, 0.47, 0.254)
    side("Scatter", 0.936, 0.332, 161, -0.62, -0.103, 2.112, 0.44, 0.57)


def place_flock(scene):
    camera = scene.camera
    basis = camera.matrix_world.to_quaternion()
    start = camera.matrix_world.translation.copy()
    position = Vector((392.155, 430.937, 64.761))
    path = bpy.data.objects["00   The Witness  •  trajectory"]
    lights = bpy.data.collections["10   Reflected light"].objects
    for obj in (path, camera, bpy.data.objects["03   Glide target"], *lights):
        obj.delta_location = position - start
    for name, watts in [
        ("Crown light", 417),
        ("Glacial cirrus", 354),
        ("Rim of cloud", 329),
        ("Cloud fill", 337),
        ("High cirrus", 794),
        ("Gap in cloud", 324),
        ("Light on water", 522),
    ]:
        bpy.data.lights[name].energy = watts
    bpy.data.lights["Gap in cloud"].size = 1.54
    base, indices = birds.midrange()
    wings(base, indices.reshape(-1, 3).tolist())
    companions(position, basis, base, indices)
    weather = st.group("11   Passing shower", color=7)
    spray(basis, weather).location = position
    bpy.ops.mesh.primitive_cube_add()
    cloud = bpy.context.object
    for collection in list(cloud.users_collection):
        collection.objects.unlink(cloud)
    weather.objects.link(cloud)
    cloud.name = "Passing shower"
    cloud.rotation_euler = basis.to_euler()
    cloud.scale = (41.0, 45.0, 184.0)
    cloud.location = position + basis @ Vector((0, 0, -209))
    cloud.data.materials.append(mist())
    cloud.visible_shadow = cloud.visible_diffuse = cloud.visible_glossy = False
    cloud.display_type = "WIRE"
    cloud.select_set(False)
    bpy.context.view_layer.objects.active = camera
    camera.select_set(True)
    bpy.context.view_layer.update()
    assert (camera.matrix_world.translation - position).length < 0.001
    assert basis.rotation_difference(camera.matrix_world.to_quaternion()).angle < 0.001


def frame_portrait(scene):
    render = scene.render
    render.use_motion_blur = False
    render.use_border = False
    render.image_settings.color_depth = "16"
    render.image_settings.compression = 47
    render.resolution_percentage = 100
    render.resolution_x = 3000
    render.resolution_y = 4290
    scene.cycles.samples = 256
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.012
    camera = scene.camera
    lens = camera.data
    lens.sensor_height = 24 * 4290 / 6480
    lens.shift_x = 60 / 4290
    lens.shift_y = -69 / 4290
    lens.dof.aperture_fstop = 18.5
    lens.dof.focus_object = bpy.data.objects["05   Eye focus"]
    bpy.context.view_layer.update()
    target = lens.dof.focus_object.matrix_world.translation
    point = world_to_camera_view(scene, camera, target)
    eye = np.array((point.x * 3000, (1 - point.y) * 4290))
    print("Eye in portrait", eye, flush=True)
    assert np.allclose(eye, [2145, 1983], atol=6)
    render.filepath = "//frames/witness-in-flight.png"
    scene.name = "The Witness  •  In flight"
    scene.frame_start = scene.frame_end = 1030
    scene.timeline_markers.clear()
    scene.timeline_markers.new("In flight", frame=1030)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                view = area.spaces.active.region_3d
                view.view_perspective = "CAMERA"
                view.view_camera_zoom = -8.0
                view.view_location = target
                view.view_distance = 1.25
                view.view_rotation = camera.matrix_world.to_quaternion()
    notes = bpy.data.texts[scene["Director notes"]]
    credit = notes.as_string().split("Credits\n", 1)[1]
    notes.clear()
    notes.write(
        """MURMURATION     /     THE WITNESS
In flight     •     A portrait in the flock

F12 renders a 3000 × 4290 still in Cycles. All assets are packed.
Camera 03 follows the eye's focus plane at frame 1030.
For the moving take open The Fjord.blend.

The pose, rig and feather materials are shared with the main shot.
Here the camera and bird sit deeper in the flock, with more detailed
background birds, eight independently posed crows, spindrift, sea mist
and reflected light. The reference is The Stillness, concept 07.

Credits
"""
        + credit
    )
    notes.cursor_set(0)


def main():
    scene = bpy.context.scene
    assert scene.name == "The Fjord  •  One Beat"
    scene.frame_set(1030)
    scene.camera = next(
        o for o in scene.objects if o.type == "CAMERA" and o.name.startswith("03")
    )
    bpy.context.view_layer.update()
    place_flock(scene)
    frame_portrait(scene)
    st.gpu()
    bpy.context.preferences.filepaths.save_version = 0
    output = st.ROOT / "In Flight.blend"
    assert output.resolve() != Path(bpy.data.filepath).resolve()
    result = bpy.ops.wm.save_as_mainfile(
        filepath=str(output), compress=True, relative_remap=False
    )
    assert "FINISHED" in result


if __name__ == "__main__":
    main()
