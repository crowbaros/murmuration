"""Measure cancellation and first submission on a pair of private Sway outputs."""

import argparse
import csv
import os
import re
import select
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from wayland import desktop, stop

START = b"murmuration/1 start balanced fixed=0 gentle=0 dim=0 natural=0\n"
COLUMNS = (
    "round",
    "build",
    "trigger",
    "stop",
    "before_ms",
    "exit_ms",
    "cpu_ms",
    "peak_kib",
    "decode_ms",
    "graphics_ms",
    "first_ms",
    "submissions",
    "checkpoint",
)


def readable(fd, timeout=20):
    if not select.select([fd], [], [], timeout)[0]:
        raise TimeoutError("player did not respond")


def trial(player, pack, env, trigger, signal, root):
    """Time until process exit, including cleanup. Never send a desktop key."""

    def power(setting):
        subprocess.run(
            ["swaymsg", "-q", "output * power " + setting],
            env=env,
            check=True,
            timeout=5,
        )

    state = root / "weather"
    live = trigger in ("first", "blanked")
    command = [
        player,
        "watch",
        "--desktop-v1",
        "--pack",
        pack,
        "--stats",
        "--state",
        state,
    ]
    report = bytearray()

    def expect(*markers):
        while not all(marker in report for marker in markers):
            readable(child.stderr)
            block = os.read(child.stderr.fileno(), 4096)
            if not block or len(report) > 64 * 1024:
                raise RuntimeError("missing player report")
            report.extend(block)

    with subprocess.Popen(
        command,
        env=env,
        bufsize=0,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    ) as child:
        try:
            readable(child.stdout)
            assert child.stdout.read(64) == b"murmuration/1 ready\n"
            start = time.monotonic_ns()
            child.stdin.write(START)
            if live:
                expect(b"panel=0 frame=1 ", b"panel=1 frame=1 ")
                if trigger == "blanked":
                    power("off")
                    time.sleep(0.5)
            elif trigger == "pack":
                time.sleep(0.036)
            else:
                expect(b"decoded_ms=")
                time.sleep(trigger / 1000)
            # Wait on this PID instead of sampling at a fixed interval. Keep
            # the writer open so a byte cannot be mistaken for EOF.
            with os.fdopen(os.pidfd_open(child.pid), "rb", buffering=0) as pid:
                sent = time.monotonic_ns()
                if signal == "eof":
                    child.stdin.close()
                else:
                    child.stdin.write(b"?")
                readable(pid)
                exited = time.monotonic_ns()
                _, status, usage = os.wait4(child.pid, 0)
                child.returncode = os.waitstatus_to_exitcode(status)
            assert child.returncode == 0 and not child.stdout.read(1)
            report.extend(child.stderr.read())
        finally:
            stop(child)
            if trigger == "blanked":
                power("on")
    checkpoints = len(list(state.glob("*.json")))
    if live:
        assert checkpoints == 1
    elif b"prepared pipelines=" not in report:
        assert b"outputs=" not in report and b"frame=" not in report
        assert not state.exists(), "interrupted startup wrote a checkpoint"

    def value(pattern):
        match = re.search(pattern + rb"=([0-9.]+)", report)
        return match[1].decode("ascii") if match else ""

    return (
        round((sent - start) / 1e6, 2),
        round((exited - sent) / 1e6, 2),
        round((usage.ru_utime + usage.ru_stime) * 1000, 2),
        usage.ru_maxrss,
        value(b"decoded_ms"),
        value(b"prepare_ms"),
        value(rb"frame=1 [^\n]+elapsed_ms"),
        value(b"exit submissions"),
        checkpoints,
    )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("pack", type=Path)
    cli.add_argument("players", type=Path, nargs="+")
    cli.add_argument("--rounds", type=int, default=4)
    args = cli.parse_args()
    if args.rounds < 1:
        cli.error("choose at least one round")
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(COLUMNS)
    builds = list(enumerate(args.players, start=1))
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        with desktop(root, root) as env:
            for n in range(args.rounds):
                # Balance the order for EOF and byte over four rounds.
                signal = "byte" if n % 2 else "eof"
                order = builds[::-1] if n % 4 in (1, 2) else builds
                for trigger in ("pack", 50, 160, 380, 540, "first", "blanked"):
                    for index, player in order:
                        with tempfile.TemporaryDirectory(dir=root) as folder:
                            row = trial(
                                player.resolve(),
                                args.pack.resolve(),
                                env,
                                trigger,
                                signal,
                                Path(folder),
                            )
                            out.writerow((n + 1, index, trigger, signal, *row))
                            sys.stdout.flush()


if __name__ == "__main__":
    main()
