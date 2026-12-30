"""Capture the first seven seconds of six live mixes in a private Sway session."""

import argparse
import array
import csv
import math
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from audio import SINK
from wayland import keyboard_desktop, stop, wait

MIXES = {
    "original": "100,100,100",
    "shore": "100,40,30",
    "flight": "30,30,100",
    "water": "100,0,0",
    "wind": "0,100,0",
    "wings": "0,0,100",
}
SIZE = 7 * 48000 * 4


def listen(binary, pack, root, env, mix):
    sink = root / "pw-cat"
    sink.write_text(f"#!{sys.executable}\n" + SINK)
    sink.chmod(0o700)
    args = [
        binary,
        "watch",
        "--pack",
        pack,
        "--span",
        "--stats",
        "--weather",
        "fair",
        "--cue",
        "encounter",
        "--at",
        "29",
        "--audio",
        "--mix",
        mix,
    ]

    def samples():
        paths = list(root.glob("*.pcm"))
        assert len(paths) <= 1, "more than one stream"
        return paths and paths[0].stat().st_size >= SIZE

    with (root / "visit.log").open("w") as log:
        player = subprocess.Popen(args, env={**env, "PATH": str(root)}, stderr=log)
        try:
            wait(lambda: samples() or player.poll() is not None, "missing audio", 30)
            assert samples()
            subprocess.run(
                ["swaymsg", "-q", '[app_id="murmuration"] focus'],
                env=env,
                check=True,
                timeout=5,
            )
            subprocess.run(
                ["wtype", "-s", "150", "-k", "Escape"], env=env, check=True, timeout=5
            )
            assert player.wait(timeout=5) == 0
        finally:
            stop(player)
    logged = (root / "visit.log").read_text()
    assert all(f"panel={i} frame=1 " in logged for i in (0, 1))
    (path,) = root.glob("*.pcm")
    return path.read_bytes()[:SIZE]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("pack", type=Path)
    parser.add_argument("out", type=Path)
    a = parser.parse_args()
    a.out.mkdir()
    with TemporaryDirectory() as tmp, (a.out / "levels.csv").open("w") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(
            ["name", "water", "wind", "wings", "rms", "peak", "rms_dbfs", "peak_dbfs"]
        )
        root = Path(tmp)
        with keyboard_desktop(root, root) as env:
            for name, mix in MIXES.items():
                directory = root / name
                directory.mkdir()
                pcm = listen(a.binary.resolve(), a.pack.resolve(), directory, env, mix)
                samples = array.array("h", pcm)
                peak = max(map(abs, samples))
                rms = math.sqrt(sum(x * x for x in samples) / len(samples))
                assert 0 < rms < peak <= 3277
                row = [
                    name,
                    *mix.split(","),
                    f"{rms:.2f}",
                    peak,
                    *(f"{20 * math.log10(x / 32768):.2f}" for x in (rms, peak)),
                ]
                writer.writerow(row)
                print(*row, flush=True)
                subprocess.run(
                    [
                        "ffmpeg",
                        "-nostdin",
                        "-v",
                        "error",
                        "-n",
                        "-f",
                        "s16le" if sys.byteorder == "little" else "s16be",
                        "-ar",
                        "48000",
                        "-ac",
                        "2",
                        "-i",
                        "pipe:0",
                        "-af",
                        "afade=t=out:st=6.75:d=0.25",
                        "-map_metadata",
                        "-1",
                        "-c:a",
                        "libopus",
                        "-b:a",
                        "80k",
                        a.out / (name + ".ogg"),
                    ],
                    input=pcm,
                    timeout=15,
                    check=True,
                )


if __name__ == "__main__":
    main()
