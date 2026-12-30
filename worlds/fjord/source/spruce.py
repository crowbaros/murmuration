from math import cos, pi, sin, sqrt
from pathlib import Path

import numpy as np

root = Path(__file__).resolve().parents[1]
drafts = root / "drafts"


class Canopy:
    def __init__(self, seed):
        self.rng = np.random.default_rng(seed)
        self.vert = []
        self.faces = []
        self.color = []

    def pole(self, centers, radii, sides, col):
        centers = np.float32(centers)
        radii = np.float32(radii)
        d = centers[-1] - centers[0]
        d /= np.linalg.norm(d)
        a = np.cross(d, [1, 0, 0]) if abs(d[0]) < 0.7 else np.cross(d, [0, 1, 0])
        a /= np.linalg.norm(a)
        b = np.cross(a, d)
        index = len(self.vert)
        p = np.arange(sides) * 2 * pi / sides
        ring = np.cos(p)[:, None] * a + np.sin(p)[:, None] * b
        points = centers[:, None, :] + ring[None, :, :] * radii[:, None, None]
        self.vert.extend(points.reshape(-1, 3))
        self.color.extend([col] * (sides * len(centers)))
        for j in range(len(centers) - 1):
            for i in range(sides):
                f = index + j * sides + i
                g = index + j * sides + (i + 1) % sides
                self.faces.extend([(f, f + sides, g + sides), (f, g + sides, g)])

    def spire(self, age, style):
        r = self.rng

        def random(a, b):
            return r.uniform(a, b)

        lean = np.array([random(-0.032, 0.029), random(-0.019, 0.018), 0])

        def core(z):
            return (
                np.array([0.0032 * sin(z * 10.4 + 0.6), 0.00155 * cos(z * 10), z])
                + z * z * lean
            )

        stages = 32 if age else 16
        z = np.linspace(-0.055, 1.003, stages)
        trunk = 0.0104 if style != 3 else 0.008
        self.pole(
            [core(t) for t in z],
            trunk * (1.09 - 0.968 * z) ** 1.11,
            9 if age else 5,
            0.02,
        )
        if age:
            levels = int(random(21, 30))
            bare = {0: 0.07, 1: 0.17, 2: 0.32, 3: 0.25}[style]
            drape = random(0.32, 0.52)
            radius = [0.249, 0.222, 0.19, 0.214][style] * random(0.87, 1.1)
            rotation = random(0, 6.28)
            for j in range(levels + 1):
                u = j / levels
                h = 0.058 + 0.93 * (1 - (1 - u) ** 1.09) + random(-0.009, 0.012)
                branches = r.integers(5, 9)
                rotation += random(1.58, 2.8)
                rz = radius * (1 - h) ** 0.77 * min(1, 0.71 + h * 1.92)
                rz *= 1 + 0.14 * sin(j * 1.78)
                for k in range(branches):
                    if r.random() < (0.125 if h < 0.68 else 0.07):
                        continue
                    a = rotation + 2 * pi * k / branches + random(-0.21, 0.21)
                    ca, sa = cos(a), sin(a)
                    f = np.array([ca, sa, 0])
                    side = np.array([-sa, ca, 0])
                    up = np.array([0, 0, 1.0])
                    z0 = h + random(-0.008, 0.008)
                    start = core(z0)
                    dead = bool(h < bare + random(-0.035, 0.035) or r.random() < 0.067)
                    size = rz * random(0.65, 1.34)
                    if dead:
                        size *= random(0.32, 0.87)
                    swing = random(-0.14, 0.15)
                    b = random(-0.31, 0.05) + h**2 * 0.57
                    lift = random(0.24, 0.58)
                    hang = drape * random(0.54, 1.28) * (1 - h * 0.73)

                    def branch(
                        t,
                        start=start,
                        size=size,
                        f=f,
                        side=side,
                        swing=swing,
                        up=up,
                        b=b,
                        hang=hang,
                        lift=lift,
                    ):
                        return start + size * (
                            f * t
                            + side * swing * t * t
                            + up
                            * (
                                b * t
                                - hang * np.sin(t * pi) * 0.47
                                + lift * t**4 * 0.57
                            )
                        )

                    rr = max(0.00048, 0.0027 * size / 0.157)
                    self.pole(
                        [branch(t) for t in [0, 0.39, 0.74, 1]],
                        [rr, rr * 0.77, rr * 0.37, 0.000086],
                        4,
                        0.042,
                    )
                    if dead:
                        continue
                    count = int(11 + size * 38)
                    c = random(0.26, 0.76)
                    for l in range(count):
                        t = (l + random(0.03, 0.83)) / count
                        sideflag = 1 if l % 2 else -1
                        base = branch(t)
                        size1 = (
                            size
                            * random(0.163, 0.325)
                            * (0.45 + 0.55 * sin(t**0.65 * pi))
                            + 0.002
                        )
                        sidev = side * sideflag * random(0.38, 0.91)
                        droop = -random(0.19, 0.94) * (1.32 - t) + 0.29 * t + 0.31 * h
                        stem = size1 * (sidev + f * random(0.31, 0.89) + up * droop)
                        self.spray(base, stem, up, f, c, random(0.28, 0.60), r)
                        if l % 3 == 1 or h > 0.79:
                            self.spray(
                                base,
                                0.76
                                * size1
                                * (f * 0.59 + up * random(-0.72, 1.22) + sidev * 0.25),
                                side,
                                up,
                                c + 0.14,
                                0.36,
                                r,
                            )
            self.spray(
                core(0.93),
                np.array([0.001, 0, 0.089]),
                np.array([1, 0, 0]),
                np.array([0, 1, 0]),
                0.91,
                0.12,
                r,
            )
        else:
            rot = random(0, pi)
            for j in range(15):
                h = 0.065 + j * 0.066
                for i in range(5):
                    a = rot + i * 2 * pi / 5
                    c = random(0.23, 0.87)
                    size = 0.186 * (1 - h) ** 0.82 * random(0.63, 1.4)
                    f = np.array([cos(a), sin(a), 0])
                    side = np.array([-sin(a), cos(a), 0])
                    up = np.array([0, 0, 1])
                    base = core(h + random(-0.029, 0.029))
                    stem = size * (f + up * random(-0.86, 0.29)) + up * 0.036
                    self.spray(base, stem, up, side, c, 0.34, r, small=True)
                rot += 2.61

    def spray(self, b, stem, up, f, c, w, r, small=False):
        le = sqrt(stem.dot(stem))
        cross = (
            np.array(
                [
                    stem[1] * up[2] - stem[2] * up[1],
                    stem[2] * up[0] - stem[0] * up[2],
                    stem[0] * up[1] - stem[1] * up[0],
                ]
            )
            / le
        )
        cross = le * w * cross
        apex = b + stem + up * (le * 0.12)
        mid = b + stem * 0.55
        offset = le * w * up
        k = len(self.vert)
        if small:
            self.vert.extend(
                [b, mid + cross, mid - cross, apex, mid + offset, mid - offset * 1.69]
            )
            self.faces.extend(
                [
                    (k, k + 1, k + 2),
                    (k + 3, k + 2, k + 1),
                    (k, k + 4, k + 5),
                    (k + 3, k + 5, k + 4),
                ]
            )
            self.color.extend([c * 0.45, c, c, c * 0.82, c * 0.84, c * 0.59])
        else:
            self.vert.extend(
                [
                    b,
                    mid + cross,
                    mid - cross,
                    apex,
                    mid + offset * 0.66,
                    mid - offset,
                    mid + stem * 0.25 - cross * 0.87 - offset * 0.39,
                    mid + stem * 0.17 + cross * 1.33 - offset * 0.72,
                ]
            )
            self.faces.extend(
                [
                    (k, k + 1, k + 4),
                    (k, k + 4, k + 2),
                    (k + 3, k + 4, k + 6),
                    (k + 3, k + 7, k + 4),
                    (k, k + 5, k + 4),
                    (k + 3, k + 4, k + 5),
                    (k + 1, k + 5, k + 7),
                    (k + 2, k + 6, k + 5),
                ]
            )
            self.color.extend(
                [c * 0.42, c, c * 0.91, c + 0.12, c + 0.14, c * 0.62, c * 0.9, c * 0.87]
            )

    def save(self, path):
        np.savez(
            drafts / path,
            P=np.float32(self.vert),
            F=np.int32(self.faces),
            S=np.float32(self.color),
        )


def prepare():
    for i in range(12):
        c = Canopy(48211 + i * 7)
        c.spire(i < 8, i % 4)
        c.save(f"Fir{i:02d}")
        print("Tree", i, len(c.vert), len(c.faces), flush=True)


if __name__ == "__main__":
    prepare()
