"""Compare Studio's stills against the same uninterrupted native flight."""

import argparse
import os
import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from scene import Scene, command


def pixels(path):
    return subprocess.check_output(
        ["ffmpeg", "-v", "error", "-i", path, "-pix_fmt", "rgba", "-f", "rawvideo", "-"],
        timeout=20,
    )


def check(player, pack, root, fixed):
    scene = Scene(light="Last light", weather="Clearing", spectacles="None", fixed=fixed)
    camera = "fixed" if fixed else "moving"
    # At 2 fps frame 39 is exactly 19.5 seconds. The offline player still
    # steers at 60 Hz. Read one picture at a time, before any video encoding.
    args = ["record", *scene.arguments(), "--size", "1920x1080", "--fps", "2", "--frames", "40"]
    reference = {}
    with subprocess.Popen(command(player, pack, args), stdout=subprocess.PIPE) as flight:
        for index in range(40):
            frame = flight.stdout.read(1920 * 1080 * 4)
            assert len(frame) == 1920 * 1080 * 4, f"short frame {index}"
            if index in (0, 39):
                reference[index / 2] = frame
        assert not flight.stdout.read(1) and flight.wait(timeout=10) == 0

    for offset, expected in reference.items():
        target = root / f"{camera}-{offset}.png"
        result = subprocess.run(
            command(player, pack, scene.still(target, offset)),
            stderr=subprocess.PIPE,
            check=True,
            timeout=120,
        )
        reports = re.findall(rb"(?m)^lead=(\d+) total=(\d+)$", result.stderr)
        if offset:
            assert reports[0][0] == b"0" and reports[-1][0] == reports[-1][1]
        else:
            assert not reports
        assert pixels(target) == expected, f"{camera} camera differs at {offset} s"
        print(f"{camera} camera at {offset} s matches continuous flight")

    opening = root / f"{camera}.json"
    opening.write_bytes(subprocess.check_output(command(player, pack, scene.opening()), timeout=15))
    args = ["record", "--replay", str(opening), "--from-launch", "--at", "19.5", "--frames", "1"]
    replay = subprocess.check_output(command(player, pack, args), timeout=120)
    assert replay == reference[19.5], f"{camera} camera replay differs at 19.5 s"
    args = ["record", "--replay", str(opening), "--sample-at", "0,0.137,19.5"]
    samples = subprocess.check_output(command(player, pack, args), timeout=120)
    size = len(reference[0])
    assert len(samples) == 3 * size
    assert samples[:size] == reference[0] and samples[-size:] == reference[19.5]
    print(f"{camera} camera scene reopens on the same turn")


def check_encoder(player, pack, root):
    destination = root / "flight clip.mp4"
    args = ["record", "--size", "320x180", "--frames", "1", "--mp4", str(destination)]
    argv = command(player.absolute(), pack, args)

    def failure(reason):
        result = subprocess.run(
            argv,
            check=False,
            env={**os.environ, "PATH": str(root)},
            capture_output=True,
            timeout=30,
        )
        assert result.returncode != 0 and reason in result.stderr and not result.stdout

    destination.write_bytes(b"keep")
    failure(b"choose a new MP4 destination")
    assert destination.read_bytes() == b"keep"
    destination.unlink()
    failure(b"install FFmpeg with libx264")
    assert not destination.exists()
    encoder = root / "ffmpeg"
    encoder.write_text("#!/bin/sh\n/bin/cat >/dev/null\n")
    encoder.chmod(0o700)
    failure(b"FFmpeg did not save a clip")
    assert not destination.exists()
    print("The player rejects an existing clip and missing or incomplete encodes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--player", type=Path, required=True)
    parser.add_argument("--pack", type=Path, required=True)
    options = parser.parse_args()
    with TemporaryDirectory() as folder:
        for fixed in (False, True):
            check(options.player, options.pack, Path(folder), fixed)
        check_encoder(options.player, options.pack, Path(folder))
