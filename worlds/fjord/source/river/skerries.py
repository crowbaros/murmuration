from pathlib import Path

import cv2 as cv
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
DRAFTS = ROOT / "drafts/river"
STEP = 0.0225
WIDTH, HEIGHT = 1664, 896
ORIGIN = 6.0
SHELVES = [
    (-14.96, 19.9, 3.21, 1.82, 1.67, -0.34),
    (-12.53, 18.9, 4.24, 1.12, 0.78, -0.39),
    (-7.82, 18.43, 2.06, 1.17, 0.65, 0.27),
    (-5.31, 17.51, 2.79, 0.98, 0.92, -0.26),
    (-5.53, 18.7, 1.53, 1.69, 1.36, -0.18),
    (-3.76, 16.93, 1.86, 0.62, 0.52, -0.08),
    (-2.13, 17.01, 0.87, 0.53, 0.18, 0.09),
    (-3.83, 15.31, 0.86, 0.46, 0.26, -0.09),
    (-2.91, 12.31, 1.47, 0.73, 0.43, -0.68),
    (-2.67, 11.05, 0.94, 0.46, 0.18, 0.23),
    (-1.72, 11.87, 0.39, 0.29, 0.11, 0.19),
    (-3.05, 8.7, 1.78, 0.93, 0.74, -0.29),
    (2.47, 10.21, 1.37, 0.96, 0.89, 0.38),
    (1.24, 10.07, 0.72, 0.44, 0.36, 0.11),
    (1.83, 9.46, 0.83, 0.48, 0.23, -0.07),
    (0.81, 9.87, 0.42, 0.23, 0.16, 0.27),
    (2.25, 8.62, 0.48, 0.27, 0.14, 0.12),
    (4.94, 11.36, 1.84, 1.03, 0.88, 0.63),
    (3.48, 13.23, 1.62, 0.49, 0.51, 0.22),
    (1.73, 14.03, 0.48, 0.33, 0.22, -0.48),
    (1.15, 21.04, 0.93, 0.51, 0.18, -0.32),
    (5.11, 22.31, 1.63, 1.11, 0.96, -0.26),
    (3.62, 21.74, 1.97, 0.64, 0.32, -0.42),
    (8.6, 21.85, 2.03, 1.16, 1.4, 0.17),
    (10.1, 20.3, 3.41, 1.08, 1.15, -0.34),
    (9.31, 18.74, 1.46, 0.41, 0.37, -0.12),
    (13.54, 17.61, 2.06, 1.29, 1.16, 0.36),
]


def plate():
    data = cv.imread(str(ROOT / "inputs/rock_face_04_disp_2k.png"), -1)
    if data.ndim == 3:
        data = data[:, :, 0]
    f = data.astype("f")
    return (f - f.mean()) / f.std()


