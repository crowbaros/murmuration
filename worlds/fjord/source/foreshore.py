from math import cos, sin

import bpy
import numpy as np
import studio as st
from coast import atmosphere
from mathutils import Vector
from studio import attr, grid, mesh


def box_data(n):
    x, y = np.meshgrid(np.linspace(-1, 1, n), np.linspace(-1, 1, n))
    z = np.ones_like(x)
    c = np.stack([x.ravel(), y.ravel(), z.ravel()], axis=1)
    pts = np.concatenate([np.roll(c * k, d, axis=1) for k in [1, -1] for d in range(3)])
    ix = grid(n, n)
    polys = np.concatenate(
        [ix + i * n * n if i < 3 else ix[:, ::-1] + i * n * n for i in range(6)]
    )
    return pts, polys


def unit_box(seed, p):
    g = seed
    normals = np.vstack([np.identity(3), -np.identity(3)])
    normals += g.normal(0, 0.176, (6, 3))
    rand = g.normal(0, 1, (13, 3))
    rand *= g.uniform(0.638, 0.978, (13, 1)) / np.linalg.norm(rand, axis=1)[:, None]
    plane = np.vstack([normals, rand])
    local = p / np.maximum(0.2, np.max(p @ plane.T, axis=1))[:, None]
    n1, n2, n3 = g.uniform(0, 19, 3)
    a, b, c = local.T
    layer = 0.042 * np.sin(n1 + 5.4 * a + 2.6 * c + np.sin(2.61 * b)) + 0.051 * np.sin(
        n2 - 4.62 * c + 2.39 * b
    )
    layer += 0.033 * np.sin(
        a * 13.3 + c * 0.4 + np.sin(5.54 * b + n3)
    ) + 0.026 * np.sin(c * 14.14 + a * 4.23 + n2)
    layer += 0.017 * np.cos(a * 17.13 + c * 19.23 + b * 6.5)
    layer -= 0.112 * np.exp(-9.4 * np.abs(np.sin(a * 3.45 + n1 + c * 1.21)))
    layer -= 0.067 * np.exp(-10.4 * np.abs(np.sin(c * 5.1 + n2 - a * 0.79)))
    return local * (1 + layer[:, None])


def stone(ob, x, z):
    hit, point, _n, _idx = ob.ray_cast(
        Vector((x, 160, z)) - ob.location, Vector((0, 1, 0)), distance=241
    )
    if not hit:
        return
    return np.array(point + ob.location)


def shore(col):
    g = np.random.default_rng(94917)
    ob = bpy.data.objects["01   Black head"]
    mat = ob.data.materials[0]
    st.bpy.context.view_layer.update()
    for size, name, n, count in [
        (1, "01   Split faces", 12, 268),
        (0.51, "02   Boulders", 8, 296),
        (0.141, "03   Waterline", 4, 913),
    ]:
        P, F, A = [], [], []
        pts, ix = box_data(n)
        for i in range(count):
            x = g.uniform(-165, -16)
            if size == 1.0:
                z = g.uniform(1.8, min(25, -0.324 * x))
                if g.random() < 0.13:
                    z = g.uniform(9, min(24, max(10, -0.42 * x)))
            elif size > 0.23:
                z = g.exponential(2.12)
            else:
                z = g.exponential(0.68) - 0.2
            p = stone(ob, x, z)
            if p is None:
                continue
            L = g.uniform(0.59, 1.41) * size * min(1, abs(x) / 27.0)
            dims = (
                np.array(
                    [g.uniform(0.79, 2.8), g.uniform(0.71, 2.57), g.uniform(2.8, 6.68)]
                )
                * L
            )
            if size < 0.99:
                dims[2] *= 0.5
                p[1] -= g.exponential(0.85) * L
            else:
                p[1] += g.uniform(0.52, 1.8) * L
                dims[2] *= 1.0 - 0.39 * np.clip((z - 9) / 8, 0.0, 1.0)
            if g.random() < 0.20:
                dims = dims[[2, 0, 1]] * 0.82
            p[2] = max(p[2], -0.25)
            q = unit_box(g, pts) * dims
            az = g.normal(0.03, 0.305)
            tilt = g.normal(-0.285, 0.165)
            if size < 0.9:
                tilt = g.uniform(-1.3, 0.83)
            q = q @ np.array(
                [[cos(az), sin(az), 0], [-sin(az), cos(az), 0], [0, 0, 1.0]]
            )
            q = q @ np.array(
                [[cos(tilt), 0, -sin(tilt)], [0, 1, 0], [sin(tilt), 0, cos(tilt)]]
            )
            q[:, 1] += (0.24 + g.uniform(-0.1, 0.22)) * q[:, 2]
            q += p
            c = np.zeros_like(q)
            c[:, 0] = g.uniform(0.51, 1.14) * (
                1 + 0.13 * np.sin(q[:, 0] * 2.43 + q[:, 2] * 1.74)
            )
            if size < 0.9:
                c[:, 0] *= 1.07
            F.append(ix + len(P) * len(pts))
            P.append(q)
            A.append(c)
        P = np.vstack(P)
        obj = mesh(name, col, P, np.vstack(F), mat, False)
        attr(obj, "Surface", np.vstack(A))
        attr(obj, "Atmosphere", atmosphere(P), "FLOAT_COLOR")
