"""Time a standalone visit on private outputs, without sending input to end it."""

import argparse
import csv
import re
import subprocess
import tempfile
import time
from pathlib import Path

from wayland import keyboard_desktop, stop, wait


def exercise(player, pack, root, env):
    def visit(name, *flags, pause=False, turn_off=False, cancel=False):
        trace = root / f"{name}.csv"
        log = root / f"{name}.log"
        length = 60 if cancel else 2
        command = [
            player,
            "watch",
            "--pack",
            pack,
            "--stats",
            "--stop-after",
            str(length),
            "--moment",
            "383600",
            "--natural",
            "--timings",
            trace,
            *flags,
        ]
        if pause:
            command.append("--paused")
        with log.open("w") as stream:
            proc = subprocess.Popen(command, env=env, stderr=stream)
            try:

                def ready():
                    assert proc.poll() is None, log.read_text()[-350:]
                    return "panel=0 frame=1 " in log.read_text()

                wait(ready, "no first frame", timeout=30)
                first = time.monotonic()
                if turn_off:
                    subprocess.run(
                        ["swaymsg", "-q", "output * power off"],
                        env=env,
                        check=True,
                        timeout=5,
                    )
                if cancel:
                    # The first submission can precede keyboard focus,
                    # especially just after both screens woke up.
                    subprocess.run(
                        ["swaymsg", "-q", '[app_id="murmuration"] focus'],
                        env=env,
                        check=True,
                        timeout=5,
                    )
                    subprocess.run(
                        ["wtype", "-s", "150", "-k", "Escape", "-s", "150"],
                        env=env,
                        check=True,
                        timeout=5,
                    )
                assert proc.wait(timeout=7) == 0
                elapsed = time.monotonic() - first
            finally:
                stop(proc)
                if turn_off:
                    subprocess.run(
                        ["swaymsg", "-q", "output * power on"],
                        env=env,
                        check=True,
                        timeout=5,
                    )
        with trace.open() as file:
            frames = list(csv.DictReader(file))
        report = log.read_text()
        assert frames and "exit submissions=" in report
        assert "HEADLESS-" not in report
        if cancel:
            assert "visit timer elapsed" not in report
            return
        assert "visit timer elapsed" in report and 1.65 < elapsed < 6
        first_ms = float(frames[0]["elapsed_ms"])
        exit_ms = float(
            re.search(r"exit submissions=\d+ elapsed_ms=([\d.]+)", report)[1]
        )
        assert (length * 1000) - 1 <= exit_ms - first_ms < 6000
        if pause:
            assert len({row["world_s"] for row in frames}) == 1
        if "--span" in flags:
            assert (
                "display=0 pixels=1920x1080 scale=1.00000 refresh_mhz=60000" in report
            )
            assert "display=1 pixels=1440x900 scale=1.25000 refresh_mhz=75000" in report
            assert "viewport=0 film=3840x1350 crop=2400x1350+0+0" in report
            assert "viewport=1 film=3840x1350 crop=1440x900+2400+0" in report
        return frames

    visit("paused", pause=True)
    frames = visit("moving", "--span", "--speed", "25", "--fps", "30")
    travel = float(frames[-1]["world_s"]) - float(frames[0]["world_s"])
    assert 0.32 < travel < 0.6
    visit("dark", "--span", pause=True, turn_off=True)
    visit("cancel", "--idle", cancel=True)
    print(
        "The timer starts at the first picture, survives pause and display sleep and yields to Escape"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ["player", "pack"]:
        parser.add_argument(name, type=Path)
    options = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        with keyboard_desktop(root, root) as env:
            env.update(HOME=folder, XDG_STATE_HOME=str(root / "state"))
            exercise(options.player, options.pack, root, env)
