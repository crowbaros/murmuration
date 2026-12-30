import bpy
import numpy as np
import studio as st
from kinetics import motion
from mathutils import Euler, Matrix, Vector
from sections import eye_x, eye_z
from studio import DRAFTS, Graph, attr, link, mesh

blacks = {
    "Bristle": (0.045, 0.048, 0.071, 0.428, 0.47),
    "Brow": (0.005, 0.007, 0.012, 0.604, 0.161),
    "Crown": (0.012, 0.014, 0.021, 0.49, 0.251),
    "Hackles": (0.011, 0.015, 0.020, 0.51, 0.35),
    "Lesser covert": (0.018, 0.022, 0.033, 0.497, 0.407),
    "Down": (0.006, 0.009, 0.015, 0.59, 0.31),
    "Contour": (0.014, 0.018, 0.026, 0.52, 0.34),
    "Flight feather": (0.007, 0.011, 0.02, 0.385, 0.39),
    "Tail": (0.010, 0.014, 0.022, 0.414, 0.38),
    "Quill": (0.089, 0.108, 0.152, 0.35, 0.40),
    "Secondary": (0.009, 0.014, 0.020, 0.426, 0.34),
    "Covert": (0.013, 0.018, 0.028, 0.476, 0.36),
    "Ice": (0.003, 0.258, 0.407, 0.346, 0.42),
    "Ice quill": (0.029, 0.34, 0.526, 0.371, 0.3),
}
others = {
    "Waterline": (0.008, 0.012, 0.021, 0.253, 0.14),
    "Lore": (0.005, 0.007, 0.009, 0.572, 0.24),
    "Lid": (0.123, 0.135, 0.171, 0.307, 0.4),
    "Culmen edge": (0.019, 0.025, 0.033, 0.373, 0.43),
    "Tomium": (0.224, 0.262, 0.336, 0.298, 0.53),
    "Orbital ring": (0.012, 0.014, 0.020, 0.513, 0.155),
    "Iris": (0.023, 0.018, 0.017, 0.199, 0.34),
    "Cornea": (0.0025, 0.0031, 0.0054, 0.203, 0.467),
    "Keratin": (0.030, 0.033, 0.049, 0.329, 0.59),
    "Mandible": (0.027, 0.031, 0.049, 0.389, 0.46),
    "Gape": (0.002, 0.002, 0.003, 0.753, 0.1),
    "Scutes": (0.011, 0.012, 0.017, 0.563, 0.24),
}


