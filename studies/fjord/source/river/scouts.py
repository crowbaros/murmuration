import sys
from itertools import pairwise
from math import cos, pi, sin, tau
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sections import (
    body_sections,
    eye_height,
    eye_tilt,
    eye_width,
    eye_x,
    eye_z,
    jaw_sections,
)


def scout():
    vertices = []
    triangles = []

    def point(x, height, span, wing, light):
        vertices.append((x, height, span, wing, light))
        return len(vertices) - 1

    def surface(rows, closed=False):
        for a, b in pairwise(rows):
            for j in range(0 if closed else 1, len(a)):
                triangles.extend((a[j - 1], a[j], b[j], b[j], b[j - 1], a[j - 1]))
        if closed:
            for edge in (rows[0], rows[-1][::-1]):
                for j in range(2, len(edge)):
                    triangles.extend((edge[0], edge[j], edge[j - 1]))

    torso = []
    for index in (0, 1, 2, 3, 5, 6, 8, 11, 14, 16, 17, 18, 20):
        x, crown, breast, radius = np.multiply(body_sections[index], 0.001)
        row = []
        for j in range(12):
            angle = j * tau / 12
            h = cos(angle)
            lift = 0.5 * (crown + breast + h * (crown - breast))
            shine = 0.20 + 0.16 * h + 0.4 * max(0, h) ** 5
            row.append(point(x, lift, radius * sin(angle), 0, shine))
        torso.append(row)
    surface(torso, True)

    bill = []
    for index in (3, 5, 8, 10, 12, 14, 17):
        x, top, jaw, base, radius = np.multiply(jaw_sections[index], 0.001)
        row = []
        for j in range(8):
            angle = j * tau / 8
            height = cos(angle)
            z = jaw + height * (top - jaw if height > 0 else jaw - base)
            row.append(
                point(
                    x,
                    z,
                    radius * sin(angle),
                    0,
                    0.13 + 0.12 * height + 0.39 * max(0, height) ** 5,
                )
            )
        bill.append(row)
    surface(bill, True)

    profile = np.asarray(body_sections, float) * 0.001
    for side in (-1, 1):
        eye = []
        for scale, relief in (
            (1.53, 0.001),
            (1.05, 0.003),
            (0.76, 0.004),
            (0.33, 0.005),
        ):
            rim = []
            for j in range(10):
                angle = j * tau / 10
                x = eye_x + scale * eye_width * sin(angle)
                y = eye_z + scale * (
                    eye_height * cos(angle) * 0.94 - eye_tilt * sin(angle) * 1.7
                )
                top, base, radius = (
                    np.interp(x, profile[:, 0], line) for line in profile.T[1:]
                )
                h = (2 * y - top - base) / (top - base)
                z = radius * (1 - h * h) ** 0.5 + relief
                shade = 0.04
                if scale > 1.0:
                    shade += 0.49 * max(0.0, cos(angle)) ** 2
                if scale < 0.5 and j in (0, 1):
                    shade = 0.81
                rim.append(point(x, y, side * z, 0, shade))
            eye.append(rim)
        surface(eye, True)

    tail = []
    for j in range(25):
        t = (j - 12) / 12
        ridge = j % 2
        tip = -0.563 + 0.068 * t * t + 0.012 * (1 - ridge)
        height = -0.015 + 0.037 * t * t + 0.004 * ridge
        tail.append(
            [
                point(-0.19, 0.018, 0.055 * t, -1, 0.19),
                point(tip, height, 0.147 * t, -1, 0.26 + 0.17 * ridge),
            ]
        )
    surface(tail)
    sections = [
        (0.012, -0.159, 0.122, 0.035, 0.042),
        (0.098, -0.194, 0.138, 0.052, 0.040),
        (0.185, -0.227, 0.134, 0.058, 0.033),
        (0.259, -0.249, 0.133, 0.061, 0.031),
        (0.365, -0.268, 0.167, 0.063, 0.028),
        (0.462, -0.269, 0.189, 0.056, 0.024),
        (0.519, -0.261, 0.199, 0.052, 0.022),
        (0.587, -0.223, 0.189, 0.047, 0.020),
        (0.649, -0.155, 0.162, 0.037, 0.015),
        (0.718, -0.111, 0.108, 0.025, 0.010),
        (0.778, -0.074, 0.033, 0.014, 0.006),
    ]
    for side in (-1, 1):
        coverts = []
        for span, edge, leading, lift, depth in sections:
            z = side * span
            chord = leading - edge
            coverts.append(
                [
                    point(edge, lift - 0.035, z, 1, 0.28),
                    point(edge + chord * 0.61, lift + depth * 0.73, z, 1, 0.44),
                    point(edge + chord * 0.86, lift + depth, z, 1, 0.66),
                    point(leading, lift, z, 1, 0.54),
                    point(edge + chord * 0.76, lift - depth, z, 1, 0.11),
                ]
            )
        surface(coverts, True)

        fans = []
        for k in range(21):
            u = k / 20
            z = 0.078 + 0.482 * u
            edge = -0.201 - 0.136 * sin(u * 1.80) + 0.028 * (1 - u) ** 3
            t = k % 2
            h = 0.012 + 0.009 * sin(pi * u) - 0.018 * u
            fans.append(
                [
                    point(edge + 0.20, h + 0.033, side * (0.092 + 0.462 * u), 1, 0.29),
                    point(
                        edge + 0.009 * (1 - t),
                        h + t * 0.004,
                        side * z,
                        1,
                        0.22 + 0.22 * t,
                    ),
                ]
            )
        surface(fans)

        for j, (x, z) in enumerate(
            [
                (-0.333, 0.669),
                (-0.311, 0.764),
                (-0.259, 0.865),
                (-0.184, 0.951),
                (-0.098, 1.001),
                (-0.022, 1.024),
                (0.045, 0.986),
                (0.097, 0.917),
                (0.130, 0.814),
            ]
        ):
            root = -0.237 + j * 0.047
            finger = []
            for t, width in [
                (0.0, 0.044),
                (0.54, 0.053),
                (0.806, 0.042),
                (0.929, 0.03),
                (0.983, 0.017),
                (1.0, 0.004),
            ]:
                f = j / 8
                mid = root + (x - root) * t + (0.027 * f - 0.029) * sin(t * pi)
                span = side * (0.452 + (z - 0.452) * t)
                h = 0.031 + 0.017 * sin(pi * t) - (0.048 - 0.028 * f) * t * t
                finger.append(
                    [
                        point(mid - width, h - width * 0.22, span, 1, 0.18),
                        point(
                            mid + width * 0.23,
                            h + width * 0.36,
                            span,
                            1,
                            0.39 + 0.1 * (j % 2),
                        ),
                        point(mid + width, h + width * 0.24, span, 1, 0.29),
                    ]
                )
            surface(finger)
    return np.array(vertices, "<f4"), np.array(triangles, "<u2")
