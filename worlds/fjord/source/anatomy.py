from math import pi

import numpy as np
from scipy.interpolate import PchipInterpolator
from sections import (
    body_sections,
    eye_height,
    eye_tilt,
    eye_width,
    eye_x,
    eye_z,
    jaw_sections,
)


def ease(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def loft(rows):
    data = np.array(rows) * 0.001
    return PchipInterpolator(data[:, 0], data[:, 1:])


profile = loft(body_sections)


def shape(x):
    return np.moveaxis(profile(x), -1, 0)


def facial_relief(x, z):
    u = x - eye_x
    v = z - eye_z
    pit = -0.0048 * np.exp(-((u / 0.022) ** 2 + (v / 0.017) ** 2))
    brow = 0.0092 * np.exp(
        -(((u - 0.009) / 0.034) ** 2 + ((v - 0.015 + 0.149 * u) / 0.0081) ** 2)
    )
    lore = -0.0052 * np.exp(-(((x - 0.31) / 0.031) ** 2 + ((z - 0.062) / 0.0092) ** 2))
    cheek = 0.0016 * np.exp(-(((x - 0.255) / 0.032) ** 2 + ((z - 0.046) / 0.011) ** 2))
    return pit + brow + lore + cheek


def face_width(x, z, relief=True):
    top, bottom, w = shape(x)
    c = np.clip((2 * z - top - bottom) / (top - bottom), -1, 1)
    radius = np.sqrt(1 - c * c)
    return radius * (w + (facial_relief(x, z) if relief else 0))


def skin(x, a):
    top, bottom, w = shape(x)
    z = 0.5 * (top + bottom + (top - bottom) * np.cos(a))
    y = (w + facial_relief(x, z)) * np.sin(a)
    return np.stack([x, y, z], axis=-1)


def orbit(m, side):
    def patch(inner, outer, n, material, bulge):
        t, a = np.meshgrid(
            np.linspace(0, 1, n), np.linspace(0, 2 * pi, 113), indexing="ij"
        )
        r = inner + (outer - inner) * t
        c, s = np.cos(a), np.sin(a)
        x = eye_x + eye_width * r * c
        z = eye_z + eye_height * r * s + eye_tilt * r * c
        z -= ease(0.71, 1.24, r) * (0.00242 + 0.00122 * c) * ease(-0.08, 0.71, s)
        fold = ease(0.85, 1.35, r)
        x += fold * (0.0011 * c**5 - 0.00019)
        z += fold * (0.00014 * np.cos(7 * a + 0.35) - 0.00014 * c - 0.00005 * s)
        height = bulge(t, r, c, s)
        y = face_width(x, z, False) + height
        detail = np.stack([r * c, r * s, r], axis=-1)
        m.add(
            np.stack([x, side * y, z], axis=-1), material, "Head", detail, rev=side < 0
        )

    def dome(t, r, c, s):
        return (
            0.00317
            - 0.00432 * r * r
            + (0.00341 * s + 0.00287 * c) * r * (1 - 0.70 * r**3.3)
        )

    def lid(t, r, c, s):
        return (
            -0.00172
            + (0.00155 + 0.000055 * c + 0.00009 * np.sin(10 * t + 6 * c))
            * np.sin(pi * t) ** 0.68
            + 0.00023 * s
        )

    patch(0.0001, 0.661, 17, "Cornea", dome)
    patch(0.661, 1.045, 15, "Iris", dome)
    patch(
        1.045,
        1.126,
        6,
        "Waterline",
        lambda t, r, c, s: (
            (1 - t) * dome(t, r, c, s) - 0.00172 * t + 0.00067 * np.sin(pi * t)
        ),
    )
    patch(1.126, 1.417, 12, "Orbital ring", lid)
    patch(
        1.417,
        2.18,
        14,
        "Lore",
        lambda t, r, c, s: (
            (1 - t) * (-0.00172 + 0.00023 * s)
            + t
            * (
                facial_relief(eye_x + eye_width * r * c, eye_z + eye_height * r * s)
                - 0.00035
            )
        ),
    )

    def eyelid(upper):
        t = np.linspace(-1, 1, 57)
        if upper:
            x = eye_x + 0.01547 * t - 0.00101
            z = eye_z + 0.00047 + 0.00051 * t + 0.00855 * (1 - t * t) ** 0.78
            z += 0.00012 * np.sin(t * 11 + 0.85)
            width = 0.00003 + 0.000819 * (1 - t * t) ** 0.69 * (
                1.0 - 0.37 * t + 0.071 * np.cos(9 * t)
            )
            offset = -0.00005 + 0.00051 * (1 - t * t) - 0.00092 * ease(-0.32, 0.91, t)
        else:
            x = eye_x + 0.0173 * t - 0.00251
            z = (
                eye_z
                + 0.00056
                + 0.00023 * t
                - 0.01352 * (1 - t * t) ** 0.76 * (1 + 0.246 * t)
            )
            z += 0.000214 * np.sin(7.6 * t)
            width = 0.000014 + 0.000754 * (1 - t * t) ** 0.59 * (
                1.02 + 0.092 * np.sin(9 * t + 1.41)
            )
            offset = (
                0.00055
                - 0.00102 * ease(0.65, 0.976, abs(t))
                + 0.00012 * np.sin(15 * t + 1.624)
            )
        offset -= 0.0015 * ease(0.874, 1, abs(t))
        edge_length = np.hypot(x - eye_x, z - eye_z)
        outward = np.stack(
            [(x - eye_x) / edge_length, (z - eye_z) / edge_length], axis=-1
        )
        w = np.linspace(-1.0, 1.0, 13)

        def ridge(d, height, name):
            shift = width[:, None, None] * d[None, :, None] * outward[:, None, :]
            sx = x[:, None] + shift[:, :, 0]
            sz = z[:, None] + shift[:, :, 1]
            sy = (
                face_width(sx, sz, False)
                + offset[:, None]
                + height[None, :] * width[:, None]
            )
            detail = np.stack(
                np.broadcast_arrays(t[:, None], d[None, :], int(upper)), axis=-1
            )
            m.add(
                np.stack([sx, side * sy, sz], axis=-1),
                name,
                "Head",
                detail,
                rev=(side < 0) ^ upper,
            )

        ridge(w, 0.82 * np.sqrt(1 - w * w), "Lid")
        ridge(
            np.array([-2.53, -1.81, -1.25, -1]),
            np.array([-1.87, -0.71, -0.27, 0.01]),
            "Orbital ring",
        )
        ridge(
            np.array([1, 1.42, 2.1, 3.24, 4.78]),
            np.array([0.02, -0.19, -0.21, -0.64, -2.31]),
            "Orbital ring",
        )

    eyelid(False)
    eyelid(True)


bill_sections = loft(jaw_sections)


def bill_point(x, a, upper=True):
    top, line, bottom, w = np.moveaxis(bill_sections(x), -1, 0)
    c = np.maximum(0, np.cos(a))
    lip = 0.00112 * (1 - ease(0.439, 0.482, x))
    if upper:
        h = (top - line - lip) * c**1.23
        y = w * np.sin(a) * (0.995 - 0.155 * c**1.83)
        z = line + lip + h
        pit = np.exp(
            -(((x - 0.369) / 0.0082) ** 2 + ((np.abs(a) - 0.995) / 0.126) ** 2)
        )
        y *= 1 - 0.059 * pit
        z -= 0.00145 * pit
    else:
        y = (
            w
            * (0.985 - 0.046 * ease(0.338, 0.309, x) * ease(0.006, 0.33, c))
            * np.sin(a)
        )
        z = line - lip - (line - lip - bottom) * c**0.75
    return np.stack([x, y, z], axis=-1)


def bill(m, rng):
    for upper in (True, False):
        end = 0.4857 if upper else 0.4818
        t, a = np.meshgrid(
            np.linspace(0, 1, 89), np.linspace(-pi / 2, pi / 2, 53), indexing="ij"
        )
        x = 0.281 + (end - 0.281) * np.sin(0.5 * pi * t)
        p = bill_point(x, a, upper)
        m.add(p, "Keratin" if upper else "Mandible", "Head", detail=p, rev=upper)
        m.add(np.stack([p[:, 0], p[:, -1]], axis=1), "Gape", "Head", rev=not upper)
    for side in [-1, 1]:
        x = np.linspace(0.282, 0.4818, 88)
        edge = np.full_like(x, side * pi * 0.5)
        hi = bill_point(x, edge)
        lo = bill_point(x, edge, False)
        m.add(np.stack([lo, hi], axis=1), "Gape", "Head", rev=side < 0)
        up = hi.copy()
        up[:, 2] += 0.00027
        up[:, 1] -= side * 0.00024
        m.cord(
            up,
            0.00008 + 0.00083 * np.sin(np.linspace(0, pi, len(x))) ** 0.49,
            "Culmen edge",
            "Head",
            n=9,
        )
        lo[:, 2] -= (
            0.00061
            + 0.000151 * np.sin(377 * x + side * 1.5)
            + 0.000041 * np.cos(1063 * x)
        )
        m.cord(
            lo,
            0.00004
            + 0.001172
            * np.sin(np.linspace(0, pi, len(x))) ** 0.48
            * (1 - 0.59 * ease(0.361, 0.476, x)),
            "Tomium",
            "Head",
            n=9,
        )
        a, t = np.meshgrid(np.linspace(0, 2 * pi, 37), np.linspace(0.02, 1, 10))
        aperture = bill_point(
            0.369 + 0.0066 * np.cos(a) * t, side * (0.995 + 0.085 * np.sin(a) * t)
        )
        aperture[:, :, 1] += side * 0.00016
        aperture[:, :, 2] += 0.00036
        m.add(aperture, "Gape", "Head", rev=side < 0)
        for j in range(182):
            alpha = rng.uniform(0.003, 1.187)
            start = rng.uniform(0.298, 0.339)
            end = (
                rng.uniform(0.361, 0.397)
                - 0.019 * alpha**3.45
                + 0.0049 * np.cos(16.5 * alpha)
                + 0.0031
            )
            end = max(end, start + 0.013)
            t, h = np.meshgrid(
                np.linspace(0, 1, 14), np.array([-1, -0.46, 0, 0.46, 1]), indexing="ij"
            )
            x = start + (end - start) * t
            spread = rng.uniform(0.0105, 0.0405)
            a = (
                alpha * (0.81 + 0.19 * t)
                + 0.095 * np.sin(t * pi)
                + rng.uniform(-0.061, 0.1) * t
            )
            a = side * (a + spread * h * (0.024 + np.sin(pi * t) ** 0.67))
            p = bill_point(x, a)
            lift = (
                0.0004
                + 0.00149 * np.sin(pi * 1.013 * t)
                + 0.000432 * (1 - h * h) * (1 - 0.87 * t**4)
                + rng.uniform(-0.00065, 0.00064) * t
            )
            p[:, :, 1] += lift * np.sin(a)
            p[:, :, 2] += lift * np.cos(a)
            m.add(
                p,
                "Bristle",
                "Head",
                np.stack(
                    [x, spread * h * 0.031, np.full_like(h, rng.uniform(0.18, 0.92))],
                    axis=-1,
                ),
                rev=side > 0,
            )


def feathers(m, rng):
    zones = [
        (-0.225, 0.146, 68, 82),
        (0.123, 0.219, 48, 201),
        (0.219, 0.30, 51, 207),
        (0.30, 0.354, 30, 171),
        (0.354, 0.394, 13, 57),
    ]
    t, h = np.meshgrid(
        np.array([0, 0.22, 0.42, 0.65, 0.81, 0.945, 1]),
        np.array([-1, -0.49, 0, 0.49, 1]),
        indexing="ij",
    )
    for xa, xb, rows, n in zones:
        for j, x in enumerate(np.linspace(xa, xb, rows, endpoint=False)):
            length = np.interp(
                x,
                [-0.225, 0.06, 0.135, 0.2, 0.276, 0.321, 0.394],
                [0.077, 0.059, 0.043, 0.032, 0.024, 0.017, 0.018],
            )
            for i in range(n):
                a = (i + 0.48 * (j % 2) + rng.uniform(-0.42, 0.42)) * 2 * pi / n
                base = x + rng.uniform(-0.45, 0.45) * (xb - xa) / rows
                L = length * rng.uniform(0.61, 1.41)
                L = min(L, base + 0.325)
                transition = ease(0.088, 0.242, base)
                c = np.cos(a)
                side = np.sign(np.sin(a))
                if base > 0.335 and c > -0.3 + (base - 0.335) * -12:
                    continue
                if base > 0.352 and c > -0.81:
                    continue
                width = rng.uniform(0.49, 1.07) * 2 * pi / n
                vane = 0.02 + 0.98 * np.sin(np.pi * t**1.16) ** (
                    0.37 + 0.36 * transition
                )
                X = base - L * t + L * 0.048 * np.sin(t * 11 + h * 2.5 + base * 407) * h
                drift = (1 - transition) * rng.uniform(0.01, 0.164) + transition * (
                    rng.uniform(-0.093, 0.056) + 0.105 * c
                )
                twist = 0.733 * (ease(0.158, 0.255, base) - ease(0.158, 0.255, X))
                A = (
                    a
                    + h * width * vane
                    + side * drift * t
                    + twist
                    + 0.018 * np.sin(pi * t) * np.sin(t * 5 + a * 40 + base * 389)
                )
                P = skin(X, A)
                z = P[:, :, 2]
                eye = ((X - eye_x) / 0.0144) ** 2 + ((z - eye_z) / 0.0121) ** 2
                if np.min(eye) < 1:
                    continue
                normal = np.stack([np.zeros_like(A), np.sin(A), np.cos(A)], axis=-1)
                rise = rng.uniform(0.027, 0.071) * (0.68 + 0.32 * np.abs(np.sin(a)))
                layer = L * (0.0073 + rise * t**1.51 + 0.021 * (1.0 - h * h)) - 0.00038
                layer += 0.00033 * np.sin(pi * t) * np.sin(h * 3 + base * 690)
                P += normal * layer[:, :, None]
                detail = np.stack(
                    [
                        L * t,
                        h * length * 0.099,
                        np.full(t.shape, rng.uniform(0.18, 0.97)),
                    ],
                    axis=-1,
                )
                mat = "Contour" if base < 0.16 else "Hackles" if c < -0.25 else "Crown"
                if 0.278 < base < 0.351 and 0.057 < z[0, 2] < 0.088 - 0.028 * (
                    base - 0.27
                ):
                    mat = "Brow"
                m.add(P, mat, "Body", detail)


def cheek(m, side, rng):
    t, h = np.meshgrid(
        np.array([0, 0.24, 0.45, 0.66, 0.82, 0.944, 1]),
        np.array([-1, -0.48, 0, 0.48, 1]),
        indexing="ij",
    )

    def tuft(start, end, width, lift, name, arch=0):
        dx, dz = np.subtract(end, start)
        length = np.hypot(dx, dz)
        span = width * h * (0.04 + 0.96 * np.sin(pi * t) ** 0.81)
        x = start[0] + dx * t - dz / length * span
        z = start[1] + dz * t + dx / length * span + arch * np.sin(pi * t)
        if name == "Crown":
            u = (x - eye_x) / eye_width
            v = (z - eye_z - eye_tilt * u) / eye_height
            radius = np.hypot(u, v)
            edge = 1.33 - 0.245 * ease(-0.15, 0.44, v)
            outside = 1 + np.maximum(0, edge - radius) / np.maximum(0.0001, radius)
            x = eye_x + eye_width * u * outside
            z = eye_z + (eye_height * v + eye_tilt * u) * outside
        y = (
            face_width(x, z)
            + lift * (1.06 * t**0.81 + 0.29 * np.sin(pi * t) - 0.12 * h * h)
            + 0.0002
        )
        accent = rng.uniform(0.24, 0.93)
        p = np.stack([x, side * y, z], axis=-1)
        detail = np.stack([t * length, span, np.full_like(h, accent)], axis=-1)
        m.add(p, name, "Head", detail, rev=side < 0)

    u = rng.uniform
    for j in range(80):
        a = u(-1, 1)
        x = eye_x + 0.0181 * a
        z = eye_z + 0.0129 + 0.0039 * (1 - a * a) + 0.00041 * a + u(-0.002, 0.0028)
        tuft(
            (x + 0.011, z + 0.0023),
            (x - u(0.001, 0.009), z - u(0.0022, 0.0059)),
            u(0.00068, 0.00172),
            u(0.001, 0.0025),
            "Brow",
            0.00028,
        )
    for j in range(105):
        a = u(0.12 * pi, 1.69 * pi)
        x = eye_x + 0.0162 * np.cos(a)
        z = eye_z + 0.0157 * np.sin(a) + 0.00116 * np.cos(a)
        if 0.22 * pi < a < 0.95 * pi:
            continue
        tuft(
            (x, z),
            (x - u(0.006, 0.022), z + u(-0.006, 0.0047)),
            u(0.00056, 0.00192),
            u(0.0009, 0.0031),
            "Crown",
            u(-0.002, 0.002),
        )
    for j in range(78):
        a = u(-1, 1)
        x = 0.296 + 0.005 * a + u(-0.011, 0.005)
        z = 0.0534 + 0.011 * a
        tuft(
            (x, z),
            (x + u(0.002, 0.015) + 0.009 * a, z + 0.001 - u(0.0001, 0.0063)),
            u(0.00045, 0.00146),
            u(0.0011, 0.0027),
            "Brow",
            u(-0.002, 0.002),
        )
    for j in range(102):
        a = u(-1, 1)
        x = 0.282 + u(0.001, 0.012)
        z = 0.032 + 0.008 * a
        tuft(
            (x, z),
            (
                x + 0.013 + 0.0027 * (1 - a * a) + u(-0.0028, 0.0028),
                z - u(0.0015, 0.006),
            ),
            u(0.00054, 0.00159),
            u(0.0011, 0.00342),
            "Brow",
            u(-0.002, 0.003),
        )
    border = np.random.default_rng(70362 + side)
    for j in range(62):
        alpha = border.uniform(-0.29, 0.114)
        x = eye_x + border.uniform(0.0123, 0.0169)
        z = eye_z + alpha * 0.037
        tuft(
            (x + 0.0102, z + 0.0043),
            (x, z),
            border.uniform(0.00031, 0.0012),
            border.uniform(0.0013, 0.0025),
            "Brow",
            border.uniform(0.00024, 0.0017),
        )
    for j in range(98):
        x = border.uniform(0.283, 0.304)
        z = border.uniform(0.046, 0.052) + 0.18 * (x - 0.296)
        tuft(
            (x, z),
            (x + border.uniform(0.004, 0.0171), z + border.uniform(-0.0061, 0.0008)),
            border.uniform(0.00026, 0.00083),
            border.uniform(0.00115, 0.00243),
            "Brow",
            border.uniform(-0.00064, 0.0015),
        )
    for j in range(184):
        x = u(0.201, 0.296)
        z = u(0.005, 0.047)
        if z > eye_z - 0.025 and x > eye_x - 0.021:
            continue
        tuft(
            (x, z),
            (x - u(0.016, 0.04), z - u(0.009, 0.024)),
            u(0.00071, 0.00259),
            u(0.0018, 0.0036),
            "Hackles",
            u(-0.004, 0.003),
        )


def torso(m, rng):
    X, A = np.meshgrid(
        np.linspace(-0.326, 0.399, 227), np.linspace(0, pi * 2, 129), indexing="ij"
    )
    m.add(skin(X, A), "Down", "Body", rev=True)
    feathers(m, rng)
    for side in [-1, 1]:
        orbit(m, side)
    bill(m, rng)
    for side in [-1, 1]:
        cheek(m, side, rng)
    loose_barbs(m)
    for i in range(512):
        base = rng.uniform(0.232, 0.38)
        a = pi + rng.uniform(-0.48, 0.48)
        length = rng.uniform(0.011, 0.035)
        t, h = np.meshgrid(np.linspace(0, 1, 7), np.array([-1, 0, 1]), indexing="ij")
        x = base - length * t
        theta = (
            a
            + h * rng.uniform(0.012, 0.049) * (0.06 + np.sin(pi * t) ** 0.77)
            + rng.uniform(-0.109, 0.12) * t
        )
        p = skin(x, theta)
        p[:, :, 2] -= rng.uniform(0.00096, 0.0040) * t**2 - 0.0006 * h * h - 0.0009
        detail = np.stack(
            [length * t, h * 0.0011, np.full_like(h, rng.uniform(0.19, 0.9))], axis=-1
        )
        m.add(p, "Hackles", "Body", detail)


def loose_barbs(m):
    rng = np.random.default_rng(52813)
    groups = {}
    for k, vertices in enumerate(m.P):
        name = m.names[m.mat[k][0]]
        if name not in ("Hackles", "Brow", "Bristle", "Crown", "Contour"):
            continue
        if len(vertices) not in (35, 70):
            continue
        if vertices[0, 0] < 0.119:
            continue
        if name not in ("Brow", "Bristle") and rng.random() > 0.36:
            continue
        bone = m.bones[m.group[k][0]]
        groups.setdefault((name, bone), []).append(k)
    for (name, bone), ids in groups.items():
        split_vanes(m, rng, name, bone, ids)


def split_vanes(m, rng, name, bone, ids):
    positions = np.stack([m.P[k].reshape(-1, 5, 3) for k in ids])
    length = positions.shape[1]
    count = 6 if name in ("Brow", "Bristle") else 4
    positions = np.repeat(positions, count, axis=0)
    num = len(positions)
    mid = positions[:, :, 2]
    half = (positions[:, :, 4] - positions[:, :, 0]) * 0.5
    side = rng.choice([-1.0, 1.0], (num, 1, 1))
    h = rng.uniform(0.09, 0.93, (num, 1, 1)) * side
    p = mid + half * h
    t = np.linspace(0, 1, 6)[None, :, None]
    u = rng.uniform(0.25, 0.61, (num, 1, 1))
    v = u + (1.0 - u) * t
    y = (v[:, :, 0] * (length - 1)).clip(0, length - 1.001)
    j = y.astype(int)
    i = np.arange(num)[:, None]
    frac = (y - j)[:, :, None]

    def sample(a):
        return a[i, j] * (1 - frac) + a[i, j + 1] * frac

    q = sample(p)
    f = sample(half)
    tangent = q[:, -2] - q[:, 1]
    across = f[:, 0] / np.maximum(
        np.linalg.norm(f[:, 0], axis=1, keepdims=True), 1.0e-10
    )
    normal = np.cross(tangent, across)
    normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1.0e-10)
    normal *= np.sign((normal[:, 1:] * q[:, 0, 1:]).sum(axis=1, keepdims=True))
    end = rng.uniform(-0.24, 0.38, (num, 1, 1))
    q += t**2 * tangent[:, None, :] * end
    q += t**1.73 * side * f[:, 0:1] * rng.uniform(0.07, 1.11, (num, 1, 1))
    q += normal[:, None, :] * (
        t * rng.uniform(0.0001, 0.00057, (num, 1, 1)) + 0.000108 * np.sin(t * 4.9)
    )
    wave = t * rng.uniform(2.3, 6.1, (num, 1, 1))
    q += across[:, None, :] * rng.uniform(0.00001, 0.000193, (num, 1, 1)) * np.sin(wave)
    w = rng.uniform(0.000035, 0.000141, (num, 1, 1)) * (1.02 - t**1.75)
    stripes = np.stack((q - w * across[:, None, :], q + w * across[:, None, :]), axis=2)
    x = stripes[:, :, :, 0]
    z = stripes[:, :, :, 2]
    dx = (x - eye_x) / eye_width
    dz = (z - eye_z - eye_tilt * dx) / eye_height
    outside = (np.hypot(dx, dz) > 1.56 - 0.24 * ease(-0.18, 0.77, dz)).all(axis=(1, 2))
    if not np.any(outside):
        return
    radius = np.linalg.norm(q - q[:, 0:1], axis=-1)[:, :, None]
    shade = rng.uniform(0.24, 1, (num, 1, 1))
    coords = np.stack(
        np.broadcast_arrays(
            radius, np.stack((-w[:, :, 0], w[:, :, 0]), axis=-1), shade
        ),
        axis=-1,
    )
    m.strands(stripes[outside], name, bone, coords[outside])