def material(name):
    g = Graph("Witness  •  " + name, (blacks | others)[name][:3])
    r, b, c, rough, shine = (blacks | others)[name]
    shade = (r, b, c)
    normal = None
    props = {}
    if name in blacks:
        along, across, vary = g.split(
            g.node("Attribute", "Barbs", attribute_name="Keratin").outputs["Vector"]
        )
        if name not in ("Quill", "Down", "Ice quill"):
            cross = g.math("ABSOLUTE", across)
            u = g.math("MULTIPLY_ADD", cross, -0.92, along, title="Feather vane")
            v = g.math("MULTIPLY_ADD", vary, 51.0, g.math("MULTIPLY", u, 1360.0))
            a = g.out(
                "CombineXYZ",
                "Along the shaft",
                [v, g.math("MULTIPLY", cross, 77.0), vary],
            )
            texture = g.noise(a, 1, 2, 0.47, "Interlocking barbs")
            normal = g.out(
                "Bump",
                "Fine ridges",
                {"Strength": 0.24, "Distance": 0.000083, "Height": texture},
            )
            groove = g.ramp(texture, 0.18, 0.82, 0.37, 1.65, "Barb tint")
            energy = g.math("MULTIPLY", groove, g.ramp(vary, 0.25, 0.92, 0.62, 1.42))
            if name != "Ice":
                lw = g.node("LayerWeight", "Angle of light", {"Blend": 0.43})
                rim = lw.outputs["Facing"]
                cool = g.mix(
                    vary,
                    (0.011, 0.019, 0.028),
                    (0.018, 0.015, 0.032),
                    title="Petrol and violet",
                )
                shade = g.mix(rim, shade, cool, title="Iridescence")
            shade = g.vec("SCALE", shade, None, None, energy)
            if name in (
                "Lesser covert",
                "Contour",
                "Covert",
                "Tail",
                "Flight feather",
                "Secondary",
                "Ice",
            ):
                local = g.out("CombineXYZ", "Vane coordinates", [along, across, vary])
                bars = g.noise(
                    g.vec("MULTIPLY", local, (89.0, 343.0, 55.0)),
                    1.0,
                    3.5,
                    0.59,
                    "Vane mottling",
                )
                flank = g.noise(
                    g.vec("MULTIPLY", local, (23.0, 115.0, 4.0)),
                    1,
                    2,
                    0.52,
                    "Colour bands",
                )
                flake = g.ramp(bars, 0.26, 0.77, 0.38, 1.71, "Soft edges")
                power = g.math(
                    "MULTIPLY", flake, g.ramp(flank, 0.22, 0.81, 0.74, 1.12, "Indigo")
                )
                if name in ("Tail", "Flight feather", "Secondary", "Ice"):
                    lumen = g.ramp(cross, 0.001, 0.005, 1.6, 0.82, "Spine")
                    power = g.math("MULTIPLY", power, lumen)
                shade = g.vec("SCALE", shade, None, None, power)
                texture_amount = g.ramp(
                    bars, 0.264, 0.78, rough + 0.137, rough - 0.131, "Vane roughness"
                )
                rough = g.math(
                    "MULTIPLY", texture_amount, g.ramp(vary, 0.24, 0.87, 0.91, 1.13)
                )
                shine = g.ramp(
                    flank, 0.26, 0.712, shine * 0.47, shine * 1.17, "Dark sides"
                )
                normal = g.out(
                    "Bump",
                    "Soft underlayer",
                    {
                        "Strength": 0.33,
                        "Distance": 0.00063,
                        "Height": bars,
                        "Normal": normal,
                    },
                )
            if name in ("Crown", "Brow", "Hackles", "Bristle"):
                local = g.out(
                    "CombineXYZ", "Barbs along the vane", [along, across, vary]
                )
                fibres = g.noise(
                    g.vec("MULTIPLY", local, (73.0, 1410.0, 40.0)),
                    1.0,
                    2.7,
                    0.58,
                    "Silk",
                )
                tangent = g.ramp(fibres, 0.249, 0.74, 0.42, 1.985, "Barb contrast")
                shade = g.vec("SCALE", shade, None, None, tangent)
                normal = g.out(
                    "Bump",
                    "Soft feather strands",
                    {
                        "Normal": normal,
                        "Height": fibres,
                        "Strength": 0.36,
                        "Distance": 0.000322,
                    },
                )
                rough = g.ramp(fibres, 0.24, 0.83, rough + 0.107, rough - 0.162)
            if name == "Brow":
                shade = g.vec("SCALE", shade, None, None, 0.46)
            props["Anisotropic"] = 0.33
            props["Sheen Weight"] = (
                0.014 if name == "Brow" else 0.11 if name != "Ice" else 0.12
            )
            if name in ("Tail", "Flight feather", "Secondary"):
                props["Sheen Weight"] = 0.045
            props["Sheen Tint"] = (
                (0.221, 0.218, 0.36) if name != "Ice" else (0.06, 0.55, 0.97)
            )
        if name in ("Lesser covert", "Covert"):
            grain = g.noise(
                g.vec("MULTIPLY", local, (111.0, 1370.0, 84.0)),
                1.0,
                3.13,
                0.615,
                "Fine filaments",
            )
            shade = g.vec(
                "SCALE", shade, None, None, g.ramp(grain, 0.254, 0.749, 0.24, 1.53)
            )
            props["Sheen Weight"] = 0.079
        if name in ("Flight feather", "Tail", "Secondary", "Ice"):
            light = g.ramp(cross, 0.0008, 0.004, 1.42, 0.91, "Silver beside the quill")
            shade = g.vec("SCALE", shade, None, None, light)
            bands = g.noise(
                g.vec("MULTIPLY", local, (66.0, 1206.0, 49.0)),
                1.0,
                2.37,
                0.55,
                "Fibre bundles",
            )
            shade = g.vec(
                "SCALE", shade, None, None, g.ramp(bands, 0.26, 0.79, 0.37, 1.73)
            )
            rake = g.ramp(
                g.math("ABSOLUTE", across), 0.003, 0.048, 0.98, 0.68, "Velvet edge"
            )
            shine = g.math("MULTIPLY", shine, rake)
            if name == "Ice":
                glaze = g.mix(
                    g.ramp(along, 0.201, 0.367),
                    (0.003, 0.052, 0.123),
                    (0.001, 0.434, 0.536),
                    title="Cobalt to turquoise",
                )
                shade = g.mix(0.39, shade, glaze)
                edge = g.ramp(cross, 0.024, 0.042, 1.0, 0.31, "Ink at the margin")
                side = g.ramp(across, -0.023, 0.021, 0.49, 1.42, "Vane overlap")
                tip = g.ramp(along, 0.404, 0.455, 1.0, 0.251, "Dark tip")
                shade = g.vec(
                    "SCALE",
                    shade,
                    None,
                    None,
                    g.math("MULTIPLY", edge, g.math("MULTIPLY", tip, side)),
                )
        if name in ("Ice", "Ice quill"):
            dark = g.node("NewGeometry", "Inside of the vane").outputs["Backfacing"]
            shade = g.mix(dark, shade, (0.006, 0.013, 0.023), title="Dark underside")
            props["Sheen Tint"] = g.mix(dark, (0.062, 0.55, 0.97), (0.06, 0.085, 0.17))
    elif name in ["Keratin", "Mandible", "Scutes"]:
        xyz = g.node("TexCoord", "Beak").outputs["Generated"]
        if name != "Scutes":
            xyz = g.node(
                "Attribute", "Keratin structure", attribute_name="Keratin"
            ).outputs["Vector"]
        grain = g.noise(
            g.vec("MULTIPLY", xyz, (133.0, 539.0, 564.0)), 1.0, 3.0, 0.62, "Striations"
        )
        normal = g.out(
            "Bump", "Grain", {"Strength": 0.32, "Distance": 0.0003, "Height": grain}
        )
        fleck = g.noise(xyz, 213.0, 4.0, 0.66, "Keratin mottling")
        intensity = g.ramp(fleck, 0.25, 0.81, 0.33, 1.82, "Calcification")
        shade = g.vec("SCALE", shade, None, None, intensity)
        rough = g.ramp(grain, 0.25, 0.75, rough - 0.06, rough + 0.23)
        if name != "Scutes":
            x, _, z = g.split(xyz)
            taper = g.ramp(
                x,
                0.359,
                0.466,
                1.12,
                0.33 if name == "Mandible" else 0.75,
                "Wear at tip",
            )
            shade = g.vec("SCALE", shade, None, None, taper)
            glint = (
                g.ramp(z, 0.049, 0.067, 0.6, 1.26, "Upper ridge")
                if name == "Keratin"
                else g.ramp(z, 0.024, 0.042, 0.29, 1.36, "Lip")
            )
            shade = g.vec("SCALE", shade, None, None, glint)
            grains = g.noise(
                g.vec("MULTIPLY", xyz, (292.0, 735.0, 824.0)),
                1.0,
                2.8,
                0.68,
                "Keratin flecks",
            )
            edge_gloss = g.ramp(
                grains, 0.607, 0.772, 0.0, 0.964 if name == "Mandible" else 0.29
            )
            shade = g.mix(edge_gloss, shade, (0.193, 0.21, 0.257), title="Worn ridges")
            if name == "Keratin":
                edge = g.node("LayerWeight", "Polished rim", {"Blend": 0.5}).outputs[
                    "Facing"
                ]
                rim = g.ramp(edge, 0.45, 0.999, 0, 0.98, "Sky at grazing angles")
                shade = g.mix(rim, shade, (0.201, 0.231, 0.262), title="Keratin edge")
                rough = g.math("MULTIPLY", rough, g.ramp(edge, 0.4, 0.94, 1, 0.71))
    if name in ("Lid", "Orbital ring"):
        fixed = g.node("TexCoord", "Eyelid").outputs["Generated"]
        fold = g.noise(
            g.vec("MULTIPLY", fixed, (729.0, 256.0, 232.0)), 1, 3, 0.57, "Folds"
        )
        normal = g.out(
            "Bump", "Skin", {"Strength": 0.32, "Distance": 0.00041, "Height": fold}
        )
        shade = g.vec("SCALE", shade, None, None, g.ramp(fold, 0.3, 0.71, 0.54, 1.34))
        if name == "Lid":
            u, v, _ = g.split(
                g.node("Attribute", "Lid surface", attribute_name="Keratin").outputs[
                    "Vector"
                ]
            )
            base = g.ramp(g.math("ABSOLUTE", v), 0.22, 1, 0.99, 0.47, "Wet edge")
            drift = g.math("MULTIPLY", base, g.ramp(u, 0.27, 0.89, 1.0, 0.1, "Canthus"))
            mask = g.math(
                "MULTIPLY", drift, g.ramp(u, -0.99, -0.63, 0.19, 1, "Far corner")
            )
            shade = g.vec("SCALE", shade, None, None, mask)
            shine = g.math("MULTIPLY", shine, mask)
    if name == "Tomium":
        local = g.node("TexCoord", "Lip").outputs["Generated"]
        flecks = g.noise(
            g.vec("MULTIPLY", local, (79, 261, 219)), 1, 4.3, 0.63, "Warm highlights"
        )
        vel = g.ramp(flecks, 0.226, 0.761, 0.537, 1.275, "Keratin ridges")
        shade = g.vec("SCALE", shade, None, None, vel)
        rough = g.ramp(flecks, 0.213, 0.798, 0.413, 0.265)
        normal = g.out(
            "Bump", "Grain", {"Strength": 0.34, "Distance": 0.000164, "Height": flecks}
        )
    if name in ["Cornea", "Iris"]:
        local = g.node("Attribute", "Pigment", attribute_name="Keratin").outputs[
            "Vector"
        ]
        u, v, radius = g.split(local)
        horizon = g.ramp(v, -0.31, 0.065, 0.035, 1.0, "Shade from the lid")
        shine = g.math("MULTIPLY", shine, horizon)
        if name == "Iris":
            pattern = g.out(
                "CombineXYZ",
                "Fibres",
                [
                    g.math("DIVIDE", u, radius),
                    g.math("DIVIDE", v, radius),
                    g.math("MULTIPLY", radius, 0.15),
                ],
            )
            strands = g.noise(pattern, 13.5, 3.7, 0.55, "Iris striae")
            limbus = g.ramp(radius, 0.848, 1.04, 1.0, 0.27, "Limbus")
            tint = g.mix(
                g.ramp(strands, 0.28, 0.72),
                (0.009, 0.009, 0.012),
                (0.036, 0.033, 0.038),
                title="Umber",
            )
            shade = g.vec("SCALE", tint, None, None, limbus)
        props.update(
            {"Coat Weight": g.math("MULTIPLY", 0.51, horizon), "Coat Roughness": 0.193}
        )
    surf = g.out(
        "BsdfPrincipled",
        name,
        {
            "Base Color": shade,
            "Roughness": rough,
            "Specular IOR Level": shine,
            "Normal": normal,
            **props,
        },
    )
    return g.end(surf)


