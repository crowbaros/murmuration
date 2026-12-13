import json
import struct
import sys
from pathlib import Path

import cv2 as cv
import numpy as np
from extension import coverts, flight_arm, folded_target, save_deployment, shape_sheet
from feathers import DRAFTS, OUT, POINT, batches, detail, ramp, unit
from scipy.interpolate import PchipInterpolator

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from anatomy import shape, skin
from sections import eye_x, eye_z

ROOT = DRAFTS.parent
PX = 650.0
X = 440.0
GROUND = 500.0
ROCK = 26
CLAW = 27
ANKLE = 28
TARSUS = 29


def remap(x, y, z):
    return np.stack(
        np.broadcast_arrays((x - X) / PX, y / PX, (GROUND - z) / PX), axis=-1
    )


def adapt(points):
    a, b, c = points.T
    neck = PchipInterpolator(
        [
            -0.341,
            -0.326,
            -0.266,
            -0.19,
            -0.072,
            0.012,
            0.08,
            0.119,
            0.15,
            0.178,
            0.205,
            0.226,
            0.245,
            0.286,
        ],
        [
            [244, 372, 247, 381, 3],
            [257, 369, 263, 379, 4],
            [269, 337, 324, 383, 33],
            [295, 294, 371, 414, 72],
            [339, 233, 442, 431, 99],
            [384, 203, 509, 370, 101],
            [429, 164, 554, 302, 101],
            [455, 139, 580, 249, 89],
            [473, 118, 592, 217, 79],
            [490, 95, 589, 204, 71],
            [510, 85, 590, 186, 63],
            [532, 78, 583, 171, 55],
            [560, 85, 570, 173, 45],
            [581, 92, 596, 169, 41],
        ],
        axis=0,
    )
    low = np.clip(a, -0.326, 0.286)
    top, bottom, width = shape(low)
    bx, bz, fx, fz, radius = neck(low).T
    v = (top - c) / (top - bottom)
    throat = ramp(v, 0.204, 0.671)
    back = bx + (fx - bx) * v
    chest = bz + (fz - bz) * v
    side = b * (radius / width)
    scale = 529.0
    dx = (a - eye_x) * scale
    dz = (c - eye_z) * scale
    u = 576.0 + 0.9971 * dx + 0.017 * dz
    v = 122.0 + 0.013 * dx - 1.02 * dz
    tilt = ramp(a, 0.191, 0.253)
    v -= ramp(c, 0.072, 0.122) * (1.0 - ramp(a, 0.226, 0.311)) * 9.8
    chest -= ramp(a, 0.078, 0.233) * 14.0
    v -= 14.0
    pad, drop = PchipInterpolator(
        [
            0.145,
            0.16,
            0.179,
            0.191,
            0.203,
            0.214,
            0.221,
            0.228,
            0.237,
            0.247,
            0.257,
            0.266,
            0.28,
        ],
        [
            [0.0, 0.0],
            [0.0, 0.0005],
            [0.0, 0.003],
            [-0.001, 0.0063],
            [-0.001, 0.0126],
            [0.0035, 0.0176],
            [0.0085, 0.0167],
            [0.012, 0.0122],
            [0.0129, 0.0062],
            [0.0073, 0.0025],
            [0.002, 0.0007],
            [0.0, 0.0],
            [0.0, 0.0],
        ],
        axis=0,
    )(np.clip(a, 0.145, 0.28)).T
    return remap(
        back + (u - back) * tilt + PX * pad * throat,
        side + (scale * b - side) * tilt,
        chest + (v - chest) * tilt + PX * drop * throat,
    )


def contour(name, material, h, w):
    if material == "Scutes" or (material == "Keratin" and h <= 10):
        return 0, 0, 0.0
    if material in ("Crown", "Hackles", "Brow", "Contour") and h <= 9:
        if w == 2:
            return 0, 0, 0.0
        return min(h, 5), min(w, 3), 0.54 if material == "Contour" else 0.47
    if material == "Down":
        return min(h, 159), min(w, 91), 1.0
    return detail(name, material, h, w)


