"""Compare a live paused flight on two private outputs with the encoder input."""

import argparse
import csv
import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path

from long_visit import FPS, SIZE
from selections import HERE, gallery_options, programme

sys.path.insert(0, str(HERE.parents[2] / "engine/tests"))
from snapshots import decode
from wayland import keyboard_desktop, stop, wait


def encoder_input(folder, name):
    return subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-xerror",
            "-f",
            "image2pipe",
            "-c:v",
            "png",
            "-i",
            "pipe:0",
            "-frames:v",
            "1",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-",
        ],
        input=(folder / f"pictures/{name}.png").read_bytes(),
        stdout=subprocess.PIPE,
        timeout=15,
        check=True,
    ).stdout


def pixels(command, panel):
    width, height = SIZE
    ppm = command("grim", "-t", "ppm", "-o", panel, "-")
    header, shape, peak, rgb = ppm.split(b"\n", 3)
    if (header, shape, peak) != (b"P6", f"{width} {height}".encode(), b"255"):
        raise ValueError("Wrong output size or colour depth")
    if len(rgb) != width * height * 3:
        raise ValueError("Incomplete output picture")
    return rgb


def compare(player, pack, folder, cut, root, env):
    name = cut.opening.name
    scene = folder / f"scenes/{name}.json"
    cut.check_scene(scene)
    reference = encoder_input(folder, name)
    frame = cut.first + cut.picture
    log = root / "reports"
    width, height = SIZE
    size = f"{width}x{height}"

    def command(*args):
        return subprocess.check_output(args, env=env, cwd=root, timeout=12)

    def picture(panel):
        return pixels(command, panel)

    left, right = "HEADLESS-1", "HEADLESS-2"
    for panel, hz, x in ((left, 60, 0), (right, 120, width)):
        command("swaymsg", "-q", f"output {panel} mode {size}@{hz}Hz scale 1 pos {x} 0")
    # Keep the player's entire status stream in private storage. Only the
    # selected frame, picture digests and error counts go in the public table.
    with log.open("w") as reports, tempfile.TemporaryFile() as image:
        process = subprocess.Popen(
            [
                player,
                "watch",
                "--pack",
                pack,
                "--replay",
                scene,
                "--mirror",
                "--size",
                size,
                "--paused",
                "--from-launch",
                "--at",
                str(frame / FPS),
                "--adaptive",
                "--snapshot",
                "--ready",
            ],
            stdout=image,
            stderr=reports,
            stdin=subprocess.DEVNULL,
            env=env,
            cwd=root,
        )
        try:

            def ready():
                if process.poll() is not None:
                    raise RuntimeError(f"Player exited before {name}")
                return "ready" in log.read_text().splitlines()

            wait(ready, "first submission", timeout=480)
            wait(lambda: any(picture(left)), "left picture")
            rgb = picture(left)
            wait(lambda: picture(right) == rgb, "matching second picture")
            command("swaymsg", "-q", f"focus output {right}")
            command("wtype", "-s", "150", "-k", "F12", "-s", "150")
            if process.wait(timeout=10) != 0:
                raise RuntimeError(f"Player could not save {name}")
            image.seek(0)
            if decode(image.read()) != rgb:
                raise ValueError(f"F12 differs from the panels for {name}")
        finally:
            stop(process)
    if len(reference) != len(rgb) or len(rgb) != width * height * 3:
        raise ValueError("Wrong picture length")
    changed = maximum = 0
    if rgb != reference:
        for a, b in zip(rgb, reference, strict=True):
            if a != b:
                changed += 1
                maximum = max(maximum, abs(a - b))
    return (
        name,
        frame,
        changed,
        maximum,
        hashlib.sha256(reference).hexdigest(),
        hashlib.sha256(rgb).hexdigest(),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("player", type=Path)
    parser.add_argument("pack", type=Path)
    parser.add_argument("folder", type=Path, help="Full render_selections.py output")
    group = parser.add_mutually_exclusive_group()
    gallery_options(group)
    group.add_argument("--light", action="store_true")
    group.add_argument("--weather", action="store_true")
    group.add_argument("--passage", action="store_true")
    parser.add_argument("--scene", action="append", help="One or more scene basenames")
    args = parser.parse_args()
    _, films = programme(
        light=args.light,
        weather=args.weather,
        passage=args.passage,
        gallery=args.gallery,
    )
    cuts = {cut.opening.name: cut for film in films for cut in film.cuts}
    if args.scene and set(args.scene) - cuts.keys():
        parser.error("Choose a scene in this programme without the .json extension")
    table = csv.writer(sys.stdout, lineterminator="\n")
    table.writerow(
        ("scene", "frame", "changed_channels", "peak", "input_rgb", "live_rgb")
    )
    different = False
    for name in args.scene or cuts:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with keyboard_desktop(root, root) as env:
                row = compare(
                    args.player.resolve(),
                    args.pack.resolve(),
                    args.folder.absolute(),
                    cuts[name],
                    root,
                    env,
                )
        table.writerow(row)
        sys.stdout.flush()
        different |= bool(row[2])
    return int(different)


if __name__ == "__main__":
    sys.exit(main())
