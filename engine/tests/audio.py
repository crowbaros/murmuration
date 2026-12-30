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

from wayland import keyboard_desktop, stop, wait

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

    def run(weather, *args, name=None):
        selected = name == "selected"
        directory = root / (name or weather)
        directory.mkdir()
        sink = directory / "pw-cat"
        if name != "unavailable":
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
                    "--mirror" if selected else "--span",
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
                        f"panel={i} frame=1 " in log.read_text()
                        for i in range(1 if selected else 2)
                    ),
                    "visible views",
                    timeout=15,
                )
                sway('[app_id="murmuration"] focus')
                if "--idle" in args or name in ("silent", "unavailable"):
                    wait(
                        lambda: "frame=60 " in log.read_text(),
                        "one second of silent flight",
                    )
                    press("F2" if "--idle" in args else "Escape")
                    assert player.wait(timeout=4) == 0
                    assert not streams(), "silent playback started a listener"
                    assert log.read_text().count(
                        "Environmental audio unavailable."
                    ) == int(name == "unavailable")
                    return
                first = playing(1)
                if name == "water":
                    press("F2")
                    stopped(first)
                    press("minus")
                    press("space")
                    press("space")
                    assert len(streams()) == 1
                    press("F2")
                    last = playing(2)
                    press("equal")
                    assert last.stat().st_size > 192_000 and len(streams()) == 2
                else:
                    press("space")
                    stopped(first)
                    press("space")
                    second = playing(2)
                    sway(
                        "output HEADLESS-1 disable"
                        if selected
                        else "output * power off"
                    )
                    stopped(second)
                    time.sleep(0.4)
                    assert len(streams()) == 2
                    if selected:
                        assert (
                            "outputs=0" in log.read_text()
                            and "dark=1" in log.read_text()
                        )
                        assert "panel=1 frame=" not in log.read_text()
                    sway(
                        "output HEADLESS-1 enable" if selected else "output * power on"
                    )
                    last = playing(3)
                press("Escape")
                assert player.wait(timeout=4) == 0
                stopped(last)
                assert len(streams()) == (2 if name == "water" else 3)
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
    run("mist", "--idle", "--mix", "10,80,50")
    run("fair", "--mix", "0,0,0", name="silent")
    run("fair", name="unavailable")
    water = run("fair", "--mix", "25,0,0", name="water")
    assert 0 < water < fair
    run("fair", "--show-on", "HEADLESS-1", name="selected")
    print("A dark output never keeps the listener running without a visible flight.")
    print(
        f"Stereo RMS in fair weather {fair:.1f}, in rain {rain:.1f}, quiet water {water:.1f}."
    )
    print("Mute, volume controls, silent mix and idle silence passed.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("binary", type=Path)
    cli.add_argument("pack", type=Path)
    args = cli.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        with keyboard_desktop(root, root) as env:
            exercise(args.binary.resolve(), args.pack.resolve(), root, env)
