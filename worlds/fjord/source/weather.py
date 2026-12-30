from math import radians

import studio as st
from studio import Graph, key, mesh


def vapor(name, color, amount, aspect, seed):
    g = Graph(name, (0.43, 0.53, 0.68))
    p = g.node("TexCoord", "Fog bank").outputs["Object"]
    adv = g.node("VectorMath", "Wind through mist", [p, (0, 0, 0)], operation="ADD")
    key(
        adv.inputs[1],
        "default_value",
        [(1, (seed, 2, 0)), (st.END, (seed - 0.211, 2.136, 0.063))],
    )
    q = g.vec("MULTIPLY", adv.outputs[0], aspect, title="Turbulence")
    curl = g.node(
        "TexNoise",
        "Eddies",
        {"Vector": q, "Scale": 0.73, "Detail": 3.5, "Roughness": 0.63},
    ).outputs["Color"]
    distorted = g.vec("MULTIPLY_ADD", curl, (1.61, 1.45, 1.63), q, title="Shear")
    density = g.noise(distorted, 1.2, 4.25, 0.62, "Water droplets")
    weight = g.node("VectorMath", "Soft edge", [p, p], operation="DOT_PRODUCT").outputs[
        "Value"
    ]
    edge = g.ramp(weight, 0.06, 1, 1, 0, "Feather")
    cutoff = g.math("MULTIPLY_ADD", weight, 0.17, 0.385)
    knots = g.ramp(
        g.math("SUBTRACT", density, cutoff), 0.014, 0.324, 0, amount, "Density"
    )
    if name.startswith("21"):
        body = g.ramp(weight, 0.0, 0.90, 1.0, 0.0, "Heart of the squall")
        floor = g.math("MULTIPLY", body, amount * 0.211)
        knots = g.math("ADD", knots, floor)
        tint = g.ramp(density, 0.293, 0.73, 0.528, 1.47, "High wind")
        color = g.vec("SCALE", color, None, None, tint)
    absfac = g.math("MULTIPLY", knots, edge, title="Extinction")
    em = g.vec("SCALE", color, None, None, absfac, title="Scattered skylight")
    vol = g.out(
        "VolumeCoefficients",
        "Sea mist",
        {
            "Absorption Coefficients": absfac,
            "Scatter Coefficients": (0, 0, 0),
            "Emission Coefficients": em,
        },
    )
    g.mat.cycles.emission_sampling = "NONE"
    g.mat.cycles.volume_step_rate = 0.74
    return g.end(None, vol)


