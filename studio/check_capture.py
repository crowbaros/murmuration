"""Compare Studio's stills against the same uninterrupted native flight."""

import argparse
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
    scene = Scene(light="Blue hour", weather="Clearing", spectacles="None", fixed=fixed)
    camera = "fixed" if fixed else "moving"
    # At 2 fps frame 39 is exactly 19.5 seconds. The offline player still
    # steers at 60 Hz. Read one picture at a time, before any video encoding.
    args = [
        "record", *scene.arguments(), "--size", "1920x1080", "--fps", "2", "--frames", "40"
    ]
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
        subprocess.run(
            command(player, pack, scene.still(target, offset)), check=True, timeout=120
        )
        assert pixels(target) == expected, f"{camera} camera differs at {offset} s"
        print(f"{camera} camera at {offset} s matches continuous flight")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--player", type=Path, required=True)
    parser.add_argument("--pack", type=Path, required=True)
    options = parser.parse_args()
    with TemporaryDirectory() as folder:
        for fixed in (False, True):
            check(options.player, options.pack, Path(folder), fixed)
