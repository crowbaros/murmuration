from pathlib import Path

import cv2 as cv
import numpy as np
from scipy.interpolate import PchipInterpolator

cv.setNumThreads(5)
base = Path(__file__).resolve().parents[1]
drafts = base / "drafts"


def sat(x):
    return np.clip(x, 0.0, 1.0)


def curve(a, b, q):
    t = sat((q - a) / (b - a))
    return t * t * (3 - 2 * t)


def card(q, points):
    xx, yy = np.array(points).T
    k = PchipInterpolator(xx, yy)
    return np.float32(0.36 * k(np.clip(q, xx[0], xx[-1])) + 0.64 * np.interp(q, xx, yy))


class Field:
    def __init__(self, seed):
        self.gen = np.random.default_rng(seed)
        self.buffer = self.gen.normal(0, 1, (512, 512)).astype("f")

    def __call__(self, u, v, scale=1, aspect=1, angle=0):
        co = np.float32(np.cos(angle) / scale)
        si = np.float32(np.sin(angle) / scale)
        x, y = self.gen.uniform(0, 390, 2).astype("f")
        a = x + co * u + si * v
        b = y + (co * v - si * u) / aspect
        return cv.remap(
            self.buffer,
            a.astype("f"),
            b.astype("f"),
            cv.INTER_CUBIC,
            borderMode=cv.BORDER_WRAP,
        )

    def fbm(self, u, v, scale, octaves, aspect=1.0, angle=0.0, gain=0.5):
        r = 0
        for i in range(octaves):
            r += self(u, v, scale * 2.07 ** (-i), aspect, angle + 0.13 * i) * gain**i
        return r


def normal(P):
    a, b = np.gradient(P, axis=(0, 1))
    N = np.cross(b, a)
    return N / (1e-12 + np.linalg.norm(N, axis=-1)[:, :, None])


def blur(z, s):
    return cv.GaussianBlur(z, (0, 0), s)