def upper():
    source, index = batches("Witness body", np.random.default_rng(88951), contour)
    p = source["where"].astype(float) / 28000
    n = source["normal"].astype(float) / 127
    d = adapt(p)
    jacobian = np.stack(
        [(adapt(p + 0.00001 * axis) - d) * 1.0e5 for axis in np.eye(3)], axis=-1
    )
    x, y, z = jacobian.transpose(2, 0, 1)
    inv = np.stack([np.cross(y, z), np.cross(z, x), np.cross(x, y)], axis=1)
    normal = unit(np.einsum("nki,nk->ni", inv, n))
    source["normal"] = np.rint(np.clip(normal, -1, 1) * 127)
    source["where"] = np.rint(d * 28000.0)
    head = np.maximum(
        (source["type"] >= 1024).astype(float), ramp(p[:, 0], 0.099, 0.243)
    )
    source["flex"][:, 0] = np.rint(127 * head)
    source["flex"][:, 1] = np.rint(127 * ramp(p[:, 0], -0.224, 0.135))
    source["type"] %= 32
    return source, index, (p, n)


class Skin:
    def __init__(self):
        self.verts = []
        self.tris = []
        self.n = 0
        self.deployment = []

    def append(self, v, f, deployment=None):
        self.deployment.append(deployment)
        self.verts.append(v)
        self.tris.append(f.reshape(-1, 3).astype("u4") + self.n)
        self.n += len(v)

    def sheet(
        self,
        p,
        kind,
        region,
        uv,
        tone,
        along=0.52,
        across=0,
        normal=None,
        weight=1,
        target=None,
    ):
        rows, cols = p.shape[:2]
        if normal is None:
            a, b = np.gradient(p, axis=(0, 1))
            normal = unit(np.cross(a, b))
        result = np.zeros((rows, cols), dtype=POINT)
        assert abs(p).max() < 1.17, (kind, abs(p).max(), region)
        result["where"] = np.rint(28000 * p)
        result["type"] = 1024 * region + kind
        result["normal"] = np.rint(127 * normal)
        result["attribute"] = np.rint(np.clip(uv, -1.98, 1.98) * 16384)
        result["tone"] = np.rint(127 * np.clip(tone, 0, 1))
        result["along"] = np.rint(127 * np.clip(along, 0, 1))
        result["across"] = np.rint(127 * np.clip(across, -1, 1))
        result["flex"][:, :, 1] = np.rint(127 * weight)
        k = np.arange(rows * cols).reshape(rows, cols)[:-1, :-1].ravel()
        faces = np.stack([k, k + cols, k + 1, k + 1, k + cols, k + cols + 1], axis=1)
        airborne = None if target is None else (target, shape_sheet(target))
        self.append(result.ravel(), faces, airborne)

    def join(self):
        return np.concatenate(self.verts), np.concatenate(self.tris)

    def save(self, title):
        data, faces = self.join()
        assert np.max(faces) == len(data) - 1
        with (OUT / (title + ".bin")).open("wb") as handle:
            handle.write(struct.pack("<II", len(data), faces.size))
            data.tofile(handle)
            faces.tofile(handle)
        info = {"vertices": len(data), "triangles": len(faces)}
        (OUT / (title + ".json")).write_text(json.dumps(info, indent=2) + "\n")
        if title == "roost":
            save_deployment(
                OUT / "unfold.bin", self.deployment, list(map(len, self.verts))
            )
            ice = data[(data["type"] % 32) == 21]
            assert len(ice) == 49 * 13 and np.all(ice["where"][:, 1] < 0)
        print(title, info)