def smooth(x, a, b):
    v = np.clip((x - a) / (b - a), 0.0, 1.0)
    return v * v * (3 - 2 * v)


def bind(name, collection, rig, materials):
    d = np.load(DRAFTS / (name + ".npz"))
    xyz = d["P"]
    ob = mesh(name, collection, xyz, d["F"], smooth=True)
    for k in d["names"]:
        k = str(k)
        if k not in materials:
            materials[k] = material(k)
        ob.data.materials.append(materials[k])
    ob.data.polygons.foreach_set("material_index", d["material"].ravel())
    attr(ob, "Keratin", d["detail"])
    if name == "Right wing":
        iceids = [list(d["names"]).index(n) for n in ["Ice", "Ice quill"]]
        index = np.unique(d["F"][np.isin(d["material"], iceids)])
        objgroup = ob.vertex_groups.new(name="Cyan  •  right secondary")
        objgroup.add(index.tolist(), 1.0, "REPLACE")

    def weight(bone, w):
        grp = ob.vertex_groups.new(name=bone)
        v = np.round(np.clip(w, 0, 1) * 96).astype("i")
        for level in np.unique(v):
            if level:
                ids = np.nonzero(v == level)[0].tolist()
                grp.add(ids, float(level) / 96.0, "REPLACE")

    if name == "Witness body":
        w = np.where(
            d["part"] == list(d["bones"]).index("Head"),
            1,
            smooth(xyz[:, 0], 0.158, 0.255),
        )
        weight("Head", w)
        weight("Body", 1.0 - w)
    elif name == "Rectrices":
        weight("Tail", np.ones(len(xyz)))
    else:
        side = "R" if name.startswith("Right") else "L"
        dist = np.abs(xyz[:, 1])
        root = smooth(dist, 0.026, 0.136)
        elbow = smooth(dist, 0.175, 0.349)
        wrist = smooth(dist, 0.387, 0.571)
        tip = smooth(dist, 0.635, 0.899)
        for bone, w in [
            ("Body", 1.0 - root),
            ("Humerus." + side, root - elbow),
            ("Ulna." + side, elbow - wrist),
            ("Hand." + side, wrist - tip),
            ("Primaries." + side, tip),
        ]:
            weight(bone, w)
    if "vanes" in d:
        vanes(ob, d, xyz)
    ob.parent = rig
    mod = ob.modifiers.new("Wing, tail and head controls", "ARMATURE")
    mod.object = rig
    mod.use_deform_preserve_volume = True
    return ob


