"""Exercise a persistent Fjord in a private two-output Wayland session."""

import argparse
import json
import re
import subprocess
import tempfile
from pathlib import Path

from wayland import keyboard_desktop, stop, wait


def exercise(binary, pack, root, env):
    state = root / "state"
    log = root / "flight.log"

    def run(*args, keys=()):
        with log.open("w") as reports:
            player = subprocess.Popen(
                [binary, "--pack", pack, "--state", state, "--span", "--stats", *args],
                env=env,
                stderr=reports,
            )
            try:
                wait(
                    lambda: all(
                        f"panel={i} frame=1 " in log.read_text() for i in (0, 1)
                    ),
                    "two views of the Fjord",
                    timeout=15,
                )
                if "--paused" not in args:
                    wait(lambda: "frame=60 " in log.read_text(), "one second of flight")
                subprocess.run(
                    ["swaymsg", "-q", '[app_id="murmuration"] focus'],
                    env=env, check=True, timeout=3,
                )
                if keys:
                    sequence = [part for key in keys for part in ("-k", key, "-s", "70")]
                    subprocess.run(
                        ["wtype", "-s", "150", *sequence],
                        env=env, timeout=6, check=True,
                    )
                subprocess.run(
                    ["wtype", "-s", "150", "-k", "Escape", "-s", "150"],
                    env=env, timeout=3, check=True,
                )
                assert player.wait(timeout=4) == 0
            finally:
                stop(player)
        (checkpoint,) = state.glob("*.json")
        return checkpoint, json.loads(checkpoint.read_text())

    path, start = run()
    assert start["clock"]["simulation_steps"] > 0
    start["clock"]["calendar_ms"] -= 86_400_000
    path.write_text(json.dumps(start))
    _, resumed = run("--paused")
    assert resumed["clock"]["simulation_steps"] == start["clock"]["simulation_steps"]
    assert resumed["clock"]["weather_tick"] >= start["clock"]["weather_tick"] + 1440
    assert resumed["weather"] != start["weather"]
    assert resumed["content"] == start["content"]
    print("one checkpoint, two displays, paused return after a day passed")

    # Seek thirty playback seconds at 50%, 25%, 63% and finally Gentle.
    # Changing speed by itself must keep the current pose. Both views use
    # the same clock and the 63% launch limit stays in force.
    _, slowed = run(
        "--moment", "31", "--paused", "--speed", "63",
        keys=(
            "Down", "Right", "Down", "Right", "Up", "Up", "Up", "Right", "m", "Right",
            "period", "period", "period",
        ),
    )
    positions = re.findall(r"paused=true cue=clock time=([0-9.]+)", log.read_text())
    assert list(map(float, positions)) == [
        31, 46, 46, 53.5, 53.5, 53.5, 72.4, 72.4, 86.8, 86.8333, 86.8667, 86.9,
    ]
    assert slowed["clock"]["simulation_steps"] == resumed["clock"]["simulation_steps"]
    print("live speed, Gentle, seek and single steps keep a paused checkpoint still")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("binary", type=Path)
    parser.add_argument("pack", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        with keyboard_desktop(root, root) as env:
            exercise(args.binary.resolve(), args.pack.resolve(), root, env)
