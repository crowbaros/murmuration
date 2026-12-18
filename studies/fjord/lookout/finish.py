import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image

import gaze
import native_take
from check_motion import check
from choreography import CAMERAS, FPS, MARKS, SECONDS, samples
from engine import HERE, treatment
from shoot import verify

sys.path.append(str(HERE.parent / "trial"))
from builds import sha
from screening import audit, capture

STEPS = FPS * SECONDS
SIZE = native_take.SIZE
DUET = (2400, 1000)
FLIGHT = "The Fjord.html"
VIEWS = ("unreal", "cycles")
PAIRS = {
    "both": VIEWS,
    "native-cycles": ("native", "cycles"),
    "native-unreal": ("native", "unreal"),
}


def read(path):
    return json.loads(path.read_text())


def save(path, body):
    with path.open("x") as fp:
        json.dump(body, fp, indent=2)
        fp.write("\n")


def conditions(unreal, cycles, native=None):
    recipe = None
    for track in CAMERAS:
        game = read(unreal / track / "pictures.json")
        reference = read(cycles / track / "render.json")
        details = {
            "unreal": {
                "warmup": game["warmup"],
                "steps": game["steps"],
                "settings": treatment(game),
            },
            "cycles": {
                key: reference[key]
                for key in ("source", "device", "gpu_denoising", "blender", "samples")
            },
        }
        if native is not None:
            details["native"] = native_take.settings(
                read(native / track / "native.json"), track
            )
        if recipe is not None and details != recipe:
            raise ValueError("The cameras use different settings")
        recipe = details
    return recipe


def source(folder, renderer, track):
    def image(n):
        return folder / f"{n:06}.png"

    hashes = []
    if renderer == "unreal":
        data = read(folder / "pictures.json")
        expected = {
            "size": list(SIZE),
            "track": track,
            "at": 0,
            "count": STEPS,
            "rate": FPS,
        }
        if any(data[k] != v for k, v in expected.items()) or data["steps"] < 1:
            raise ValueError("Unmatched Unreal take")
        treatment(data)
        if data["review"] != verify(folder, SIZE, STEPS):
            raise ValueError("Unmatched log")
        rows = np.loadtxt(folder / "exposure.txt")
        expected = np.array(list(samples(track, 0, FPS, STEPS, data["steps"])))
        if rows.shape != expected.shape or not np.allclose(
            rows, expected, atol=1e-9, rtol=0
        ):
            raise ValueError("Unmatched exposure table")
    elif renderer == "native":
        data = read(folder / "native.json")
        native_take.settings(data, track)
    elif renderer == "cycles":
        data = read(folder / "render.json")
        if (
            data["camera"] != track
            or data["rate"] != FPS
            or (data["width"], data["height"]) != SIZE
        ):
            raise ValueError("Unmatched Cycles take")
    else:
        raise ValueError("Unknown renderer")
    for i in range(STEPS):
        file = image(i)
        digest = sha(file)
        if (
            renderer == "cycles"
            and digest != file.with_suffix(".sha256").read_text().strip()
        ):
            raise ValueError(f"Check frame {i}")
        if hashes and hashes[-1] == digest:
            raise ValueError(f"Repeated source at frame {i}")
        hashes.append(digest)
    if renderer == "native" and native_take.fingerprint(hashes) != data["sequence"]:
        raise ValueError("Unmatched native pictures")
    if track == "fixed":
        check(image(99), image(339))
    return hashes


def command(folders, destination, codec, count):
    if len(folders) not in {1, 2}:
        raise ValueError("Expected a single take or a pair")
    args = ["ffmpeg", "-hide_banner", "-nostdin", "-n", "-v", "error", "-xerror"]
    for folder in folders:
        args += [
            "-threads",
            "3",
            "-framerate",
            str(FPS),
            "-start_number",
            "0",
            "-i",
            folder / "%06d.png",
        ]
    if len(folders) == 1:
        args += ["-filter_threads", "4", "-vf", capture.conversion()]
    else:
        width, height = DUET
        scale = capture.conversion(f"{width}:{height}:")
        graph = f"[0:v]{scale}[a];[1:v]{scale}[b];[a][b]vstack=inputs=2:shortest=1[v]"
        args += [
            "-filter_complex_threads",
            "6",
            "-filter_complex",
            graph,
            "-map",
            "[v]",
        ]
    return [
        *args,
        "-frames:v",
        str(count),
        "-threads",
        "8",
        *capture.output_video(destination, codec),
    ]