def ridge(
    name,
    origin,
    keys,
    depth,
    seed,
    nx,
    nv,
    snowline=100000,
    near=False,
    erode=1,
    fall=False,
):
    np.random.default_rng(seed)
    field = Field(seed + 5)
    left, right = keys[0][0], keys[-1][0]
    x, v = np.meshgrid(
        np.linspace(left, right, nx, dtype="f"), np.linspace(-1.14, 1.11, nv, dtype="f")
    )
    width = max(p[1] for p in keys)
    sf = width / 155
    s = x + 0.9 * sf * field.fbm(x, v * width, 24 * sf, 3, 2.3)
    footprint = card(s, keys)
    h = np.maximum(footprint, 0)
    q = v * width
    ridge_offset = 4 * sf * field.fbm(s, q, 53 * sf, 4, 2.3) + 18 * sf * field(
        s, q, 148 * sf, 3.0
    )
    taper = 0.23 + 0.77 * np.power(np.minimum(1, h / width), 0.62)
    y = 1000 + ridge_offset + (v + 0.06 * np.sin(np.pi * v)) * depth * taper
    xx = x * (1 + ridge_offset * 0.001)
    z = footprint - np.abs(v) ** 1.72 * (h + 7 * sf)
    r = field.fbm(s, q, 51 * sf, 4, 1.3) * sf
    z += (
        erode
        * (r * 3.9 + sf * field.fbm(s, q, 16 * sf, 4, 1.15) * 1.47)
        * curve(-10, 36, h)
    )
    f = field.fbm(xx, z, 22 * sf, 4, 1.1) * sf
    g = field.fbm(xx, z, 44 * sf, 5, 0.8) * sf
    xx += f * 0.83
    s = xx + z * 0.214 + g * 1.7 + 7 * sf * np.sin(0.021 * xx / sf + q * 0.016 / sf)
    a = z * 0.61 + q * 0.325
    gullies = 0
    for i in range(6):
        d = 2.1 ** (-i)
        ravine = field(s, a, sf * 16 * d, 3.75 - 0.35 * i, 0.125 * (i % 3 - 1))
        gullies += sf * d * (0.5 - np.abs(ravine) + 0.41 * np.exp(-np.abs(ravine) * 4))
    broad = field.fbm(xx, q, 16 * sf, 5, 1.9, 0.24) * sf
    cut = 1.25 * gullies + 2.27 * broad
    cut *= curve(0, 30, h) * (0.29 + 0.71 * curve(0.03, 0.82, abs(v))) * erode
    z += cut * 0.84
    y += cut * np.sign(v) * 1.37
    cliff = 1 - curve(0.06, 0.93, 1 - abs(v))
    strata = field.fbm(xx, q, 35 * sf, 4, 0.78, -0.41) * 1.6
    plane = z / sf - xx / sf * 0.23 + strata
    ledges = np.tanh(3.3 * np.sin(plane * 0.31)) + 0.45 * np.tanh(
        4 * np.cos(plane * 0.80)
    )
    y -= sf * ledges * (0.8 if near else 0.53) * cliff
    z += 0.38 * sf * ledges
    weather = field.fbm(s, a, 6 * sf, 5, 2.1, 0.1)
    z += 0.67 * sf * weather
    y += 0.72 * sf * field.fbm(xx, a, 5 * sf, 4, 0.57, -0.1)
    if near:
        rough = field.fbm(s, a, 6 * sf, 6, 1.35, 0.24)
        joint = field.fbm(xx - 1.02 * z, q + 1.3 * z, 9 * sf, 5, 2.8, 0.57)
        y += sf * (rough * 0.71 + 0.89 * joint + 0.56 * np.tanh(5 * joint))
        xx += sf * joint * 0.45
        z += sf * (0.67 * joint + 0.53 * rough)
    if fall:
        channel = (
            196 + 0.10 * (z - 100) + 2.8 * np.sin(0.073 * z) + 4.5 * curve(82, 85, z)
        )
        channel_mask = (
            curve(9, 1, abs(xx - channel)) * curve(132, 81, z) * curve(5, 25, z)
        )
        y += 4.75 * channel_mask
        z -= 1.42 * channel_mask
    P = np.float32(np.stack([xx, y, z], axis=2) * (origin * 0.001))
    X, Y, Z = np.moveaxis(P, -1, 0)
    if near or fall:
        unit = 1.0 if near else 7.2
        px = X / unit
        pz = Z / unit
        warp = field.fbm(px, pz, 11, 4, 1.45) * 0.54
        strike = px + 0.29 * pz + warp + 0.44 * np.sin(0.43 * pz - 0.03 * px)
        shear = field.fbm(strike, pz, 3.4, 3, 4.8, 0.087)
        joint = field.fbm(strike - 0.68 * pz, pz, 4.1, 3, 3.75, -0.26)
        flutes = field.fbm(strike, pz, 1.34, 3, 5.5, 0.02)
        walls = (
            0.98 * np.tanh(3.2 * shear)
            + 0.72 * shear
            + 0.58 * np.tanh(4.3 * joint)
            + 0.42 * joint
            + 0.42 * np.clip(1.89 * flutes, -0.93, 0.99)
            + 0.54 * np.abs(flutes)
        )
        crack = (
            np.exp(-5.55 * np.abs(shear + 0.34)) * 1.71
            + np.exp(-5.2 * np.abs(joint)) * 0.95
        )
        scarp = 15.2 + 0.048 * (-px - 62) + 1.9 * field.fbm(px, pz, 13.0, 3, 4.5)
        rim = curve(scarp + 11, scarp, pz)
        if near:
            change = curve(-0.28, -0.79, v) * curve(0, 11, h)
            cliff_y = Y + (-0.57 * np.minimum(pz, scarp) + walls + crack) * (
                rim * 0.93 + 0.07
            )
            Y[:] += change * (cliff_y - Y)
            X[:] += change * (0.217 * walls + 0.147 * flutes)
        if fall:
            catchment = curve(124, 321, X) * curve(734, 517, X)
            c = curve(-0.06, -0.4, v) * catchment
            upper = curve(45, 146, Z) * curve(230, 178, Z)
            Y[:] -= c * (111 * upper - 6.5 * walls - 4 * crack)
            X[:] += c * (2.56 * walls - 0.19 * Z + 17)
    if near:
        Z[:] -= curve(34, 87, Z) ** 1.4 * (12.1 + 2.33 * np.cos(0.41 * X))
    N = normal(P)
    spacing = (right - left) / nx
    rock = field.fbm(s, a, 7.7 * sf, 5, 0.98, 0.15)
    shade = (Z - blur(Z, 3.1)) / (origin * 0.001 * spacing)
    shade2 = (Z - blur(Z, 15)) / (origin * 0.001 * spacing)
    curve(0.19, 0.8, N[:, :, 2])
    conc = curve(-0.18, 2.0, -shade - 0.32 * shade2)
    blanket = field.fbm(xx, z, 9 * sf, 5, 1.6, -0.43)
    snow = curve(
        snowline * 0.78,
        snowline + 22,
        Z + snowline * 0.045 * blanket + snowline * 0.085 * conc,
    )
    snow *= curve(0.62, 0.9, N[:, :, 2] + 0.13 * blanket + 0.12 * conc - 0.08)
    patina = field.fbm(xx, z, 19 * sf, 5, 1.19)
    soil = (
        curve(-0.22, 0.79, patina + 0.16 * rock)
        * curve(0.36, 0.91, N[:, :, 2] + 0.22 * conc)
        * curve(1, 10, Z)
    )
    soil *= 1 - curve(160, 460, Z)
    weight = sat(0.76 + 0.17 * rock - 0.19 * conc + 0.11 * patina)
    if near:
        snow *= 0
    attr = np.float32(np.stack([weight, snow, soil], axis=2))
    ground = np.float32(np.stack([N[:, :, 2], conc, patina], axis=2))
    np.savez(drafts / (name + ".npz"), P=P, material=attr, ground=ground)
    print(
        name,
        P.shape,
        np.min(P.reshape(-1, 3), axis=0),
        np.max(P.reshape(-1, 3), axis=0),
        flush=True,
    )


