import sys
from pathlib import Path

import numpy as np
from extension import folded_target, span
from scipy.interpolate import RegularGridInterpolator

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from anatomy import bill_sections, shape
from path import build_order
from shape import C


def volume(rng, n, beak=False):
    raw = rng.uniform(0.323 if beak else -0.286, 0.485 if beak else 0.357, 4 * n)
    if beak:
        crown, line, jaw, radius = bill_sections(raw).T
    else:
        crown, jaw, radius = shape(raw)
    weight = np.maximum(0, crown - jaw) ** 0.712
    if not beak:
        weight *= 1 + 0.39 * np.clip((raw - 0.173) * 6, 0, 1)
    pick = rng.choice(len(raw), n, replace=False, p=weight / weight.sum())
    x = raw[pick]
    a = rng.uniform(0, 2 * np.pi, n)
    r = rng.random(n) ** 0.37
    sine = r * np.sin(a)
    y = radius[pick] * r * np.cos(a)
    u = 0.5 + 0.5 * sine
    top, bottom = crown[pick], jaw[pick]
    if beak:
        z = bottom + (top - bottom) * u
        z += 0.0036 * np.tanh((z - line[pick]) * 731)
    else:
        z = bottom + (top - bottom) * u
    return np.column_stack([x, z, y, np.full(n, 0.113 if beak else 0)])


def fan(rng, n):
    parts = []
    for index, ids in enumerate(np.array_split(np.arange(n), 12)):
        t = rng.uniform(0.226, 1, len(ids))
        q = rng.uniform(-0.88, 0.88, len(ids))
        p = folded_target(0, index, t, q)
        p[:, 2] += rng.normal(0, 0.005, len(ids))
        parts.append(p)
    a = np.vstack(parts)
    return np.column_stack([a[:, [0, 2, 1]], np.full(n, 0.297)])


def arm(rng, side, n):
    points, _ = span(side)
    shape = points[:1200].reshape(30, 40, 3)
    loft = RegularGridInterpolator(
        (np.linspace(0, 1, 30), np.linspace(0, 1, 40)), shape
    )
    size = int(n * 0.336)
    v = rng.uniform(0, 0.944, size)
    p = loft((v, rng.uniform(0, 1, size)))
    p[:, 2] += rng.normal(0, 0.011, size)
    parts = [np.column_stack([p[:, [0, 2, 1]], np.full(size, 0.584)])]
    weights = np.array(
        [0.57, 0.78, 1.0, 1.22, 1.41, 1.44, 1.37, 1.08, 0.76, 0.41] + [0.53] * 13
    )
    numbers = rng.multinomial(n - size, weights / weights.sum())
    for j, count in enumerate(numbers):
        t = rng.uniform(0.031, 0.999, count) ** 0.727
        hand = j < 10
        spread = 1 - 0.48 * np.clip((t - 0.48) * 2.64, 0, 1) if hand else 1
        q = rng.uniform(-1.0, 1.0, count) * spread
        p = folded_target(side, j, t, q)
        p[:, 2] += rng.normal(0, 0.008, count)
        k = 0.791 + 0.027 * j if hand else 0.682
        parts.append(np.column_stack([p[:, [0, 2, 1]], np.full(count, k)]))
    return np.vstack(parts)


def landmark():
    rng = np.random.default_rng(354192)
    atlas = np.concatenate(
        [
            volume(rng, 11340),
            volume(rng, 1320, True),
            fan(rng, 2810),
            arm(rng, -1, 11700),
            arm(rng, 1, 11000),
        ]
    )
    assert atlas.shape == (len(C), 4)
    assert np.isfinite(atlas).all()
    return atlas[build_order(C, atlas[:, :3])]
