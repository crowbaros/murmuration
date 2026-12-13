import struct

import cv2 as cv
import numpy as np
from air_check import ASPECTS, margin
from glide_check import Silhouette
from scope import DRAFTS, Scope

SEEDS = [
    1,
    6,
    12,
    31,
    53,
    57,
    76,
    91,
    193,
    208,
    225,
    607,
    817,
    1188,
    1580,
    9801,
    55169,
    311884,
]


def follow(camera, seed, t):
    return camera.fetch(float(t), 1040, "narrows", seed)


def course(camera, seed):
    site = follow(camera, seed, 0)["reach"]["site"]
    turn = site["stride"] * (115.57 + 0.94 * site["turn"])
    return site["stride"], turn


def banks():
    block = (DRAFTS / "narrows.bin").read_bytes()
    n, m = struct.unpack_from("<II", block)
    vertices = (
        np.frombuffer(block, "<i2", count=n * 8, offset=8).reshape(n, 8)[:, :3] / 128
    )
    triangles = np.frombuffer(block, "<u4", count=m, offset=8 + n * 16).reshape(-1, 3)
    face = vertices[triangles]
    low = face.min(axis=1)
    high = face.max(axis=1)
    bounds = np.column_stack((low[:, 0], high[:, 0], low[:, 1], high[:, 1], high[:, 2]))
    woods = (DRAFTS / "stands.bin").read_bytes()
    lines = [bounds]
    pos = 0
    while pos < len(woods):
        n, count, m = struct.unpack_from("<III", woods, pos)
        pos += 12
        tree = (
            np.frombuffer(woods, "<i2", count=n * 8, offset=pos).reshape(n, 8)[:, :3]
            / 24000
        )
        pos += n * 16
        roots = np.frombuffer(woods, "<i2", count=count * 8, offset=pos).reshape(
            count, 8
        )
        pos += count * 16 + m * 2
        x, y, z, h = (roots[:, :4] / 128).T
        radius = h * (
            np.linalg.norm(tree[:, :2], axis=1).max() * roots[:, 6] / 16384 + 0.04
        )
        top = z + h * (tree[:, 2].max() + 0.02)
        lines.append(
            np.column_stack((x - radius, x + radius, y - radius, y + radius, top))
        )
    assert pos == len(woods)
    x0, x1, y0, y1, top = np.concatenate(lines).T
    west = x1 < 0
    assert np.all(west | (x0 > 0))
    ranges = np.full((2, 310), 1e3)
    left = np.int32(np.floor(y0)) + 250
    right = np.int32(np.floor(y1)) + 250
    limits = np.where(west, -x1, x0)
    for offset in range(1 + (right - left).max()):
        valid = left + offset <= right
        np.minimum.at(
            ranges, (west[valid].astype(int), left[valid] + offset), limits[valid]
        )
    return cv.erode(ranges, np.ones((1, 5), "u1")), top.max()


def clearance(camera, starts):
    banks_x, top = banks()
    closest = np.full(4, 1.0e3)
    camera.size = (11520, 2160)
    for seed, (stride, _) in starts.items():
        paths = []
        for q in np.arange(23.1, 166, 0.5):
            frame = follow(camera, seed, q * stride)
            x, y, z, flip = frame["common"]["uStrait"]
            paths.append((x * flip, y, 5.3 + z, 0))
            for bird in frame["cast"]:
                tag, weight, _, _ = bird["uPassing"]
                if tag == 4 or weight <= 0:
                    continue
                a, b, c, span = bird["uCentre"]
                paths.append(((a + x) * flip, b + y, c + z, span * 1.16))
        x, y, z, radius = np.asarray(paths).T
        idx = np.clip(np.floor(y).astype(int) + 250, 0, banks_x.shape[1] - 1)
        gap = (
            np.maximum(z - top, np.minimum(x + banks_x[1, idx], banks_x[0, idx] - x))
            - radius
        )
        for i, mask in enumerate([radius == 0, radius > 0]):
            closest[i] = min(closest[i], gap[mask].min())
            closest[2 + i] = min(closest[2 + i], (z - radius)[mask].min())
    print(
        "Rock and canopy, water surface, camera then birds",
        closest.round(3),
        flush=True,
    )
    assert min(closest[:2]) > 0.52 and closest[2] > 2.4 and closest[3] > 0.26, closest


def views(camera, body, starts):
    for size in [*ASPECTS, (5344, 2560)]:
        camera.size = size
        edge = np.ones(4)
        centre = 1.0
        angle = 1.0
        for seed, (_, start) in starts.items():
            for q in (-0.38, -0.2, 0, 0.16, 0.31):
                shot = follow(camera, seed, start + 1.751 + q)
                (bird,) = [b for b in shot["cast"] if b["uPassing"][0] == 0]
                points, eye, ice, dorsal = body.measure(camera, shot, bird)
                edge = np.minimum(edge, margin(points))
                angle = min(angle, float(dorsal))
                for x in (eye, ice):
                    if size[0] in (7680, 11520):
                        for col in range(3840, size[0], 3840):
                            centre = min(centre, abs(x[0] - col / size[0]))
                    if size == (3840, 4320):
                        centre = min(centre, abs(x[1] - 0.5))
                    if size == (5344, 2560):
                        centre = min(
                            centre, max(3840 / 5344 - x[0], x[0] - 3904 / 5344)
                        )
        print(size, edge.round(3), round(centre, 3), round(angle, 3), flush=True)
        assert min(edge) > 0.04 and centre > 0.019 and angle > 0.063, (
            size,
            edge,
            centre,
            angle,
        )


def changes(camera):
    def exposure(frame):
        camera.paint(frame, "quiet")
        return camera.read().astype("f")

    for seed in [1, 91, 9801]:
        stride, start = course(camera, seed)

        def clock(u, start=start, seed=seed):
            a, b = start - 26, start + 28
            for _ in range(33):
                t = (a + b) / 2
                shot = follow(camera, seed, t)
                if shot["reach"]["time"] - 1040 < start + u:
                    a = t
                else:
                    b = t
            return (a + b) / 2

        for t in [23 * stride, clock(-1.91), clock(5.56), 166 * stride]:
            past = follow(camera, seed, t - 0.000001)
            future = follow(camera, seed, t + 0.000001)

            def stage(frame):
                return (frame["common"]["uFocus"][1], frame["common"]["uStrait"][3])

            assert stage(past) != stage(future)
            diff = abs(exposure(past) - exposure(future))
            print(
                "Pass boundary",
                seed,
                round(t, 3),
                round(float(diff.mean()), 5),
                int(diff.max()),
                flush=True,
            )
            assert diff.mean() < 0.006 and (diff > 12).mean() < 0.00012
        shot = follow(camera, seed, start + 1.751)
        soft = exposure(shot)
        shot["common"]["uFocus"] = [0, 0]
        shot["lens"] = None
        sharp = exposure(shot)

        def detail(data):
            return np.mean(
                abs(cv.Laplacian(cv.cvtColor(data, cv.COLOR_BGR2GRAY), cv.CV_32F))
            )

        print(
            "Falloff at the turn",
            seed,
            round(float(detail(soft) / detail(sharp)), 4),
            flush=True,
        )
        assert detail(soft) < 0.77 * detail(sharp)


def main():
    screen = Scope(960, 540)
    try:
        changes(screen)
        starts = {seed: course(screen, seed) for seed in SEEDS}
        outline = Silhouette(screen.ctx)
        views(screen, outline, starts)
        clearance(screen, starts)
    finally:
        screen.close()


if __name__ == "__main__":
    main()