def terrain(high):
    q = 1 if high else 0.53

    def r(n, d, prof, thick, seed, res, lines, *a, **kw):
        ridge(n, d, prof, thick, seed, int(res * q), int(lines * q), *a, **kw)

    r(
        "Strait",
        10500,
        [
            (-1420, 6),
            (-870, 104),
            (-742, 62),
            (-655, 100),
            (-605, 136),
            (-527, 82),
            (-414, 108),
            (-334, 79),
            (-294, 93),
            (-235, 79),
            (-137, 53),
            (-91, 46),
            (-67, 42),
            (-52, 34),
            (-28, 42),
            (-8, 48),
            (18, 66),
            (45, 60),
            (76, 87),
            (270, 120),
            (430, 80),
            (489, 51),
            (513, 67),
            (562, 38),
            (638, 65),
            (668, 81),
            (722, 66),
            (829, 127),
            (1300, 10),
        ],
        199,
        710,
        1840,
        206,
        450,
        erode=1.28,
    )
    r(
        "Needles",
        7820,
        [
            (-381, 0),
            (-283, 64),
            (-188, 104),
            (-127, 77),
            (-106, 80),
            (-94, 67),
            (-83, 70),
            (-59, 48),
            (-44, 57),
            (-39, 54),
            (-32, 58),
            (-25, 61),
            (-11, 53),
            (-5, 43),
            (8, 50),
            (23, 41),
            (70, 78),
            (114, 52),
            (150, -9),
        ],
        103,
        93,
        1170,
        237,
        335,
        erode=1.16,
    )
    r(
        "Inland ice",
        6670,
        [
            (299, -4),
            (410, 48),
            (467, 72),
            (492, 68),
            (511, 59),
            (521, 77),
            (538, 94),
            (547, 74),
            (557, 69),
            (570, 53),
            (584, 58),
            (599, 70),
            (614, 60),
            (645, 76),
            (679, 57),
            (753, 93),
            (835, 3),
        ],
        101,
        429,
        944,
        217,
        350,
    )
    r(
        "Western divide",
        4680,
        [
            (-995, -2),
            (-812, 57),
            (-650, 104),
            (-582, 87),
            (-520, 105),
            (-477, 98),
            (-430, 87),
            (-374, 132),
            (-275, 143),
            (-225, 81),
            (-185, 92),
            (-149, 81),
            (-139, 86),
            (-124, 71),
            (-99, 71),
            (-85, 64),
            (-80, 59),
            (-70, 56),
            (-60, 48),
            (-49, 30),
            (-34, 21),
            (-22, 14),
            (-5, -6),
        ],
        156,
        2183,
        1280,
        269,
        425,
    )
    r(
        "Hidden channel",
        4050,
        [
            (-122, -5),
            (-92, 7),
            (-45, 18),
            (-35, 32),
            (-16, 52),
            (-5, 69),
            (6, 74),
            (18, 73),
            (35, 82),
            (49, 83),
            (70, 103),
            (135, 105),
            (211, 100),
            (262, 117),
            (381, 88),
            (470, 73),
            (550, 36),
            (620, 22),
            (710, -3),
        ],
        126,
        73,
        1152,
        251,
        351,
    )
    r(
        "Vesper",
        3080,
        [
            (-186, -12),
            (-76, 4),
            (-45, 13),
            (-4, 27),
            (24, 51),
            (45, 84),
            (64, 103),
            (85, 114),
            (99, 115),
            (106, 121),
            (119, 122),
            (144, 133),
            (167, 132),
            (181, 128),
            (205, 121),
            (222, 122),
            (248, 109),
            (277, 103),
            (310, 115),
            (348, 101),
            (411, 72),
            (466, 55),
            (515, 13),
            (591, -8),
        ],
        178,
        416,
        1521,
        343,
        319,
        erode=1.09,
    )
    r(
        "East wall",
        2110,
        [
            (-198, -4),
            (-31, 1),
            (13, 5),
            (34, 11),
            (58, 19),
            (76, 37),
            (97, 48),
            (116, 53),
            (139, 72),
            (160, 78),
            (174, 80),
            (188, 92),
            (196, 97),
            (209, 102),
            (226, 104),
            (249, 115),
            (281, 131),
            (304, 143),
            (320, 139),
            (346, 131),
            (382, 109),
            (393, 93),
            (417, 87),
            (431, 69),
            (465, 52),
            (485, 47),
            (501, 32),
            (529, 18),
            (574, 7),
            (604, -6),
        ],
        204,
        5821,
        1792,
        420,
        353,
        fall=True,
    )
    r(
        "Rain coast",
        1570,
        [
            (42, -8),
            (96, 3),
            (129, 12),
            (163, 15),
            (180, 24),
            (219, 27),
            (256, 43),
            (283, 47),
            (303, 45),
            (328, 46),
            (366, 66),
            (419, 49),
            (454, 37),
            (486, 18),
            (540, 7),
            (586, -8),
        ],
        95,
        1688,
        991,
        251,
        erode=0.82,
    )
    r(
        "Blue spur",
        1760,
        [
            (-795, -12),
            (-698, 78),
            (-646, 67),
            (-606, 39),
            (-560, 58),
            (-463, 128),
            (-306, 158),
            (-240, 128),
            (-175, 92),
            (-143, 86),
            (-114, 79),
            (-97, 71),
            (-80, 46),
            (-65, 43),
            (-52, 30),
            (-45, 21),
            (-32, 9),
            (-24, -2),
        ],
        140,
        992,
        1192,
        234,
    )
    r(
        "East cape",
        1085,
        [
            (398, -8),
            (461, 3),
            (481, 12),
            (524, 16),
            (559, 22),
            (582, 25),
            (603, 30),
            (644, 29),
            (686, 39),
            (748, 59),
            (888, 70),
            (950, -5),
        ],
        78,
        880,
        910,
        226,
        erode=0.56,
    )
    r(
        "Black head",
        315,
        [
            (-606, -2),
            (-567, 23),
            (-554, 52),
            (-541, 67),
            (-523, 77),
            (-481, 138),
            (-450, 162),
            (-422, 205),
            (-407, 225),
            (-380, 245),
            (-347, 278),
            (-334, 266),
            (-319, 252),
            (-295, 218),
            (-283, 198),
            (-264, 182),
            (-241, 162),
            (-214, 150),
            (-197, 141),
            (-178, 119),
            (-162, 111),
            (-149, 102),
            (-133, 87),
            (-123, 76),
            (-110, 71),
            (-95, 57),
            (-78, 42),
            (-68, 33),
            (-59, 24),
            (-55, 13),
            (-46, -6),
        ],
        291,
        279,
        1732,
        646,
        near=True,
        erode=0.59,
    )


if __name__ == "__main__":
    import sys

    terrain("--fine" in sys.argv)
