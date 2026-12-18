from math import pi

import numpy as np
from scipy.interpolate import PchipInterpolator

rng = np.random.default_rng(76195)


def smooth(a, b, x):
    r = np.clip((x - a) / (b - a), 0, 1)
    return r * r * (3 - 2 * r)


def uniform(a, b, n):
    return rng.uniform(a, b, n)


def normal(n):
    return rng.normal(0, 1, n)


def blob(n, center, radii, tilt):
    b = rng.normal(0, 1, (n, 3))
    b = b / np.linalg.norm(b, axis=1)[:, None] * uniform(0, 1, n)[:, None] ** 0.41
    b = b * np.array(radii)
    b[:, 1] += b[:, 0] * tilt
    return b + np.array(center)


def make():
    chest = blob(7200, (0.024, 0, 0), (0.268, 0.091, 0.106), 0.105)
    chest[:, 1] -= 0.011 * np.cos((chest[:, 0] - 0.165) * 12)
    neck = blob(1950, (0.200, 0.043, 0), (0.126, 0.086, 0.080), 0.32)
    crown = blob(2500, (0.289, 0.084, 0), (0.104, 0.086, 0.077), 0.10)
    fore = blob(1040, (0.36, 0.10, 0), (0.069, 0.049, 0.042), -0.035)
    bill = uniform(0, 1, 1450) ** 1.47
    beak = np.stack(
        [
            0.364 + 0.169 * bill,
            0.087
            + 0.012 * bill
            - 0.043 * bill**3
            + uniform(-0.034, 0.043, len(bill)) * (1 - bill) ** 0.65,
            uniform(-0.016, 0.016, len(bill)) * (1 - bill),
        ],
        axis=1,
    )
    tail = uniform(0, 1, 4030)
    fan = uniform(-1, 1, len(tail))
    vane = np.rint(fan * 6) / 6
    tip = 0.410 - 0.052 * fan**2 - 0.015 * (fan - vane) ** 2 * 144
    fan = fan * (1 - tail * 0.75) + vane * tail * 0.75
    tailshape = np.stack(
        [
            -0.131 - tail * tip,
            0.003
            - 0.038 * tail
            + 0.024 * tail**1.5
            + normal(len(tail)) * (0.019 - 0.016 * tail)
            + 0.088 * tail * fan,
            0.113 * (0.54 + 0.89 * tail) * fan,
        ],
        axis=1,
    )
    trunk = np.vstack([chest, neck, crown, fore, beak, tailshape])
    parts = []
    for side, n in ((-1, 10400), (1, 9600)):
        span = uniform(0, 1, n)
        w = uniform(-1, 1, n)
        s = span**1.06
        wj = np.rint(w * 3) / 3
        tip = (
            0.883
            + 0.131 * np.sqrt(1 - (wj * 0.97) ** 2)
            - 0.045 * wj**2
            - 0.043 * wj
            - 0.009 * normal(n)
        )
        s = s * (1 - smooth(0.5, 0.85, s) * (1 - tip))
        w = w * (1 - 0.8 * smooth(0.53, 0.9, s)) + wj * (0.8 * smooth(0.53, 0.9, s))
        xi = PchipInterpolator(
            [0, 0.21, 0.42, 0.55, 0.75, 0.90, 1],
            [0.003, -0.012, 0.021, 0.023, -0.054, -0.192, -0.280],
        )(s)
        chord = PchipInterpolator(
            [0, 0.145, 0.40, 0.57, 0.73, 0.94, 1],
            [0.14, 0.199, 0.186, 0.145, 0.180, 0.220, 0.18],
        )(s)
        xi += w * chord
        yi = 0.034 + normal(n) * (0.019 - 0.011 * s) + 0.017 * (1 - w * w)
        zi = side * (0.035 + 0.91 * s)
        parts.append(np.stack([xi, yi, zi], axis=1))
    wing = np.vstack(parts)
    intact = np.vstack([trunk, wing])
    return intact, len(trunk)


C, start = make()
N = len(C)


def wingpose(t):
    p = C.copy()
    f = p[start:]
    s = abs(f[:, 2])
    side = np.sign(f[:, 2])
    a = (t - 14.35) - 1.4 * s
    angle = 0.355 * np.cos(a * 0.615) + 0.020 + 0.014 * side
    c = 0.017 * np.sin(2.25 * s * pi - 0.35) + 0.026 * np.sin(pi * s)
    f[:, 1] += (
        np.sin(angle) * s
        + c
        + 0.009 * s * side
        - 0.03 * s**2
        + side * 0.050 * s * s
        + 0.44 * (f[:, 0] + 0.20 * s) * s
    )
    f[:, 2] *= np.cos(angle)
    f[:, 0] += (
        0.057 * s * np.sin(a * 0.7)
        - 0.115 * s
        - 0.092 * side * s
        - 0.055 * side * s * s
    )
    p[:, 1] += 0.014 * np.sin((t - 14.4) * 0.84)
    yaw = 0.279 + (t - 14.5) * 0.014
    a = np.cos(yaw)
    b = np.sin(yaw)
    x, _y, z = p.T.copy()
    p[:, 0] = a * x + b * z
    p[:, 2] = -b * x + a * z
    p[:, 1] += x * 0.053
    return p * 177


def locate(t):
    return np.array([(t - 15) * 14.9 + 2, 22.5, 650 + (15 - t) * 5.9])


def project(pts):
    return np.array(
        [
            (pts[:, 0] * 2.85 / pts[:, 2] + 8 / 9) * 1080,
            (0.5 - pts[:, 1] * 2.85 / pts[:, 2]) * 1080,
        ]
    ).T
