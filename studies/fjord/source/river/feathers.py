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
    if material == "Cornea":
        return 8, 13, 1.0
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
    finger = ramp(index, 1.9, 4.2) * (1 - ramp(index, 8.1, 9.9))
    notch = ramp(along, 0.46 + 0.05 * np.sin(index * 2.6), 0.72)
    emargination = 0.239 + 0.121 * (rim[:, :, :, 0] > 0)
    emargination -= 0.194 * ramp(along, 0.816, 0.996)
    blades -= rim * (notch * finger * emargination)[:, :, :, None]
    reach = np.array(
        [0.0, 0.003, 0.011, 0.034, 0.051, 0.058, 0.046, 0.039, 0.018, 0.004]
    )[index]
    blades[:, :, :, 1] += side * reach * along**1.61
    blades[:, :, :, 0] -= (
        finger * (0.031 + 0.012 * np.cos(index * 3.7)) * along**2.27
        + finger * 0.029 * along**8.41
    )
    blades[:, :, :, 1] -= side * 0.013 * finger * along**12.2
    blades[:, :, :, 2] += (
        finger * (0.023 + 0.012 * np.sin(1.7 * index + side)) * along**3
    )
    return blades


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
        if title == "Flight feather":
            order = np.searchsorted(src["vanes"][:, 1], start[chosen]).astype(int)
            assert np.array_equal(src["vanes"][order, 1], start[chosen])
            v = fingers(v, order, -1 if name == "Right wing" else 1)
            verts[grid] = v
        if title == "Tail":
            along = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, h))
            v[:, :, :, 0] -= 0.049 * along[None, :, None]
            v[:, :, :, 1] *= 1 + 0.042 * along[None, :, None]
            verts[grid] = v
        if title == "Lesser covert" and h == 7:
            mid = v[:, :, w // 2 : w // 2 + 1, :]
            rachis = mid.copy()
            tip = np.linspace(0.0, 1.0, h)[None, :, None, None]
            span = v - mid
            fan = 1.34 + 0.97 * tip**3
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
        root = (
            np.arange(len(point), dtype="i")
            .reshape(len(chosen), n, m)[:, :-1, :-1]
            .ravel()
            + count
        )
        triangles = np.stack(
            [root, root + 1, root + m + 1, root, root + m + 1, root + m], axis=1
        ).reshape(-1, 3)
        index.append(triangles[:, ::-1] if reverse else triangles)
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
