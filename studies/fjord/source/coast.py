from math import radians

import bpy
import numpy as np
import studio as st
from studio import DRAFTS, Graph, attr, grid, key, link, mesh


def sky(col):
    g = Graph("Last light  •  Kloppenheim after rain", world=True)
    p = g.out("TexCoord", "Celestial sphere")
    p = g.vec("MULTIPLY", p, (-1.51, 1, 2.16), title="Cloud height and scale")
    direction = g.node(
        "VectorRotate",
        "Wind aloft",
        {"Vector": p, "Axis": (0, 0, 1), "Angle": -2.147},
        rotation_type="AXIS_ANGLE",
    )
    key(direction.inputs["Angle"], "default_value", [(1, -2.150), (st.END, -2.144)])
    im = bpy.data.images.load(str(DRAFTS / "Winter light.hdr"), check_existing=True)
    im.name = "Kloppenheim 06  •  winter light"
    color = g.out("TexEnvironment", "Ice and amber", [direction.outputs[0]], image=im)
    world = g.end(g.out("Background", "Sky exposure", [color, 1.0]))
    world.cycles.sampling_method = "MANUAL"
    world.cycles.sample_map_resolution = 512
    light = bpy.data.lights.new("Reflected sky  •  north opening", "SUN")
    light.energy = 0.94
    light.angle = radians(15)
    light.color = (0.70, 0.83, 1.0)
    ob = link("North light", light, col)
    ob.rotation_euler = (radians(54), radians(-33), radians(-19))
    ob.location = (0, -180, 400)
    sun = bpy.data.lights.new("Sun through cloud", "SUN")
    sun.energy = 0.61
    sun.angle = radians(9)
    sun.color = (1, 0.738, 0.56)
    ob = link("Break in the cloud", sun, col)
    ob.rotation_euler = (radians(-76), radians(-3), radians(-1.2))
    ob.location = (35, 900, 171)
    ob.visible_glossy = False
    bpy.data.objects["North light"].visible_glossy = False


def air(g, bsdf):
    inp = g.node("Attribute", "Valley air", attribute_name="Atmosphere")
    sky = g.node("Emission", "Inscatter", [inp.outputs["Color"], 1])
    g.mat.cycles.emission_sampling = "NONE"
    return g.out(
        "MixShader", "Aerial perspective", [inp.outputs["Alpha"], bsdf, sky.outputs[0]]
    )


def rock(name, scale, near=False):
    g = Graph(name, (0.075, 0.103, 0.141))
    pos = g.out("NewGeometry", "Survey coordinates")
    dull, snow, heather = g.split(
        g.node(
            "Attribute", "Bedrock, snow, ground cover", attribute_name="Surface"
        ).outputs["Vector"]
    )
    p = g.vec("MULTIPLY", pos, (1 / scale, 1 / scale, 1 / scale), title="Outcrop scale")
    w = g.node(
        "TexNoise",
        "Folded strata",
        {"Vector": p, "Scale": 1.31, "Detail": 3.0, "Roughness": 0.56},
    ).outputs["Color"]
    uv = g.vec("MULTIPLY_ADD", w, (0.16, 0.13, 0.125), p, title="Fissures")
    uv = g.out(
        "VectorRotate",
        "Tilt of bedding",
        {"Vector": uv, "Axis": (0, 1, 0), "Angle": 0.22},
    )
    cliff = g.texture("Gneiss", uv, True)
    debris = g.texture("Scree", g.vec("MULTIPLY", p, (3.71, 3.71, 3.71)), True)
    v = g.noise(p, 0.92, 5, 0.67, "Lichen colonies")
    layer = g.ramp(v, 0.43, 0.79, 0.08, 0.59, "Loose stones")
    blend = g.mix(layer, cliff, debris, title="Fractured stone")
    lum, bump, _ao = g.split(blend, "Light, relief, occlusion")
    grain = g.math("MULTIPLY", lum, dull)
    tone = g.vec("SCALE", (0.353, 0.373, 0.389), None, None, grain, title="Blue schist")
    shrub = g.vec(
        "SCALE", (0.122, 0.153, 0.067), None, None, grain, title="Alpine scrub"
    )
    moss = g.math(
        "MULTIPLY",
        heather,
        g.ramp(g.noise(pos, 1.92, 4.1, 0.73, "Bryophytes"), 0.23, 0.64, 0.23, 1.05),
    )
    tone = g.mix(moss, tone, shrub, title="Moss")
    if near:
        wet = g.ramp(g.split(pos)[2], 0.2, 3, 0.43, 1, "High-water line")
        tone = g.vec("SCALE", tone, None, None, wet, title="Dark wet stone")
    hl = g.math(
        "MULTIPLY_ADD", g.math("SUBTRACT", v, 0.5), 0.66, snow, title="Windblown edges"
    )
    slope = g.ramp(hl, 0.25, 0.70, 0.0, 1.0, "Sheltered snow")
    tone = g.mix(slope, tone, (0.764, 0.81, 0.85), title="Last snow")
    norm = g.out(
        "Bump",
        "Stone grain",
        {"Height": bump, "Strength": 0.76, "Distance": scale * 0.044},
    )
    lift = g.vec(
        "MULTIPLY", tone, (0.081, 0.105, 0.138) if near else (0.023, 0.039, 0.076)
    )
    bsdf = g.out(
        "BsdfPrincipled",
        "Gneiss and drifts",
        {
            "Base Color": tone,
            "Emission Color": lift,
            "Emission Strength": 1,
            "Normal": norm,
            "Roughness": 0.59,
            "IOR": 1.42,
            "Specular IOR Level": 0.29,
        },
    )
    return g.end(air(g, bsdf))