def skeleton(col, title="01   Flight rig"):
    data = bpy.data.armatures.new(title)
    rig = link(title, data, col)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")

    def bone(name, head, tail, parent=""):
        b = data.edit_bones.new(name)
        b.head = head
        b.tail = tail
        if parent:
            b.parent = data.edit_bones[parent]
        return b

    bone("Body", (-0.135, 0, 0), (0.177, 0, 0.012))
    bone("Head", (0.177, 0, 0.012), (0.31, 0, 0.074), "Body")
    bone("Tail", (-0.135, 0, 0), (-0.522, 0, -0.02), "Body")
    for side, flag in [(-1, "R"), (1, "L")]:
        bone(
            "Humerus." + flag,
            (0.073, side * 0.059, 0.022),
            (-0.031, side * 0.246, 0.034),
            "Body",
        )
        bone(
            "Ulna." + flag,
            (-0.031, side * 0.246, 0.034),
            (0.105, side * 0.461, 0.032),
            "Humerus." + flag,
        )
        bone(
            "Hand." + flag,
            (0.105, side * 0.461, 0.032),
            (-0.006, side * 0.721, 0.023),
            "Ulna." + flag,
        )
        bone(
            "Primaries." + flag,
            (-0.006, side * 0.721, 0.023),
            (-0.109, side * 1.029, 0.009),
            "Hand." + flag,
        )
    bpy.ops.object.mode_set(mode="OBJECT")
    rig.data.display_type = "STICK"
    rig.show_in_front = True
    rig.select_set(False)
    return rig


