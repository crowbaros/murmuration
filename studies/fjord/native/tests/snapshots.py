"""Compare F12 with the last picture on each private Wayland surface."""

import argparse
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path

from wayland import desktop, stop, wait


def decode(png):
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    pos = 8
    chunks = set()
    while pos < len(png):
        chunks.add(png[pos + 4 : pos + 8])
        pos += 12 + int.from_bytes(png[pos : pos + 4], "big")
    assert pos == len(png)
    assert {b"IHDR", b"sRGB", b"IDAT", b"IEND"} <= chunks
    assert chunks <= {b"IHDR", b"sRGB", b"IDAT", b"IEND", b"gAMA", b"cHRM"}
    return subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-xerror",
            "-i",
            "pipe:0",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-",
        ],
        input=png,
        timeout=10,
    )


def exercise(binary, pack, root, env):
    left, right = "HEADLESS-1", "HEADLESS-2"

    def command(*args):
        return subprocess.check_output(args, env=env, timeout=8)

    def sway(action):
        command("swaymsg", "-q", action)

    def key(name):
        command("wtype", "-s", "150", "-k", name, "-s", "150")

    def pixels(output):
        ppm = command("grim", "-t", "ppm", "-o", output, "-")
        header, _, maximum, rgb = ppm.split(b"\n", 3)
        assert header == b"P6" and maximum == b"255"
        return rgb

    @contextmanager
    def watch(*args):
        log = root / "player.log"
        with log.open("w") as reports, tempfile.TemporaryFile() as image:
            player = subprocess.Popen(
                [
                    binary,
                    "watch",
                    "--pack",
                    pack,
                    "--stats",
                    "--paused",
                    "--moment",
                    "5376900",
                    "--sky",
                    "local",
                    "--flock",
                    "1024",
                    "--weather",
                    "fair",
                    "--natural",
                    "--highlights",
                    "61",
                    *args,
                ],
                env=env,
                stdout=image,
                stderr=reports,
                stdin=subprocess.PIPE,
            )
            try:
                player.stdin.write(b"[62,-6]\n")
                player.stdin.close()

                def ready():
                    assert player.poll() is None, log.read_text()[-400:]
                    return "panel=0 frame=1 " in log.read_text()

                wait(ready, "no first picture", timeout=30)
                sway('[app_id="murmuration"] focus')

                def finish(name="F12"):
                    key(name)
                    assert player.wait(timeout=10) == 0
                    image.seek(0)
                    return image.read()

                yield player, finish
            finally:
                stop(player)

    sway(f"output {left} mode 1024x576@60Hz scale 1 pos 0 0")
    sway(f"output {right} mode 1024x768@75Hz scale 1 pos 1024 0")
    with watch("--snapshot", "--mirror", "--size", "1024x576") as (_, finish):
        wait(lambda: any(pixels(left)), "missing mirror")
        first = pixels(left)
        key("Right")
        wait(lambda: pixels(left) != first, "seek did not move the flight")
        source = pixels(left)
        bars = bytes(1024 * 96 * 3)
        wait(lambda: pixels(right) == bars + source + bars, "mirror did not settle")
        sway(f"focus output {right}")
        assert decode(finish()) == source
        assert max(source) <= 155
        print(
            "The mirrored snapshot after a seek has no bars and respects the highlight limit"
        )
    with watch("--snapshot", "--span") as (_, finish):
        sway(f"focus output {right}")
        wait(lambda: any(pixels(right)), "missing right view")
        source = pixels(right)
        assert len(source) == 1024 * 768 * 3
        assert decode(finish()) == source
        print("A snapshot matches the focused panorama panel, without private metadata")
    with watch("--snapshot", "--span", "--show-on", left) as (player, finish):
        sway(f"focus output {right}")
        key("F12")
        assert player.poll() is None and not any(pixels(right))
        sway(f"focus output {left}")
        assert finish("Escape") == b""
        print("A black panel cannot take a snapshot and Escape emits no picture")
    with watch("--fullscreen") as (player, finish):
        key("F12")
        assert player.poll() is None
        assert finish("Escape") == b""
        print("F12 does nothing until snapshot output is requested")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("pack", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        with desktop(root, root) as env:
            exercise(args.binary.resolve(), args.pack.resolve(), root, env)
