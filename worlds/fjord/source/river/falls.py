import argparse

import numpy as np
from narrows import OUT, coast_data, forest_shadow, planting, planting_data, skylight
from topography import Field, card, curve, normal


def channels(z):
    drop = np.clip(
        (np.sqrt(1.61**2 + 19.62 * np.maximum(0.0, 142 - z)) - 1.61) / 9.81, 0.0, 4.02
    )
    below = np.clip(
        (np.sqrt(2.64**2 + 19.62 * np.maximum(0.0, 34 - z)) - 2.64) / 9.81, 0.0, 2.34
    )
    rapids = np.clip((57.0 - z) / 23.0, 0.0, 1.0)
    x = 9.0 - 5.58 * drop + 0.47 * np.sin(10 * drop / 4.02)
    x -= 10 * rapids - 1.1 * np.sin(7 * rapids) + 2.24 * below
    x += 1.26 * np.clip(z - 142.0, 0.0, 21.0)
    y = -4.6 * drop - 26.0 * rapids - 5.71 * below + np.clip(z - 142, 0.0, 21.0) * 4.5
    return x, y


def table(x, z, field):
    ledge = card(
        z,
        [
            (-3, -106),
            (1, -78),
            (4, -56),
            (6, -48),
            (14, -39),
            (28, -39),
            (33, -45),
            (35, -44),
            (47, -31),
            (56.7, -19),
            (60, -4),
            (67, 1),
            (86, 3),
            (121, 9),
            (141, 1.31),
            (142, 1.6),
            (144, 11),
            (155, 54),
            (169, 69),
            (181, 74),
            (222, 94),
        ],
    )
    axis, stream = channels(z)
    dx = x - axis
    bowl = 1.0 - curve(8.0, 81.0, abs(dx))
    flank = curve(64.0, 5.0, z)
    shelf = curve(137.0, 166.0, z)
    f = field.fbm(x, z, 32.0, 5, 1.64, 0.24)
    steep = field.fbm(x, z, 18.1, 5, 1.62, -0.27)
    foot = curve(63.0, 55.0, z)
    shoulder = field.fbm(x, z, 73.0, 5, 1.7, -0.34)
    scar = field.fbm(x, z, 22.0, 5, 0.37, -0.31)
    angle = z - 0.26 * x - 3.13 * f - 1.31 * steep
    face = x + 0.268 * z + 2.3 * steep + 1.57 * shoulder
    ledges = np.tanh(4.92 * field.fbm(x, angle, 12.0, 3, 0.53, 0.017))
    pillar = field.fbm(face, z, 12.8, 4, 4.31, 0.046)
    slabs = field.fbm(face - 0.57 * z, z, 7.2, 4, 3.87, -0.119)
    blocks = field.fbm(face, z, 3.6, 4, 3.43, -0.052)
    cleft = 2.7 * np.tanh(pillar * 2.2) + 1.19 * np.tanh(slabs * 4.1)
    fault = 0.59 * blocks + 1.16 * np.tanh(blocks * 3.1)
    cracks = np.exp(-5.58 * abs(pillar + 0.073)) + 0.61 * np.exp(-5.13 * abs(slabs))
    relief = field.fbm(face, z, 6.21, 4, 1.17, 0.37)
    fracture = field.fbm(x, angle, 4.3, 4, 0.56, 0.47)
    rake = 1.03 * ledges + 1.67 * blocks + 2.18 * cracks
    raw = cleft + fault + 1.12 * relief + 0.71 * fracture + rake
    cross = card(
        x,
        [
            (-224, -106),
            (-187, -86),
            (-139, -77),
            (-113, -45),
            (-81, -54),
            (-62, -40),
            (-53, -37),
            (-39, -21),
            (-31, -18),
            (-20, -12),
            (-9, -3),
            (0, -0.2),
            (11, -1.4),
            (19, -10),
            (28, -21),
            (43, -15),
            (68, -53),
            (94, -66),
            (134, -39),
            (159, -78),
            (218, -137),
        ],
    )
    spread = 0.5 + 0.5 * np.tanh(1.4 * steep + 0.41 * pillar)
    up = curve(130.0, 142.0, z)
    breadth = 3.9 + 5.4 * up * curve(0.0, 14.0, z - 142.0)
    rim = curve(breadth - 1.5, breadth + 1.4 + 1.6 * spread, abs(dx))
    channel = 1.0 - curve(3.8, 15.9 + 2.37 * spread, abs(dx))
    bluff = 1.0 - curve(6.0, 49.0, abs(dx))
    lower = curve(35.0, 55.0, z) * curve(61.0, 56.8, z)
    weathered = 1.0 - 0.65 * curve(114.0, 185.0, z)
    y = ledge + cross * weathered + raw
    y += (6.1 * f + 5.91 * pillar + 3.11 * scar + 7.2 * shoulder) * (
        0.33 + 0.76 * (1.0 - bluff)
    )
    y += 22.0 * (bowl - 1.0) * flank + 8.0 * shelf * scar
    y += (-7.1 + 1.21 * steep) * (1.0 - bowl)
    upper = np.clip(142 - z, 0.0, 28.0) * 0.47
    reveal = curve(35.0, 27.0, z) * 8.0
    head = curve(140.0, 142.0, z)
    erosion = (0.42 + 0.58 * curve(0.0, 6.0, abs(dx))) * (
        0.581 * fracture + 0.384 * blocks + 0.611 * ledges
    )
    bed = stream + 0.27 + erosion - 2.9 * curve(4.0, 12.0, abs(dx))
    knoll = (-5.81 + 2.9 * spread + 1.79 * pillar + 0.65 * raw) * up
    crag = (-1.97 + 0.47 * raw) * curve(65.0, 57.0, z) * curve(28.0, 36.0, z)
    bed += rim * (knoll + crag)
    bed += up * (0.41 * fracture + 0.31 * shelf * blocks + 0.36 * spread)
    inner = stream + 1.73 + upper + 1.96 * scar + 1.66 * f
    back = np.maximum(inner, stream + 1.67 + np.maximum(0.0, upper) * 0.36 + erosion)
    spray = curve(81.0, 137.0, z)
    steeps = 0.973 * raw - 2.4 * np.maximum(0.0, 0.46 - f)
    recess = curve(1.0, 7.0, abs(dx)) * (0.27 + spray * 0.73)
    upper_wall = (back + steeps * recess) * (1 - head) + head * bed
    stage = curve(57.0, 63.0, z)
    trough = reveal + bed + 1.14 * (1.0 - lower)
    stream_bed = (1.0 - stage) * trough + stage * upper_wall
    weight = channel * (1.0 - curve(161.0, 174.0, z))
    y = y * (1.0 - weight) + weight * stream_bed
    y -= np.maximum(0.0, 4.0 - z) * 4.71
    y = np.maximum(y, -103.0) + 69.0 * np.tanh(np.minimum(0.0, y + 103.0) / 69.0)
    return y, blocks, pillar, ledges, fracture, foot, shoulder


