"""Film a flight and keep a recipe with frame checksums in place of the raw pictures.

A raw 1080p frame takes 8 MB, so a minute at 60 fps takes 30 GB. The player can
draw the same pictures again. ``replay`` does that and checks every one.
"""

import argparse
import csv
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

from builds import sha
from replay_pixels import recording

SCENE = "scene.json"
# These replace the raw output or bring in something the recipe cannot repeat.
OUTSIDE = ("--pack", "--mp4", "--output", "--state")


def setting(options, name):
    if options.count(name) != 1 or options[-1] == name:
        raise ValueError(f"Give {name} once, with a value")
    return options[options.index(name) + 1]


def prepare(options, folder):
    """Check that the options describe a repeatable take. Bring its scene along."""
    options = [
        part
        for option in options
        for part in (option.split("=", 1) if option.startswith("--") else [option])
    ]
    for name in OUTSIDE:
        if name in options:
            raise ValueError(f"A recipe cannot use {name}")
    if "--sky" in options:
        if setting(options, "--sky") == "local":
            raise ValueError("A recipe cannot use a private location")
        if "--moment" not in options:
            raise ValueError("Give --moment with --sky, or the sky follows today")
    size = setting(options, "--size")
    if "--panel-size" in options:
        # The player then writes one crop at this size.
        size = setting(options, "--panel-size")
    width, height = map(int, size.split("x"))
    fps, frames = (int(setting(options, name)) for name in ("--fps", "--frames"))
    if "--replay" in options:
        shutil.copyfile(setting(options, "--replay"), folder / SCENE)
        options[options.index("--replay") + 1] = SCENE
    return {
        "options": options,
        "width": width,
        "height": height,
        "fps": fps,
        "frames": frames,
    }


def pictures(player, pack, folder, recipe, log=None):
    """Yield each complete RGBA picture. Refuse a short or long recording."""
    options = list(recipe["options"])
    if "--replay" in options:
        options[options.index("--replay") + 1] = folder / SCENE
    if log and "--stats" not in options:
        # The player then names the graphics card. Exact pixels depend on it.
        options.append("--stats")
    stride = recipe["width"] * recipe["height"] * 4
    with recording([player, "--pack", pack, "record", *options], log) as stream:
        for number in range(recipe["frames"]):
            picture = stream.read(stride)
            if len(picture) != stride:
                raise ValueError(f"The recording ended at frame {number}")
            yield picture
        if stream.read(1):
            raise ValueError("The recording is longer than its recipe")


def encoder(recipe, film):
    # Keep the same range conversion and encoder settings as engine/src/movie.rs.
    convert = (
        "scale=in_range=full:out_color_matrix=bt709:out_range=tv,format=yuv420p,"
        "setsar=1,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709"
    )
    # fmt: off
    return [
        "ffmpeg", "-nostdin", "-loglevel", "error", "-xerror", "-n",
        "-f", "rawvideo", "-pixel_format", "rgba",
        "-video_size", f"{recipe['width']}x{recipe['height']}",
        "-framerate", str(recipe["fps"]), "-i", "pipe:0",
        "-map", "0:v:0", "-an", "-map_metadata", "-1",
        "-filter_threads", "2", "-vf", convert, "-c:v", "libx264",
        "-threads", "4", "-crf", "16", "-movflags", "+faststart", film,
    ]
    # fmt: on


def record(player, pack, folder, options):
    """Send each picture to the encoder and keep only its checksum."""
    folder.mkdir(mode=0o700)
    try:
        recipe = prepare(options, folder)
        # A build can replace either file while the take runs.
        recipe |= {"player": sha(player), "pack": sha(pack)}
        whole = hashlib.sha256()
        film = encoder(recipe, folder / "film.mp4")
        with (
            (folder / "frames.csv").open("x") as table,
            (folder / "player.log").open("x") as log,
            subprocess.Popen(film, stdin=subprocess.PIPE) as sink,
        ):
            rows = csv.writer(table, lineterminator="\n")
            rows.writerow(["frame", "sha256"])
            frames = pictures(player, pack, folder, recipe, log)
            for number, picture in enumerate(frames):
                whole.update(picture)
                rows.writerow([number, hashlib.sha256(picture).hexdigest()])
                sink.stdin.write(picture)
        if sink.returncode:
            raise ValueError("FFmpeg could not finish the film")
        recipe["sha256"] = whole.hexdigest()
        # Written last, so a folder with a recipe holds a complete take.
        (folder / "take.json").write_text(json.dumps(recipe, indent=2) + "\n")
    except BaseException:
        log = folder / "player.log"
        reason = log.read_text(errors="replace")[-2000:] if log.is_file() else ""
        # Clear up first. Writing fails if the terminal has already gone.
        shutil.rmtree(folder)
        sys.stderr.write(reason)
        raise
    return recipe


def replay(player, pack, folder):
    """Draw a saved take again. Yield each picture once its checksum matches."""
    recipe = json.loads((folder / "take.json").read_bytes())
    for name, path in (("player", player), ("pack", pack)):
        if sha(path) != recipe[name]:
            raise ValueError(f"This take used a different {name}")
    with (folder / "frames.csv").open() as table:
        digests = [row["sha256"] for row in csv.DictReader(table)]
    if len(digests) != recipe["frames"]:
        raise ValueError("The frame checksums are incomplete")
    for number, picture in enumerate(pictures(player, pack, folder, recipe)):
        if hashlib.sha256(picture).hexdigest() != digests[number]:
            raise ValueError(f"Frame {number} differs from the original take")
        yield picture


def main(arguments=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="task", required=True)
    for name, text in (
        ("record", "film a new take, with the player's record options after --"),
        ("replay", "draw a take again and write its raw pictures to standard output"),
        ("check", "draw a take again and only compare its checksums"),
    ):
        command = commands.add_parser(name, help=text)
        command.add_argument("player", type=Path)
        command.add_argument("pack", type=Path)
        command.add_argument("folder", type=Path)
        if name == "record":
            command.add_argument("options", nargs="+", metavar="option")
    args = parser.parse_args(arguments)
    files = [p.resolve() for p in (args.player, args.pack, args.folder)]
    if args.task == "record":
        recipe = record(*files, args.options)
        print(f"{recipe['frames']} frames, RGBA SHA-256 {recipe['sha256']}")
        return
    count = 0
    for picture in replay(*files):
        count += 1
        if args.task == "replay":
            sys.stdout.buffer.write(picture)
    print(f"All {count} frames match", file=sys.stderr)


if __name__ == "__main__":
    main()
