import itertools
from math import cos, pi, sin

import numpy as np
from sections import body_sections, eye_x, eye_z, jaw_sections


def far():
    vert = []
    inds = []

    def part(points, faces, flag, shade):
        k = len(vert)
        for p in points:
            vert.append((*p, flag, shade))
        for face in faces:
            inds.extend([a + k for a in face])

    def strip(section, flag, shade):
        verts = []
        faces = []
        for j, (x1, x2, y, z) in enumerate(section):
            verts.extend(((x1, y, z), (x2, y, z)))
            if j:
                faces.extend(
                    [(2 * j - 2, 2 * j - 1, 2 * j), (2 * j - 1, 2 * j, 2 * j + 1)]
                )
        part(verts, faces, flag, shade)

    section = [
        (-0.215, 0.166, 0.004, 0.014),
        (-0.213, 0.171, 0.054, 0.24),
        (-0.216, 0.191, 0.058, 0.46),
        (-0.278, 0.132, 0.032, 0.685),
        (-0.240, 0.084, 0.014, 0.816),
        (-0.151, 0.009, 0.009, 0.932),
    ]
    for i in (-1, 1):
        strip([(x, x1, y, z * i) for x, x1, y, z in section], 1, 0.37)
        for x, z in [
            (-0.27, 0.855),
            (-0.226, 0.927),
            (-0.153, 0.992),
            (-0.070, 1.0),
            (0.013, 0.96),
            (0.084, 0.89),
        ]:
            anchor = x * 0.55 + 0.016
            strip(
                [
                    (anchor - 0.062, 0.064 + anchor, 0.035, i * 0.635),
                    (x - 0.034, x + 0.034, 0.016, i * z * 0.94),
                    (x - 0.009, x + 0.009, 0.009, i * z),
                ],
                1,
                0.46,
            )
    rings = []
    for x, y, z in [
        (-0.255, 0.045, 0.051),
        (0.055, 0.095, 0.092),
        (0.240, 0.082, 0.079),
        (0.318, 0.061, 0.057),
        (0.36, 0.034, 0.033),
        (0.477, 0.005, 0.008),
    ]:
        for j in range(5):
            rings.append(
                (
                    x,
                    y * cos(j * 2 * pi / 5)
                    + 0.034 * x
                    + 0.025 * np.exp(-60 * (x - 0.32) ** 2),
                    z * sin(j * 2 * pi / 5),
                )
            )
    faces = []
    for k in range(0, len(rings) - 5, 5):
        for j in range(5):
            a = k + j
            b = k + (j + 1) % 5
            faces.extend([(a, b, b + 5), (a, a + 5, b + 5)])
    part(rings, faces, 0, 0.14)
    strip(
        [
            (-0.46, -0.185, 0, -0.122),
            (-0.548, -0.14, 0.026, 0),
            (-0.46, -0.185, 0, 0.122),
        ],
        0,
        0.92,
    )
    return np.array(vert, "f"), np.array(inds, "i")


