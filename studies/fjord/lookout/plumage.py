import math
from pathlib import Path

import numpy as np

from choreography import ease

POINT = np.dtype(
    [
        ("where", "<i2", 3),
        ("type", "<i2"),
        ("normal", "i1", 3),
        ("tone", "i1"),
        ("attribute", "<i2", 2),
        ("flex", "i1", 3),
        ("along", "i1"),
        ("spread", "i1", 3),
        ("across", "i1"),
    ]
)

SIZE = 54.5
TITLES = ("Mantle", "Flights", "Bill", "Eye", "Orbit", "Legs", "Ice", "Stone")
SURFACES = np.array(
    [
        0,
        0,
        0,
        0,
        0,
        3,
        3,
        4,
        4,
        0,
        4,
        2,
        2,
        2,
        2,
        2,
        0,
        5,
        1,
        1,
        1,
        6,
        6,
        1,
        1,
        1,
        7,
        5,
        5,
        5,
    ]
)
BONES = {
    "Anchor": (np.array([0, 0, 0]), None),
    "Poise": (np.array([0.012, 0, 0.052]), "Anchor"),
    "Gaze": (np.array([0.107, 0, 0.47]), "Poise"),
    "Fan": (np.array([-0.111, 0, 0.169]), "Poise"),
    "Near": (np.array([0.086, -0.08, 0.387]), "Poise"),
    "Far": (np.array([0.086, 0.08, 0.387]), "Poise"),
}


def tangent_charts(points, faces):
    a, b, c = points[faces].transpose(1, 0, 2)
    x = b - a
    length = np.linalg.norm(x, axis=1)
    good = length > 1e-4
    x = x / np.maximum(length[:, None], 1e-4)
    long = np.einsum("ij,ij->i", c - a, x)
    high = np.linalg.norm(np.cross(x, c - a), axis=1)
    scale = np.maximum.reduce((length, high, abs(long)))
    good &= high > np.maximum(1e-4, scale * 1e-5)
    uv = np.zeros((good.sum(), 3, 2))
    uv[:, 1, 0] = length[good] / scale[good]
    uv[:, 2, 0] = long[good] / scale[good]
    uv[:, 2, 1] = high[good] / scale[good]
    return good, uv


def orbit(position, normal):
    x = position[:, 0] - 11.402
    z = position[:, 2] - 32.867 + 0.16 * x - 0.451
    mask = (abs(x) < 4) & (abs(z) < 3)
    u = (x[mask] - 0.31) / 0.915
    w = z[mask] / 0.435
    drop = 0.139 * np.exp(-u * u - w * w)
    position[mask, 2] -= drop
    dz = 2 * drop * w / 0.435
    dx = 2 * drop * u / 0.915 + 0.16 * dz
    normal[mask, 2] /= 1 + dz
    normal[mask, 0] -= dx * normal[mask, 2]
    normal[mask] /= np.maximum(
        np.linalg.norm(normal[mask], axis=1, keepdims=True), 1e-7
    )