def fog(col):
    st.SC.cycles.volume_biased = True
    st.SC.cycles.volume_max_steps = 230
    st.SC.cycles.volume_step_rate = 2.4
    points = [
        (-1, -1, -1),
        (1, -1, -1),
        (1, 1, -1),
        (-1, 1, -1),
        (-1, -1, 1),
        (1, -1, 1),
        (1, 1, 1),
        (-1, 1, 1),
    ]
    faces = [
        (3, 2, 1, 0),
        (4, 5, 6, 7),
        (0, 1, 5, 4),
        (1, 2, 6, 5),
        (2, 3, 7, 6),
        (3, 0, 4, 7),
    ]
    blue = (0.245, 0.343, 0.476)
    pale = (0.364, 0.426, 0.514)
    amber = (0.588, 0.52, 0.433)

    def bank(name, center, radii, rotation, thickness, seed, color=blue, fine=6):
        length, depth, height = radii
        mat = vapor(name, color, thickness / depth, (fine, 2.0, 1.1), seed)
        ob = mesh(name, col, points, faces, mat, False)
        ob.display_type = "WIRE"
        ob.visible_shadow = False
        ob.visible_diffuse = False
        ob.location = center
        ob.scale = radii
        ob.rotation_euler.y = radians(-rotation)
        key(
            ob,
            "location",
            [
                (1, center),
                (
                    st.END,
                    (
                        center[0] + min(length * 0.053, 8.35),
                        center[1] - 0.005 * length,
                        center[2] + 0.021 * height,
                    ),
                ),
            ],
        )
        return ob

    bank(
        "01   At the waterline", (-43, 1190, 12), (280, 90, 14), 0.7, 0.49, 7.1, blue, 9
    )
    bank("02   Silty water", (-152, 2550, 61), (249, 154, 29), 4, 1.48, 2.1, pale, 5)
    bank(
        "03   Through the notch",
        (-148, 4810, 154),
        (570, 235, 69),
        -1,
        1.68,
        0.8,
        amber,
        6,
    )
    bank(
        "04   Loom of the divide",
        (-276, 1520, 86),
        (183, 73, 41),
        -13,
        1.84,
        4.9,
        pale,
        5,
    )
    bank("05   Hanging valley", (92, 1650, 72), (146, 52, 25), 9, 1.83, 6.2, pale, 5.3)
    bank("06   Lower woods", (459, 1330, 31), (271, 66, 31), -3, 0.79, 1.9, blue, 10.7)
    bank("07   The lip", (349, 1720, 152), (158, 42, 12), 4, 1.32, 9.31, blue, 7.1)
    bank("08   Runnel", (606, 1660, 156), (167, 93, 14), -7, 0.86, 8.1, pale, 7.9)
    bank(
        "09   Vesper wreath", (718, 1967, 214), (184, 71, 30), -4, 1.41, 3.7, pale, 4.6
    )
    bank(
        "10   Beyond the trees",
        (738, 1320, 65),
        (134, 69, 42),
        11,
        1.35,
        0.3,
        pale,
        5.7,
    )
    bank("11   Western reach", (-842, 1470, 72), (222, 106, 58), -6, 1.91, 1.91, pale)
    bank(
        "12   Swirl",
        (-79, 241, 38),
        (28, 11, 12),
        -20,
        0.62,
        6.75,
        (0.153, 0.233, 0.312),
        4.1,
    )
    bank(
        "13   Between pines",
        (-134, 231, 45),
        (38, 14, 16),
        3,
        1.21,
        1.78,
        (0.156, 0.204, 0.278),
        5.5,
    )
    bank(
        "14   First ledge",
        (-37, 245, 22),
        (25, 13, 6),
        -18,
        0.52,
        1.43,
        (0.17, 0.227, 0.297),
        5.7,
    )
    bank("15   Cavitation", (331, 1782, 58), (24, 21, 12), -4, 1.26, 1.52, blue, 3.3)
    bank("16   First spray", (339, 1796, 79), (9, 12, 31), -12, 0.76, 6.17, pale, 2.6)
    bank("17   Treetops", (227, 1260, 18), (127, 51, 13), 4, 0.48, 1.67, blue, 8.0)
    bank(
        "18   Western lift", (-289, 1710, 89), (159, 158, 75), -37, 1.74, 4.9, blue, 4.7
    )
    bank(
        "19   Drifting snow", (351, 2850, 354), (210, 70, 29), -3, 0.64, 8.6, blue, 4.7
    )
    bank("20   Cold air", (388, 1390, 112), (238, 61, 8), 4, 0.62, 1.17, blue, 8.4)

    lift = bank(
        "21   Lift in the inlet",
        (14.25, 17.3, 11.61),
        (3.16, 6.61, 3.35),
        0,
        19.7,
        9.39,
        (0.206, 0.282, 0.402),
        2.75,
    )
    lift.rotation_euler = (radians(15.0), 0, radians(-31.9))
    bank(
        "22   Veil",
        (12.39, 9.83, 9.44),
        (3.47, 4.23, 1.62),
        21,
        0.83,
        4.87,
        (0.172, 0.232, 0.328),
        2.73,
    )
    bank(
        "23   Through the cirrus",
        (19.1, 14.75, 11.8),
        (7.4, 5.25, 4.7),
        -11,
        1.59,
        4.75,
        (0.229, 0.317, 0.449),
        3.67,
    )

    squall = bank(
        "24   Cold front",
        (15.24, 17.56, 11.91),
        (3.41, 7.09, 2.37),
        0,
        1.83,
        3.27,
        (0.208, 0.299, 0.418),
        5.97,
    )
    squall.rotation_euler = (radians(29.0), radians(-6.0), radians(-29.0))
