import json
import math
import subprocess

import numpy as np

from measure import wayland


def project_point(point, view, size):
    x, y, z = point
    a, b, w, h = view
    if min(y, w, h) <= 0 or not all(map(math.isfinite, (*point, *view))):
        raise ValueError("Invalid projection")
    return [
        size[0] * (0.5 + (2.85 * x / y - a) / w),
        size[1] * (0.5 + (0.786 + 2.85 * (5.3 - z) / y - b) / h),
    ]


def sample_flight(scene, shot):
    return sample_times(
        scene, shot, [shot.at + i / shot.fps for i in range(shot.frames)]
    )


def sample_times(scene, shot, times):
    width, height = shot.size
    request = {
        "width": width,
        "height": height,
        "view": shot.cue,
        "moment": shot.moment,
        "seed": shot.seed,
        "options": {"locked": shot.locked, "reduced": shot.gentle},
    }
    queries = "".join(json.dumps({**request, "time": t}) + "\n" for t in times)
    data = subprocess.check_output(
        ["node", scene / "source/river/sampler.mjs"],
        input=queries,
        text=True,
        timeout=90,
    )
    frames = [json.loads(line) for line in data.splitlines()]
    if len(frames) != len(times):
        raise ValueError("Missing flight sample")
    return frames


def read_frames(command, size, count):
    width, height = size
    with subprocess.Popen(command, stdout=subprocess.PIPE) as player:
        try:
            pixels = np.empty((height, width, 4), dtype=np.uint8)
            for index in range(count):
                if player.stdout.readinto(pixels) != pixels.nbytes:
                    raise ValueError(f"Incomplete capture at {index}")
                yield pixels
            if player.stdout.read(1) or player.wait(timeout=15):
                raise RuntimeError("Unexpected recording output")
        finally:
            wayland.stop(player)
