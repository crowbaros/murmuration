import argparse
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parents[2] / "worlds/fjord/source")]
import coast
import forest
import studio as st
import witness

from choreography import BLINKS, CAMERAS, FPS, SECONDS, framing, membrane
from plumage import read_mesh
from sculpt import geometry, sculpt, skeleton

MATERIALS = [
    "Down",
    "Contour",
    "Crown",
    "Hackles",
    "Brow",
    "Cornea",
    "Iris",
    "Waterline",
    "Orbital ring",
    "Lore",
    "Lid",
    "Keratin",
    "Gape",
    "Mandible",
    "Culmen edge",
    "Tomium",
    "Bristle",
    "Scutes",
    "Flight feather",
    "Quill",
    "Secondary",
    "Ice",
    "Ice quill",
    "Covert",
    "Lesser covert",
    "Tail",
    "Stone",
    "Scutes",
    "Scutes",
    "Scutes",
]


def eye(name):
    g = st.Graph("Witness  •  " + name, (0.01, 0.013, 0.016))
    uv = g.node("Attribute", "Eyeball", attribute_name="Keratin").outputs["Vector"]
    u, v, _ = g.split(uv)
    radial = g.out("CombineXYZ", "Eye", [u, v, 0])
    radius = g.node("VectorMath", "Radius", [radial], operation="LENGTH").outputs[
        "Value"
    ]
    horizon = g.ramp(v, -0.34, 0.45, 0.165, 0.85, "Reflected cove")
    pigment = (0.0018, 0.0023, 0.0036)
    if name == "Iris":
        vector = g.out(
            "CombineXYZ",
            "Iris",
            [
                g.math("DIVIDE", u, radius),
                g.math("DIVIDE", v, radius),
                g.math("MULTIPLY", radius, 0.071),
            ],
        )
        grain = g.noise(vector, 17.0, 3.2, 0.53, "Striae")
        color = g.mix(
            g.ramp(grain, 0.29, 0.72),
            (0.007, 0.006, 0.004),
            (0.048, 0.031, 0.022),
            title="Umber",
        )
        depth = g.math(
            "MULTIPLY",
            g.ramp(radius, 0.823, 1.04, 1, 0.092),
            g.ramp(v, -0.54, 0.61, 1.26, 0.26),
        )
        pigment = g.vec("SCALE", color, None, None, depth)
    travel = g.math(
        "ADD", u, g.math("MULTIPLY", v, g.math("MULTIPLY_ADD", v, -0.211, 0.128))
    )
    wipe = g.out("Value", "Nictitating membrane")
    for frame in range(1, FPS * SECONDS + 2):
        if frame not in (1, FPS * SECONDS + 1) and all(
            abs((frame - 1) / FPS - t) > 0.25 for t in BLINKS
        ):
            continue
        wipe.default_value = membrane((frame - 1) / FPS)
        wipe.keyframe_insert("default_value", frame=frame)
    front = g.math("ADD", travel, g.math("MULTIPLY_ADD", wipe, 2.626, -1.284))
    closed = g.ramp(front, -0.115, 0.096, 0, 0.882, "Closing")
    veil = g.mix(
        g.ramp(v, -0.81, 0.91),
        (0.04, 0.057, 0.076),
        (0.126, 0.158, 0.192),
        title="Nictitans",
    )
    base = g.mix(closed, pigment, veil)
    surf = g.out(
        "BsdfPrincipled",
        "Eye",
        {
            "Base Color": base,
            "Roughness": g.math("MULTIPLY_ADD", closed, 0.141, 0.136),
            "Specular IOR Level": g.math("MULTIPLY", 0.567, horizon),
            "Coat Weight": 0.137,
            "Coat Roughness": 0.22,
        },
    )
    return g.end(surf)