def gravel():
    rng = np.random.default_rng(901161)
    bed = np.full((HEIGHT, WIDTH), -1.0, "f")
    y, x = np.mgrid[:HEIGHT, :WIDTH].astype("f")
    y = ORIGIN + STEP * y
    x = STEP * (x - WIDTH // 2)
    slab = plate()

    def noise(freq, a, b):
        return cv.remap(
            slab,
            x * freq + a,
            y * freq + b,
            cv.INTER_LINEAR,
            borderMode=cv.BORDER_WRAP,
        )

    large = noise(211.0, 161.7, 361.0)
    fine = noise(627.0, 673.6, 226.9)
    chips = noise(1176.0, 533.8, 774.9)
    veer = 0.044 * large + 0.016 * fine + 0.0057 * chips
    r = rng.uniform

    def stone(cx, cy, a, b, h, theta):
        size = int((max(a, b) * 1.4 + 0.48) / STEP)
        i = round(cx / STEP) + WIDTH // 2
        j = round((cy - ORIGIN) / STEP)
        window = np.s_[max(0, j - size) : j + size, max(0, i - size) : i + size]
        scatter = np.clip((a + b) * 0.54, 0.18, 1.0) * veer[window]
        dx = x[window] - cx + 1.14 * scatter
        dy = y[window] - cy - 0.86 * scatter
        c, s = np.cos(theta), np.sin(theta)
        u = (c * dx + s * dy) / a
        v = (c * dy - s * dx) / b
        reach = np.hypot(u, v)
        pitch = r(-0.38, 0.39) * u + r(-0.19, 0.37) * v
        swell = 1 + pitch - 0.24 * reach**2
        slope = r(1.74, 4.52)
        for k in range(9):
            angle = (k + r(-0.32, 0.32)) * np.pi * 2 / 9
            edge = r(0.78, 1.13) - np.sin(angle) * u - np.cos(angle) * v
            lip = (0.33 + slope * edge) * r(0.68, 1.41)
            swell = np.minimum(lip, swell)
        scale = h / (h + 0.33)
        length = dx * 0.94 - dy * 0.45 + 1.13 * scatter
        split = length * r(4.46, 9.21) + r(0, 6.28)
        crack = np.maximum(0, 0.48 - np.abs(np.sin(split))) ** 1.4
        z = h * swell - scale * (0.58 * crack + 0.033 * np.cos(2 * split))
        bed[window] = np.maximum(bed[window], z)

    for cx, cy, a, b, h, theta in SHELVES:
        stone(cx, cy, a, b, h, theta)
        for _ in range(int(4 * a + 2)):
            t = r(0, np.pi * 2)
            distance = r(0.66, 1.27)
            dx = distance * a * np.cos(t)
            dy = distance * b * np.sin(t)
            roll = r(0.057, 0.39)
            px = cx + dx * np.cos(theta) - dy * np.sin(theta)
            py = cy + dx * np.sin(theta) + dy * np.cos(theta)
            if abs(px) > 17.3 or py > 24.86:
                continue
            stone(
                px,
                py,
                roll * a,
                max(0.075, roll * b * r(0.76, 1.83)),
                roll * h * r(0.63, 1.61),
                theta + r(-0.37, 0.5),
            )
    bed += (0.75 + 0.67 * np.clip(bed, 0, 1)) * (
        0.063 * large + 0.023 * fine + 0.009 * chips
    )
    for edge in (bed[:1], bed[-1:], bed[:, :1], bed[:, -1:]):
        assert edge.max() < -0.12, edge.max()
    core = cv.GaussianBlur(bed, (7, 7), 0.912)
    top = cv.GaussianBlur(core, (11, 11), 2.2)
    grade = np.hypot(*np.gradient(core)) / STEP
    amount = 0.14 + 0.41 * np.clip(grade - 1.65, 0, 1)
    level = core + amount * (top - core)
    grain = 0.0069 * chips + 0.0041 * fine
    return np.clip(level + grain * np.clip(1.14 - grade, 0, 0.91), -0.1875, 2.47)


def exposure(bed):
    light = np.zeros_like(bed)
    for angle in np.arange(16) * np.pi / 8:
        slope = np.zeros_like(bed)
        for size in (2, 4, 7, 12, 21, 35, 57, 93, 159, 239):
            dx, dy = np.rint(size * np.array([np.cos(angle), np.sin(angle)])).astype(
                int
            )
            distance = np.hypot(dx, dy) * STEP
            shadow = np.roll(bed, (dy, dx), (0, 1)) - bed
            if dy > 0:
                shadow[:dy] = 0
            elif dy < 0:
                shadow[dy:] = 0
            if dx > 0:
                shadow[:, :dx] = 0
            elif dx < 0:
                shadow[:, dx:] = 0
            slope = np.maximum(slope, shadow / distance)
        light += slope / np.sqrt(1.0 + slope * slope)
    return np.clip(1.0 - 1.36 * light / 16, 0.08, 1.0)


def build():
    bed = gravel()
    occlusion = exposure(bed)
    level = np.rint((bed + 0.1875) * 24576).astype("u2")
    rgb = np.stack([np.rint(occlusion * 255), level % 256, level // 256], -1).astype(
        "u1"
    )
    img = DRAFTS / "skerries.webp"
    assert cv.imwrite(str(img), rgb, [cv.IMWRITE_WEBP_QUALITY, 101])
    assert np.array_equal(rgb, cv.imread(str(img)))
    active = cv.dilate(bed, np.ones((3, 3), "u1"))[:-1, :-1] > -0.109
    j, i = np.nonzero(active[::-1])
    base = (HEIGHT - 2 - j) * WIDTH + i
    tri = base[:, None] + [WIDTH, WIDTH + 1, 0, 0, WIDTH + 1, 1]
    assert tri.min() > WIDTH and tri.max() < (HEIGHT - 1) * WIDTH
    tri.astype("<u4").tofile(DRAFTS / "tide.bin")
    print(
        "Skerries",
        2 * len(base),
        "triangles, highest point",
        round(float(bed.max()), 3),
    )


if __name__ == "__main__":
    build()
