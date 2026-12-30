import argparse

import cv2 as cv
import moderngl as gl
import numpy as np
from narrows import OUT, coast_data, drafts, normal, skylight, unit
from topography import blur

RANGES = [
    ("Blue spur", 2, 2),
    ("East wall", 1, 2),
    ("Vesper", 1, 2),
    ("Hidden channel", 2, 2),
    ("Western divide", 2, 2),
    ("Inland ice", 2, 2),
    ("Needles", 1, 2),
    ("Strait", 2, 2),
]


def mountain(name, sx, sy):
    with np.load(drafts / (name + ".npz")) as ridge:
        full = ridge["P"]
        v = full[::sy, ::sx]
        m = ridge["material"][::sy, ::sx]
        g = ridge["ground"][::sy, ::sx]
    n = normal(full)[::sy, ::sx]
    n = unit(0.57 * n + 0.43 * normal(v))
    snow = m[..., 1]
    stone = m[..., 0]
    centre = g[..., 1]
    hardness = np.clip(
        0.54 * stone + 0.18 * (0.5 + g[..., 2] * 0.27) + 0.28 * (1.0 - centre), 0.0, 1.0
    )
    z = v[..., 2]
    shade = (z - blur(z, 5.7)) / np.maximum(1.0, v[..., 1] * 0.0026)
    shelf = np.clip(0.38 + 0.182 * shade + 0.217 * n[..., 2] + 0.165 * m[..., 2], 0, 1)
    marker = 128 * np.rint(snow * 255) + np.rint(shelf * 127)
    cols = v.shape[1]
    base = np.arange(z.size).reshape(z.shape)[:-1, :-1]
    joints = np.stack(
        [base, base + 1, base + cols, base + 1, base + 1 + cols, base + cols], axis=2
    )
    joints = joints.reshape(-1, 3)
    keep = np.max(z.reshape(-1)[joints], axis=1) > 46
    used = np.unique(joints[keep])
    faces = np.searchsorted(used, joints[keep])
    return (
        v.reshape(-1, 3)[used],
        n.reshape(-1, 3)[used],
        marker.ravel()[used] / 16384,
        hardness.ravel()[used],
        faces,
    )


def elevation(p, faces):
    from visibility import FRAGMENT, VERTEX

    ctx = gl.create_standalone_context(backend="egl", require=430)
    size = 2048, 1664
    depth = ctx.depth_texture(size)
    view = ctx.framebuffer(depth_attachment=depth)
    program = ctx.program(vertex_shader=VERTEX, fragment_shader=FRAGMENT)
    points = np.float32(p - [0.0, 6656.0, 816.0])
    vertex = ctx.buffer(points)
    mesh = ctx.vertex_array(
        program, [(vertex, "3f", "position")], ctx.buffer(np.uint32(faces))
    )
    program["frame"].write(
        np.diag(np.float32([1.0 / 8192.0, 1.0 / 6656.0, -1.0 / 816.0])).tobytes()
    )
    view.use()
    view.clear(depth=1)
    ctx.enable(gl.DEPTH_TEST)
    mesh.render(gl.TRIANGLES)
    values = np.frombuffer(depth.read(), dtype="<f4").reshape(size[::-1])
    heights = np.uint8(np.rint(255.0 * (1.0 - values)))
    assert ctx.error == "GL_NO_ERROR"
    ctx.release()
    assert heights.max() > 230
    if not cv.imwrite(
        str(OUT / "relief.webp"), heights, [cv.IMWRITE_WEBP_QUALITY, 101]
    ):
        raise RuntimeError("Unable to save inland elevation")


def bake(passes):
    pieces = []
    count = 0
    for args in RANGES:
        v, n, mark, rock, faces = mountain(*args)
        pieces.append((v, n, mark, rock, faces + count))
        count += len(v)
    p, n, grain, stone, f = [
        np.concatenate(part, axis=0) for part in zip(*pieces, strict=True)
    ]
    elevation(p, f)
    print("High country", count, "points", len(f), "triangles", flush=True)
    light = np.zeros((count, 4), "f")
    start = 0
    for part in pieces:
        v = part[0]
        cut = start + len(v)
        centre = 0.5 * (v.max(axis=0) + v.min(axis=0))
        radius = np.max(np.linalg.norm(v - centre, axis=1))
        scale = 146.0 / radius
        distance = np.linalg.norm(p - centre, axis=1)
        kept = distance < radius * 1.2
        kept[start:cut] = False
        mask = kept[f].all(axis=1)
        links = np.cumsum(kept) - 1
        near = np.float32((v - centre) * scale)
        other = np.float32((p[kept] - centre) * scale)
        light[start:cut] = skylight(
            near,
            n[start:cut],
            np.uint32(part[-1] - start),
            other,
            np.uint32(links[f[mask]]),
            passes,
            3072,
        )
        start = cut
    position = p / np.float32([64, 64, 8])
    block = coast_data(position, n, grain, stone, light, f)
    (OUT / "divide.bin").write_bytes(block)
    print(len(block), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=int, default=176)
    bake(parser.parse_args().samples)