def escarpment():
    field = Field(68931)
    s = np.linspace(-1, 1, 783, dtype="f")
    u = -6.0 + 86.0 * s + 136.0 * s**5
    t = np.linspace(-1, 1, 642, dtype="f")
    v = 91.0 + 91.0 * t + 18.0 * t**4 + 24.0 * t**5
    x, z = np.meshgrid(u, v)
    axis, _ = channels(z)
    edge = curve(4.0, 23.0, abs(x - axis))
    shift = field.fbm(x, z, 13.0, 4, 0.417, -0.273)
    fracture = field.fbm(x, z, 4.1, 3, 0.74, 0.13)
    block = field.fbm(x + 0.31 * z, z, 1.81, 3, 3.73, 0.157)
    z += (0.17 + 0.83 * edge) * (
        1.13 * shift + 0.63 * np.tanh(4.6 * shift) + 0.39 * fracture + 0.214 * block
    )
    x += edge * (0.36 * shift + 0.63 * np.tanh(2.8 * block) + 0.31 * fracture)
    y, bands, pillar, shelf, grain, low, soil = table(x, z, field)
    p = np.float32(np.stack([x, y, z], axis=-1))
    n = normal(p)
    exposure = curve(0.117, 0.871, n[:, :, 2])
    w = field.fbm(x + 0.21 * z, y - 0.183 * x, 18.0, 4, 1.31, -0.27)
    soil = 0.26 * soil + 0.48 * w + 0.12 * grain
    spread = curve(0.0, 5.0, z) * curve(212.0, 165.0, z) * curve(135.0, 65.0, abs(x))
    mix = field.fbm(x, z, 4.68, 3, 2.06, 0.36)
    grit = np.clip(
        0.59
        + 0.083 * bands
        + 0.14 * grain
        + 0.113 * shelf
        + 0.096 * np.tanh(1.96 * pillar),
        0.03,
        0.99,
    )
    moss = (
        np.clip(
            0.221 + 0.53 * exposure + 0.094 * mix + 0.169 * soil + 0.134 * low, 0.0, 1.0
        )
        * spread
    )
    mask = curve(4.0, 13.0, abs(x - channels(z)[0]))
    moss *= 0.57 * mask + 0.43
    indices = np.arange(x.size, dtype="u4").reshape(x.shape)
    a, b, c, d = indices[:-1, :-1], indices[:-1, 1:], indices[1:, :-1], indices[1:, 1:]
    diagonal = np.sum((p[:-1, :-1] - p[1:, 1:]) ** 2, axis=2) < np.sum(
        (p[:-1, 1:] - p[1:, :-1]) ** 2, axis=2
    )
    faces = np.where(
        diagonal[:, :, None],
        np.stack([a, b, d, d, c, a], axis=2),
        np.stack([a, b, c, b, d, c], axis=2),
    ).reshape(-1, 3)
    return p.reshape(-1, 3), n.reshape(-1, 3), grit.ravel(), moss.ravel(), faces


def build():
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=int, default=192)
    args = parser.parse_args()
    p, n, grit, moss, f = escarpment()
    axis, _ = channels(p[:, 2])
    roots, spin = planting(p, n, moss * curve(6.1, 15.0, abs(p[:, 0] - axis)))
    roots[:, 3] *= 0.883
    print(
        "Hanging river",
        len(p),
        "points",
        len(f),
        "triangles",
        len(roots),
        "trees",
        flush=True,
    )
    points, faces = forest_shadow(roots, spin)
    centre = np.float32([0.0, -45.0, 96.0])
    scale = 0.47
    light = skylight(
        (p - centre) * scale, n, f, (points - centre) * scale, faces, args.samples, 4096
    )
    out = coast_data(p, n, grit, moss, light, f)
    forest = planting_data(roots, spin)
    (OUT / "cliff.bin").write_bytes(out)
    (OUT / "groves.bin").write_bytes(forest)
    print(len(out), len(forest), flush=True)


if __name__ == "__main__":
    build()