def still(folder, dest):
    with Image.open(folder) as raw:
        if raw.size != SIZE:
            raise ValueError("Unexpected picture dimensions")
        picture = raw.convert("RGB")
        picture.info.clear()
        picture.save(dest, format="PNG", compress_level=4)


def describe(file, dimensions, count):
    capture.verify(file, dimensions, count)
    record = audit.describe(file, count)
    if record["max_gop_frames"] > FPS:
        raise ValueError("Missing keyframes")
    return record


def compare(files, count, track=None):
    width, height = (960, 400) if track else (480, 200)
    levels = []
    with (
        audit.decode(files[0], width, height) as a,
        audit.decode(files[1], width, height) as b,
        audit.decode(files[2], width, 2 * height) as ab,
    ):
        pixels = width * height * 3
        sources = audit.decoded_frames([a, b, ab], count, [pixels, pixels, pixels * 2])
        previous = None
        offsets = []
        motion = []
        for left, right, pair in sources:
            single = (
                np.frombuffer(left + right, np.uint8).reshape(2, -1).astype(np.int16)
            )
            double = np.frombuffer(pair, np.uint8).reshape(2, -1).astype(np.int16)
            offsets.append(np.abs(double - single).mean(axis=1))
            current = np.vstack((single, double))
            if track:
                location = gaze.project(len(levels) / FPS, track)
                levels.append(
                    [
                        gaze.eye(image, location)
                        for image in current.reshape(4, height, width, 3)
                    ]
                )
            if previous is not None:
                motion.append(np.abs(current - previous).mean(axis=1))
            previous = current
    values = np.array(motion)
    if not np.isfinite(values).all() or np.min(values) <= 0:
        raise ValueError("Repeated decoded frame")
    if np.max(offsets) > 4:
        raise ValueError("Paired and separate pictures diverge")
    timing = [gaze.blinks(row) for row in np.array(levels).T] if track else []
    if timing and np.max(np.ptp(timing, axis=0)) > 1:
        raise ValueError("Blink timing differs between films")
    return {
        "eye_intervals": timing,
        "max_mean_error": np.max(offsets, axis=0).tolist(),
        "minimum_change": values.min(axis=0).tolist(),
        "median_change": np.median(values, axis=0).tolist(),
        "largest_change_frame": (values.argmax(axis=0) + 1).tolist(),
    }


def movie(output, folders, hashes, name, codec):
    destination = output / "films" / f"{name}.mp4"
    dimensions = SIZE if len(folders) == 1 else (DUET[0], 2 * DUET[1])
    meta = output / "checks" / (name + ".json")
    inputs = {"sources": hashes, "codec": codec}
    if meta.is_file() and destination.is_file():
        if read(meta) != {**inputs, "output": describe(destination, dimensions, STEPS)}:
            raise ValueError(f"Existing movie does not match {name}")
    else:
        if meta.exists() or destination.exists():
            raise FileExistsError(name)
        with TemporaryDirectory(dir=output) as tmp:
            path = Path(tmp) / destination.name
            subprocess.run(
                command(folders, path, codec, STEPS), check=True, timeout=7200
            )
            report = describe(path, dimensions, STEPS)
            path.rename(destination)
            save(meta, {**inputs, "output": report})
    return destination


def prepare(output):
    if not output.is_dir():
        output.mkdir(parents=True)
    if not (output / ".lookout").is_file():
        if any(output.iterdir()):
            raise FileExistsError("Choose a new review folder")
        (output / ".lookout").touch()
    for k in ["films", "stills", "checks"]:
        (output / k).mkdir(exist_ok=True)


def take(output, track, renderer, folder, codec):
    name = f"{renderer}-{track}"
    print("Checking", name, flush=True)
    hashes = source(folder, renderer, track)
    path = movie(output, [folder], [hashes], name, codec)
    for n in MARKS:
        dest = output / "stills" / f"{name}-{n}.png"
        original = folder / f"{n:06}.png"
        if dest.is_file():
            with Image.open(original) as raw, Image.open(dest) as result:
                if not np.array_equal(raw.convert("RGB"), result.convert("RGB")):
                    raise ValueError(dest.name)
        else:
            still(original, dest)
    return path, hashes


def pair_report(output, track, name):
    stem = "compare" if name == "both" else "compare-" + name
    return output / "checks" / f"{stem}-{track}.json"


