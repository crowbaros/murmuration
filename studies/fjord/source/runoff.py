from math import pi

import bpy
import numpy as np
import studio as st
from studio import Graph, attr, key, mesh


def cascade():
    g = Graph("Hanging river  •  aerated water", (0.29, 0.39, 0.48))
    h = g.node("Attribute", "Time of fall", attribute_name="Travel").outputs["Vector"]
    d = g.node("VectorMath", "Flow", [h, (0, 0, 0)], operation="ADD")
    key(
        d.inputs[1],
        "default_value",
        [(1, (0, 0, 0)), (st.END + 1, (0, 0, -st.DURATION * 0.72))],
    )
    q = d.outputs[0]
    drops = g.noise(q, 3.3, 3, 0.55, "Foam")
    alpha = g.node("Attribute", "Spray", attribute_name="Spray").outputs["Fac"]
    a = g.ramp(drops, 0.25, 0.78, 0.08, 0.97, "Aeration")
    a = g.math("MULTIPLY", a, alpha, title="Visibility")
    mist = g.out("BsdfTransparent", "Spindrift", [(1, 1, 1)])
    white = g.mix(drops, (0.076, 0.139, 0.256), (0.297, 0.384, 0.488))
    water = g.out("Emission", "Reflected sky", [white, 0.863])
    g.mat.cycles.emission_sampling = "NONE"
    return g.end(g.out("MixShader", "Water and spray", [a, mist, water]))


def crags(col):
    from coast import atmosphere
    from foreshore import box_data, unit_box

    rng = np.random.default_rng(55218)
    v, f = box_data(12)
    points = []
    faces = []
    surf = []

    def rock(pos, radii, lean):
        p = radii * unit_box(rng, v)
        p[:, 0] += p[:, 2] * lean
        p[:, 1] += p[:, 2] * rng.uniform(-0.22, 0.31)
        points.append(p + pos)
        faces.append(f + len(v) * (len(points) - 1))
        A = np.zeros_like(p)
        A[:, 0] = rng.uniform(0.26, 0.79) * (1 + 0.19 * np.sin(p[:, 0] + p[:, 2] * 0.5))
        surf.append(A)

    for side in [-1, 1]:
        for i in range(22):
            mod = rng.uniform(0.41, 1.24)
            x = rng.uniform(8, 45)
            s = side
            w = rng.uniform(3.25, 10.5)
            z = rng.uniform(8, 29)
            rock(
                [
                    359 + s * (x + w * 0.55),
                    1844 - 0.51 * x + rng.uniform(-8, 13),
                    141 - z + 0.23 * s * x - rng.uniform(-4, 7),
                ],
                [w, 29 * mod, z],
                0.16,
            )
    rock([358, 1840, 126.6], [13, 21, 13.2], 0.083)
    rock([352, 1858, 104], [20, 26, 28], 0.09)
    rock([339, 1823, 39.3], [24, 30, 17.6], -0.19)
    for side in [-1, 1]:
        for i in range(34):
            x = rng.uniform(1.0, 58)
            w = rng.uniform(2.0, 11.0)
            z = rng.uniform(3.3, 19)
            rock(
                [
                    337 + side * x,
                    1806 - 0.4 * x + rng.uniform(-11, 8),
                    55 - z + rng.uniform(-5.2, 4.7),
                ],
                [w, 20, z],
                rng.uniform(0.022, 0.41),
            )
    for j in range(117):
        s = rng.choice([-1.0, 1.0])
        x = rng.uniform(3, 125)
        z = rng.uniform(17, 36)
        h = rng.uniform(2, 11)
        rock(
            [338 + s * x, 1786 + rng.uniform(-18, 25), z - h],
            [rng.uniform(3.0, 18), 24, h],
            -0.28,
        )
    material = bpy.data.objects["05   East wall"].data.materials[0]
    P = np.vstack(points)
    x, y, z = P.T
    time = np.sqrt(np.maximum(0, 142.0 - z) * 0.202)
    axis = 359 - 5.58 * time
    trough = np.clip((15.0 - abs(x - axis)) / 9.0, 0, 1)
    trough = trough * trough * (3 - 2 * trough) * np.clip((z - 55) / 13, 0, 1)
    y += trough * np.logaddexp(0.0, (1817.0 - 4 * time - y) / 2.3) * 2.3
    obj = mesh("01   Broken ledges", col, P, np.vstack(faces), material, False)
    attr(obj, "Surface", np.vstack(surf))
    attr(obj, "Atmosphere", atmosphere(P), "FLOAT_COLOR")


