import numpy as np
from scipy.spatial.transform import Rotation

from choreography import BLINKS, CAMERAS, FPS, SECONDS, framing
from plumage import BONES, SIZE, pose

CORNEA = np.array([11.404, -3.178, 32.825])
LUMA = np.array([0.2126, 0.7152, 0.0722])


def project(t, track):
    position = CORNEA
    action = pose(t)
    for name in ("Gaze", "Poise"):
        angles, offset = action[name]
        pivot = BONES[name][0] * SIZE
        position = (
            Rotation.from_euler("xyz", angles, degrees=True).apply(position - pivot)
            + pivot
            + offset
        )
    shot = framing(t, track)
    axis = np.array([1, -1, 1])
    lens = axis * shot.eye
    forward = axis * shot.target - lens
    forward /= np.linalg.norm(forward)
    right = np.cross(forward, [0, 0, 1])
    right /= np.linalg.norm(right)
    up = np.cross(right, forward)
    ray = position - lens
    scale = shot.focal / (36 * (ray @ forward))
    return (
        float(0.5 + scale * (ray @ right)),
        float(0.5 - 2.4 * scale * (ray @ up)),
        float(0.30 * scale),
    )


def cameras():
    return {
        name: [project(i / FPS, name) for i in range(FPS * SECONDS)] for name in CAMERAS
    }


def window(position):
    x, y, radius = position
    width = max(0.33, 70 * radius)
    left = max(0, min(1 - width, x - 0.402 * width))
    top = max(0, min(1 - width, y - 0.455 * width))
    return [round(v, 7) for v in (left, top, width)]


def windows():
    return {
        name: [window(position) for position in readings]
        for name, readings in cameras().items()
    }


def eye(image, position):
    height, width = image.shape[:2]
    u, v, r = position
    x, y, radius = round(u * width), round(v * height), r * width * 0.69
    d = int(np.ceil(radius))
    patch = image[y - d : y + d + 1, x - d : x + d + 1]
    mask = np.hypot(*np.mgrid[-d : d + 1, -d : d + 1]) <= radius
    return float(np.median(patch[mask] @ LUMA))


def blinks(levels):
    readings = np.asarray(levels)
    if len(readings) != FPS * SECONDS or not np.isfinite(readings).all():
        raise ValueError("Missing eye samples")
    results = []
    for t in BLINKS:
        center = round(t * FPS)
        before = readings[center - 13 : center - 6]
        after = readings[center + 7 : center + 14]
        normal = float(np.median(np.concatenate((before, after))))
        section = readings[center - 6 : center + 7]
        high = float(np.max(section))
        raised = np.flatnonzero(section > normal + 0.51 * (high - normal)) - 6
        if (
            high - normal < 27
            or len(raised) < 3
            or len(raised) > 10
            or 0 not in raised
            or np.any(np.diff(raised) != 1)
        ):
            raise ValueError(f"Check the eye near frame {center}")
        results.append([center + int(raised[0]), center + int(raised[-1])])
    return results