def bird(place, river):
    points, faces, normals, _, uv, finish, paint, data = read_mesh(river, "roost")
    kind = data["type"][faces[:, 0]] % 32
    used, ix = np.unique(kind, return_inverse=True)
    witness.others.update(
        {
            "Lid": (0.056, 0.067, 0.084, 0.352, 0.34),
            "Tomium": (0.113, 0.136, 0.167, 0.341, 0.455),
            "Keratin": (0.018, 0.021, 0.03, 0.36, 0.467),
            "Mandible": (0.013, 0.016, 0.023, 0.422, 0.372),
        }
    )
    dyes = [
        eye(MATERIALS[k]) if k in (5, 6) else witness.material(MATERIALS[k])
        for k in used
    ]
    ob = geometry(
        "The Witness",
        points,
        faces,
        normals,
        dyes,
        ix,
        {"Barbs": uv, "Finish": finish},
        paint,
    )
    dyes[list(used).index(13)].node_tree.nodes["Worn ridges"].inputs[
        2
    ].default_value = (0.069, 0.078, 0.102, 1.0)
    st.attr(ob, "Keratin", np.column_stack([uv, paint[:, 0]]))
    rig = skeleton(ob, data)
    rig.parent = place
    rig.hide_render = True
    return rig


def perch(place, river):
    ob, _ = sculpt(river, "ledge")
    ob.parent = place
    g = st.Graph("Slate and lichen", (0.065, 0.072, 0.111))
    coords = g.vec("SCALE", g.out("NewGeometry", "Exposed rock"), None, None, 3.64)
    moss = g.noise(coords, 1.8, 6, 0.63, "Lichen")
    bright, dent, dirt = g.split(g.texture("Gneiss", coords, True))
    veins = g.noise(coords, 23.43, 4, 0.633, "Grain")
    mask = g.ramp(g.math("MULTIPLY_ADD", bright, 0.26, moss), 0.621, 0.76)
    factor = g.math("MULTIPLY_ADD", bright, 0.86, 0.11)
    dark = g.mix(mask, (0.114, 0.151, 0.199), (0.181, 0.158, 0.069), title="Wet stone")
    tone = g.vec("SCALE", dark, None, None, factor)
    flake = g.out(
        "Bump", "Cleavage", {"Strength": 0.47, "Distance": 0.024, "Height": dent}
    )
    normal = g.out(
        "Bump",
        "Grain",
        {"Strength": 0.17, "Distance": 0.00093, "Height": veins, "Normal": flake},
    )
    surface = g.out(
        "BsdfPrincipled",
        "Gneiss",
        {
            "Base Color": tone,
            "Roughness": g.ramp(dirt, 0.17, 0.73, 0.37, 0.62),
            "Normal": normal,
        },
    )
    ob.data.materials[0] = g.end(surface)


def around(drafts):
    st.DRAFTS = coast.DRAFTS = forest.DRAFTS = drafts
    st.FPS = FPS
    st.END = FPS * SECONDS
    st.DURATION = SECONDS
    coast.sky(st.group("01    Dusk", color=3))
    coast.lake(st.group("03    Inlet", color=6))
    coast.land(st.group("04    Valley", color=5))
    forest.build(
        st.group("05    Spruce", color=4), st.group("08    Spruce sources", color=8)
    )


def panel(glow, title, pos, target, w, h, color, energy):
    lamp = bpy.data.lights.new(title, type="AREA")
    lamp.shape = "RECTANGLE"
    lamp.size = w * 0.01
    lamp.size_y = h * 0.01
    lamp.color = color
    lamp.energy = energy * np.pi
    ob = st.link(title, lamp, glow)
    ob.location = world(pos)
    if title == "The water":
        ob.visible_glossy = False
    ob.rotation_euler = (
        (world(target) - ob.location).to_track_quat("-Z", "Y").to_euler()
    )


def world(pos):
    return Vector((pos[0] * 0.01, -pos[1] * 0.01, 5.3 + pos[2] * 0.01))


