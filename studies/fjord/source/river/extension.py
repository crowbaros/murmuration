from functools import lru_cache

import numpy as np
from feathers import DRAFTS, unit
from scipy.interpolate import RegularGridInterpolator

ATLAS = {-1: "Right wing", 0: "Rectrices", 1: "Left wing"}
WIDTHS = [-1.0, -0.855, -0.58, -0.22, -0.055, 0, 0.055, 0.22, 0.58, 0.855, 1.0]
AIRSTREAM = np.dtype([("to", "<i2", 3), ("normal", "i1", 3), ("tip", "i1")])


@lru_cache(maxsize=3)
def span(side):
    with np.load(DRAFTS / (ATLAS[side] + ".npz")) as data:
        return data["P"], data["vanes"]


def folded_target(side, number, t, q):
    points, atlas = span(side)
    j, start = map(int, atlas[number, :2])
    assert j == number
    length = 73 if not side else 118 if j < 10 else 80
    vane = points[start : start + length * 11].reshape(length, 11, 3)
    grid = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, length))
    surface = RegularGridInterpolator((grid, WIDTHS), vane)
    breadth = (-side if side else 1) * q
    return surface((t, breadth))


def shape_sheet(surface):
    du, dv = np.gradient(surface, axis=(0, 1))
    return unit(np.cross(du, dv))


def coverts(side, group, f, t, q, width):
    if not side:
        root = np.array([-0.062, 0.027 * f, 0.004])
        tip = np.array([-0.326 + 0.051 * f * f, 0.119 * f, 0.01])
    else:
        u = np.clip(f, 0, 1)
        z = 0.043 + min(group, 4) * 0.005
        if group < 4:
            w = group / 3
            y = 0.039 + u * (0.503 - 0.094 * w)
            root = [0.057 + 0.053 * w, y * side, z - 0.012]
            tip = [
                -0.121 - 0.15 * np.sin(np.pi * u * 0.82) + 0.131 * w,
                (0.071 + u * (0.528 - 0.061 * w)) * side,
                z,
            ]
        else:
            w = min(1.0, (group - 4) / 4.0)
            y = 0.064 + u * 0.419
            root = [0.128, y * side, z - 0.018]
            tip = [
                -0.063 + 0.102 * w - 0.037 * u,
                (y + 0.027 + 0.04 * u) * side,
                z + 0.007 * np.sin(3.0 * u),
            ]
        root, tip = map(np.array, (root, tip))
    sweep = tip - root
    cross = unit(np.cross([0.0, 0.0, 1.0], sweep))
    face = width * q * (0.017 + 0.983 * np.sin(np.pi * t**1.2) ** 0.37)
    camber = width * (0.263 * np.sin(np.pi * t) - 0.088 * q * q)
    return (
        root
        + t[..., None] * sweep
        + face[..., None] * cross
        + camber[..., None] * np.array([0.0, 0.0, 1.0])
    )


def flight_arm(side):
    points, _ = span(side)
    return points[:1200].reshape(30, 40, 3)


def save_deployment(target, poses, metadata):
    layers = []
    assert len(poses) == len(metadata)
    for (pos, norm), count in zip(poses, metadata, strict=True):
        p = pos.reshape(-1, 3)
        n = norm.reshape(-1, 3)
        assert len(p) == count and len(n) == count
        assert np.isfinite(n).all() and np.isfinite(p).all() and abs(p).max() < 1.17
        packed = np.zeros(count, dtype=AIRSTREAM)
        packed["to"] = np.rint(p * 28000)
        packed["normal"] = np.rint(np.clip(n, -1, 1) * 127)
        layers.append(packed)
    arr = np.concatenate(layers)
    assert arr.dtype.itemsize == 10
    arr.tofile(target)