def vanes(ob, d, xyz):
    origin = ob.shape_key_add(name="Rest")
    origin.interpolation = "KEY_LINEAR"
    is_tail = ob.name == "Rectrices"
    offsets = {}

    def change(key, slice_, displacement):
        if key not in offsets:
            offsets[key] = np.zeros_like(xyz)
        offsets[key][slice_] = displacement

    for entry in d["vanes"]:
        j, start, end = map(int, entry[:3])
        points = slice(start, end)
        a, b = entry[3:6], entry[6:9]
        line = xyz[points] - a
        delta = b - a
        f = np.clip(line @ delta / (delta @ delta), 0, 1)
        side = np.sign(b[1])
        x, y, _z = line.T
        if is_tail:
            latitude = (j - 5.5) / 5.5
            angle = -0.253 * latitude
            change(
                "Fan",
                points,
                np.column_stack(
                    [
                        x * (np.cos(angle) - 1) - y * np.sin(angle),
                        x * np.sin(angle) + y * (np.cos(angle) - 1),
                        -0.006 * latitude**2 * f,
                    ]
                ),
            )
            change(
                "Rudder",
                points,
                np.column_stack([0 * f, 0.012 * f**2, 0.022 * latitude * f**1.7]),
            )
        elif j < 10:
            strength = 0.26 + 0.74 * float(smooth(j, 0.16, 5.0))
            arc = f**2.25
            twist = ((x - f * delta[0]) + 0.18 * side * (y - f * delta[1])) * f
            dz = (0.063 * arc - 0.18 * twist) * strength
            bend = np.column_stack([-0.019 * arc, -0.004 * side * arc, dz])
            change(f"P{j + 1:02d}  •  flex", points, bend)
            rotate = 0.194 * side * (4.35 - j) / 4.4
            dx = (x * (np.cos(rotate) - 1) - y * np.sin(rotate)) * f
            dy = (x * np.sin(rotate) + y * (np.cos(rotate) - 1)) * f
            change(
                "Slots",
                points,
                np.column_stack([dx, dy, -0.012 * (j - 4.5) * 0.25 * arc]),
            )
        else:
            load = f**2.17 * (0.021 + 0.0041 * np.sin(j * 1.62))
            change(
                "Trailing edge",
                points,
                np.column_stack([load * 0.16, side * load * 0.12, load]),
            )
    for key, offset in offsets.items():
        slot = ob.shape_key_add(name=key, from_mix=False)
        slot.slider_min = -1
        slot.data.foreach_set("co", np.ascontiguousarray(xyz + offset, "f").ravel())
    ob.data.shape_keys.name = ob.name + "  •  wind"


