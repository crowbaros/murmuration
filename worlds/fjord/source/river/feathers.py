import json
import struct
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
DRAFTS = ROOT / "drafts"
OUT = DRAFTS / "river"
OUT.mkdir(exist_ok=True)

FINISH = [
    "Down",
    "Contour",
    "Crown",
    "Hackles",
    "Brow",
    "Cornea",
    "Iris",
    "Waterline",
    "Orbital ring",
    "Lore",
    "Lid",
    "Keratin",
    "Gape",
    "Mandible",
    "Culmen edge",
    "Tomium",
    "Bristle",
    "Scutes",
    "Flight feather",
    "Quill",
    "Secondary",
    "Ice",
    "Ice quill",
    "Covert",
    "Lesser covert",
    "Tail",
]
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


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1.0e-9)


def ramp(x, lo, hi):
    f = np.clip((x - lo) / (hi - lo), 0, 1)
    return f * f * (3.0 - 2.0 * f)


def binding(name, cache, point, ids, code):
    if name == "Witness body":
        part = cache["part"][ids]
        head = list(cache["bones"]).index("Head")
        point["type"] = code + 1024 * (part == head).astype(int)
        return
    tail = name == "Rectrices"
    group = {"Rectrices": 2, "Right wing": 3, "Left wing": 4}[name]
    point["type"] = code + 1024 * group
    pos = cache["P"][ids]
    for v in cache["vanes"]:
        j, start, end = map(int, v[:3])
        keep = np.flatnonzero((ids >= start) & (ids < end))
        point["type"][keep] += 32 * (j + 1)
        a, b = v[3:6], v[6:9]
        line = pos[keep] - a
        delta = b - a
        f = np.clip(line @ delta / (delta @ delta), 0, 1)
        x, y, _z = line.T
        side = np.sign(b[1])
        spread = np.zeros_like(line)
        if tail:
            latitude = (j - 5.5) / 5.5
            angle = -0.253 * latitude
            bend = np.column_stack(
                [
                    x * (np.cos(angle) - 1) - y * np.sin(angle),
                    x * np.sin(angle) + y * (np.cos(angle) - 1),
                    -0.006 * latitude**2 * f,
                ]
            )
            spread = np.column_stack([0 * f, 0.012 * f**2, 0.022 * latitude * f**1.7])
        elif j < 10:
            f2 = f**2.25
            twist = ((x - f * delta[0]) + 0.18 * side * (y - f * delta[1])) * f
            bend = np.column_stack(
                [
                    -0.019 * f2,
                    -0.004 * side * f2,
                    (0.063 * f2 - 0.18 * twist) * (0.26 + 0.74 * ramp(j, 0.16, 5.0)),
                ]
            )
            angle = 0.194 * side * (4.35 - j) / 4.4
            spread = np.column_stack(
                [
                    (x * (np.cos(angle) - 1) - y * np.sin(angle)) * f,
                    (x * np.sin(angle) + y * (np.cos(angle) - 1)) * f,
                    -0.003 * (j - 4.5) * f2,
                ]
            )
        else:
            sag = f**2.17 * (0.021 + 0.0041 * np.sin(j * 1.62))
            bend = np.column_stack([sag * 0.16, side * sag * 0.12, sag])
        for k, v in [("flex", bend), ("spread", spread)]:
            assert abs(v).max() <= 0.1275
            point[k][keep] = np.rint(v * 1000)


def detail(name, material, h, w):
    if w == 2 and h <= 6:
        return 0, 0, 0.0
    if material in {"Flight feather", "Secondary", "Ice", "Tail"}:
        return min(h, 42), min(w, 9), 1.0
    if material in {"Quill", "Ice quill"}:
        return 0, 0, 0.0
    if material == "Lesser covert":
        return 6, 5, 0.165 if h == 7 else 0.196
    if material == "Down":
        return (103, 65, 1.0) if name == "Witness body" else (25, 23, 1.0)
    if material in {
        "Brow",
        "Hackles",
        "Crown",
        "Contour",
        "Lesser covert",
        "Covert",
        "Bristle",
    }:
        ratios = {
            "Brow": 0.56,
            "Hackles": 0.26,
            "Crown": 0.25,
            "Contour": 0.23,
            "Lesser covert": 0.32,
            "Covert": 0.77,
            "Bristle": 0.27,
        }
        if material in {"Covert", "Contour"} and (h > 10 or name != "Witness body"):
            return min(h, 9), min(5, w), 1.0
        return min(h, 4), min(3, w), ratios[material]
    if material in {"Keratin", "Mandible", "Tomium", "Culmen edge", "Gape"}:
        return min(h, 55), min(w, 27), 1.0
    return min(h, 25), min(w, 45), 1.0


