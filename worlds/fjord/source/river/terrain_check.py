import struct

import numpy as np
from scope import DRAFTS


def bounds(terrain, forest):
    block = (DRAFTS / terrain).read_bytes()
    n, m = struct.unpack_from("<II", block)
    vertices = (
        np.frombuffer(block, "<i2", count=n * 8, offset=8).reshape(n, 8)[:, :3] / 128
    )
    triangles = np.frombuffer(block, "<u4", count=m, offset=8 + n * 16).reshape(-1, 3)
    face = vertices[triangles]
    low = face.min(axis=1)
    high = face.max(axis=1)
    woods = (DRAFTS / forest).read_bytes()
    near, far = [low], [high]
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
        near.append(np.column_stack((x - radius, y - radius, z - 1)))
        far.append(np.column_stack((x + radius, y + radius, top)))
    assert pos == len(woods)
    return np.concatenate(near), np.concatenate(far)
