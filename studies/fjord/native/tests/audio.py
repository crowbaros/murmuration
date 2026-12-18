"""Check the PCM delivered to a private sink on a two-output Wayland desktop."""

import argparse
import math
import os
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from wayland import desktop, stop, wait

SINK = """
import os
import sys
from pathlib import Path

assert {"--playback", "--raw", "--rate=48000", "--format=s16", "--channels=2"} <= set(sys.argv)
with Path(__file__).with_name(f"{os.getpid()}.pcm").open("xb", buffering=0) as stream:
    while block := os.read(0, 1920):
        stream.write(block)
"""


def exercise(binary, pack, root, env):
    def command(*args):
        subprocess.run(args, check=True, env=env, timeout=5)

    def press(key):
        command("wtype", "-s", "150", "-k", key, "-s", "150")

    def sway(action):
        command("swaymsg", "-q", action)

    def run(weather, *args):
        directory = root / weather
        directory.mkdir()
        sink = directory / "pw-cat"
        sink.write_text(f"#!{sys.executable}\n" + SINK)
        sink.chmod(0o700)
        log = directory / "flight.log"

        def streams():
            return list(directory.glob("*.pcm"))

        def playing(index):
            def ready():
                return sum(p.stat().st_size >= 192_000 for p in streams()) >= index

            wait(ready, "one second of stereo sound")
            paths = streams()
            assert len(paths) == index, "multiple listeners for one wall"
            return next(p for p in paths if Path("/proc", p.stem).exists())

        def stopped(path):
            wait(lambda: not Path("/proc", path.stem).exists(), "sink still active")

        with log.open("w") as reports:
            player = subprocess.Popen(
                [
                    binary,
                    "--pack",
                    pack,
                    "--stats",
                    "--span",
                    "--audio",
                    "--weather",
                    weather,
                    "--cue",
                    "encounter",
                    "--at",
                    "29",
                    *args,
                ],
                env={**env, "PATH": os.fspath(directory)},
                stderr=reports,
            )
            try:
                wait(
                    lambda: all(
                        f"panel={i} frame=1 " in log.read_text() for i in (0, 1)
                    ),
                    "two views",
                    timeout=15,
                )
                sway('[app_id="murmuration"] focus')
                if "--idle" in args:
                    wait(lambda: "frame=60 " in log.read_text(), "one second of idle")
                    press("Escape")
                    assert player.wait(timeout=4) == 0
                    assert not streams(), "idle playback started a listener"
                    return
                first = playing(1)
                press("space")
                stopped(first)
                press("space")
                second = playing(2)
                sway("output * power off")
                stopped(second)
                time.sleep(0.4)
                assert len(streams()) == 2
                sway("output * power on")
                third = playing(3)
                press("Escape")
                assert player.wait(timeout=4) == 0
                stopped(third)
                assert len(streams()) == 3
            finally:
                stop(player)
        samples = list(struct.iter_unpack("=hh", first.read_bytes()[:192_000]))
        assert any(left != right for left, right in samples), "missing stereo field"
        assert max(abs(v) for pair in samples for v in pair) <= 3277
        return math.sqrt(
            sum(left * left + right * right for left, right in samples)
            / (2 * len(samples))
        )

    fair = run("fair")
    rain = run("rain")
    assert rain > fair > 0, (rain, fair)
    run("mist", "--idle")
    print(f"Stereo RMS in fair weather {fair:.1f}, in rain {rain:.1f}. Idle silent.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("binary", type=Path)
    cli.add_argument("pack", type=Path)
    args = cli.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        with desktop(root, root) as env:
            exercise(args.binary.resolve(), args.pack.resolve(), root, env)
