"""Change simulated battery states on a private Wayland desktop with Bubblewrap."""

import argparse
import errno
import os
import re
import subprocess
import tempfile
import time
from contextlib import ExitStack, contextmanager
from itertools import pairwise
from pathlib import Path

from wayland import keyboard_desktop, stop, wait

FRAME = re.compile(
    r"^panel=(\d+) .*?time=([\d.]+) .*?elapsed_ms=([\d.]+) "
    r"target_ms=([\d.]+) steering=(\d+) tick=(\d+)$",
    re.MULTILINE,
)


def exercise(player, pack, root, env):
    supplies = root / "supplies"
    supplies.mkdir()

    def battery(name, scope):
        path = supplies / name
        path.mkdir()
        (path / "type").write_text("Battery\n")
        (path / "scope").write_text(scope + "\n")
        return path / "status"

    battery("peripheral", "Device").write_text("Discharging\n")
    status = battery("internal", "System")

    def key(name):
        subprocess.run(
            ["wtype", "-s", "150", "-k", name], env=env, check=True, timeout=4
        )

    @contextmanager
    def visit(name, *flags):
        # Only this child sees the test supplies. No override in the player.
        args = [
            "bwrap",
            "--die-with-parent",
            "--ro-bind",
            "/",
            "/",
            "--proc",
            "/proc",
            "--dev-bind",
            "/dev",
            "/dev",
            "--bind",
            root,
            root,
            "--ro-bind",
            supplies,
            "/sys/class/power_supply",
            "--chdir",
            root,
            player,
            "watch",
            "--pack",
            pack,
            "--stats",
            "--adaptive",
            "--natural",
            "--flock",
            "2048",
            "--moment",
            "383600",
            "--stop-after",
            "45",
            *flags,
        ]
        log = root / f"{name}.log"
        with log.open("x") as output:
            proc = subprocess.Popen(args, env=env, stderr=output)
            try:

                def report():
                    assert proc.poll() is None, log.read_text()[-400:]
                    return log.read_text()

                wait(
                    lambda: "panel=0 frame=1 " in report(), "no first frame", timeout=25
                )
                yield report
                key("Escape")
                assert proc.wait(timeout=5) == 0
            finally:
                stop(proc)
        text = log.read_text()
        assert "exit submissions=" in text and "visit timer elapsed" not in text
        assert not any(
            word in text
            for word in ("peripheral", "internal", "HEADLESS-", "Discharging")
        )

    status.write_text("Charging\n")
    with visit("wall", "--follow-power", "--span", "--speed", "50") as report:

        def both(period):
            last = {}
            for screen, _, _, target, _, _ in FRAME.findall(report()):
                last[screen] = round(float(target), 3)
            return last == {"0": period, "1": period}

        wait(lambda: both(16.667), "peripheral battery capped the visit")
        status.write_text("Discharging\n")
        wait(lambda: both(33.333), "missed unplug", timeout=12)
        status.write_text("Charging\n")
        wait(lambda: both(16.667), "did not recover on external power", timeout=12)
        for panel in ("0", "1"):
            samples = [row for row in FRAME.findall(report()) if row[0] == panel]
            assert all(row[4] == "2048" for row in samples)
            travel = float(samples[-1][1]) - float(samples[0][1])
            elapsed = float(samples[-1][2]) - float(samples[0][2])
            assert travel > 2 and abs(travel - elapsed / 2000) < 0.25
            ticks = [int(row[5]) for row in samples]
            assert all(a < b for a, b in pairwise(ticks))
        print("Both panels follow 60 → 30 → 60 fps with the same 2,048 steering birds")

    status.write_text("Discharging\n")
    for name, target, flags in (
        ("battery", "33.33333", ["--follow-power", "--idle"]),
        ("balanced", "16.66667", ["--fps", "60"]),
        ("slower", "41.66667", ["--fps", "24", "--follow-power"]),
    ):
        with visit(name, *flags) as report:
            assert f"target_ms={target}" in report()
    print("Idle starts at 30 fps on battery, and manual limits of 60 and 24 hold")

    def screen(state):
        subprocess.run(
            ["swaymsg", "-q", "output * power " + state], check=True, env=env, timeout=4
        )

    def quiet(why):
        # Stay inactive longer than one check period. With no waiting
        # reader a nonblocking open of this FIFO must fail with ENXIO.
        time.sleep(5.25)
        try:
            with open_writer(status):
                raise AssertionError(why)
        except OSError as error:
            assert error.errno == errno.ENXIO

    # A FIFO lets us defer a status read until after the first picture.
    # In particular, dismissal must never join a blocked driver read.
    status.unlink()
    os.mkfifo(status)
    with (
        ExitStack() as blocked,
        visit("slow", "--follow-power", "--fps", "48") as report,
    ):
        assert "target_ms=33.33333" in report()
        with open_writer(status) as fd:
            fd.write(b"Charging\n")
        wait(lambda: "target_ms=20.83333" in report(), "48 fps did not return")
        # Statistics arrive only every 60 frames. A refresh can already
        # be waiting when we see the new rate. Hold that active read
        # across the pause, then look for a *new* request while paused.
        with ExitStack() as active:
            wait(
                lambda: connect(active, status, b"Charging\n"),
                "no active read before pause",
                timeout=12,
            )
            key("space")
            wait(lambda: "paused=true" in report(), "did not pause")
        quiet("paused flight polled the battery")
        key("space")
        wait(lambda: "paused=false" in report(), "did not resume")

        with ExitStack() as resumed:
            wait(
                lambda: connect(resumed, status, b"Discharging\n"),
                "no read after pause",
            )
        wait(
            lambda: "target_ms=33.33333" in report().split("paused=false", 1)[1],
            "missed unplug while paused",
        )
        try:
            with ExitStack() as active:
                wait(
                    lambda: connect(active, status, b"Discharging\n"),
                    "no active read before display sleep",
                    timeout=12,
                )
                screen("off")
            quiet("blanked flight polled the battery")
        finally:
            screen("on")

        # Hold the writer open without sending a byte until after the
        # player has exited. A blocking read or join would hang on Escape.
        wait(lambda: connect(blocked, status), "no read after wake")
    print(
        "Pause and display sleep stop power checks. Escape works during a blocked read"
    )


def connect(stack, status, reply=None):
    try:
        writer = stack.enter_context(open_writer(status))
    except OSError as error:
        if error.errno != errno.ENXIO:
            raise
        return False
    if reply:
        writer.write(reply)
    return True


def open_writer(path):
    return os.fdopen(os.open(path, os.O_WRONLY | os.O_NONBLOCK), "wb")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("player", type=Path)
    parser.add_argument("pack", type=Path)
    options = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        with keyboard_desktop(root, root) as env:
            env.update(HOME=folder, XDG_STATE_HOME=str(root / "state"))
            exercise(options.player.absolute(), options.pack.absolute(), root, env)