def atmosphere(P):
    x, y, z = np.moveaxis(P, -1, 0)
    v = np.hypot(x, y)
    seam = np.exp(-(((x / y + 0.025) / 0.17) ** 2))
    layer = np.exp(-np.maximum(z, 0) / 141)
    near = np.clip((v - 220.0) / 600.0, 0, 1)
    distance = (v / 5000.0) ** 1.14
    extinction = 1 - np.exp(
        -distance * (0.743 + 0.36 * layer) - 0.0035 - 0.091 * layer * near
    )
    a = np.clip(v / 10700.0, 0, 1)
    warm = seam * (a * a * 1.49 + 0.155 * layer)
    r = 0.029 + a * 0.098 + 0.141 * warm
    g = 0.078 + a * 0.145 + 0.094 * warm
    b = 0.197 + a * 0.185 + 0.025 * warm
    return np.float32(np.stack([r, g, b, extinction], axis=-1))


def land(col):
    front = rock("01   Wet slate  •  headland", 24, True)
    east = rock("02   Glacial rock  •  shore", 118)
    high = rock("03   Gneiss  •  snowline", 186)
    for i, k in enumerate(
        [
            "Black head",
            "East cape",
            "Blue spur",
            "Rain coast",
            "East wall",
            "Vesper",
            "Hidden channel",
            "Western divide",
            "Inland ice",
            "Needles",
            "Strait",
        ]
    ):
        q = np.load(DRAFTS / (k + ".npz"))
        P = q["P"]
        mat = front if i == 0 else east if i <= 4 else high
        tones = q["material"].copy()
        if i in [1, 2, 3, 4]:
            tones[:, :, 0] *= 0.43 + 0.57 * np.clip((P[:, :, 2] - 47) / 91, 0.0, 1.0)
        f = grid(*P.shape[:2])
        f = f[P.reshape(-1, 3)[f, 2].max(axis=1) > -2.0]
        ob = mesh(f"{i + 1:02d}   {k}", col, P, f, mat)
        attr(ob, "Surface", tones)
        attr(ob, "Atmosphere", atmosphere(P), "FLOAT_COLOR")
        tx, ty, _tz = np.median(P.reshape(-1, 3), axis=0)
        ob.location = (float(tx), float(ty), 0)
        ob.data.vertices.foreach_set(
            "co", np.ascontiguousarray(P - np.float32(ob.location)).ravel()
        )
        ob.data.update()