def pair(output, track, name, roots, takes, codec):
    keys = PAIRS[name]
    folders = [roots[k] / track for k in keys]
    separate = [takes[k][0] for k in keys]
    sources = [takes[k][1] for k in keys]
    print("Pairing", track, *keys, flush=True)
    file = movie(output, folders, sources, f"{name}-{track}", codec)
    data = compare([*separate, file], STEPS, track)
    path = pair_report(output, track, name)
    if path.exists():
        if read(path) != data:
            raise ValueError("Inconsistent decode")
    else:
        save(path, data)
    print("Matched", track, STEPS, "pictures", flush=True)


def copy_checked(source, dest, expected=None):
    digest = sha(source)
    if expected is not None and digest != expected:
        raise ValueError(f"Source does not match manifest for {source.name}")
    if dest.exists():
        if sha(dest) != digest:
            raise FileExistsError(dest.name)
    else:
        with source.open("rb") as src, dest.open("xb") as dst:
            shutil.copyfileobj(src, dst)


def viewer(output, pairs):
    program = (HERE / "viewer.js").read_text().replace("__MARKS__", json.dumps(MARKS))
    shots = None
    if (output / FLIGHT).is_file():
        shots = {track: native_take.shot(track) for track in CAMERAS}
    program = program.replace("__FLIGHT__", json.dumps(shots))
    program = program.replace("__PAIRS__", json.dumps(pairs))
    crops = json.dumps(gaze.windows(), separators=(",", ":"))
    return program.replace("__CROPS__", crops)


def gallery(output, native=False, extra=None):
    template = (HERE / "lookout.html").read_text()
    pairs = PAIRS if native else {"both": VIEWS}
    if extra:
        pairs = pairs | extra
    page = template.replace("__PLAYER__", viewer(output, pairs))
    (output / "Lookout.html").write_text(page)
    shutil.copyfile(HERE / "credits.txt", output / "Credits.txt")
    shutil.copyfile(HERE.parents[2] / "LICENSE", output / "LICENSE")


def assemble(output, native=False, extra=None):
    names = list(PAIRS) if native else ["both"]
    names.extend(extra or {})
    for track in CAMERAS:
        for name in names:
            if not pair_report(output, track, name).is_file():
                raise ValueError(f"Missing {track} for {name}")
        for n in MARKS:
            with Image.open(output / "stills" / f"unreal-{track}-{n}.png") as frame:
                frame.resize((576, 240), Image.Resampling.LANCZOS).save(
                    output / "stills" / f"{track}-{n}.webp", "WEBP", quality=91
                )
    gallery(output, native, extra)
    manifest = output / "SHA256SUMS"
    files = sorted(p for p in output.rglob("*") if p.is_file() and p != manifest)
    manifest.write_text(
        "".join(f"{sha(file)}  {file.relative_to(output)}\n" for file in files)
    )


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("output", type=Path)
    cli.add_argument("--unreal", type=Path)
    cli.add_argument("--cycles", type=Path)
    cli.add_argument("--native", type=Path)
    cli.add_argument("--flight", type=Path, help="include the matching WebGL study")
    cli.add_argument("--track", choices=CAMERAS)
    cli.add_argument("--codec", choices=["libx264", "h264_nvenc"], default="libx264")
    args = cli.parse_args()
    roots = {k: getattr(args, k) for k in (*VIEWS, "native") if getattr(args, k)}
    if not roots:
        cli.error("Specify at least one recording directory")
    prepare(args.output)
    if args.flight:
        copy_checked(args.flight, args.output / FLIGHT)
    if args.cycles and args.unreal and not args.track:
        recipe = conditions(args.unreal, args.cycles, args.native)
        settings = args.output / "checks" / "conditions.json"
        if settings.exists():
            if read(settings) != recipe:
                raise ValueError("Review settings do not match the recorded scene")
        else:
            save(settings, recipe)
    for track in [args.track] if args.track else CAMERAS:
        takes = {
            key: take(args.output, track, key, folder / track, args.codec)
            for key, folder in roots.items()
        }
        for name, keys in PAIRS.items():
            if all(key in takes for key in keys):
                pair(args.output, track, name, roots, takes, args.codec)
    if args.cycles and args.unreal and not args.track:
        assemble(args.output, bool(args.native))


if __name__ == "__main__":
    main()