class Bird(Skin):
    def __init__(self):
        super().__init__()
        self.rng = np.random.default_rng(685318)
        self.wing = 1

    def plume(
        self,
        a,
        b,
        width,
        offset,
        layer,
        kind,
        arch=3.1,
        saber=0.12,
        part=3,
        number=None,
        covert=None,
    ):
        a = np.asarray(a)
        b = np.asarray(b)
        length = np.linalg.norm(b - a)
        d = (b - a) / length
        across = np.array([-d[1], d[0]])
        r = self.rng.uniform
        flight = kind in (18, 20, 21, 25)
        rows = 49 if flight else (23 if length > 71 else 14)
        columns = (
            [
                -1.0,
                -0.896,
                -0.72,
                -0.31,
                -0.074,
                -0.014,
                0,
                0.014,
                0.074,
                0.31,
                0.72,
                0.896,
                1.0,
            ]
            if flight
            else [-1.0, -0.73, -0.18, 0, 0.18, 0.73, 1.0]
        )
        t, q = np.meshgrid(
            0.5 - 0.5 * np.cos(np.linspace(0, np.pi, rows)), columns, indexing="ij"
        )
        envelope = np.sin(np.pi * t ** (1.24 - 0.23 * saber))
        outline = 0.009 + 0.991 * envelope ** (0.271 + 0.21 * saber)
        if kind == 24:
            outline = outline**1.47
        face = q * width * outline * (1 + 0.226 * saber * np.sign(q))
        face *= 1.0 - 0.344 * saber * ramp(t, 0.736, 0.956)
        for _ in range(6 if flight else 2):
            inc = r(0.23, 0.979) + 0.049 * abs(q)
            cut = np.exp(-(((t - inc) / r(0.005, 0.017)) ** 2))
            face *= (
                1.0
                - (np.sign(q) == self.rng.choice([-1, 1])) * r(0.04, 0.24) * q**4 * cut
            )
        face *= (
            1.0
            + 0.014 * np.cos(66 * t + 1.7 * q + length)
            + 0.019 * np.sin(118 * t + 4.1 * q)
        )
        curve = arch * np.sin(np.pi * t) + 0.38 * np.sin(11 * t + length) + face
        coord = a + (b - a) * t[:, :, None] + across * curve[:, :, None]
        x, z = coord.transpose(2, 0, 1)
        if part == 2:
            dist = offset + 0.21 * face + 6 * np.sin(np.pi * t) + layer * t
        else:
            dd = 428.0 - x
            dy = z - 287.0
            u = 0.795 * dd + 0.606 * dy
            v = 0.795 * dy - 0.606 * dd
            shell = 1.0 - ((u - 29.0) / 225.0) ** 2 - ((v + 18.0) / 116.0) ** 2
            flank = np.sqrt(np.logaddexp(0.0, shell * 7.11) / 7.11)
            dist = self.wing * (
                12.0
                + 88.0 * flank
                + offset * (0.311 + 0.433 * flank)
                + layer * t
                + width * (0.14 - 0.091 * q * q + 0.026 * np.exp(-21 * abs(q)))
            )
            dist += self.wing * (
                0.692 * np.cos(np.pi * t) + 0.184 * np.sin(t * 12.0 + length + 0.7 * q)
            )
        if kind == 18:
            dist += (
                self.wing * (17.6 + 5.6 * ramp(x, 120.0, 356.0)) * ramp(t, 0.238, 0.823)
            )
        p = remap(x, dist, z)
        attribute = np.stack([t * length / PX, face / PX], axis=-1)
        side = self.wing if part == 3 else 0
        if number is None:
            target = coverts(side, *covert, t, q, width / PX * 1.166)
        else:
            target = folded_target(side, number, t, q)
        self.sheet(p, kind, part, attribute, r(0.31, 0.91), t, q, target=target)
        if flight or length > 97:
            path = p[:, len(columns) // 2, :]
            fade = 1.0 - 0.87 * t[:, 0]
            self.cord(
                path,
                0.47 * fade * (0.6 + saber),
                22 if kind == 21 else 19,
                part,
                6,
                airborne=target[:, len(columns) // 2, :],
            )

    def cord(self, p, width, kind, part, steps=9, weight=1, tone=0.43, airborne=None):
        d = unit(np.gradient(p, axis=0))
        x = unit(np.cross(d, [0.0, 1.0, 0.0]))
        y = unit(np.cross(x, d))
        t, a = np.meshgrid(
            np.linspace(0.0, 1.0, len(p)),
            np.linspace(0.0, 2 * np.pi, steps + 1),
            indexing="ij",
        )
        axis = (
            x[:, None, :] * np.cos(a)[:, :, None]
            + y[:, None, :] * np.sin(a)[:, :, None]
        )
        radius = np.broadcast_to(width, len(p))[:, None, None] / PX
        uv = np.stack([t, a / (2 * np.pi)], axis=2)
        target = airborne[:, None, :] + axis * radius
        self.sheet(
            p[:, None, :] + axis * radius,
            kind,
            part,
            uv,
            tone,
            t,
            0,
            weight=weight,
            target=target,
        )

    def fan(self):
        for i in range(12):
            f = (i - 5.5) / 5.5
            self.plume(
                [338 - 16 * f, 358 + 4 * f],
                [51.0 + 42 * f * f + 6 * f, 554 + 26 * f - 27 * f * f],
                16.6,
                15 * f,
                22 * f,
                25,
                -3 * f,
                0.43,
                2,
                number=i,
            )
        for i in range(15):
            f = (i - 7) / 7
            self.plume(
                [348.0, 342.0 + 21 * f],
                [200.0 + 13 * f, 443 + 10 * f],
                13.0,
                10 * f,
                16 * f,
                25,
                6 * f,
                0.2,
                2,
                covert=(0, f),
            )

    def fold(self, side):
        self.wing = side
        r = self.rng.uniform
        starts = [
            (423, 238),
            (451, 251),
            (467, 257),
            (482, 269),
            (473, 272),
            (479, 267),
            (464, 278),
            (449, 284),
            (461, 276),
            (471, 278),
        ]
        tips = [
            (204, 403),
            (169, 426),
            (125, 448),
            (106, 469),
            (97, 474),
            (103, 465),
            (117, 440),
            (136, 420),
            (147, 409),
            (195, 381),
        ]
        for i, (a, b) in enumerate(zip(starts, tips, strict=True)):
            self.plume(
                a,
                b,
                18.9 - i * 0.23,
                10 + i * 2.07,
                3.4,
                18,
                -9.0 + i * 0.43,
                0.73,
                number=i,
            )
        for k in range(13):
            f = k / 12
            a = (506 - 119 * f, 263 - 39 * f)
            b = (365.0 - 209 * f, 391.0 - 19 * f - 47 * f**4 - 9.0 * np.sin(f * 2.13))
            if k == 0:
                self.plume(a, b, 19.0, 28, 3.8, 20, -12, 0.17, covert=(0, 0.08))
            else:
                self.plume(
                    a,
                    b,
                    19.0 + 4 * f,
                    28 + 1.54 * k,
                    3.8,
                    20,
                    -12 + f * 15,
                    0.17,
                    number=10 + k - (k <= 7),
                )
        self.plume(
            (474, 272),
            (338, 413) if side < 0 else (349, 386),
            11.5,
            48,
            3.8,
            21 if side < 0 else 20,
            -3.91,
            0.37,
            number=17,
        )
        arcs = [
            (531, 244, 401, 196, 411, 368, 161, 306, 10, 23, 53),
            (546, 237, 422, 188, 447, 340, 229, 254, 11, 24, 62),
            (544, 225, 434, 180, 481, 319, 261, 248, 10, 22, 71),
            (544, 211, 449, 172, 510, 284, 311, 219, 10, 19, 79),
            (538, 212, 453, 178, 511, 270, 351, 212, 11, 16, 86),
            (537, 203, 466, 171, 518, 242, 382, 193, 10, 13, 92),
        ]
        for j, (rx, ry, sx, sy, tx, ty, ux, uy, count, width, layer) in enumerate(arcs):
            for k in range(count):
                f = (k + r(-0.18, 0.18)) / (count - 1)
                root = (rx + (sx - rx) * f + r(-4, 4), ry + (sy - ry) * f + r(-4, 4))
                end = (
                    tx + (ux - tx) * f + r(-12, 12),
                    ty + (uy - ty) * f + 19.4 * np.sin(f * np.pi) + r(-9, 9),
                )
                self.plume(
                    root,
                    end,
                    width * r(0.93, 1.2),
                    layer + 1.07 * k,
                    2.4,
                    23 if j < 4 else 24,
                    r(-8, 4),
                    0.151,
                    covert=(j, f),
                )
        for j in range(5):
            for k in range(17):
                f = (k + r(-0.39, 0.39)) / 16
                x = 538 - 72 * f - 2.1 * j + r(-3, 4)
                z = 186 - 11 * f + 6.9 * j + 19 * (f - 0.53) ** 2 + r(-5, 5)
                self.plume(
                    (x, z),
                    (x - 29 - 43 * f + r(-7, 12), z + 36 - 22 * f + r(-11, 12)),
                    r(7.9, 15.9),
                    101.0 - j * 1.73,
                    0.34,
                    24,
                    r(-5.0, 3.0),
                    0.024,
                    covert=(4 + j, f),
                )
        for k in range(55):
            f = k / 55.0
            x = 539 - 87 * f + r(-5, 6)
            z = 186 - 8 * f + 19 * (f - 0.46) ** 2 + r(-9, 10)
            a = (x, z)
            b = (x - 29 - 47 * f + r(-6, 12), z + 44 - 35 * f + r(-14, 12))
            self.plume(
                a,
                b,
                r(2.5, 9.0),
                r(101.0, 107.0),
                0.54,
                24,
                r(-8.0, 2.0),
                0.65,
                covert=(9, f),
            )
        stretched = flight_arm(side)
        span = abs(stretched[:, :, 1])
        x = 486.0 - 231.0 * span + 127.0 * stretched[:, :, 0]
        y = side * (48.0 + 29.0 * span + 75.0 * stretched[:, :, 2])
        z = 246.0 + 129.0 * span - 223.0 * stretched[:, :, 0]
        uv = np.stack([span, stretched[:, :, 0]], axis=2)
        self.sheet(remap(x, y, z), 0, 3, uv, 0.43, target=stretched)

    def hackles(self, bib=False):
        r = np.random.default_rng(38171).uniform if bib else self.rng.uniform
        t, h = np.meshgrid(
            np.array([0.0, 0.357, 0.645, 0.812, 0.96, 1.0]),
            [-1.0, -0.48, 0.0, 0.49, 1.0],
            indexing="ij",
        )
        if bib:
            n = 1063
            start = r(0.181, 0.268, (n, 1, 1))
            azimuth = r(-1.125, 1.125, (n, 1, 1))
        else:
            n = 3983
            start = r(-0.196, 0.241, (n, 1, 1))
            azimuth = r(-1.276, 1.276, (n, 1, 1))
        throat = ramp(start, 0.116, 0.209)
        length = r(0.014, 0.039, (n, 1, 1)) * (1.0 - 0.28 * throat)
        width = r(0.008, 0.041, (n, 1, 1)) * (1.0 - 0.36 * throat)
        if bib:
            width *= 1.47
            length *= 1.18
        taper = np.sin(np.pi * t) ** 0.76
        angle = np.pi + azimuth + width * h * taper + r(-0.047, 0.052, (n, 1, 1)) * t
        x = start - length * t + 0.00046 * taper * np.cos(1.6 * h + start * 513 + 5 * t)
        down = skin(x, angle)
        pos = adapt(down.reshape(-1, 3)).reshape(down.shape)
        drift = t**1.62 * (1.0 - 0.087 * h * h * taper)
        bend = r(0.0015, 0.0075, (n, 1, 1)) * (1.0 + 0.41 * throat) * drift
        front = (1.0 + 0.22 * np.sin(start * 191)) * (0.71 + 0.29 * throat)
        if bib:
            bend *= 1.21
        pos[:, :, :, 0] += (
            front * np.cos(azimuth) * bend - 0.0013 + throat * 0.0028 * taper
        )
        pos[:, :, :, 1] -= np.sin(azimuth) * bend
        drag = r(0.0015, 0.013, (n, 1, 1)) * drift + 0.0008 * t
        pos[:, :, :, 2] -= drag * (0.42 if bib else 1.0)
        for j in range(n):
            uv = np.stack([t * length[j], width[j] * 0.073 * h], axis=-1)
            self.sheet(
                pos[j], 3, 0, uv, r(0.09, 0.91), t, h, weight=0.76, target=down[j]
            )
            self.verts[-1]["flex"][:, 0] = round(
                127 * ramp(start[j, 0, 0], 0.099, 0.243)
            )

    def leg(self, side):
        far = side > 0
        y = side * 32.0
        x = 453.0 + (-18 if far else 13)
        z = rock_at(x, y)
        t = np.linspace(0.0, 1.0, 89)
        path = remap(
            x - 66 * (1 - t) + 4 * np.sin(t * np.pi),
            y + side * 3 * t,
            z - 123 * (1 - t),
        )
        radius = (
            7.03
            - 2.32 * np.sin(t * np.pi)
            + 0.63 * np.exp(-(((t - 0.912) / 0.035) ** 2))
        ) * (0.97 + 0.056 * np.sin(61 * t * np.pi))
        ankle = np.array([-0.099, side * 0.048, -0.068])
        heel = np.array([-0.168, side * 0.036, -0.057])
        extended = ankle + t[:, None] * (heel - ankle)
        self.cord(
            path,
            radius,
            TARSUS,
            4,
            15,
            ramp(1.0 - t, 0.045, 0.92)[:, None],
            airborne=extended,
        )
        for i in [-1, 0, 1, 2]:
            s = np.linspace(0.0, 1.0, 63)
            length = [62, 48, -61, 51][i]
            dx = length * s
            dy = (i if i != 2 else 0.2) * s * 29
            px = x + dx
            py = y + dy - 5 * np.sin(s * np.pi)
            h = rock_at(px, py) - 3.86 - (11.9 if i == 2 else 4.36) * np.sin(s * np.pi)
            thickness = (
                4.12
                - 0.96 * s
                + 0.48 * np.cos(28 * np.pi * s)
                + 1.92 * np.exp(-(((s - 0.89) / 0.075) ** 2))
            )
            tip = np.array([-0.051 if i != 2 else -0.026, 0.011 * i, 0.008])
            toe_air = heel + s[:, None] * tip
            toe_air[:, 2] -= 0.003 * np.sin(np.pi * s)
            self.cord(remap(px, py, h), thickness, ANKLE, 4, 10, 0.0, airborne=toe_air)
            x0, y0, z0 = px[-1], py[-1], h[-1]
            q = s**0.74
            toe = remap(
                x0 + np.sign(length) * 17 * np.sin(q * np.pi * 0.53),
                y0 + 5 * i * q,
                z0 - 5.01 * np.sin(np.pi * q) + 14.45 * q * q,
            )
            hook = toe_air[-1] + np.array([-0.012, 0.001 * i, 0.014]) * s[:, None]
            hook[:, 2] -= 0.004 * np.sin(np.pi * s)
            self.cord(
                toe, 0.087 + 3.16 * (1.0 - q) ** 0.75, CLAW, 4, 10, 0.0, airborne=hook
            )


def rock_at(x, y):
    dx = np.asarray(x) - X
    shift = 0.059 * np.maximum(0.0, -dx - 37.0) ** 1.334
    return (
        467.0
        + 0.00101 * (dx + 183) ** 2
        + 0.00202 * (y - shift) ** 2
        + 2.6 * np.sin(0.055 * dx + 0.02 * y)
        + 1.73 * np.sin(0.014 * dx - 0.07 * y)
    )


def basalt():
    s = Skin()
    tex = cv.imread(str(ROOT / "inputs" / "rock_face_04_disp_2k.png"), -1)
    tex = tex.astype("f") / 65535.0
    if tex.ndim == 3:
        tex = tex[:, :, 0]
    x, y = np.meshgrid(
        np.linspace(-282, 964, 312), np.linspace(-465, 380, 221), indexing="ij"
    )
    a = np.float32(x + 548.0)
    b = np.float32(y + 895.0)
    raw = cv.remap(tex, a, b, cv.INTER_LINEAR, borderMode=cv.BORDER_WRAP)
    height = (raw - np.mean(raw)) / np.std(raw)
    bump = 0.8 + 9.8 * ramp(np.hypot(x - X, y), 77.0, 213.0)
    z = rock_at(x, y) + np.clip(height, -3.3, 3.3) * bump
    fine = cv.remap(tex, a * 3.31, b * 3.31, cv.INTER_LINEAR, borderMode=cv.BORDER_WRAP)
    z += np.clip((fine - np.mean(fine)) / np.std(fine), -2.0, 2.0) * (
        1.28 + 0.116 * bump
    )
    ridge = 20 * np.sin(x * 0.022) + 41 * np.sin(0.015 * y + 0.6)
    slate = ((x + 115.0) * 0.86 - (y + 38.0) * 0.36) + ridge
    z += ramp(np.hypot(x - X, y), 107.0, 318.0) * (
        54 * ramp(-slate, -18.0, 24.0)
        - 27 * ramp(-slate, 42.0, 134.0)
        + 34 * ramp(y + 0.416 * (x - X) + 0.53 * ridge, 131.0, 164.0)
        + 43 * ramp(-y - 0.274 * x + 0.21 * ridge, 81.0, 116.0)
    )
    left = ramp(-x + 0.22 * ridge, 52.0, 257.0)
    right = ramp(x + 0.29 * ridge, 782.0, 951.0)
    z += left * (127 + 201 * left) + 281 * right * right
    z = 1218.0 - np.logaddexp((1218.0 - z) * 0.016, 0.0) / 0.016
    p = remap(x, y, z)
    uv = np.stack([a, b], axis=2) / 2048.0
    s.sheet(p, ROCK, 5, uv, 0.5 + 0.179 * height)
    return s


def build():
    bird = Bird()
    bird.append(*upper())
    bird.hackles()
    bird.hackles(bib=True)
    bird.fan()
    for side in (1, -1):
        bird.fold(side)
        bird.leg(side)
    bird.save("roost")
    rock = basalt()
    rock.save("ledge")
    np.full((rock.n, 2), 63, np.uint8).tofile(OUT / "ledge.ao")
    im = cv.imread(str(ROOT / "inputs" / "rock_face_04_diff_2k.jpg"))
    assert im.shape == (2048, 2048, 3)
    assert cv.imwrite(str(OUT / "rock.webp"), im, [cv.IMWRITE_WEBP_QUALITY, 86])


if __name__ == "__main__":
    build()