def camera(views, track):
    cam = bpy.data.cameras.new(track.title())
    cam.sensor_fit = "HORIZONTAL"
    cam.sensor_width = 36
    cam.clip_start = 0.014
    cam.clip_end = 50000
    cam.dof.use_dof = True
    cam.dof.aperture_blades = 9
    cam.passepartout_alpha = 1
    cam.display_size = 0.136
    ob = st.link(cam.name, cam, views)
    ob.rotation_mode = "QUATERNION"
    for i in range(1, FPS * SECONDS + 2) if track == "moving" else [1]:
        view = framing((i - 1) / FPS, track)
        eye, target = world(view.eye), world(view.target)
        cam.lens = view.focal
        cam.dof.focus_distance = view.focus * 0.01
        cam.dof.aperture_fstop = view.aperture
        ob.location = eye
        ob.rotation_quaternion = (target - eye).to_track_quat("-Z", "Y")
        if track == "moving":
            for attr in ["location", "rotation_quaternion"]:
                ob.keyframe_insert(attr, frame=i)
            for attr in ["lens", "dof.focus_distance"]:
                cam.keyframe_insert(attr, frame=i)
    return ob


def create(drafts, river, output):
    output.mkdir(parents=True)
    st.setup()
    s = st.SC
    s.name = "Lookout"
    s.render.fps = FPS
    s.frame_end = FPS * SECONDS + 1
    s.timeline_markers.clear()
    s.animation_data_clear()
    s.render.use_motion_blur = False
    s.render.resolution_x = 3840
    s.render.resolution_y = 1600
    s.cycles.samples = 96
    s.cycles.use_denoising = True
    s.render.image_settings.color_depth = "8"
    s.view_settings.exposure = 0.1
    s.render.image_settings.compression = 28
    s.render.use_stamp = False
    s.render.use_file_extension = True
    s.render.use_persistent_data = True
    s.render.film_transparent = False
    s.render.filepath = "//frames/Vigil-"
    s.world = None
    around(drafts)
    glow = st.group("02    Light from the inlet", color=3)
    views = st.group("00    Cameras", color=4)
    place = st.link("At the water's edge", None, st.group("06    The Witness", color=2))
    place.location.z = 5.3
    place.scale = (0.01,) * 3
    perch(place, river)
    bird(place, river)
    panel(
        glow,
        "North opening",
        (69, 122, 132),
        (7, 0, 28),
        126,
        98,
        (0.651, 0.802, 1.0),
        5.13,
    )
    panel(glow, "Snow", (-89, 73, 76), (0, 0, 18), 123, 67, (0.514, 0.699, 1.0), 2.96)
    panel(
        glow, "The water", (41, 119, -57), (0, 0, 14), 175, 48, (0.55, 0.721, 1.0), 8.62
    )
    panel(
        glow,
        "Channel",
        (92, -71, 20.8),
        (0, 0, 4.5),
        62,
        24,
        (0.945, 0.832, 0.718),
        1.16,
    )
    panel(
        glow,
        "Afterglow",
        (-102, -84, 110),
        (-2, 0, 19),
        124,
        28,
        (1.0, 0.713, 0.582),
        5.83,
    )
    cams = {key: camera(views, key) for key in CAMERAS}
    s.camera = cams["moving"]
    for label, t in [
        ("At rest", 0.18),
        ("The turn", 3.33),
        ("A sound", 5.56),
        ("Release", 9.47),
    ]:
        s.timeline_markers.new(label, frame=1 + round(t * FPS))
    s.frame_set(1 + round(1.96 * FPS))
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                view = area.spaces.active
                view.overlay.show_overlays = False
                view.shading.color_type = "MATERIAL"
                view.clip_start = 0.01
                view.clip_end = 45000
                view.region_3d.view_perspective = "CAMERA"
                view.region_3d.view_camera_zoom = 10
                view.region_3d.view_location = (0.0, 0.0, 5.54)
                view.region_3d.view_distance = 2
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.file.pack_all()
    for image in bpy.data.images:
        if image.packed_file:
            file = "//drafts/" + Path(image.filepath).name
            for part in image.packed_files:
                part.filepath = file
            image.filepath_raw = file
    saved = bpy.ops.wm.save_as_mainfile(
        filepath=str(output / "Lookout.blend"), compress=True, relative_remap=False
    )
    if "FINISHED" not in saved:
        raise RuntimeError("Could not save the scene")


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("drafts", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--river", type=Path)
    args = cli.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    create(
        args.drafts.resolve(),
        (args.river or args.drafts / "river").resolve(),
        args.output.resolve(),
    )


if __name__ == "__main__":
    main()