def animate_channels(owner, name, frames, props):
    data = owner.animation_data_create()
    data.action = bpy.data.actions.new(name)
    for path, samples, group in props:
        for index, values in enumerate(np.asarray(samples).reshape(len(frames), -1).T):
            curve = data.action.fcurve_ensure_for_datablock(
                owner, path, index=index, group_name=group
            )
            curve.keyframe_points.add(len(frames))
            curve.keyframe_points.foreach_set(
                "co", np.float32(np.column_stack([frames, values])).ravel()
            )
            curve.update()


def posture(rig, angles, frames, head=None):
    n = len(frames)
    absolute = {"Body": np.broadcast_to(np.eye(3), (n, 3, 3))}
    props = []
    if head is not None:
        absolute["Head"] = head
    for bone, row in angles.items():
        absolute[bone] = np.asarray([Euler(tuple(v), "XYZ").to_matrix() for v in row])
    for b in rig.pose.bones:
        k = b.name
        if k == "Body":
            continue
        b.rotation_mode = "QUATERNION"
        base = np.asarray(b.bone.matrix_local.to_3x3())
        relative = (
            base.T @ absolute[b.parent.name].transpose(0, 2, 1) @ absolute[k] @ base
        )
        q = np.array([Matrix(v).to_quaternion() for v in relative])
        signs = np.where(np.sum(q[1:] * q[:-1], axis=1) < 0, -1.0, 1.0)
        q[1:] *= np.cumprod(signs)[:, None]
        props.append((b.path_from_id("rotation_quaternion"), q, k))
    animate_channels(rig, rig.name + "  •  flight", frames, props)