def outlying(name, material, h, w):
    if material == "Down":
        return (36, 19, 1.0) if name == "Witness body" else (12, 13, 1.0)
    if material in {"Flight feather", "Secondary", "Ice", "Tail"} and w > 2:
        return 11, 5, 1.0
    if material in {"Keratin", "Mandible", "Gape"} and h > 20:
        return 23, min(w, 13), 1.0
    if material == "Covert" and h > 15:
        return 5, 3, 1.0
    if material in {"Cornea", "Iris", "Orbital ring", "Waterline", "Lore", "Lid"}:
        return min(h, 9), min(w, 15), 1.0
    if material == "Brow" and h > 6:
        return 3, 3, 0.076
    if material == "Covert" and h >= 14:
        return 5, 3, 0.54
    if material == "Crown" and h > 6:
        return 3, 3, 0.023
    return 0, 0, 0.0


def fingers(blades, rows, side):
    _, length, width, _ = blades.shape
    t = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, length))
    index = rows[:, None, None]
    along = t[None, :, None]
    rim = blades - blades[:, :, width // 2 : width // 2 + 1]
    finger = ramp(index, 1.6, 3.95) * (1 - ramp(index, 8.1, 9.98))
    notch = ramp(along, 0.323 + 0.048 * np.sin(index * 2.6), 0.606)
    emargination = 0.427 + 0.157 * (rim[:, :, :, 0] > 0)
    emargination -= 0.355 * ramp(along, 0.656, 0.968)
    blades -= rim * (notch * finger * emargination)[:, :, :, None]
    reach = np.array(
        [0.0, 0.003, 0.011, 0.034, 0.051, 0.058, 0.046, 0.039, 0.018, 0.004]
    )[index]
    blades[:, :, :, 1] += side * reach * along**1.61
    blades[:, :, :, 0] -= (
        finger * (0.033 + 0.008 * np.cos(index * 3.7)) * along**2.11
        + finger * 0.009 * along**6.18
    )
    blades[:, :, :, 1] -= side * 0.005 * finger * along**9.2
    blades[:, :, :, 2] += (
        finger * (0.023 + 0.012 * np.sin(1.7 * index + side)) * along**3
    )
    return blades


def secondaries(blades, side):
    _, rows, cols, _ = blades.shape
    along = 0.5 - 0.5 * np.cos(np.linspace(0.0, np.pi, rows))[None, :, None]
    spine = blades[:, :, cols // 2 : cols // 2 + 1]
    span = blades - spine
    outer = side * span[:, :, :, 1] > 0
    broad = ramp(along, 0.548, 0.944)
    width = np.where(outer, 0.633 + 0.348 * broad, 0.948 + 0.18 * broad)
    span[:, :, :, :2] *= width[:, :, :, None]
    span[:, :, :, 2] *= np.where(outer, 0.887, 1.0)
    return spine + span


def wrist(points):
    arm = points.copy()
    span = np.abs(arm[..., 1])
    tip = ramp(span, 0.444, 0.739)
    reach = arm[..., 1] * (1.0 - 0.193 * tip)
    for dim, target in [(0, 0.049), (2, 0.031)]:
        arm[..., dim] += tip * (target - arm[..., dim])
    arm[..., 1] = reach
    return arm


def grid_faces(count, h, w, reverse=False, offset=0):
    i = (
        np.arange(count * h * w, dtype=np.uint32)
        .reshape(count, h, w)[:, :-1, :-1]
        .ravel()
        + offset
    )
    tris = np.stack([i, i + 1, i + w + 1, i, i + w + 1, i + w], axis=-1).reshape(-1, 3)
    return tris[:, ::-1] if reverse else tris


def worn_tips(blades, seed, length):
    count, rows, cols, _ = blades.shape
    random = np.random.default_rng(1291 + seed)
    line = blades[:, :, cols // 2]
    axis = unit(line[:, -1] - line[:, 0])
    along = np.linspace(0, 1, rows)[None, :, None]
    across = np.linspace(-1, 1, cols)[None, None, :]
    wear = random.uniform(-0.58, 0.63, (count, 1, 1))
    wear = wear + 0.448 * across * np.sin(
        129 * seed + np.arange(count)[:, None, None] * 1.71
    )
    age = random.uniform(0.17, 1, (count, 1, 1))
    split = age * random.random((count, 1, cols)) ** 2.75
    split[:, :, cols // 2] = 0.0
    worn = ramp(along, 0.728, 0.979) * (0.527 * split + 0.63 * wear)
    worn += 0.47 * wear * ramp(along, 0.198, 0.864)
    blades -= length * worn[:, :, :, None] * axis[:, None, None, :]


def split_edges(vanes, rows, seed):
    rng = np.random.default_rng(4933 + seed)
    for blade in vanes:
        for edge, inside in ((0, 1), (-1, -2)):
            for i in (rng.integers(22, 28), rng.integers(30, 34), rng.integers(36, 40)):
                if rng.random() < 0.485:
                    continue
                a, b, c = rows[i - 1 : i + 2]
                lip = blade[b, edge].copy()
                cut = rng.uniform(0.42, 0.93)
                blade[b, edge] += (blade[b, inside] - lip) * cut
                blade[b, edge, 2] -= rng.uniform(-0.0003, 0.00095)
                blade[b, inside] += (blade[b, inside] - lip) * max(0.0, cut - 0.72)
                blade[a, edge] += rng.uniform(0.52, 0.79) * (lip - blade[a, edge])
                blade[c, edge] += rng.uniform(0.596, 0.844) * (lip - blade[c, edge])


def batches(name, rng, res):
    src = np.load(DRAFTS / (name + ".npz"))
    verts = src["P"]
    faces = src["F"]
    first = faces.min(axis=1)
    last = faces.max(axis=1)
    cut = np.r_[
        0, np.where(first[1:] > np.maximum.accumulate(last)[:-1])[0] + 1, len(faces)
    ]
    start = first[cut[:-1]]
    width = last[cut[:-1]] - start - 1
    height = np.diff(cut) // (width - 1) + 1
    assert np.all(np.diff(cut) % (width - 1) == 0)
    assert np.all(start[1:] == start[:-1] + height[:-1] * width[:-1])
    material = src["material"][cut[:-1]]
    rev = faces[cut[:-1], 0] != start
    groups = np.column_stack([material, height, width, rev])
    names = src["names"]
    positions = []
    index = []
    normals = []
    codes = []
    uv = []
    count = 0
    for group in np.unique(groups, axis=0):
        idx, h, w, reverse = group
        title = str(names[idx])
        n, m, rate = res(name, title, int(h), int(w))
        if rate == 0:
            continue
        chosen = np.flatnonzero((groups == group).all(axis=1))
        chosen = chosen[rng.random(len(chosen)) < rate]
        if not len(chosen):
            continue
        row = np.unique(np.rint(np.linspace(0, h - 1, n)).astype(int))
        col = np.unique(np.rint(np.linspace(0, w - 1, m)).astype(int))
        grid = (
            start[chosen, None, None]
            + np.arange(h)[None, :, None] * w
            + np.arange(w)[None, None, :]
        )
        v = verts[grid]
        if title == "Down" and name.endswith("wing"):
            v = wrist(v)
            verts[grid] = v
        if title == "Flight feather":
            order = np.searchsorted(src["vanes"][:, 1], start[chosen]).astype(int)
            assert np.array_equal(src["vanes"][order, 1], start[chosen])
            v = fingers(v, order, -1 if name == "Right wing" else 1)
            verts[grid] = v
        if title in ("Secondary", "Ice"):
            v = secondaries(v, -1 if name == "Right wing" else 1)
            verts[grid] = v
        if title == "Tail":
            along = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, h))
            v[:, :, :, 0] -= 0.049 * along[None, :, None]
            v[:, :, :, 1] *= 1 + 0.042 * along[None, :, None]
            verts[grid] = v
        if title in {"Flight feather", "Secondary", "Tail", "Ice"}:
            edge = {"Flight feather": 0.005, "Tail": 0.014}.get(title, 0.009)
            worn_tips(v, int(idx) * 31 + int(name == "Left wing"), edge)
            verts[grid] = v
        if title in {"Flight feather", "Secondary", "Tail", "Ice"} and n == 42:
            split_edges(v, row, int(idx) * 43 + int(name == "Left wing"))
            verts[grid] = v
        if title == "Lesser covert" and h == 7:
            mid = v[:, :, w // 2 : w // 2 + 1, :]
            rachis = mid.copy()
            tip = np.linspace(0.0, 1.0, h)[None, :, None, None]
            span = v - mid
            fan = 1.18 + 0.643 * tip**3
            v = rachis + span * fan
            v[:, 1:-1, :, 2] -= 0.00069 * (span[:, 1:-1, :, 1] / 0.007) ** 2
            v[:, :, 0, 2] -= 0.00032
            v[:, :, -1, 2] -= 0.00032
            v[:, -1] = 0.42 * v[:, -1] + 0.58 * v[:, -2]
            verts[grid] = v
        u, d = np.gradient(v, axis=(1, 2))
        normal = unit(np.cross(d, u))
        if reverse:
            normal *= -1
        xyz = grid[:, row][:, :, col]
        nor = normal[:, row][:, :, col, :]
        point = xyz.ravel()
        positions.append(point)
        normals.append(nor.reshape(-1, 3))
        codes.append(np.full(len(point), FINISH.index(title), np.int16))
        u, v = np.meshgrid(row / (h - 1), col / (w - 1), indexing="ij")
        uv.append(np.tile(np.column_stack([u.ravel(), v.ravel()]), [len(chosen), 1]))
        index.append(grid_faces(len(chosen), n, m, reverse, count))
        count += len(point)
    ids = np.concatenate(positions)
    uv = np.concatenate(uv)
    data = src["detail"][ids]
    a = np.zeros(len(ids), dtype=POINT)
    a["where"] = np.rint(verts[ids] * 28000)
    assert abs(verts[ids]).max() <= 1.16
    a["normal"] = np.rint(np.concatenate(normals) * 127)
    a["tone"] = np.rint(np.clip(data[:, 2], 0, 1) * 127)
    a["attribute"] = np.rint(np.clip(data[:, :2], -1.99, 1.99) * 16384)
    a["along"] = np.rint(uv[:, 0] * 127)
    a["across"] = np.rint((2 * uv[:, 1] - 1) * 127)
    binding(name, src, a, ids, np.concatenate(codes))
    return a, np.concatenate(index).astype("<u4")


def upper_back(x, y):
    centre = np.interp(
        x,
        [-0.331, -0.27, -0.19, -0.11, -0.059, 0.01, 0.087, 0.153, 0.222],
        [-0.009, 0.036, 0.062, 0.085, 0.103, 0.111, 0.118, 0.122, 0.1185],
    )
    shoulder = 0.108 - 0.031 * ramp(y, 0.054, 0.264) - 0.024 * ramp(-x, 0.041, 0.176)
    body = centre - (1.0 - ramp(-x, 0.125, 0.233)) * 0.277 * y * y
    edge = 0.041 * ramp(x, 0.1, 0.19) + 0.026 * ramp(-x, 0.116, 0.208)
    join = ramp(y, 0.008, 0.135)
    return body + (shoulder - body - edge) * join


def scapulars(side):
    layers = []
    rng = np.random.default_rng(33825 + side)
    for row in range(26):
        extent = 0.085 + 0.076 * np.sin(np.pi * (row + 0.37) / 26) ** 0.831
        for j in range(20):
            t = (j + rng.uniform(-0.34, 0.34) + 0.555) / 20
            y = t * extent
            u = (row + rng.uniform(-0.31, 0.33) + 0.49) / 26
            x = (
                0.201
                - 0.069 * ramp(y, 0.053, 0.155)
                - u * (0.386 - 0.109 * ramp(y, 0.02, 0.153))
            )
            direction = (0.29 + 0.067 * u) * ramp(y, 0.002, 0.135) + rng.uniform(
                -0.091, 0.124
            )
            size = rng.uniform(0.043, 0.091) * (0.951 + 0.279 * u)
            width = rng.uniform(0.0039, 0.00847)
            if row < 6:
                size *= 0.755
                width *= 0.749
            layers.append(
                [
                    x,
                    y,
                    size,
                    width,
                    direction,
                    rng.uniform(-1, 1),
                    rng.uniform(0.22, 0.77),
                ]
            )
    x, y, size, width, bend, draft, tone = np.array(layers).T[:, :, None, None]
    t = np.array([0.0, 0.26, 0.47, 0.661, 0.81, 0.939, 1.0])[None, :, None]
    q = np.array([-1.0, -0.517, 0.0, 0.517, 1.0])[None, None, :]
    arc = width * q * (0.012 + 0.988 * np.sin(np.pi * t**1.34) ** 0.59)
    a = x - t * size + bend * arc
    b = y + t * size * (bend + 0.058 * t * draft) + arc
    bridge = ramp(b, 0.009, 0.096)
    z = upper_back(a, np.abs(b)) - 0.0071 * (1.0 - t) ** 2
    z += 0.0031 * t**1.26 + 0.00174 * draft + 0.00063 * (1.0 - q * q)
    z += 0.00021 * np.sin(9.0 * t + 2.2 * q + draft * 12.1)
    z -= 0.0057 * ramp(-a, 0.122, 0.23) * (1.0 - bridge) + 0.014 * ramp(b, 0.147, 0.232)
    points = np.stack([a, side * b, z], axis=-1)
    return feather_grid(side, points, t, q, t * size, arc, tone, "Contour", side)


def feather_grid(side, points, t, q, length, arc, tone, material, sign):
    du, dv = np.gradient(points, axis=(1, 2))
    normal = unit(np.cross(dv, du)) * sign
    uv = np.stack(np.broadcast_arrays(length, arc), axis=-1)
    n, h, w, _ = points.shape
    data = np.zeros((n, h, w), dtype=POINT)
    data["type"] = 1024 * (3 if side < 0 else 4) + FINISH.index(material)
    data["where"] = np.rint(points * 28000)
    data["normal"] = np.rint(normal * 127)
    data["tone"] = np.rint(tone * 127)
    data["attribute"] = np.rint(uv * 16384)
    data["along"] = np.rint(t * 127)
    data["across"] = np.rint(q * 127)
    return data.ravel(), grid_faces(n, h, w, sign < 0)


def greater_coverts(side, face):
    rng = np.random.default_rng(2501 + 2 * side + face)
    path = DRAFTS / ("Right wing.npz" if side < 0 else "Left wing.npz")
    with np.load(path) as lib:
        atlas = lib["vanes"]
    j = atlas[:, 0]
    outer = j < 10
    u = np.clip(j / 9.0, 0.0, 1.0)
    s = np.clip((j - 10) / 12.0, 0.0, 1.0)
    base = atlas[:, 3:5].copy()
    blade = atlas[:, 6:8] - base
    primary = 0.434 - 0.091 * np.sin(np.pi * u) - 0.167 * ramp(u, 0.64, 0.972)
    secondary = 0.659 - 0.087 * ramp(s, 0.15, 0.85)
    ratio = np.where(outer, primary, secondary) + rng.uniform(-0.017, 0.018, len(j))
    root = base.copy()
    root[:, 0] += np.where(outer, 0.0, 0.035)
    root[:, 1] -= side * np.where(outer, 0.072, 0.013)
    end = base + blade * ratio[:, None]
    end[:, 0] += np.where(outer, 0.011 * np.sin(u * np.pi), -0.004)
    end[:, 1] += np.where(outer, 0.016 * side, 0)
    vector = end - root
    length = np.linalg.norm(vector, axis=-1)
    axis = unit(vector)
    cross = np.stack([axis[:, 1], -axis[:, 0]], axis=1) * side
    t = (0.5 - 0.5 * np.cos(np.linspace(0.0, np.pi, 19)))[None, :, None]
    q = np.array([-1.0, -0.802, -0.463, -0.124, 0.0, 0.124, 0.463, 0.802, 1.0])[
        None, None, :
    ]
    width = np.where(
        outer,
        0.033 + 0.007 * np.sin(np.pi * u) - 0.009 * ramp(u, 0.667, 0.98),
        0.033 - 0.004 * s,
    )
    envelope = 0.012 + 0.988 * np.sin(np.pi * t**1.356) ** 0.311
    shift = rng.uniform(-0.0039, 0.0047, (len(j), 1, 1))
    color = rng.uniform(0.36, 0.91, (len(j), 1, 1))
    face_width = width[:, None, None] * q * envelope * (1.0 + 0.144 * q)
    face_width *= 1.0 + 0.021 * np.sin(t * 73.0 + 2.0 * q + color * 51.0) * q * q
    bend = face_width + shift * np.sin(np.pi * t)
    xy = (
        root[:, None, None]
        + vector[:, None, None] * t[..., None]
        + cross[:, None, None] * bend[..., None]
    )
    height = np.where(outer, 0.0295, 0.023 + 0.004 * s)[:, None, None]
    ripple = 0.00167 * np.sin(t * 6.61 + q * 1.38 + color * 7.6)
    camber = (0.015 + 0.004 * np.sin(np.pi * t) - 0.0037 * q * q) * envelope
    camber = (
        camber + 0.00148 * np.exp(-16.0 * abs(q)) + 0.008 + 0.007 * (1.0 - t) + ripple
    )
    camber += 0.003 * outer[:, None, None] * (1.0 - t)
    if face < 0:
        camber += 0.0085 + 0.004 * (1.0 - t)
    z = (
        height
        + face * camber
        - 0.006
        * ramp(np.abs(xy[..., 1]), 0.427, 0.687)
        * ramp(xy[..., 0], 0.065, 0.151)
    )
    points = np.concatenate([xy, z[..., None]], axis=-1)
    return feather_grid(
        side,
        points,
        t,
        q,
        t * length[:, None, None],
        face_width,
        color,
        "Covert",
        side * face,
    )


def build(stem, res):
    rng = np.random.default_rng(74182)
    buffers = []
    triangles = []
    n = 0
    for part in ["Witness body", "Right wing", "Left wing", "Rectrices"]:
        a, f = batches(part, rng, res)
        print(part, len(a), len(f), flush=True)
        buffers.append(a)
        triangles.append(f + n)
        n += len(a)
    if res is detail:
        for side in (-1, 1):
            for patch, faces in (
                scapulars(side),
                greater_coverts(side, 1),
                greater_coverts(side, -1),
            ):
                buffers.append(patch)
                triangles.append(faces + n)
                n += len(patch)
    a = np.concatenate(buffers)
    f = np.concatenate(triangles)
    assert POINT.itemsize == 24 and f.max() == n - 1 and len(a) == n
    ice = a[(a["type"] % 32 == 21) | (a["type"] % 32 == 22)]
    assert len(ice) >= (300 if res is detail else 55)
    assert np.all(ice["type"] // 1024 == 3) and np.all((ice["type"] % 1024) // 32 == 18)
    with (OUT / (stem + ".bin")).open("wb") as stream:
        stream.write(struct.pack("<II", n, f.size))
        a.tofile(stream)
        f.tofile(stream)
    print("Witness", n, "vertices", len(f), "triangles")
    report = {
        "vertices": n,
        "triangles": len(f),
        "surfaces": FINISH,
        "feather_vertices": len(ice),
    }
    (OUT / (stem + ".json")).write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    build("witness", detail)
    build("outlier", outlying)
