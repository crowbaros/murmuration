from math import pi, sin
from pathlib import Path

import numpy as np
from scipy.interpolate import PchipInterpolator

dst = Path(__file__).resolve().parents[1] / "drafts"
rng = np.random.default_rng(117841)
fringe_rng = np.random.default_rng(88655)


def safe(q):
    return q / (np.linalg.norm(q, axis=-1, keepdims=True) + 1.0e-12)


def smooth(a, b, d):
    p = np.clip((d - a) / (b - a), 0, 1)
    return p * p * (3 - 2 * p)


class Model:
    def __init__(self, title):
        self.title = title
        self.P = []
        self.F = []
        self.mat = []
        self.attr = []
        self.group = []
        self.names = []
        self.bones = []
        self.count = 0
        self.vanes = []

    def add(self, pos, mat, part, detail=(0.5, 0.5, 0.5), rev=False):
        if mat not in self.names:
            self.names.append(mat)
        if part not in self.bones:
            self.bones.append(part)
        H, W = pos.shape[:2]
        pp = pos.reshape(-1, 3)
        z = self.count
        i = np.arange(H * W).reshape(H, W)[:-1, :-1].ravel() + z
        q = np.stack([i, i + 1, i + W + 1, i + W], axis=-1)
        self.F.append(q[:, ::-1] if rev else q)
        self.P.append(pp)
        self.mat.append(np.full(len(i), self.names.index(mat), "i"))
        self.group.append(np.full(len(pp), self.bones.index(part), "i"))
        self.attr.append(np.broadcast_to(detail, (H, W, 3)).reshape(-1, 3))
        self.count += len(pp)

    def strands(self, strips, material, part, detail):
        count, n, _, _ = strips.shape
        i = (
            np.arange(count * n, dtype="i").reshape(count, n)[:, :-1].ravel() * 2
            + self.count
        )
        self.P.append(strips.reshape(-1, 3))
        self.F.append(np.stack([i, i + 1, i + 3, i + 2], axis=-1))
        self.mat.append(np.full(len(i), self.names.index(material), "i"))
        self.attr.append(detail.reshape(-1, 3))
        self.group.append(np.full(count * n * 2, self.bones.index(part), "i"))
        self.count += count * n * 2

    def cord(self, C, width, material, part, axis=(0, 0, 1), n=7):
        p = np.array(C)
        d = safe(np.gradient(p, axis=0))
        a = safe(np.cross(d, axis))
        b = np.cross(a, d)
        v = np.linspace(0, 2 * pi, n + 1)[None, :, None]
        s = np.broadcast_to(width, (len(p),))[:, None, None]
        pos = p[:, None, :] + s * (
            np.cos(v) * a[:, None, :] + np.sin(v) * b[:, None, :]
        )
        self.add(pos, material, part, rev=True)

    def fringe(self, P, h, t, mat, part, tone):
        n = 94 if mat == "Tail" else 224 if mat == "Flight feather" else 115
        patches = fringe_rng.uniform(0.4, 0.985, size=(n // 3 + 1, 1))
        edge = np.clip(
            patches.repeat(3, axis=0)[:n]
            + fringe_rng.uniform(-0.004, 0.004, size=(n, 1)),
            0.38,
            0.989,
        )
        sign = fringe_rng.choice([-1.0, 1.0], size=(n, 1))
        u = np.linspace(0, 1, 5)[None]
        leading = edge - (1 - u) * fringe_rng.uniform(0.017, 0.052, (n, 1))
        j = np.maximum(0, np.searchsorted(t[:, 0], leading) - 1)
        f = ((leading - t[j, 0]) / (t[j + 1, 0] - t[j, 0]))[:, :, None]
        k = np.where(sign < 0, 0, h.shape[1] - 1)
        inner = k - sign.astype(int)
        outer = P[j, k] * (1 - f) + P[j + 1, k] * f
        inside = P[j, inner] * (1 - f) + P[j + 1, inner] * f
        q = (
            inside
            + (outer - inside)
            * (u * (fringe_rng.uniform(1.04, 1.62, (n, 1))))[:, :, None]
        )
        q[:, :, 2] += u**2 * fringe_rng.uniform(-0.00079, 0.00091, (n, 1))
        q[:, :, 0] += u**2 * fringe_rng.uniform(-0.0013, 0.00035, (n, 1))
        width = fringe_rng.uniform(0.000075, 0.000305, (n, 1)) * (1.05 - u**2)
        a = safe(outer - inside) * width[:, :, None]
        strips = np.stack([q - a, q + a], axis=2)
        length = np.linalg.norm(P[-1, 5] - P[0, 5])
        signal = np.stack(
            [
                leading * length,
                np.broadcast_to(sign * 0.023, leading.shape),
                np.full_like(leading, tone),
            ],
            axis=-1,
        )
        self.strands(
            strips, mat, part, np.broadcast_to(signal[:, :, None, :], strips.shape)
        )

    def plume(
        self,
        a,
        b,
        width,
        part,
        mat="Flight feather",
        bow=0.012,
        arch=0.013,
        curl=0.003,
        primary=0,
        res=22,
        underside=False,
        flight=None,
    ):
        start_index = self.count
        a = np.array(a)
        b = np.array(b)
        length = np.linalg.norm(b - a)
        d = (b - a) / length
        up = np.float64([0.0, 0.0, -1.0 if underside else 1.0])
        side = safe(np.cross(up, d))
        t = np.linspace(0, 1, max(res, 12) if mat == "Lesser covert" else res)
        t = 0.5 - 0.5 * np.cos(t * pi)
        h = (
            np.array([-1, -0.855, -0.58, -0.22, -0.055, 0, 0.055, 0.22, 0.58, 0.855, 1])
            if res > 15
            else np.array([-1.0, -0.56, 0.0, 0.56, 1.0])
        )
        h, t = np.meshgrid(h, t)
        sidew = 1 + 0.245 * primary * np.sign(h)
        signed = primary
        primary = abs(primary)
        vane = 0.014 + 0.984 * np.sin(pi * np.power(t, 0.96 + primary * 0.06)) ** (
            0.336 + primary * 0.259
        )
        vane *= 1 - primary * (0.213 + 0.063 * np.sign(h * signed)) * smooth(
            0.51, 0.73, t
        )
        vane *= 1 - 0.11 * primary * smooth(0.53, 0.615, t) * smooth(
            0.75, 0.61, t
        ) * np.maximum(0, -np.sign(h * signed))
        if not primary:
            vane = 0.014 + 0.986 * np.sin(pi * t**1.25) ** 0.29
            if mat == "Lesser covert":
                vane = 0.009 + 0.991 * np.sin(pi * t**1.24) ** 0.526
        face = h * width * vane * sidew
        if mat == "Ice":
            face *= 1.0 - 0.291 * smooth(0.61, 0.935, t) * np.maximum(0.0, h)
        if primary:
            face *= 1.0 - primary * 0.182 * smooth(0.72, 0.995, t)
        if mat in ("Flight feather", "Secondary", "Ice", "Tail"):
            face *= (
                1.0
                + 0.019 * np.sin(140 * t + 25 * h + length * 373)
                + 0.013 * np.sin(192 * t + 18 * h)
            )
        jitter = rng.uniform(-0.032, 0.032)
        billow = width * jitter * np.sin(28 * t + 3 * h)
        bend = (
            width * rng.uniform(0.17, 0.34) * primary * np.sign(sidew[-1, 0] - 1) * t**4
        )
        if res > 15:
            for i in range(5 if primary else 3):
                centre = rng.uniform(0.44, 0.99)
                fac = rng.uniform(0.046, 0.154)
                g = t - centre + (1 - abs(h)) * 0.137
                w = np.where(
                    h * rng.choice([-1.0, 1.0]) > 0,
                    (abs(h) ** 3) * np.exp(-np.square(g / 0.0067)),
                    0.0,
                )
                face *= 1.0 - w * fac
        line = (
            a
            + (b - a) * t[:, :, None]
            + side * (bow * np.sin(t * pi) + billow + bend)[:, :, None]
        )
        line += up * (arch * np.sin(pi * t**1.04))[:, :, None]
        keel = np.exp(-np.abs(h) * 24) * (1.17 - t * 0.8) * width * 0.054
        shell = (
            width * (0.038 - 0.104 * h * h) * (1 - 0.89 * t**5)
            + keel
            + curl * h * (t + 0.2) * vane
        )
        if mat in ("Flight feather", "Secondary", "Tail", "Ice"):
            shell += (
                width
                * (
                    0.015 * np.sin(28 * t + length * 371 + 5 * h)
                    + 0.024 * np.sin(9 * h + 12 * t + length * 23)
                )
                * vane
                * h
                * h
            )
        P = line + face[:, :, None] * side + shell[:, :, None] * up
        tone = rng.uniform(0.28, 0.93)
        signal = np.stack([t * length, face, np.full(t.shape, tone)], axis=-1)
        self.add(P, mat, part, signal, True)
        if res > 15:
            j = h.shape[1] // 2
            self.cord(
                P[:, j],
                (1.1 - t[:, j]) * (width * (0.032 if flight is not None else 0.017)),
                "Quill" if mat != "Ice" else "Ice quill",
                part,
                n=5,
            )

        if flight is not None:
            self.fringe(P, h, t, mat, part, tone)
            self.vanes.append((flight, start_index, self.count, *a, *b))

    def save(self):
        f = dst / (self.title + ".npz")
        np.savez(
            f,
            P=np.float32(np.vstack(self.P)),
            F=np.int32(np.vstack(self.F)),
            detail=np.float32(np.vstack(self.attr)),
            part=np.concatenate(self.group),
            material=np.concatenate(self.mat),
            bones=self.bones,
            names=self.names,
            **({"vanes": np.array(self.vanes)} if self.vanes else {}),
        )
        print(self.title, self.count, "verts", len(self.names), "materials", flush=True)


def torso(m):
    from anatomy import torso as build

    build(m, np.random.default_rng(117841))
    for side in [-1, 1]:
        ankle = np.array([-0.125, side * 0.042, -0.067])
        heel = np.array([-0.173, side * 0.029, -0.052])
        t = np.linspace(0, 1, 9)[:, None]
        m.cord(ankle + (heel - ankle) * t, 0.0071, "Scutes", "Body")
        for i in range(3):
            L = 0.056 + (i == 1) * 0.011
            p = heel + np.array([-L, 0.014 * side * (i - 1), 0.012]) * t
            p[:, 2] -= 0.003 * np.sin(t[:, 0] * pi)
            m.cord(p, 0.004 * (1 - 0.56 * t[:, 0]), "Scutes", "Body")
            tip = p[-1] + np.array([-0.013, 0.004 * side * (i - 1), 0.012]) * t
            tip[:, 2] -= 0.004 * np.sin(t[:, 0] * pi)
            m.cord(tip, 0.00246 * (1 - 0.987 * t[:, 0]), "Keratin", "Body")


def tail(m):
    for k in range(12):
        a = (k - 5.5) / 5.5
        m.plume(
            [-0.135, 0.032 * a, -0.013 - 0.006 * abs(a)],
            [
                -0.557 + 0.073 * a * a + rng.uniform(-0.006, 0.005),
                0.161 * a,
                -0.027 - 0.018 * a * a + 0.003 * sin(k * 3.1),
            ],
            0.0385,
            "Tail",
            "Tail",
            bow=-0.012 * a,
            arch=0.013,
            curl=0.005 * a,
            res=73,
            flight=k,
        )
    for u in [-1, 1]:
        for j in range(15):
            a = (j - 7) / 7
            m.plume(
                [-0.075, 0.05 * a, 0.019 * u - 0.01],
                [
                    -0.317 + 0.057 * a * a + rng.uniform(-0.02, 0.02),
                    0.108 * a,
                    0.019 * u - 0.021,
                ],
                0.019,
                "Tail",
                "Contour",
                bow=-0.003 * a,
                arch=0.011,
                curl=0.003 * a,
                res=15,
                underside=u < 0,
            )


def shoulder(m, side, mode):
    gen = np.random.default_rng(4017 + side)
    jitter = gen.uniform
    for layer in range(2):
        for j in range(16):
            t = (j + 0.47 * (layer % 2)) / 15.0
            spacing = 0.034 + 0.222 * t
            root = [
                -0.035 + 0.047 * layer + 0.023 * t,
                side * spacing,
                0.057 + 0.004 * layer - 0.009 * t,
            ]
            end = [
                -0.203
                + 0.058 * t
                - 0.009 * np.sin(pi * t)
                + 0.035 * layer
                + jitter(-0.013, 0.017),
                side * (spacing + 0.029 + 0.079 * t + jitter(-0.010, 0.010)),
                0.035 + 0.01 * t + 0.009 * layer + jitter(-0.004, 0.004),
            ]
            m.plume(
                root,
                end,
                jitter(0.015, 0.025),
                mode,
                "Covert",
                bow=-0.009 * side,
                arch=0.009,
                curl=0.0031 * side,
                res=14,
            )
    for j in range(1530):
        u = jitter(0.045, 0.571)
        weight = smooth(0.041, 0.13, u) * (1 - smooth(0.365, 0.585, u))
        x = 0.124 - 0.044 * smooth(0.43, 0.59, u) - jitter(0.0, 0.157)
        z = (
            0.055
            + 0.014 * weight
            + 0.008 * (1 - smooth(0.11, 0.26, u))
            + 0.006 * sin(u * 8.7)
            + jitter(-0.003, 0.003)
        )
        L = jitter(0.038, 0.087)
        z -= 0.026 * smooth(0.063, 0.136, x)
        root = [x, side * u, z - 0.017]
        end = [x - L, side * (u + L * jitter(0.25, 0.68)), z + jitter(-0.0021, 0.0023)]
        m.plume(
            root,
            end,
            jitter(0.0033, 0.0096),
            mode,
            "Lesser covert",
            bow=jitter(-0.005, 0.002) * side,
            arch=0.0051,
            curl=side * jitter(-0.002, 0.0022),
            res=8,
        )
    for j in range(440):
        u = jitter(0.021, 0.144)
        f = smooth(0.032, 0.125, u)
        x = jitter(0.023, 0.137)
        z = 0.093 - 0.015 * f - 0.017 * smooth(0.101, 0.143, x)
        root = [x, side * u, z - 0.011]
        end = [
            x - jitter(0.041, 0.109),
            side * (u + jitter(0.012, 0.051)),
            z + jitter(-0.004, 0.0013),
        ]
        m.plume(
            root,
            end,
            jitter(0.003, 0.0081),
            mode,
            "Lesser covert",
            bow=-0.0013 * side,
            arch=0.0058,
            curl=0.003 * side,
            res=8,
        )


def wing(m, side):
    suffix = "R" if side < 0 else "L"
    mode = "Wing." + suffix
    u = np.array([0.022, 0.08, 0.155, 0.234, 0.305, 0.405, 0.494, 0.581, 0.678, 0.739])
    fore = PchipInterpolator(
        u, [0.129, 0.138, 0.138, 0.129, 0.144, 0.157, 0.13, 0.064, 0.001, -0.060]
    )
    aft = PchipInterpolator(
        u, [-0.183, -0.172, -0.147, -0.128, -0.107, -0.101, -0.12, -0.152, -0.148, -0.1]
    )
    ridge = PchipInterpolator(
        u, [0.015, 0.019, 0.033, 0.039, 0.039, 0.036, 0.031, 0.027, 0.021, 0.014]
    )
    s, t = np.meshgrid(
        np.linspace(0.022, 0.739, 30), np.linspace(0, 2 * pi, 40), indexing="ij"
    )
    X = 0.5 * (aft(s) + fore(s)) + 0.5 * (fore(s) - aft(s)) * np.cos(t)
    Z = ridge(s) + (0.029 * (1 - 0.89 * s)) * np.sin(t)
    m.add(np.stack([X, side * s, Z], axis=-1), "Down", mode, rev=side < 0)
    tips = [
        (-0.365, 0.639, 0.014),
        (-0.359, 0.717, 0.016),
        (-0.337, 0.821, 0.019),
        (-0.28, 0.952, 0.018),
        (-0.185, 1.042, 0.013),
        (-0.078, 1.09, 0.009),
        (0.032, 1.078, 0.003),
        (0.136, 1.016, 0.001),
        (0.18, 0.917, -0.003),
        (0.175, 0.745, -0.002),
    ]
    for j, (x, span, tip) in enumerate(tips):
        t = j / 9
        root = [0.032 + 0.096 * t, side * (0.455 + 0.061 * t), 0.022 + 0.007 * t]
        end = [x, side * span, tip + 0.003 * sin(3 * j + side)]
        w = 0.062 - 0.024 * smooth(0.53, 1, t)
        m.plume(
            root,
            end,
            w,
            mode,
            bow=side * (0.007 + 0.027 * sin(pi * t) - 0.012 * t),
            arch=0.006 + 0.004 * sin(t * pi),
            curl=side * (0.005 + 0.001 * t),
            primary=side * (0.025 + 0.975 * smooth(0.087, 0.514, t)),
            res=118,
            flight=j,
        )
    for j in range(13):
        t = j / 12
        start = [0.055 + 0.021 * t, side * (0.034 + 0.389 * t), 0.011]
        end = [
            -0.24 - 0.124 * t - 0.063 * sin(pi * t) + rng.uniform(-0.005, 0.006),
            side * (0.068 + 0.52 * t + 0.018 * sin(pi * t)),
            0.008 + 0.009 * t + rng.uniform(-0.0015, 0.0015),
        ]
        special = j == 7 and side < 0
        m.plume(
            start,
            end,
            0.044716,
            mode,
            "Ice" if special else "Secondary",
            bow=-side * (0.006 + 0.004 * t),
            arch=0.0131 if special else 0.0125,
            curl=-side * 0.0055,
            res=80,
            flight=10 + j,
        )
    for lower in [False, True]:
        sign = -1 if lower else 1
        for j in range(11):
            t = j / 10
            z = 0.029 + 0.014 * sign
            m.plume(
                [-0.039 + 0.147 * t, side * (0.366 + 0.179 * t), z],
                [
                    -0.129 + 0.234 * t**1.55 + rng.uniform(-0.007, 0.007),
                    side
                    * (
                        0.511
                        + 0.145 * sin(0.74 * t * pi)
                        + 0.019 * t
                        + rng.uniform(-0.004, 0.004)
                    ),
                    0.026 + sign * (0.009 + 0.003 * np.cos(pi * t)),
                ],
                0.035 - 0.009 * t,
                mode,
                "Covert",
                bow=0.011 * side,
                arch=0.008,
                curl=side * 0.003,
                res=31,
                underside=lower,
            )
        for ring in range(4):
            n = 15 + ring * 3
            for j in range(n):
                t = (j + 0.43 * (ring % 2)) / n
                k = 0.043 + 0.421 * t
                u = 0.059 + 0.53 * t + 0.028 * sin(t * pi)
                sx = fore(k) - 0.057 + 0.014 * ring
                ex = (
                    -0.099
                    - 0.031 * t
                    - 0.022 * sin(1.24 * t * pi)
                    + 0.04 * ring
                    + 0.004 * sin(t * 15)
                    + rng.uniform(-0.0045, 0.0045)
                )
                h = ridge(k) + sign * (0.011 + 0.002 * ring)
                z = ridge(k) + sign * (
                    0.006 + 0.005 * ring + rng.uniform(-0.0014, 0.0014)
                )
                width = 0.031 - 0.0041 * ring
                m.plume(
                    [sx, k * side, h],
                    [ex, side * (u + rng.uniform(-0.003, 0.003)), z],
                    rng.uniform(0.923, 1.073) * width,
                    mode,
                    "Covert",
                    bow=-0.005 * side,
                    arch=0.0072,
                    curl=-0.0019 * side,
                    res=24 if ring == 0 else 15,
                    underside=lower,
                )
        for l in range(238):
            a = rng.uniform(0.027, 0.23)
            wide = rng.uniform(0.011, 0.018)
            x = rng.uniform(0.003, 0.117)
            depth = rng.uniform(0.061, 0.133)
            m.plume(
                [x, side * a, 0.035 + 0.015 * sign],
                [
                    x - depth,
                    side * (a + rng.uniform(0.01, 0.05)),
                    0.027 + (0.035 - 0.035 * a) * sign,
                ],
                wide,
                mode,
                "Contour",
                bow=-side * 0.004,
                arch=0.011,
                curl=0.0008,
                res=7,
                underside=lower,
            )
        for k in range(245):
            a = rng.uniform(0.161, 0.563)
            patch = rng.uniform(0.011, 0.018)
            x = fore(a) - rng.uniform(0.0, 0.091)
            depth = rng.uniform(0.044, 0.092)
            z = ridge(a)
            m.plume(
                [x, side * a, z + sign * 0.017],
                [
                    x - depth,
                    side * (a + rng.uniform(0.037, 0.09)),
                    z + sign * (0.027 - 0.008 * a + rng.uniform(-0.004, 0.004)),
                ],
                patch,
                mode,
                "Covert",
                bow=-side * 0.007,
                arch=0.012,
                curl=0.0013,
                res=8,
                underside=lower,
            )
        for k in range(175):
            a = rng.uniform(0.041, 0.6)
            b = a + rng.uniform(0.028, 0.097)
            x = fore(a)
            arc = rng.uniform(0.78, 1.15)
            m.plume(
                [x - 0.002, side * a, ridge(a)],
                [x - rng.uniform(0.032, 0.078), side * b, ridge(a) + 0.026 * sign],
                0.0088 * arc,
                mode,
                "Contour",
                bow=-side * 0.001,
                arch=0.011,
                curl=0.0008,
                res=7,
                underside=lower,
            )
    for j in range(3):
        a = j / 2
        m.plume(
            [0.124, side * (0.337 + a * 0.04), 0.037],
            [0.196 - 0.076 * a, side * (0.64 + 0.022 * a), 0.042],
            0.0157,
            mode,
            "Covert",
            bow=0.006 * side,
            arch=0.01,
            res=37,
            primary=side * 0.62,
        )

    saved = rng.bit_generator.state
    shoulder(m, side, mode)
    rng.bit_generator.state = saved
    mantle(m, side, mode)


def mantle(m, side, mode):
    gen = np.random.default_rng(1618 + side)
    along, across = np.meshgrid(
        np.linspace(0, 1, 7), np.array([-1, -0.47, 0, 0.47, 1]), indexing="ij"
    )

    def height(x, k):
        heel = 1 - smooth(0.023, 0.181, k)
        h = 0.076 + 0.033 * heel - 0.021 * smooth(0.17, 0.595, k)
        lead = 0.009 * smooth(0.07, 0.159, x) + 0.025 * smooth(0.114, 0.164, x)
        back = 0.022 * smooth(-0.032, -0.142, x)
        midline = np.interp(
            x,
            [-0.225, -0.19, -0.072, 0.012, 0.08, 0.119, 0.15],
            [0.029, 0.054, 0.086, 0.10, 0.108, 0.116, 0.117],
        )
        blend = 1.0 - smooth(0.006, 0.106, abs(k))
        return (h - lead - back) * (1.0 - blend) + (
            midline - 0.0051 - 0.0028 * (1.0 - smooth(-0.11, 0.04, x))
        ) * blend

    mantle_ids = []
    for j in range(4406):
        u = gen.uniform(0.001, 0.569)
        v = gen.uniform(-0.072, 0.144) - 0.074 * smooth(0.425, 0.59, u)
        length = gen.uniform(0.039, 0.087)
        end = 0.28 + 0.35 * smooth(0.031, 0.249, u) + gen.uniform(-0.21, 0.18)
        w = gen.uniform(0.0029, 0.0076)
        width = w * across * (0.022 + 0.98 * np.sin(along**1.27 * pi) ** 0.541)
        X = (
            v
            - along * length
            + width * end
            + 0.0023 * np.sin(pi * along) * smooth(0.13, 0.4, u)
        )
        Y = u + along * length * end + width + 0.0013 * sin(j) * np.cos(7 * along)
        Z = (
            height(X, Y)
            + gen.uniform(0.0019, 0.0042) * along**1.17
            + 0.0014 * (1.0 - across**2)
        )
        Z += 0.00039 * np.sin(7.1 * along + 2 * across + j) + gen.uniform(
            -0.00145, 0.00137
        )
        P = np.stack([X, Y * side, Z], axis=-1)
        data = np.stack(
            [length * along, width, np.full(X.shape, gen.uniform(0.18, 0.96))], axis=-1
        )
        if j % 2 == 0:
            mantle_ids.append(len(m.P))
        m.add(P, "Lesser covert", mode, data, rev=side < 0)
    from anatomy import split_vanes

    split_vanes(m, gen, "Lesser covert", mode, mantle_ids)


if __name__ == "__main__":
    m = Model("Witness body")
    torso(m)
    m.save()
    rng.bit_generator.advance(49401)
    m = Model("Rectrices")
    tail(m)
    m.save()
    for side in (-1, 1):
        m = Model("Right wing" if side < 0 else "Left wing")
        wing(m, side)
        m.save()
