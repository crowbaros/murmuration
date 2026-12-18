import argparse
import importlib
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import numpy as np
from PIL import Image
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter1d

from builds import sha

from . import audit, capture, witness

VISIT = witness.AWAKENING[0]
RATE = VISIT.rate
FIRST = 600
STOP = 1200
SLOW = 3
COUNT = (STOP - FIRST) * SLOW
SURVEY = np.arange(FIRST - 40, STOP + 41, 2)
ANGLES = ("brow", "glint", "shore")
MARKS = (0, 315, 720, 966, 1095, 1362, 1782)
SAMPLES = sorted({*MARKS, COUNT - 1, 867, 955, 977, 1050, *range(0, COUNT, RATE)})
SHUTTER = 144


def flight_frame(frame):
    if not -0.5 <= frame < COUNT:
        raise ValueError("Outside the take")
    return FIRST + frame / SLOW


def world_time(frame):
    return VISIT.start + flight_frame(frame) / RATE


def ease(first, last, position):
    s = min(1, max(0, (position - first) / (last - first)))
    return s**3 * (10 + s * (6 * s - 15))


def survey(camera, atlas):
    flock = atlas.Tracks(camera)
    masks = [atlas.eye & (atlas.y * side > 0) for side in (1, -1)]
    if any(m.sum() != 820 for m in masks):
        raise ValueError("The two eyes need 820 birds apiece")
    focus = []
    for n in SURVEY:
        scene = camera.fetch(VISIT.start + float(n) / RATE, 0)
        (group,) = (b for b in scene["flocks"] if b["uWind"][1] == 8)
        positions, depth = flock.positions(scene["common"], group)
        if group["number"] != 38170 or not np.all(depth[atlas.eye] > 0):
            raise ValueError("The survey lost the flock")
        focus.append([np.median(positions[m], axis=0) for m in masks])
    return np.asarray(focus, float)


def guide(centres):
    if centres.shape != (len(SURVEY), 2, 2) or not np.all(
        (centres > 0) & (centres < 1)
    ):
        raise ValueError("Missing or out-of-frame eye positions")
    return CubicSpline(SURVEY, gaussian_filter1d(centres, 6, axis=0), extrapolate=False)


def aim(focus, angle, frame):
    n = flight_frame(frame)
    if angle == "shore":
        return 0.464, 0.412, 1.51
    eyes = focus(n)
    centre = eyes.mean(axis=0)
    if angle == "brow":
        approach = ease(612, 860, n) * ease(1191, 935, n)
        reach = 4.18**approach
        turn = ease(603, 818, n) * ease(1198, 949, n)
        target = centre + [0, 0.006 + 0.051 * (1 - turn)]
        start = [0.5, 0.5]
    elif angle == "glint":
        approach = ease(660, 835, n) * ease(1095, 841, n)
        reach = 1.46 * 7.9**approach
        turn = ease(592, 794, n) * ease(1210, 979, n)
        glance = ease(865, 1050, n)
        eye = eyes[0] + (eyes[1] - eyes[0]) * glance
        target = centre + (eye - centre) * approach
        start = [0.485, 0.410]
    else:
        raise ValueError("Unrecognized view")
    x, y = start + (target - start) * turn
    return x, y, reach


def lens(world, shot):
    a, b, width, height = world
    x, y, reach = shot
    if not (0 < x < 1 and 0 < y < 1 and 1 <= reach < 12):
        raise ValueError("Invalid lens")
    if not all(np.isfinite(world)) or min(width, height) <= 0:
        raise ValueError("Invalid canvas")
    return [
        a + (x - 0.5) * width,
        b + (y - 0.5) * height,
        width / reach,
        height / reach,
    ]


def exposure(camera, shutter, times, focus, angle, frame):
    shutter.begin()
    for dt in times:
        at = frame + dt * RATE
        picture = camera.fetch(world_time(at), 0, locked=angle == "shore")
        common = picture["common"]
        if picture["cast"] or picture["vigil"]:
            raise ValueError("Unexpected foreground encounter")
        if [g["number"] for g in picture["flocks"] if g["uWind"][1] == 8] != [38170]:
            raise ValueError("Missing Awakening flock")
        window = lens(common["uWorld"], aim(focus, angle, at))
        common.update(uView=window, uWorld=window)
        camera.paint(picture, close_flock=True)
        shutter.add()
    shutter.finish(len(times))
    return camera.resolved.read(components=4, alignment=1)


def writer(movie, size, codec):
    limits = (
        ["-maxrate", capture.PANORAMA_RATE, "-bufsize", "600M"]
        if codec == "h264_nvenc"
        else []
    )
    return [
        *capture.input_video(size, "pipe:0"),
        "-filter_threads",
        "4",
        "-vf",
        "vflip," + capture.conversion(),
        *limits,
        *capture.output_video(movie, codec),
    ]


def stamp(pic, size):
    return (
        Image.frombytes("RGBA", size, pic)
        .transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        .convert("RGB")
    )


def adjacent(frame, count):
    return [i for i in (frame - 1, frame + 1) if 0 <= i < count]


