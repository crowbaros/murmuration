import struct
import sys
from pathlib import Path

import cv2 as cv
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from spruce import Canopy, drafts

OUT = drafts / "river"
TILE = 256


class Spruce(Canopy):
    def __init__(self, seed):
        super().__init__(seed)
        self.limbs = []
        self.needles = []

    def pole(self, centers, radii, sides, col):
        self.limb = np.array(centers)
        self.bud = True
        for i in range(len(centers) - 1):
            a, b = centers[i : i + 2]
            if max(a[2], b[2]) < 0.194:
                continue
            self.limbs.append([*a, radii[i] * 64, *b, radii[i + 1] * 64])

    def spray(self, b, stem, up, f, c, w, r, small=False):
        if b[2] < 0.2:
            return
        length = np.linalg.norm(stem)
        apex = b + stem + up * (length * 0.066)
        if w > 0.15:
            origin = self.limb[:-1]
            axis = np.diff(self.limb, axis=0)
            u = np.clip(
                np.sum((b - origin) * axis, axis=1) / np.sum(axis * axis, axis=1), 0, 1
            )
            joints = origin + u[:, None] * axis
            b = joints[np.argmin(np.linalg.norm(joints - b, axis=1))]
            if self.bud:
                self.bud = False
                tip = self.limb[-1]
                outward = axis[-1]
                left = np.array([-outward[1], outward[0], 0])
                for i in range(3):
                    p = tip - (0.21 + i * 0.28) * outward
                    aim = (
                        tip
                        + (0.48 - i * 0.37) * outward
                        + np.sin(i * 4.1) * 0.56 * left
                    )
                    aim[2] += 0.062 * np.linalg.norm(outward)
                    self.needles.append([*p, -0.31, *aim, min(1, c + 0.123)])
        self.needles.append([*b, -w, *apex, min(1, c)])

    def encode(self):
        lengths = [len(self.limbs), len(self.needles)]
        nodes = np.array(self.limbs + self.needles)
        assert np.max(abs(nodes)) < 32767 / 30000
        payload = np.rint(nodes * 30000).astype("<i2")
        assert np.all(np.any(payload[:, :3] != payload[:, 4:7], axis=1))
        return struct.pack("<II", *lengths) + payload.tobytes()


def frond(seed):
    rng = np.random.default_rng(seed)
    r = rng.uniform
    size = TILE * 4
    image = np.zeros((size, size), dtype=np.uint8)

    def shoot(a, b, width, brightness):
        p, q = np.rint(np.array([a, b]) * size).astype(np.int32)
        cv.line(
            image,
            tuple(p),
            tuple(q),
            brightness,
            max(1, round(width * size)),
            cv.LINE_AA,
        )

    def fan(a, b, weight):
        line = b - a
        normal = np.array([line[1], -line[0]]) / np.linalg.norm(line)
        n = round(np.linalg.norm(line) * r(80, 140))
        bend = normal * r(-0.043, 0.043)

        def stem(t):
            return a + line * t + bend * np.sin(t * np.pi)

        for i in range(n):
            t = i / n
            point = stem(t)
            shoot(point, stem((i + 1) / n), 0.003 + weight * (1 - t), 255)
            for sign in [-1, 1]:
                at = (i + r(0.05, 0.98)) / n
                origin = stem(at)
                reach = r(0.021, 0.069) * (1 - 0.54 * at**3)
                tip = origin + reach * (
                    normal * sign * r(0.19, 0.94) + line * r(0.75, 1.6)
                )
                shoot(origin, tip, r(0.0028, 0.008), int(r(146, 256)))

    def spine(t):
        return np.array(
            [0.5 + 0.021 * (np.sin(7 * t + seed) - np.sin(seed)), 0.015 + 0.867 * t]
        )

    for j in range(13):
        t = (j + r(0.11, 0.85)) / 15
        hand = (-1) ** j
        span = (1 - t**1.67) * r(0.173, 0.368)
        p = spine(t)
        end = p + np.array([hand * span, (1 - t) ** 0.58 * r(0.18, 0.374)])
        fan(p, end, 0.011)
        if j < 10:
            root = p * 0.41 + end * 0.59
            fan(root, root + np.array([hand * r(0.017, 0.109), r(0.037, 0.139)]), 0.006)
    for j in range(14):
        a = spine(j / 14)
        d = spine((j + 1) / 14)
        shoot(a, d, 0.022 - j * 0.00097, 255)
    fan(spine(0.76), np.array([0.5, 0.972]), 0.012)
    return cv.resize(image, (TILE, TILE), interpolation=cv.INTER_AREA)


def main():
    OUT.mkdir(exist_ok=True)
    forest = []
    for i in range(5):
        tree = Spruce(48211 + i * 7)
        tree.spire(True, i % 4)
        forest.append(tree.encode())
        print("Crown", i, len(tree.limbs), len(tree.needles))
    (OUT / "spruce.bin").write_bytes(b"".join(forest))
    maps = [frond(24781 + i) for i in range(4)]
    atlas = np.block([maps[:2], maps[2:]])
    assert cv.imwrite(str(OUT / "fronds.webp"), atlas, [cv.IMWRITE_WEBP_QUALITY, 89])


if __name__ == "__main__":
    main()