def lake(col):
    g = Graph("Inlet  •  quarter-speed surface", (0.024, 0.053, 0.089))
    p = g.out("NewGeometry", "Metres")
    pos = g.split(p)
    depth = pos[1]
    breeze = g.vec("MULTIPLY", p, (0.021, 0.075, 0.01), title="Sheltered water")
    wind = g.ramp(
        g.noise(breeze, 1.0, 3, 0.55, "Surface wind"), 0.24, 0.80, 0.67, 1.52, "Gusts"
    )
    base = (0, 0, 0)
    details = [
        ("Fetch", 48, 0.0056, -0.036, 0.012),
        ("Catspaws", 24, -0.0057, -0.017, 0.0107),
        ("Rills", 9, 0.0062, -0.011, 0.0042),
    ]
    for name, L, vx, vy, amount in details:
        freq = g.vec(
            "MULTIPLY", p, (1 / L, 1 / L, 0), title=name + "  •  " + str(L) + " m"
        )
        move = g.node(
            "VectorMath", name + "  •  drift", [freq, (0, 0, 0)], operation="ADD"
        )
        key(
            move.inputs[1],
            "default_value",
            [
                (1, (0, 0, 0)),
                (st.END + 1, (st.DURATION * vx / L, st.DURATION * vy / L, 0)),
            ],
        )
        tile = g.texture(name, move.outputs[0])
        diff = g.vec("SUBTRACT", tile, (0.5, 0.5, 0.5))
        amp = g.ramp(
            depth,
            64,
            1150 if L == 48 else 482,
            amount * 7.4,
            amount * 4.7 if L == 48 else 0.006,
            "Distance damping",
        )
        base = g.vec("MULTIPLY_ADD", diff, amp, base, title="Add " + name)
    xy = g.vec("MULTIPLY", base, (1.0, 1.0, 0.0))
    xy = g.vec("SCALE", xy, None, None, wind, title="Ripple strength")
    n = g.vec(
        "NORMALIZE", g.vec("ADD", xy, p.node.outputs["Normal"]), title="Surface normal"
    )
    fresnel = g.out("Fresnel", "Fresh water", {"IOR": 1.333, "Normal": n})
    nrg = g.math("MULTIPLY_ADD", fresnel, 0.61, 0.117)
    refl = g.vec(
        "SCALE", (0.838, 0.881, 0.912), None, None, nrg, title="Deep water absorption"
    )
    m = g.out(
        "BsdfAnisotropic",
        "Sky and rock reflections",
        {"Color": refl, "Roughness": 0.024, "Normal": n},
    )
    water = g.end(m)
    width = 513
    depth = 348
    x, y = np.meshgrid(np.linspace(-1, 1, width), np.geomspace(48, 2000, depth))
    x = x * y * 1.03
    z = 0.004 * np.cos(0.37 * x + 0.65 * y) * np.cos(y * 0.18) + 0.0038 * np.sin(
        0.105 * x - 0.86 * y
    )
    z *= np.clip((590 - y) / 240, 0, 1)
    z *= np.clip((1.03 - np.abs(x / y)) / 0.12, 0.0, 1.0)
    P = np.stack([x, y, z], axis=-1)
    lake = mesh("01   Long reach", col, P, grid(depth, width), water)
    lake.shape_key_add(name="Still water")
    for j, (vx, vy, amplitude, period) in enumerate(
        [(0.16, 0.62, 0.0048, 31), (-0.217, 0.957, 0.0036, 22)]
    ):
        for w, offset in [("cos", 0), ("sin", np.pi / 2)]:
            q = lake.shape_key_add(name=f"Swell {j + 1}  •  {w}")
            q.slider_min = -1.0
            delta = (
                np.cos(vx * x + vy * y + offset)
                * amplitude
                * np.clip((470 - y) / 248, 0, 1)
                * np.clip((1.03 - np.abs(x / y)) / 0.12, 0.0, 1.0)
            )
            q.data.foreach_set(
                "co", np.float32(P + delta[:, :, None] * [0, 0, 1]).ravel()
            )
            key(
                q,
                "value",
                [
                    (st.frame(t), float(np.cos(2 * np.pi * t / period + offset)))
                    for t in np.arange(0, st.DURATION + 2, 0.6)
                ],
            )
    mesh(
        "02   Offshore",
        col,
        [(-19000, 2000, 0), (19000, 2000, 0), (19000, 19400, 0), (-19000, 19400, 0)],
        [[0, 1, 2, 3]],
        water,
    )
    mesh(
        "03   Behind the lens",
        col,
        [(-19000, -900, 0), (19000, -900, 0), (19000, 48, 0), (-19000, 48, 0)],
        [[0, 1, 2, 3]],
        water,
    )
    for sign, name in [(-1, "04   West reach"), (1, "05   East reach")]:
        corners = [
            (sign * 1.03 * 48, 48, 0),
            (sign * 19000, 48, 0),
            (sign * 19000, 2000, 0),
            (sign * 2060, 2000, 0),
        ]
        mesh(name, col, corners, [[0, 1, 2, 3][::sign]], water)
    return lake