def animate(rig, path):
    with np.load(DRAFTS / "Encounter.npz") as plan:
        sec = plan["sec"]
        frames = plan["frame"]
        angles = plan["attitude"]
        rots, flex, lift = motion(sec - 34.3, angles[:, 0])
        up = np.array([Euler(tuple(e)).to_matrix().col[2] for e in angles])
        location = (
            plan["position"] + up * lift[:, None] * smooth(sec, 5.9, 6.85)[:, None]
        )
        path.rotation_mode = "XYZ"
        path["Flock identity"] = int(plan["identity"])
        animate_channels(
            path,
            "The inlet  •  flight path",
            frames,
            [("location", location, "Course"), ("rotation_euler", angles, "Attitude")],
        )
        posture(rig, rots, frames, plan["look"])
        for name, movements in flex.items():
            keys = bpy.data.objects[name].data.shape_keys
            props = [
                (keys.key_blocks[k].path_from_id("value"), v, k)
                for k, v in movements.items()
            ]
            animate_channels(keys, keys.name, frames, props)


def build(col, camcol):
    rig = skeleton(col)
    path = st.link("00   The Witness  •  trajectory", None, col)
    path.empty_display_type = "PLAIN_AXES"
    path.empty_display_size = 0.2
    rig.parent = path
    rig.scale = (0.535,) * 3
    mats = {}
    for k in ["Witness body", "Right wing", "Left wing", "Rectrices"]:
        bind(k, col, rig, mats)
    animate(rig, path)
    close = bpy.data.cameras.new("03   The Witness  •  flight detail")
    close.sensor_fit = "VERTICAL"
    close.sensor_height = 24.0
    close.lens = 148.0
    close.clip_start = 0.03
    close.clip_end = 50000
    close.display_size = 0.43
    close.passepartout_alpha = 1.0
    close.dof.use_dof = True
    close.dof.focus_object = path
    close.dof.aperture_fstop = 15.0
    ob = link(close.name, close, camcol)
    ob.location = (0, 0, st.HEIGHT)
    st.key(
        ob,
        "location",
        [
            (st.frame(32.25), (0, -1.53, 5.39)),
            (st.frame(33.42), (0, -1.29, 5.367)),
            (1030, (0, 0, st.HEIGHT)),
            (st.frame(35.6), (0, -0.41, 5.32)),
        ],
        False,
    )
    track = ob.constraints.new("TRACK_TO")
    glide = link("03   Glide target", None, camcol)
    glide.empty_display_size = 0.017
    with np.load(DRAFTS / "Encounter.npz") as plan:
        centre = plan["position"].copy()
        q = plan["sec"] - 34.3
        centre[:, 0] += 0.082 * smooth(-q, 0.0, 1.52) + 0.122 * smooth(q, 0.0, 1.36)
        finish = smooth(q, 3.37, 4.1)
        hold = centre[np.argmin(abs(q - 3.974))]
        centre += finish[:, None] * (hold - centre)
        animate_channels(
            glide,
            "Glide between wingbeats",
            plan["frame"],
            [("location", centre, "Point of aim")],
        )
    track.target = glide
    track.track_axis = "TRACK_NEGATIVE_Z"
    track.up_axis = "UP_Y"
    focus = link("05   Eye focus", None, camcol)
    focus.empty_display_type = "SPHERE"
    focus.empty_display_size = 0.008
    focus.parent = rig
    focus.parent_type = "BONE"
    focus.parent_bone = "Head"
    skull = rig.data.bones["Head"]
    focus.location = skull.matrix_local.inverted() @ Vector(
        (eye_x, -0.07, eye_z)
    ) - Vector((0, skull.length, 0))
    profile = close.copy()
    profile.name = "05   The Witness  •  profile"
    profile.sensor_height = 2.58
    profile.dof.focus_object = focus
    profile.dof.aperture_fstop = 16.0
    profile.shift_x = 0.079
    detail = link(profile.name, profile, camcol)
    st.key(
        detail,
        "location",
        [
            (st.frame(32.75), (2.46, -1.57, 5.411)),
            (st.frame(33.5), (4.105, -1.18, 5.47)),
            (1030, (5.68, -0.191, 5.409)),
            (st.frame(35.6), (8.867, -1.57, 5.552)),
        ],
        False,
    )
    gaze = detail.constraints.new("TRACK_TO")
    gaze.target = focus
    gaze.track_axis = "TRACK_NEGATIVE_Z"
    gaze.up_axis = "UP_Y"
    return path, ob


