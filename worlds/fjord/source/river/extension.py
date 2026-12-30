from functools import lru_cache

import numpy as np
from feathers import DRAFTS, fingers, secondaries, unit, wrist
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
    if side and j < 10:
        vane = fingers(vane[None].copy(), np.array([j]), side)[0]
    elif side:
        vane = secondaries(vane[None], side)[0]
    else:
        vane = vane.copy()
        vane[:, :, 0] -= 0.049 * grid[:, None]
        vane[:, :, 1] *= 1 + 0.042 * grid[:, None]
    surface = RegularGridInterpolator((grid, WIDTHS), vane)
    breadth = (-side if side else 1) * q
    return surface((t, breadth))


def shape_sheet(surface):
    du, dv = np.gradient(surface, axis=(0, 1))
    return unit(np.cross(du, dv))


def coverts(side, group, f, t, q, width):
    sign = 1
    if not side:
        root = np.array([-0.062, 0.027 * f, 0.004])
        tip = np.array([-0.326 + 0.051 * f * f, 0.119 * f, 0.01])
    else:
        u = np.clip(f, 0, 1)
        sign = -1 if group in {0, 2, 4, 6, 8} else 1
        arm = flight_arm(side)
        y = 0.038 + u * 0.472
        stations = np.abs(arm[:, 0, 1])
        front = np.interp(y, stations, arm[:, 0, 0])
        ridge = np.interp(y, stations, arm[:, 0, 2])
        phase = np.sin(41 * f + group * 3.07 + side)
        if group < 4:
            row = group // 2
            y += 0.009 * row
            root = [front - 0.079 + row * 0.034, y * side, ridge + 0.013 * sign]
            tip = [
                -0.156 - 0.089 * np.sin(np.pi * u * 0.91) + row * 0.074 + 0.012 * phase,
                (0.061 + 0.544 * u + 0.027 * np.sin(2.84 * u)) * side,
                ridge + sign * (0.03 + 0.006 * row + 0.002 * phase),
            ]
            width *= 1.17
        elif group < 8:
            row = (group - 4) // 2
            root = [front - 0.043 + row * 0.023, y * side, ridge + 0.019 * sign]
            tip = [
                front - 0.19 + 0.063 * row + 0.009 * phase,
                (y + 0.013 + 0.071 * u) * side,
                ridge + sign * (0.033 + 0.004 * row + 0.002 * phase),
            ]
            width *= 1.15
        else:
            root = [front - 0.008, (y - 0.005) * side, ridge + 0.007 * sign]
            tip = [
                front - 0.074 - 0.012 * phase,
                (y + 0.046 + 0.01 * phase) * side,
                ridge + sign * (0.037 + 0.0027 * phase),
            ]
            width *= 1.16
        root, tip = map(np.array, (root, tip))
    sweep = tip - root
    cross = unit(np.cross([0.0, 0.0, 1.0], sweep))
    face = width * q * (0.017 + 0.983 * np.sin(np.pi * t**1.2) ** 0.37)
    camber = width * (0.263 * np.sin(np.pi * t) - 0.088 * q * q)
    return (
        root
        + t[..., None] * sweep
        + face[..., None] * cross
        + camber[..., None] * np.array([0.0, 0.0, sign])
    )


def flight_arm(side):
    points, _ = span(side)
    return wrist(points[:1200].reshape(30, 40, 3))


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