def midrange():
    vertices = []
    faces = []

    def point(p, m=0, shade=0.5):
        vertices.append((*p, m, shade))
        return len(vertices) - 1

    def surface(rows, closed=False):
        for a, b in itertools.pairwise(rows):
            for i in range(0 if closed else 1, len(a)):
                faces.extend((a[i - 1], a[i], b[i], b[i], b[i - 1], a[i - 1]))

    def roundness(center, size, level):
        x, y, z = center
        a, b, c = size
        rings = []
        for j in range(21):
            d = j * pi / 20
            row = []
            for i in range(32):
                t = i * pi / 16
                br = 0.56 + 0.38 * cos(t) * sin(d) + 0.09 * cos(d)
                row.append(
                    point(
                        (
                            x + a * cos(d),
                            y + b * sin(d) * cos(t),
                            z + c * sin(d) * sin(t),
                        ),
                        0,
                        level * br,
                    )
                )
            rings.append(row)
        surface(rings, True)

    rows = []
    for x, top, bottom, radius in np.array(body_sections) * 0.001:
        row = []
        for i in range(32):
            r = i * pi / 16
            z = 0.5 * (top + bottom + (top - bottom) * cos(r))
            row.append(point((x, z, radius * sin(r)), 0, 0.30 + 0.23 * cos(r)))
        rows.append(row)
    surface(rows, True)
    for sign in (-1, 1):
        roundness((eye_x, eye_z, sign * 0.065), (0.012, 0.011, 0.007), 0.13)
    rows = []
    for x, top, lip, base, width in np.array(jaw_sections) * 0.001:
        row = []
        for j in range(24):
            r = j * pi / 12
            z = lip + (top - lip if cos(r) >= 0 else lip - base) * cos(r)
            row.append(point((x, z, width * sin(r)), 0, 0.38 + 0.35 * cos(r)))
        rows.append(row)
    surface(rows, True)

    def feather(a, b, width, value, style, curve=0.012):
        rows = []
        for t in np.linspace(0, 1, 10):
            w = width * (0.18 + sin(t**1.38 * pi) ** 0.51 * 0.82) * (1.0 - 0.15 * t)
            axis = np.subtract(b, a)
            ort = np.cross(np.array([0.0, 1.0, 0.0]), axis)
            ort = ort / np.linalg.norm(ort)
            row = []
            for h in [-1.0, -0.52, -0.08, 0.0, 0.12, 0.62, 1.0]:
                x, y, z = a + t * axis + h * w * ort
                x += curve * sin(pi * t)
                y += 0.0075 * (1 - h * h) + 0.014 * sin(pi * t)
                row.append(
                    point(
                        (x, y, z), style, value * (1 - 0.31 * abs(h)) + 0.085 * (h == 0)
                    )
                )
            rows.append(row)
        surface(rows)

    for t in np.linspace(-1, 1, 13):
        feather(
            (-0.17, -0.006, t * 0.024),
            (-0.564 + 0.054 * t * t, -0.04 + 0.016 * t * t, t * 0.14),
            0.031,
            0.92,
            0,
        )
    for sign in (-1, 1):
        rows = []
        for x1, x2, y, z in [
            (-0.2, 0.14, 0.021, 0.02),
            (-0.15, 0.16, 0.052, 0.24),
            (-0.149, 0.158, 0.049, 0.447),
            (-0.21, 0.092, 0.038, 0.645),
            (-0.174, 0.034, 0.030, 0.806),
            (-0.124, -0.035, 0.011, 0.871),
        ]:
            row = []
            for t in np.linspace(0, 1, 11):
                row.append(
                    point(
                        (x1 + (x2 - x1) * t, y + 0.025 * sin(pi * t), sign * z),
                        1,
                        0.4 + 0.12 * t,
                    )
                )
            rows.append(row)
        surface(rows)
        tips = [
            (-0.32, 0.614),
            (-0.328, 0.673),
            (-0.320, 0.75),
            (-0.296, 0.846),
            (-0.246, 0.926),
            (-0.181, 0.993),
            (-0.105, 1.022),
            (-0.036, 0.998),
            (0.031, 0.957),
            (0.112, 0.869),
            (0.154, 0.782),
        ]
        for j, (x, z) in enumerate(tips):
            t = j / (len(tips) - 1)
            feather(
                (-0.074 + t * 0.203, 0.026, sign * (0.33 + 0.18 * t)),
                (x, 0.019 - 0.032 * t, sign * z),
                0.053 - 0.018 * t,
                0.55 + 0.17 * t,
                1,
                -0.016,
            )
        for j in range(12):
            t = j / 11
            feather(
                (0.062, 0.020, sign * (0.045 + 0.417 * t)),
                (
                    -0.191 - 0.143 * t - 0.025 * sin(pi * t),
                    0.006,
                    sign * (0.097 + 0.483 * t),
                ),
                0.045,
                0.6 + 0.07 * cos(j),
                1,
                0.017,
            )
        for layer in range(3):
            for j in range(20):
                t = (j + 0.2 * layer) / 20
                feather(
                    (0.135, 0.039, sign * (0.035 + 0.555 * t)),
                    (
                        -0.12 + 0.047 * layer - 0.069 * t,
                        0.056 + 0.005 * layer,
                        sign * (0.115 + 0.569 * t),
                    ),
                    0.033,
                    0.38 + 0.14 * layer + 0.11 * cos(4.1 * j),
                    1,
                    0.006,
                )
    return np.array(vertices, "f"), np.array(faces, "i")