def read_mesh(root, name):
    if name not in {"roost", "ledge"}:
        raise ValueError(name)
    path = Path(root) / f"{name}.bin"
    count, indices = map(int, np.fromfile(path, "<u4", count=2))
    if (
        indices % 3
        or not count
        or not indices
        or path.stat().st_size != 8 + count * POINT.itemsize + indices * 4
    ):
        raise ValueError(name)
    points = np.fromfile(path, POINT, count=count, offset=8)
    faces = np.fromfile(path, "<u4", offset=8 + count * POINT.itemsize).reshape(-1, 3)
    shade = path.with_suffix(".ao")
    if shade.stat().st_size != 2 * count:
        raise ValueError(name)
    exposure = np.fromfile(shade, "u1").reshape(count, 2) / 63
    if faces.max() >= count or exposure.max() > 1:
        raise ValueError(name)
    position = points["where"].astype(float) * (SIZE / 28000)
    normal = points["normal"].astype(float)
    normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1)
    kind = points["type"] % 32
    part = points["type"] // 1024
    if name == "ledge":
        if np.any((kind != 26) | (part != 5)):
            raise ValueError("Expected ledge")
    elif np.any((kind == 26) | ~np.isin(part, [0, 2, 3, 4])):
        raise ValueError("Expected roost")
    if kind.max() >= len(SURFACES) or np.any(np.ptp(kind[faces], axis=1)):
        raise ValueError("Unexpected surface")
    if name == "roost":
        orbit(position, normal)
    folded = (part == 3) & np.isin(kind, [18, 20, 21, 23, 24])
    normal[folded & (position[:, 1] < 0)] *= -1
    a, b, c = position[faces].transpose(1, 0, 2)
    cross = np.cross(b - a, c - a)
    reverse = np.einsum("ij,ij->i", cross, normal[faces].sum(1)) < 0
    faces[reverse] = faces[reverse, ::-1]
    faces = faces[np.einsum("ij,ij->i", cross, cross) > 1.0e-16]
    if not faces.size:
        raise ValueError("Empty surface")
    materials = SURFACES[kind[faces[:, 0]]]
    uv = points["attribute"] / 16384
    paint = np.column_stack(
        [
            points["tone"] / 127,
            points["along"] / 127,
            0.5 + 0.5 * points["across"] / 127,
            exposure[:, 0],
        ]
    )
    finish = np.column_stack([kind, exposure[:, 1]])
    return position, faces, normal, materials, uv, finish, paint, points


def weights(points):
    part = points["type"] // 1024
    spine, neck = np.clip(points["flex"][:, [1, 0]].T / 127, 0, 1)
    near = points["where"][:, 1] < 0
    tail = part == 2
    wing = part == 3
    neck = np.where(part == 0, neck, 0)
    return {
        "Anchor": 1 - spine,
        "Poise": spine * (1 - neck) * (~(tail | wing)),
        "Gaze": spine * neck,
        "Fan": spine * tail,
        "Near": spine * wing * near,
        "Far": spine * wing * ~near,
    }


def pose(t):
    breathe = math.sin(t * 2.93 + 0.62 * math.sin(t * 0.817)) * 0.73 + 0.23 * math.sin(
        4.9 * t - 0.17
    )
    tip = ease(t, 0.87, 1.22) - ease(t, 2.54, 2.97)
    turn = ease(t, 3.06, 3.55) - ease(t, 8.42, 8.88)
    look = ease(t, 4.82, 5.07) - ease(t, 7.13, 7.42)
    press = ease(t, 6.08, 6.49) - ease(t, 7.65, 8.62)
    easeback = ease(t, 9.41, 10.08)
    neck = 1.3 * math.sin(0.84 * t + 0.6) + 0.35 * breathe
    tail = math.sin(t * 1.68 + 0.57)
    wing = ease(t, 8.98, 9.34) - ease(t, 9.37, 9.93)
    return {
        "Poise": (
            (0, 1.05 * turn + 0.21 * breathe - 0.74 * easeback, 0),
            (0, 0, 0.091 * breathe - 0.12 * turn),
        ),
        "Gaze": (
            (
                -0.6 + 4 * tip - 2.1 * turn - 4.3 * look,
                3.1 + neck - 3.8 * tip + 2.74 * turn + 2.36 * press - 2.5 * easeback,
                -6.5
                - 4.67 * tip
                - 29.3 * turn
                - 12.6 * look
                + 2.03 * press
                + 7.63 * easeback
                + 0.94 * math.sin(1.39 * t),
            ),
            (0.118 * turn + 0.079 * press, 0, 0.31 * tip - 0.29 * turn - 0.17 * press),
        ),
        "Fan": (
            (
                0,
                math.degrees(0.372) - 1.1 * turn + 1.29 * wing + 0.53 * tail,
                1.1 * turn + 0.19 * tail,
            ),
            (0, 0, 0),
        ),
        "Near": (
            (0.48 * wing, 0.18 * breathe + 2.18 * wing, 0.45 * wing),
            (0, -0.086 * breathe - 0.431 * wing, 0.09 * wing),
        ),
        "Far": (
            (-0.19 * wing, 0.14 * breathe + 0.65 * wing, 0),
            (0, 0.068 * breathe + 0.121 * wing, 0.057 * wing),
        ),
    }
