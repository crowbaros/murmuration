import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from anatomy import bill_point, ease, face_width, skin
from path import build_order
from sections import eye_height, eye_tilt, eye_width, eye_x, eye_z
from shape import C


def feathers(rng, n):
    x = rng.uniform(0.135, 0.353, n)
    a = rng.uniform(-np.pi, np.pi, n)
    p = skin(x, a)
    centre = 0.5 * (skin(x, np.zeros(n)) + skin(x, np.full(n, np.pi)))
    density = rng.random(n) ** 0.226
    p = centre + (p - centre) * density[:, None]
    outer = 1 - ease(0.139, 0.201, x)
    p[:, 0] -= outer * rng.uniform(-0.027, 0.023, n)
    p[:, 2] -= 0.011 * outer
    tone = np.cos(a) * 0.042 + 0.054 * density + 0.035 * outer
    return np.column_stack([p, tone])


def ruff(rng, n, side):
    groups = 69
    k = rng.integers(groups, size=n)
    y = rng.uniform(0.028, 0.091, groups)[k]
    x = rng.uniform(0.196, 0.297, groups)[k]
    t = rng.uniform(0, 1, n) ** 1.27
    z = rng.uniform(-0.003, 0.061, groups)[k]
    distance = t * rng.uniform(0.069, 0.149, groups)[k]
    y = 0.49 * (y + face_width(x, z)) + distance * (0.464 + 0.182 * np.sin(0.78 * k))
    x -= distance * 0.686
    z -= distance * (0.884 + 0.25 * t)
    y -= 0.011 * t * t
    p = np.column_stack([x, side * y, z])
    p += (
        rng.normal(size=(n, 3))
        * np.array([0.007, 0.0029, 0.005])
        * (1 + 0.41 * t[:, None])
    )
    return np.column_stack([p, 0.21 + 0.012 * np.sin(k)])


def mandible(rng, n, upper):
    x = 0.313 + 0.1726 * rng.random(n) ** 1.195
    a = rng.uniform(-np.pi / 2, np.pi / 2, n)
    p = bill_point(x, a, upper)
    p += rng.normal(size=(n, 3)) * np.array([0.0011, 0.0013, 0.00129])
    ridge = (np.cos(a) ** 5) * 0.136
    return np.column_stack([p, 0.366 + ridge if upper else np.full(n, 0.293)])


def brow(rng, n, side):
    u = rng.uniform(0, 1, n)
    x = eye_x + 0.038 - 0.08 * u
    z = eye_z - 0.0025 + 0.024 * u - 0.0095 * u * u
    z += rng.normal(0, 0.0037, n)
    y = face_width(x, z) + rng.uniform(-0.005, 0.004, n)
    return np.column_stack([x, side * y, z, -0.31 + 0.08 * u])


def orbit(rng, n, side):
    a = rng.uniform(-np.pi, np.pi, n)
    f = rng.uniform(0, 1, n)
    r = np.where(f < 0.63, np.sqrt(f / 0.63), 1.108 + 0.163 * (f - 0.63) / 0.37)
    c, s = r * np.cos(a), r * np.sin(a)
    x = eye_x + eye_width * c
    z = eye_z + eye_height * s + eye_tilt * c
    y = face_width(x, z, False) + 0.00317 - 0.00432 * r * r
    socket = 0.792 + 0.081 * (0.62 * s + 0.39 * c)
    marks = np.where(r > 1, socket, 0.613)
    return np.column_stack([x, side * y, z, marks])


def visage():
    rng = np.random.default_rng(685117)
    samples = [
        feathers(rng, 18970),
        mandible(rng, 4940, True),
        mandible(rng, 1740, False),
    ]
    for side in [-1, 1]:
        samples.extend(
            [orbit(rng, 820, side), brow(rng, 1060, side), ruff(rng, 4380, side)]
        )
    profile = np.vstack(samples)
    profile[:, 0] -= eye_x
    profile[:, 2] -= eye_z
    assert profile.shape == (len(C), 4) and np.isfinite(profile).all()
    guide = profile[:, [1, 2, 0]] * np.array([5.8, 3.2, -3.5])
    guide[:, 1] -= profile[:, 0] * 1.8
    return profile[build_order(C, guide)]
