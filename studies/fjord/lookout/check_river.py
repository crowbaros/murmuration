import importlib
import sys
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

from choreography import FPS, SECONDS, framing, membrane
from plumage import BONES, SIZE, pose, read_mesh, weights

TRACKS = {"fixed": "lookout", "moving": "lookout", "detail": "profile"}
SENSOR = np.array([3840, 1600])


def animate(rest, influences, time):
    action = pose(time)

    def bend(points, name):
        angles, shift = action[name]
        root = BONES[name][0] * SIZE
        rotation = Rotation.from_euler("xyz", angles, degrees=True)
        return root + rotation.apply(points - root) + shift

    body = rest * influences["Anchor"][:, None]
    for name in action:
        points = rest if name == "Poise" else bend(rest, name)
        body += bend(points, "Poise") * influences[name][:, None]
    return body


def project(world, time, track):
    camera = framing(time, track)
    axis = [1, -1, 1]
    eye = np.multiply(camera.eye, axis)
    forward = np.multiply(camera.target, axis) - eye
    forward /= np.linalg.norm(forward)
    right = np.cross(forward, [0, 0, 1])
    right /= np.linalg.norm(right)
    up = np.cross(right, forward)
    ray = world - eye
    slopes = np.column_stack([ray @ right, -ray @ up]) / (ray @ forward)[:, None]
    return SENSOR / 2 + SENSOR[0] * camera.focal / 36 * slopes


def compare(scope, projector, rest, influences):
    scope.size = tuple(SENSOR.tolist())
    for track, cue in TRACKS.items():
        peak = 0
        for frame in range(FPS * SECONDS):
            time = frame / FPS
            sample = scope.fetch(time, 387108, cue, locked=track == "fixed")
            command = sample["vigil"]
            blink = command["uVigil"][0]
            assert abs(blink - membrane(time)) < 1e-7, (track, time, blink)
            expected = project(animate(rest, influences, time), time, track)
            actual, _ = projector.project(sample)
            error = abs(actual * SENSOR - expected).max()
            peak = max(peak, error)
        print(
            track, "maximum displacement in pixels", round(float(peak), 4), flush=True
        )
        assert peak < 0.03, (track, peak)


def transition(scope, projector, name):
    scope.size = tuple(SENSOR.tolist())

    def at(time):
        sample = scope.fetch(time, 387108, name)
        uv, _ = projector.project(sample)
        return uv * SENSOR

    for t in [-8.5, -8, -0.25, 12.86, 16.8, 17.37, 23.9, 23.95, 26.3]:
        jump = np.max(abs(at(t + 0.00001) - at(t - 0.00001)))
        assert jump < 0.1, (name, t, jump)
    previous = at(12)
    fastest = 0
    for frame in range(12 * FPS + 1, 28 * FPS + 1):
        current = at(frame / FPS)
        fastest = max(fastest, np.max(abs(current - previous)))
        previous = current
    print(
        name,
        "largest step on the pullback in pixels",
        round(float(fastest), 3),
        flush=True,
    )
    assert fastest < 20, (name, fastest)


def sightlines(scope, river, data):
    kind = data["type"] % 32
    beak = (kind == 11) & (data["where"][:, 0] > 10300)
    eye = (kind == 5) & (data["where"][:, 1] < 0)
    crown = (kind == 2) & (data["where"][:, 2] > 17338)
    selected = data[(beak | eye | crown) & (np.arange(len(data)) % 11 == 0)]
    projector = river.Projection(
        scope.ctx, selected, np.zeros(len(selected), river.AIRSTREAM)
    )
    desks = {
        (3840, 4320): (0, 0, 1, 0.5),
        (5336, 2560): (0, 200 / 2560, 3840 / 5336, 2360 / 2560),
        (7680, 2160): (0, 0, 0.5, 1),
        (7744, 2160): (0, 0, 3840 / 7744, 1),
        (11520, 2160): (1 / 3, 0, 2 / 3, 1),
    }
    checks = [
        0,
        0.91,
        2,
        3.165,
        4,
        5.65,
        6.88,
        7.9,
        8.59,
        9.25,
        10.2,
        11.9,
        13,
        14,
        15,
        16,
        17.3,
        18,
        19.6,
        20,
        21.7,
        23.54,
        24.5,
        25.7,
        26.4,
        28,
        29,
        29.9,
        30.5,
        31.3,
        32.6,
        33.1,
        33.55,
        34,
        34.27,
        34.41,
        34.53,
        34.6,
    ]
    for size in sorted(
        {(512, 1650), (3840, 1600), (5120, 1440), (7680, 4320), *river.ASPECTS, *desks}
    ):
        scope.size = size
        x, y, right, bottom = desks.get(size, (0, 0, 1, 1))
        least = (np.inf,)
        for name in ("lookout", "profile"):
            for locked in (False, True):
                for seed in (9801, 1, 7, 19, 921):
                    for t in checks:
                        shot = scope.fetch(t, 387108, name, seed, locked=locked)
                        pts, _ = projector.project(shot)
                        margins = river.margin((pts - [x, y]) / [right - x, bottom - y])
                        least = min(
                            least, (float(margins.min()), name, locked, seed, t)
                        )
        print(size, "head clearance", least, flush=True)
        assert least[0] > 0.035, (size, least)


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "source/river"))
    river = importlib.import_module("air_check")
    scope = river.Scope(320, 180)
    try:
        points, *_, data = read_mesh(river.OUT, "roost")
        kind = data["type"] % 32
        pick = np.arange(len(data)) % 979 == 0
        pick |= (kind == 5) & (np.arange(len(data)) % 29 == 0)
        selected = data[pick]
        influences = weights(selected)
        assert all(v.max() > 0.75 for v in influences.values())
        projector = river.Projection(
            scope.ctx, selected, np.zeros(len(selected), river.AIRSTREAM)
        )
        print(
            len(selected),
            "vertices in each of",
            FPS * SECONDS * len(TRACKS),
            "frames",
            flush=True,
        )
        compare(scope, projector, points[pick], influences)
        for name in ("lookout", "profile"):
            transition(scope, projector, name)
        sightlines(scope, river, data)
    finally:
        scope.close()


if __name__ == "__main__":
    main()
