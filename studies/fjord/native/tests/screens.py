"""Check the displayed pictures on private, headless Wayland outputs."""

import argparse
import csv
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path

from wayland import desktop, stop, wait


def exercise(binary, pack, root, env):
    def command(*args):
        return subprocess.check_output(args, env=env, timeout=8)

    def sway(action):
        command("swaymsg", "-q", action)

    def screen(output):
        ppm = command("grim", "-t", "ppm", "-o", output, "-")
        header, size, maximum, pixels = ppm.split(b"\n", 3)
        assert header == b"P6" and maximum == b"255"
        w, h = map(int, size.split())
        assert len(pixels) == w * h * 3
        return w, h, pixels

    def key(name):
        command("wtype", "-s", "150", "-k", name, "-s", "150")

    @contextmanager
    def watch(name, *args):
        log = root / f"{name}.log"
        with log.open("w") as reports:
            player = subprocess.Popen(
                [
                    binary,
                    "watch",
                    "--pack",
                    pack,
                    "--stats",
                    "--paused",
                    "--moment",
                    "383600",
                    "--weather",
                    "clearing",
                    "--flock",
                    "1024",
                    "--natural",
                    *args,
                ],
                env=env,
                stderr=reports,
            )
            try:

                def ready():
                    assert player.poll() is None, log.read_text()[-400:]
                    return "panel=0 frame=1 " in log.read_text()

                wait(ready, "no opening frame", timeout=30)
                sway('[app_id="murmuration"] focus')
                yield log
                key("Escape")
                assert player.wait(timeout=8) == 0
            finally:
                stop(player)

    left, right = "HEADLESS-1", "HEADLESS-2"
    sway(f"output {left} mode 1024x576@60Hz scale 1 pos 0 0")
    sway(f"output {right} mode 1024x768@75Hz scale 1 pos 1024 0")
    with watch("mirror", "--mirror", "--size", "1024x576") as log:
        wait(lambda: "panel=1 frame=1 " in log.read_text(), "second view")
        wait(lambda: any(screen(left)[2]), "empty mirrored flight")
        w, h, picture = screen(left)
        assert (w, h) == (1024, 576)
        border = bytes(1024 * 96 * 3)
        wait(
            lambda: screen(right) == (1024, 768, border + picture + border),
            "mirrored view differs or has incorrect letterbox bars",
        )
        key("Right")
        wait(
            lambda: screen(left)[2] != picture, "seek left both copies paused at launch"
        )
        next_picture = screen(left)[2]
        wait(
            lambda: screen(right)[2] == border + next_picture + border,
            "mirrored views disagree after seek",
        )
        sway(f"output {right} transform 90")
        wait(lambda: "size: [768, 1024]" in log.read_text(), "portrait resize")

        def portrait():
            w, h, data = screen(right)
            if (w, h) != (768, 1024):
                return False
            edge = w * 296 * 3
            return (
                not any(data[:edge])
                and not any(data[-edge:])
                and all(any(data[y * w * 3 : (y + 1) * w * 3]) for y in (296, 727))
            )

        wait(portrait, "portrait copy cropped or stretched the flight")
        assert screen(left)[2] == next_picture
        sway(f"output {right} disable")
        wait(lambda: "outputs=1" in log.read_text(), "removing the copy")
        assert screen(left)[2] == next_picture
        sway(f"output {right} enable transform normal")
        wait(lambda: log.read_text().count("outputs=2") >= 2, "returning the copy")
        wait(
            lambda: screen(right)[2] == border + next_picture + border,
            "the returning display changed the composition",
        )
        assert screen(left)[2] == next_picture
    print("Both views share the full film through seek, portrait rotation and hotplug")

    timings = root / "mirrored.csv"
    with watch(
        "automatic",
        "--mirror",
        "--fps",
        "30",
        "--adaptive",
        "--highlights",
        "61",
        "--timings",
        timings,
    ) as log:
        wait(lambda: "panel=1 frame=1 " in log.read_text(), "two mirrored views")
        assert "wall=1024x768" in log.read_text()

        def bars():
            w, h, pixels = screen(left)
            rows = [pixels[i * w * 3 : (i + 1) * w * 3] for i in range(h)]
            edge = 128 * 3
            return (
                (w, h) == (1024, 576)
                and 0 < max(pixels) <= 155
                and all(
                    not any(row[:edge])
                    and not any(row[-edge:])
                    and any(row[edge : edge + 3])
                    and any(row[-edge - 3 : -edge])
                    for row in rows
                )
            )

        wait(bars, "automatic mirror lost its side bars or highlight limit")
        key("space")
        wait(
            lambda: all(f"panel={i} frame=60 " in log.read_text() for i in (0, 1)),
            "both outputs should continue while playing",
            timeout=20,
        )
    with timings.open() as src:
        rows = list(csv.DictReader(src))
    clocks = {}
    for row in rows:
        t = row["world_s"]
        assert clocks.setdefault(row["submission"], t) == t
    for i, height in enumerate((576, 768)):
        sent = [r for r in rows if r["panel"] == str(i)]
        assert len(sent) >= 60 and all(
            (int(r["width"]), int(r["height"])) == (1024, height) for r in sent
        )
        assert float(sent[-1]["world_s"]) > float(sent[0]["world_s"])
    print("The largest screen sets the film, both copies advance on one clock")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("pack", type=Path)
    options = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        with desktop(root, root) as env:
            exercise(options.binary.resolve(), options.pack.resolve(), root, env)
