from math import pi

import numpy as np
from instancing import scatter
from studio import DRAFTS, Graph, attr, group, link, mesh


def needles(distant=False):
    g = Graph(
        "Shore pines" if distant else "Spruce  •  needles and bark",
        (0.036, 0.054, 0.048),
    )
    c = g.node("Attribute", "Bough tips", attribute_name="Tender").outputs["Fac"]
    color = g.mix(
        c, (0.019, 0.014, 0.012), (0.032, 0.063, 0.033), title="Spring growth"
    )
    pine = g.out(
        "BsdfPrincipled",
        "Young spruce",
        {
            "Base Color": color,
            "Specular IOR Level": 0.29,
            "Roughness": 0.68,
            "Emission Color": (0.0038, 0.0056, 0.006),
            "Emission Strength": 1.0,
        },
    )
    g.mat.cycles.emission_sampling = "NONE"
    if distant:
        p = g.out("NewGeometry")
        depth = g.ramp(g.split(p)[1], 900, 2300, 0.152, 0.44, "Across the inlet")
        ambient = g.out("Emission", "Blue hour", [(0.049, 0.108, 0.212), 1.0])
        pine = g.out("MixShader", "Valley air", [depth, pine, ambient])
    return g.end(pine)


def build(col, library):
    rng = np.random.default_rng(99173)
    near = group("01   Tall trees", col)
    grove = group("02   Sheltered slopes", col)
    far = group("03   Forest across the water", col)
    types = group("01   Coastal spruce", library)
    silhouettes = group("02   Distant spruce", library)
    mat = needles()
    mat2 = needles(True)
    models = []
    for i in range(12):
        data = np.load(DRAFTS / (f"Fir{i:02d}.npz"))
        ob = mesh(
            f"Picea  •  {i + 1:02d}",
            types if i < 8 else silhouettes,
            data["P"],
            data["F"],
            mat if i < 8 else mat2,
            False,
        )
        ob.location = (0.0, 0.0, -50.0 - i * 3)
        attr(ob, "Tender", data["S"], "FLOAT")
        models.append(ob.data)
    q = np.load(DRAFTS / "Black head.npz")
    v = q["P"].reshape(-1, 3)
    W = q["ground"].reshape(-1, 3)
    x, y, z = v.T
    t = x / y
    slope = W[:, 0]
    level = (z - 5.3) / y

    def sprout(n, pos, ht, i):
        ob = link(n, models[i], near)
        ob.location = pos
        ob.location.z -= 0.19
        radius = rng.uniform(1.05, 1.43)
        ob.scale = (ht * radius, ht * radius, ht)
        ob.rotation_euler = (
            rng.uniform(-0.045, 0.045),
            rng.uniform(-0.054, 0.041),
            rng.uniform(0, pi * 2),
        )
        return ob

    edges = [
        (-0.576, 9),
        (-0.562, 13.5),
        (-0.542, 14),
        (-0.526, 19),
        (-0.491, 11.9),
        (-0.483, 16.4),
        (-0.469, 12.8),
        (-0.45, 8.5),
        (-0.416, 12),
        (-0.385, 9.4),
        (-0.37, 4.5),
        (-0.286, 10.5),
        (-0.269, 8.8),
        (-0.257, 5.3),
        (-0.237, 12.5),
        (-0.223, 7.7),
        (-0.198, 9.7),
        (-0.187, 6.7),
        (-0.167, 10.9),
        (-0.154, 6.9),
        (-0.143, 7.65),
        (-0.127, 4),
        (-0.114, 6.9),
        (-0.091, 3.8),
    ]
    roots = []
    for i, (desired, height) in enumerate(edges):
        pick = (abs(t - desired) < 0.006) & (slope > 0.58) & (z > 1.9)
        if not np.any(pick):
            continue
        id = np.argmax(
            np.where(pick, level - abs(t - desired) * 0.67 - 0.00035 * abs(y - 299), -1)
        )
        roots.append(v[id])
        sprout(f"Skyline  •  {i + 1:02d}", v[id], height, (i * 5 + 1) % 8)
    grove_ids = (
        (z > 10.9) & (slope > 0.54) & (y < 327) & (t < -0.084) & (np.abs(t) < 0.67)
    )
    prob = np.clip(0.74 + 0.46 * W[:, 2], 0.12, 1.05) * np.clip(
        (-t - 0.077) / 0.19, 0.09, 1
    )
    prob *= np.clip(0.15 + z / 30, 0.36, 1)
    candidates = np.where(grove_ids)[0]
    pts, scale, tw, ids = [], [], [], []
    for index in rng.choice(
        candidates, 5600, replace=False, p=prob[candidates] / prob[candidates].sum()
    ):
        if rng.random() > prob[index]:
            continue
        ht = rng.uniform(1.45, 6.65) * np.clip((-t[index] - 0.054) / 0.2, 0.47, 1.41)
        if len(pts) > 512:
            break
        a = v[index]
        if np.square(np.subtract(roots, a)).sum(axis=1).min() < max(
            1.8, (ht * 0.445) ** 2
        ):
            continue
        if rng.random() < 0.057 and ht > 5:
            ht *= 1.54
        roots.append(a)
        pts.append(a)
        scale.append(ht)
        tw.append(
            (rng.uniform(-0.11, 0.09), rng.uniform(-0.08, 0.11), rng.uniform(0, 2 * pi))
        )
        ids.append(rng.integers(0, 8))
    scatter("Windfall", grove, types, pts, scale, tw, ids)
    print("Headland firs", len(pts), len(near.objects), flush=True)
    gn = None
    for name, count, hs in [
        ("East cape", 6700, 8.5),
        ("Rain coast", 14100, 4.6),
        ("Blue spur", 8300, 5.0),
        ("East wall", 9650, 5.7),
    ]:
        q = np.load(DRAFTS / (name + ".npz"))
        v = q["P"].reshape(-1, 3)
        W = q["ground"].reshape(-1, 3)
        x, y, z = v.T
        windbreak = (
            np.sin(x * 0.045 + y * 0.066)
            + np.cos(x * 0.101 - y * 0.02) * 0.84
            + W[:, 2]
            + np.cos(y * 0.061 + x * 0.007)
        )
        crown = np.clip((113 - z) / 85, 0.0, 1.0)
        exposure = (
            np.clip(0.56 + 0.23 * windbreak, 0.03, 1)
            * (np.clip(W[:, 0], 0.0, 1)) ** 1.5
        )
        if name == "East cape":
            exposure += 0.21
        prob = (z > 2.3) * (W[:, 0] > 0.23) * (crown**1.9) * exposure
        if name == "East wall":
            prob *= np.clip((abs(x - 391) - 8) / 49, 0.03, 1)
        if name == "Rain coast":
            prob *= np.clip((x - 160) / 177, 0.0, 1)
        ids = rng.choice(len(v), count, replace=False, p=prob / prob.sum())
        ht = (
            np.clip(rng.normal(1, 0.29, count), 0.23, 1.54)
            * hs
            * np.clip(crown[ids], 0.4, 1.0)
        )
        twists = np.stack(
            [
                rng.normal(0, 0.072, count),
                rng.normal(0, 0.059, count),
                rng.uniform(0, 2 * pi, count),
            ],
            axis=1,
        )
        positions = v[ids].copy()
        positions[:, 2] -= 0.29
        _trees, gn = scatter(
            name, far, silhouettes, positions, ht, twists, rng.integers(0, 4, count), gn
        )
