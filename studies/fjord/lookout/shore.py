import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plumage import tangent_charts
from relief import NAMES
from sculpt import export, geometry, material, settings


def cells(x):
    rows, cols = x.shape[:2]
    f = np.arange(rows * cols, dtype="i4").reshape(rows, cols)[:-1, :-1].ravel()
    return np.stack(
        [f, f + 1, f + cols, f + 1, f + cols + 1, f + cols], axis=-1
    ).reshape(-1, 3)


def ridge(data, stride):
    p = data["P"][::stride, ::stride]
    faces = cells(p)
    v = p.reshape(-1, 3)
    vis = v[faces, 2].max(1) > -2
    albedo = np.clip(data["material"][::stride, ::stride].reshape(-1, 3), 0, 1)
    return v, faces[vis], np.column_stack([albedo, np.ones(len(v))])


def grove(drafts, front):
    rng = np.random.default_rng(99173)
    p = front["P"].reshape(-1, 3)
    slope = front["ground"].reshape(-1, 3)[:, 0]
    x, y, z = p.T
    angle = x / y
    ground = np.flatnonzero(
        (z > 1.9) & (slope > 0.48) & (angle > -0.38) & (angle < -0.056) & (y < 359)
    )
    models = [np.load(drafts / f"Fir{i:02}.npz") for i in range(8, 12)]
    pts = []
    for pick in rng.choice(ground, 3100, replace=False):
        v = p[pick]
        height = rng.uniform(3.5, 13.5) * np.clip(
            (-angle[pick] - 0.04) * 5.73, 0.55, 1.21
        )
        if pts and np.square(np.array(pts) - v).sum(axis=1).min() < max(
            2.7, (height * 0.29) ** 2
        ):
            continue
        pts.append(v)
        tree = models[rng.integers(0, len(models))]
        a = rng.uniform(-np.pi, np.pi)
        c, s = np.cos(a), np.sin(a)
        vertices = tree["P"] @ np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])
        vertices = vertices * height + v - [0, 0, 0.32]
        tone = np.clip(
            tree["S"].reshape(-1, 1) * 0.33 + rng.uniform(0.27, 0.53), 0.0, 1.0
        )
        color = np.column_stack([tone, tone, tone, np.ones_like(tone)])
        yield vertices, tree["F"], color
        if len(pts) >= 422:
            break


def terrain(root):
    points, faces, colors, slots = [], [], [], []

    def join(cluster, i):
        p, q, c = cluster
        faces.append(q + sum(map(len, points)))
        points.append(p)
        colors.append(c)
        slots.append(np.full(len(q), i))

    for i, name in enumerate(NAMES):
        data = np.load(root / (name + ".npz"))
        if i == 0:
            for tree in grove(root, data):
                join(tree, 1)
        join(ridge(data, 4 if i == 0 else 6), 0)
    v = np.concatenate(points)
    v = (v - [0, 0, 5.3]) * 100
    triangles = np.concatenate(faces)
    keep, uv = tangent_charts(v, triangles)
    return geometry(
        "Banks",
        v,
        triangles[keep],
        None,
        [
            material("Fells", (0.06, 0.084, 0.12)),
            material("Grove", (0.035, 0.04, 0.037)),
        ],
        np.concatenate(slots)[keep],
        {"Rock": uv},
        np.concatenate(colors),
    )


def setting(name, p, uv, color, reverse=False):
    triangles = cells(p)
    if reverse:
        triangles = triangles[:, ::-1]
    return geometry(
        name,
        p.reshape(-1, 3),
        triangles,
        None,
        [material(name, color)],
        np.zeros(len(triangles)),
        {"View": uv.reshape(-1, 2)},
        np.ones((p.size // 3, 4)),
    )


def heaven():
    phi, theta = np.meshgrid(
        np.linspace(-np.pi, np.pi, 513), np.linspace(-1.5705, 1.5705, 165)
    )
    x, y = np.sin(phi) * np.cos(theta), np.cos(phi) * np.cos(theta)
    z = np.sin(theta)
    u = 0.25 + (2.150 - np.unwrap(np.arctan2(1.51 * x, y), axis=1)) / (np.pi * 2)
    v = 0.5 - np.arctan2(2.16 * z, np.hypot(1.51 * x, y)) / np.pi
    return setting(
        "Horizon",
        np.stack([x, y, z], -1) * 1990000,
        np.stack([u, v], -1),
        (0.19, 0.26, 0.38),
    )


def water():
    x, y = np.meshgrid(np.linspace(-1650, 1650, 17), np.linspace(-84, 3302, 21))
    return setting(
        "Firth",
        np.stack([x, y, np.full_like(x, -5.3)], -1) * 100,
        np.stack([x, y], -1) / 400,
        (0.03, 0.06, 0.085),
    )


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("drafts", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    settings()
    args.output.mkdir(exist_ok=True, parents=True)
    for ob in [terrain(args.drafts), heaven(), water()]:
        export(args.output / (ob.name + ".fbx"), [ob], False)


if __name__ == "__main__":
    main()
