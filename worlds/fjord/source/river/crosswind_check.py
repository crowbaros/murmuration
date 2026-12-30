import cv2 as cv
import moderngl as gl
import numpy as np
from air_check import ASPECTS, margin
from glide_check import Silhouette
from scope import Scope, shader

SEEDS = [9801, 1, 2, 7, 9, 13, 47, 83, 104, 142, 571, 1137, 816, 77018]


def picture(source, dt, seed=9801, **options):
    return source.fetch(58 + float(dt), 1200, "crosswind", seed, **options)


def position(source, test, shot):
    [bird] = [b for b in shot["cast"] if b["uPassing"][0] == 0]
    assert bird["quality"]
    return test.measure(source, shot, bird)


def frame(source, test, locked):
    minimum, join, angle = 1, 1, 1
    lines = {
        (7680, 2160): [(0, 0.5)],
        (11520, 2160): [(0, 1 / 3), (0, 2 / 3)],
        (3840, 4320): [(1, 0.5)],
        (5344, 2560): [(0, 3872 / 5344)],
    }
    times = np.linspace(-0.38, 0.46, 13) if locked else np.linspace(-6.0, 6.0, 43)
    for seed in SEEDS:
        for dt in times:
            shot = picture(source, dt, seed, locked=locked)
            pts, eye, ice, dorsal = position(source, test, shot)
            minimum = min(minimum, margin(pts).min())
            if abs(dt) < 0.23 and shot["pursuit"]["side"] == 1:
                angle = min(angle, dorsal)
            if abs(dt) < (0.21 if locked else 0.81):
                for axis, line in lines.get(source.size, []):
                    join = min(join, abs(eye[axis] - line), abs(ice[axis] - line))
    print(
        "Shore" if locked else "Bank",
        source.size,
        round(float(minimum), 4),
        round(float(join), 4),
        round(float(angle), 4),
        flush=True,
    )

    assert minimum > 0.043 and join > 0.039 and angle > 0.48


def contact(source, test):
    trace = (
        shader("quill.glsl")
        + """
out vec2 tip;
void main() {
    tip=pointOfContact(uBrush.x);
    gl_Position=vec4(0.,0.,0.,1.);
}"""
    )
    program = source.ctx.program(vertex_shader=trace, varyings=["tip"])
    probe = source.ctx.vertex_array(program, [])
    xy = source.ctx.buffer(reserve=8)
    for seed in SEEDS:
        lowest, error = 1, 0
        entries = []
        wet = 0
        for dt in np.linspace(-0.78, 0.79, 51):
            shot = picture(source, dt, seed)
            position(source, test, shot)
            i = np.argmin(test.positions[:, 2])
            x, y, z = test.positions[i]
            lowest = min(lowest, z)
            entries.append((shot["pursuit"]["time"], z))
            if z >= 0:
                continue
            wet += 1
            t, side, _, _ = shot["common"]["uBrush"]
            _, _, begin, end = shot["common"]["uQuill"]
            assert side != 0 and int(test.parts[i]) == (3282 if side > 0 else 4306)
            assert begin - 0.003 < t < end + 0.003
            source.tune(program, shot["common"])
            probe.transform(xy, mode=gl.POINTS, vertices=1)
            projected = np.frombuffer(xy.read(), "f")
            error = max(error, np.linalg.norm(projected - [x, y]))
        times, heights = np.asarray(entries).T
        crossings = np.flatnonzero(np.diff(heights < 0))
        assert len(crossings) == 2
        _, _, begin, end = picture(source, 0, seed)["common"]["uQuill"]
        for i, when in zip(crossings, (begin, end), strict=True):
            dt = times[i + 1] - times[i]
            contact_time = times[i] - dt * heights[i] / (heights[i + 1] - heights[i])
            assert abs(contact_time - when) < 0.00065, (seed, contact_time, when)
        print(
            "Contact",
            seed,
            wet,
            round(float(lowest), 6),
            round(float(error), 6),
            flush=True,
        )
        assert -0.0063 < lowest < -0.0048 and error < 0.00073 and wet > 11


def wake(source):
    for seed in (7, 9801):
        for dt in (-0.76, 0.19, 0.52, 1.04, 4.93):
            shot = picture(source, dt, seed)
            source.paint(shot)
            first = source.read()
            shot["common"]["uBrush"] = [0, 0, 0, 0]
            source.paint(shot)
            difference = np.max(np.abs(np.int16(first) - source.read()), axis=2)
            count = int((difference > 7).sum())
            print("Spray", seed, dt, count, int(difference.max()), flush=True)
            if dt < 0 or dt > 4:
                assert count == 0
            else:
                assert count > 24 and difference.max() > 25


def water_motion(source):
    def water(t):
        source.paint(picture(source, t))
        frame = cv.resize(source.read(), (384, 216), interpolation=cv.INTER_AREA)
        return cv.cvtColor(frame[145:], cv.COLOR_BGR2GRAY)

    changes = [
        cv.absdiff(water(t), water(t + 1 / 60)).mean()
        for t in np.arange(-7, 7.01, 0.275)
    ]
    print(
        "Water during the bank",
        np.percentile(changes, [50, 95, 100]).round(3),
        flush=True,
    )
    assert max(changes) < 9.2


def main():
    source = Scope(1280, 720)
    try:
        water_motion(source)
        wake(source)
        test = Silhouette(source.ctx)
        contact(source, test)
        for size in [*ASPECTS, (5344, 2560)]:
            source.size = size
            frame(source, test, False)
            frame(source, test, True)
    finally:
        source.close()


if __name__ == "__main__":
    main()