def compare(path, size, decoded, index, count):
    reduced = witness.scaled(size, 5)
    with Image.open(path) as still:
        if still.size != size or any(n % 5 for n in size):
            raise ValueError(f"Wrong picture size at {path.name}")
        image = still.convert("RGB").resize(reduced, Image.Resampling.BOX)
        reference = np.asarray(image, np.int16)

    def error(n):
        if n not in decoded or decoded[n].shape != reference.shape:
            raise ValueError(f"Missing decoded picture {n}")
        return np.abs(reference - decoded[n])

    delta = error(index)
    mean = float(delta.mean())
    other = min(float(error(n).mean()) for n in adjacent(index, count))
    if not 0 <= mean < 3 or not mean < other:
        raise ValueError(
            f"Frame differs at {path.name} ({mean:.4f}, nearest {other:.4f})"
        )
    return {
        "mean": mean,
        "peak": int(delta.max()),
        "nearest": other,
        "sha256": sha(path),
    }


def audit_take(movie, size, stills):
    proof = audit.describe(movie, COUNT)
    if proof["max_gop_frames"] > RATE or proof["pixels"] != f"{size[0]}x{size[1]}":
        raise ValueError("Unexpected frame size or time between keyframes")
    required = {j for i in SAMPLES for j in [i, *adjacent(i, COUNT)]}
    scene = SimpleNamespace(samples=required, frames=COUNT, size=size)
    decoded = {}
    changes = witness.motion(witness.sample(movie, scene, decoded))
    if set(decoded) != required or len(changes) != COUNT - 1:
        raise ValueError("Incomplete recording")
    checks = {
        n: compare(stills / f"{movie.stem}-{n}.png", size, decoded, n, COUNT)
        for n in SAMPLES
    }
    return dict(proof, checks=checks, smallest=min(changes), largest=max(changes))


def render(scene, output, angle, size, samples, codec):
    if (
        angle not in ANGLES
        or size[0] * 5 != size[1] * 12
        or min(size) <= 0
        or any(n % 10 for n in size)
    ):
        raise ValueError("Choose a view at 12:5")
    if samples not in (4, 8, 12, 16):
        raise ValueError("Choose 4, 8, 12 or 16 samples")
    sys.path.insert(0, str(scene / "source/river"))
    record = importlib.import_module("record")
    atlas = importlib.import_module("awakening_check")
    movie = output / "films" / f"{angle}.mp4"
    receipt = output / "checks" / f"{angle}.json"
    marks = [output / "stills" / f"{angle}-{n}.png" for n in MARKS]
    if any(f.exists() or f.is_symlink() for f in [movie, receipt, *marks]):
        raise FileExistsError("Choose a fresh folder or another angle")
    for target in (movie, receipt, marks[0]):
        target.parent.mkdir(parents=True, exist_ok=True)
    if Path(record.__file__).resolve() != (scene / "source/river/record.py").resolve():
        raise ValueError("Use a separate process for each scene")
    camera = record.Scope(*size)
    try:
        positions = survey(camera, atlas)
        focus = guide(positions)
        shutter = record.Shutter(camera)
        times = record.offsets(samples, SHUTTER, RATE)
        with TemporaryDirectory(dir=output) as tmp:
            folder = Path(tmp)
            clip = folder / movie.name
            with subprocess.Popen(
                writer(clip, size, codec), stdin=subprocess.PIPE
            ) as sink:
                for i in range(COUNT):
                    picture = exposure(camera, shutter, times, focus, angle, i)
                    sink.stdin.write(picture)
                    if (i + 1) % 120 == 0:
                        print(angle, i + 1, "of", COUNT, flush=True)
            if sink.returncode:
                raise RuntimeError("Failed to encode the take")
            for i in SAMPLES:
                shot = exposure(camera, shutter, times, focus, angle, i)
                stamp(shot, size).save(folder / f"{angle}-{i}.png", compress_level=2)
            result = dict(
                format=capture.verify(clip, size, COUNT),
                angle=angle,
                codec=codec,
                samples=samples,
                shutter=SHUTTER,
                start=world_time(0),
                speed=1 / SLOW,
                source=sha(Path(__file__)),
                eyes=positions.tolist(),
                survey=SURVEY.tolist(),
                inputs={
                    k: sha(scene / "source/river" / k)
                    for k in [
                        "scope.py",
                        "pack.py",
                        "record.py",
                        "awakening_check.py",
                        "formation_check.py",
                        "gathering_check.py",
                        *sorted(
                            f.name
                            for f in (scene / "source/river").iterdir()
                            if f.suffix in {".vert", ".frag", ".glsl", ".mjs"}
                            and not f.name.endswith(".test.mjs")
                        ),
                    ]
                },
                assets={
                    p.name: sha(p)
                    for p in sorted((scene / "drafts/river").iterdir())
                    if p.suffix in {".bin", ".webp"}
                },
                **audit_take(clip, size, folder),
            )
            note = folder / receipt.name
            note.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
            for f in [*marks, movie, receipt]:
                (folder / f.name).rename(f)
    finally:
        camera.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("scene", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--angle", choices=ANGLES, required=True)
    parser.add_argument("--codec", choices=["libx264", "h264_nvenc"], default="libx264")
    parser.add_argument("--samples", type=int, choices=(4, 8, 12, 16), default=16)
    parser.add_argument("--width", type=int, choices=(1920, 2880, 3840), default=3840)
    a = parser.parse_args()
    render(
        a.scene.resolve(),
        a.output,
        a.angle,
        (a.width, a.width * 5 // 12),
        a.samples,
        a.codec,
    )


if __name__ == "__main__":
    main()