def run(col):
    crags(col)
    rng = np.random.default_rng(44343)
    mat = cascade()

    def channel(title, centres, flow, thickness, opacity, branches, spread):
        t = np.linspace(0, 1, len(flow))
        for strand in range(branches):
            a = np.linspace(0, 2 * pi, 7)
            width = 1 if strand == 0 else rng.uniform(0.105, 0.61)
            lean = 0 if strand == 0 else rng.normal(0.0, 0.69)
            phi = rng.uniform(0, 2 * pi)
            ripple = 0.44 * np.cos(t * 17 + phi) + 0.093 * np.sin(83 * t + phi)
            radius = (
                thickness
                * width
                * (
                    0.905
                    + 0.072 * np.sin(t * 27 + phi)
                    + 0.091 * np.cos(45 * t + phi)
                    + 0.071 * np.sin(224 * t + phi)
                )
            )
            pos = centres.copy()
            pos[:, 0] += lean * spread + ripple * (0.38 + t)
            pos[:, 1] += rng.uniform(-1.7, 1.4) + 0.67 * np.sin(t * 7 + phi)
            R = radius[:, None]
            pockets = rng.normal(0, 0.18, (len(t), len(a)))
            pockets[:, -1] = pockets[:, 0]
            P = pos[:, None, :] + np.stack(
                [R * (np.cos(a) + pockets), R * (np.sin(a) + pockets), R * pockets],
                axis=-1,
            )
            speed = np.broadcast_to(flow[:, None], (len(flow), len(a)))
            edge = opacity * (0.85 if strand == 0 else rng.uniform(0.23, 0.73))
            edge *= np.clip(1.24 - abs(lean) * 0.28, 0.4, 1.0)
            ob = mesh(
                f"{title}  •  {strand + 1:02d}",
                col,
                P,
                st.grid(*P.shape[:2]),
                mat,
                True,
            )
            ob.visible_shadow = False
            coord = np.stack(
                [
                    np.broadcast_to(np.sin(a) * 0.30 + strand, speed.shape),
                    np.broadcast_to(0.24 * np.cos(a), speed.shape),
                    speed,
                ],
                axis=2,
            )
            attr(ob, "Travel", coord)
            attr(ob, "Spray", np.broadcast_to(edge[:, None], speed.shape), "FLOAT")

    t = np.linspace(0.0, 1.0, 105)
    P = np.stack(
        [
            386.3 - 27.3 * t + 0.63 * np.sin(t * 7),
            1912 - 99 * t,
            164 - 22 * t + 1.0 * np.sin(pi * t),
        ],
        axis=-1,
    )
    channel(
        "02   Feed",
        P,
        t * 6.0,
        0.54 + 0.57 * t,
        0.53 * np.clip(1.4 * t, 0, 1),
        5,
        0.93 + 0 * t,
    )
    t = np.linspace(0.0, 1.0, 340)
    f = 4.02 * t
    P = np.stack(
        [
            359 - 5.58 * f + 0.47 * np.sin(t * 10),
            1813 - 4.6 * f,
            142 - 1.61 * f - 0.5 * 9.81 * f * f,
        ],
        axis=-1,
    )
    channel(
        "03   Main drop",
        P,
        f,
        1.19 + 0.245 * np.cos(pi * t) + 0.91 * t**5,
        0.81 - 0.47 * t**2,
        14,
        1.27 + 3.3 * t**3,
    )
    t = np.linspace(0.0, 1.0, 132)
    P = np.stack(
        [336 - 10 * t + 1.1 * np.sin(7 * t), 1794.6 - 26.0 * t, 57.0 - t * 23], axis=-1
    )
    channel(
        "04   Rapids",
        P,
        t * 2.4,
        1.0 + 0.36 * np.sin(t * 6),
        0.3 * (1.0 - t),
        7,
        1.33 + 1.82 * t,
    )