def lighting(receiver, stage):
    def softbox(name, p, watts, size, tint):
        a = bpy.data.lights.new(name, "AREA")
        a.energy = watts
        a.color = tint
        a.shape = "DISK"
        a.size = size
        if name == "Cloud fill":
            a.shape = "ELLIPSE"
            a.size_y = 1.54
        light = link(name, a, stage)
        light.location = p
        light.rotation_euler = (
            (Vector((0.5, 8.42, 6.57)) - Vector(p)).to_track_quat("-Z", "Y").to_euler()
        )
        light.light_linking.receiver_collection = receiver
        return light

    def reflection(name, p, watts, width, height, tint):
        ob = softbox(name, p, watts, width, tint)
        ob.data.shape = "ELLIPSE"
        ob.data.size_y = height
        ob.rotation_euler = (
            (Vector((-2.13, 10.0, 5.78)) - ob.location)
            .to_track_quat("-Z", "Y")
            .to_euler()
        )
        st.key(
            ob.data,
            "energy",
            [
                (st.frame(t), watts * k)
                for t, k in [
                    (29.6, 0.0),
                    (31.4, 0.01),
                    (32.21, 0.405),
                    (32.86, 0.967),
                    (33.14, 1.0),
                    (33.75, 0.189),
                    (34.19, 0.0),
                ]
            ],
            False,
        )

    reflection(
        "Valley light", (-7.8, 51.4, 18.26), 4200.0, 12.6, 6.34, (1.0, 0.692, 0.462)
    )
    reflection("Low water", (-3.63, 5.9, 2.05), 435.0, 5.71, 4.36, (0.711, 0.816, 1.0))
    reflection("Pale hand", (-8.86, 14.7, 7.68), 789.0, 3.4, 4.8, (0.699, 0.801, 1.0))

    softbox("Cloud fill", (4.93, 1.6, 11.45), 430, 2.83, (0.62, 0.73, 1.0))
    softbox("Gap in cloud", (1.12, 1.29, 11.75), 201, 1.678, (0.67, 0.81, 1.0))
    softbox("Light on water", (-1.0, 4.7, 1.2), 481, 7.6, (0.57, 0.76, 1.0))
    softbox("Rim of cloud", (-3.5, 12.9, 14.1), 162, 8.84, (0.73, 0.82, 1.0))
    softbox("Glacial cirrus", (-3.2, 1.5, 11.6), 207, 12.2, (0.76, 0.80, 1.0))
    softbox("Crown light", (2.7, 8.1, 15.2), 295, 6.1, (0.76, 0.82, 1.0))
    softbox("High cirrus", (6.35, 18.5, 14.4), 429, 5.58, (0.87, 0.89, 1.0))
