import argparse
import shutil
import subprocess
from pathlib import Path

import finish
from check_loft import CAMERAS
from choreography import MARKS

PAIRS = {f"godot-{name}": ("godot", name) for name in ("cycles", "unreal", "native")}


def pair_command(files, output, codec):
    width, height = finish.DUET
    scale = (
        f"scale={width}:{height}:in_range=tv:out_range=tv:in_color_matrix=bt709:"
        "out_color_matrix=bt709:flags=lanczos+accurate_rnd,format=yuv420p"
    )
    graph = f"[0:v]{scale}[a];[1:v]{scale}[b];[a][b]vstack=inputs=2:shortest=1[v]"
    return [
        "ffmpeg",
        "-nostdin",
        "-n",
        "-hide_banner",
        "-loglevel",
        "error",
        "-threads",
        "4",
        "-i",
        files[0],
        "-threads",
        "4",
        "-i",
        files[1],
        "-filter_complex_threads",
        "5",
        "-filter_complex",
        graph,
        "-map",
        "[v]",
        "-threads",
        "8",
        *finish.capture.output_video(output, codec),
    ]


def add_pair(folder, track, key, sources, codec):
    target = folder / "films" / f"{key}-{track}.mp4"
    report = finish.pair_report(folder, track, key)
    if not target.exists():
        partial = target.with_suffix(".partial.mp4")
        subprocess.run(pair_command(sources, partial, codec), check=True, timeout=1800)
        partial.rename(target)
    width, height = finish.DUET
    data = {
        "stream": finish.describe(target, (width, 2 * height), finish.STEPS),
        "sha256": finish.sha(target),
        "inputs": [finish.sha(p) for p in sources],
    }
    if report.is_file():
        previous = finish.read(report)
        if not all(v == previous[k] for k, v in data.items()):
            raise ValueError(f"Changed inputs for {target.name}")
    else:
        data.update(finish.compare([*sources, target], finish.STEPS, track))
        finish.save(report, data)
    print("Compared", key, track, flush=True)


def copy(source, dest, expected):
    if finish.sha(source) != expected:
        raise ValueError(f"Source does not match manifest for {source.name}")
    if dest.exists():
        if finish.sha(dest) != expected:
            raise FileExistsError(dest.name)
    else:
        with source.open("rb") as src, dest.open("xb") as dst:
            shutil.copyfileobj(src, dst)


def prior(review, folder):
    index = {}
    for line in (review / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split("  ", 1)
        if name in index:
            raise ValueError("Repeated manifest entry")
        index[name] = digest
    files = {"checks/conditions.json"}
    for track in CAMERAS.values():
        for renderer in ("cycles", "unreal", "native"):
            files.add(f"checks/{renderer}-{track}.json")
            files.add(f"films/{renderer}-{track}.mp4")
            files.update(f"stills/{renderer}-{track}-{i}.png" for i in MARKS)
        for pair in finish.PAIRS:
            files.add(f"checks/{pair}-{track}.json")
            files.add(f"films/{pair}-{track}.mp4")
            files.add(str(finish.pair_report(Path("."), track, pair)))
    for name in sorted(files):
        copy(review / name, folder / name, index[name])


def build(review, takes, folder, codec):
    if folder.resolve().is_relative_to(
        review.resolve()
    ) or folder.resolve().is_relative_to(takes.resolve()):
        raise ValueError("Keep the source recordings separate from the screening")
    if folder.exists() and not (folder / ".loft").is_file():
        raise FileExistsError("Choose a fresh screening directory")
    finish.prepare(folder)
    (folder / ".loft").touch()
    prior(review, folder)
    for title, track in CAMERAS.items():
        source = takes / title / track
        check = finish.read(source / "check.json")
        if check["camera"] != title or len(check["blinks"]) != 2:
            raise ValueError(f"Missing pose checks for {title}")
        name = f"godot-{track}.mp4"
        movie = folder / "films" / name
        copy(source / name, movie, check["sha256"])
        copy(
            source / "check.json",
            folder / "checks" / f"godot-{track}.json",
            finish.sha(source / "check.json"),
        )
        if finish.describe(movie, finish.SIZE, finish.STEPS) != check["stream"]:
            raise ValueError("Changed film format")
        for i in MARKS:
            name = f"godot-{track}-{i}.png"
            copy(
                source / f"{title}-{i:03d}.png",
                folder / "stills" / name,
                check["stills"][str(i)],
            )
        for key, (_, other) in PAIRS.items():
            files = [movie, folder / "films" / f"{other}-{track}.mp4"]
            add_pair(folder, track, key, files, codec)
    finish.assemble(folder, native=True, extra=PAIRS)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("review", type=Path)
    parser.add_argument("takes", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--codec", choices=("libx264", "h264_nvenc"), default="libx264")
    args = parser.parse_args()
    build(args.review, args.takes, args.output, args.codec)
