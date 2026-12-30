"""Match a private return to a shareable weather cycle on two isolated outputs."""

import argparse
import hashlib
import json
import subprocess
import tempfile
import time
from pathlib import Path

from snapshots import decode
from wayland import keyboard_desktop, stop, wait


def exercise(binary, pack, root, env):
    def command(*args):
        return subprocess.check_output(args, env=env, cwd=root, timeout=15)

    guide = json.loads(command(binary, "--forecast", "9801"))
    assert guide["seed"] == 9801 and len(guide["minutes"]) == 721
    assert {"--forecast", "--weather-minute"} <= set(
        json.loads(command(binary, "--studio-info"))["options"]
    )
    for extra in (["--state", root / "invalid"], ["--pack", pack], ["--desktop-v1"]):
        refused = subprocess.run(
            [binary, "--forecast", "9801", *extra],
            env=env,
            cwd=root,
            capture_output=True,
            check=False,
            timeout=5,
        )
        assert refused.returncode != 0 and not refused.stdout
    assert not (root / "invalid").exists()

    def sway(action):
        command("swaymsg", "-q", action)

    def picture(panel):
        ppm = command("grim", "-t", "ppm", "-o", panel, "-")
        header, size, maximum, rgb = ppm.split(b"\n", 3)
        assert (header, size, maximum) == (b"P6", b"1280 720", b"255")
        assert len(rgb) == 1280 * 720 * 3
        return rgb

    left, right = "HEADLESS-1", "HEADLESS-2"
    sway(f"output {left} mode 1280x720@60Hz scale 1 pos 0 0")
    sway(f"output {right} mode 1280x720@120Hz scale 1 pos 1280 0")
    size = ("--size", "1280x720")
    opening = ("--seed", "9801", "--flock", "2048", "--moment", "383600", "--natural")

    def watch(*args):
        log = root / "reports"
        with log.open("w") as reports, tempfile.TemporaryFile() as image:
            player = subprocess.Popen(
                [
                    binary,
                    "watch",
                    "--pack",
                    pack,
                    "--mirror",
                    "--paused",
                    "--snapshot",
                    "--stats",
                    *size,
                    *args,
                ],
                env=env,
                cwd=root,
                stdout=image,
                stderr=reports,
            )
            try:

                def showing():
                    assert player.poll() is None, log.read_text()[-400:]
                    return all(f"panel={i} frame=1 " in log.read_text() for i in (0, 1))

                wait(showing, "first pictures", timeout=20)
                wait(lambda: any(picture(left)), "first mirror")
                rgb = picture(left)
                wait(lambda: picture(right) == rgb, "second mirror")
                sway(f"focus output {right}")
                command("wtype", "-s", "150", "-k", "F12", "-s", "150")
                assert player.wait(timeout=10) == 0
                image.seek(0)
                assert decode(image.read()) == rgb
                return rgb
            finally:
                stop(player)

    fresh = root / "first"
    initial = watch(*opening, "--state", fresh)
    (checkpoint,) = fresh.glob("*.json")
    origin = checkpoint.read_bytes()
    seen = set()
    for minute in (0, 150, 240):
        # Move only a copy of the first checkpoint into the past while closed.
        path = root / f"return-{minute}" / checkpoint.name
        if minute:
            saved = json.loads(origin)
            saved["clock"]["calendar_ms"] = (
                time.time_ns() // 1_000_000 - 60_000 * minute
            )
            path.parent.mkdir()
            path.write_text(json.dumps(saved))
            watch(*opening, "--state", path.parent)
            saved = json.loads(path.read_bytes())
        else:
            saved = json.loads(origin)
        assert saved["weather"] == guide["minutes"][minute]
        assert saved["clock"]["weather_tick"] == minute
        assert saved["clock"]["simulation_steps"] == 0
        print(f"Minute {minute} matched every saved weather channel", flush=True)

        # Starting a process takes real time. Compare pixels at the exact
        # minute in another copy. A future anchor yields zero extra absence.
        for camera, flags in (("moving", ()), ("shore", ("--locked",))):
            precise = root / f"aligned-{minute}-{camera}" / checkpoint.name
            precise.parent.mkdir()
            saved["clock"].update(
                weather_carry=0,
                milli_step=0,
                calendar_ms=time.time_ns() // 1_000_000 + 60_000,
            )
            precise.write_text(json.dumps(saved))
            live = watch(*opening, *flags, "--state", precise.parent)
            if not minute and not flags:
                assert live == initial
            args = (
                *opening,
                *flags,
                "--weather",
                "cycle",
                "--weather-minute",
                str(minute),
            )
            share = root / "flight.json"
            share.write_bytes(command(binary, "scene", "--pack", pack, *args))
            assert json.loads(share.read_bytes())["weather_minute"] == minute
            assert watch("--replay", share) == live
            png = root / f"{minute}-{camera}.png"
            command(binary, "still", "--pack", pack, *size, *args, "--output", png)
            assert decode(png.read_bytes()) == live
            digest = hashlib.sha256(live).hexdigest()
            print(
                f"{minute:3} {camera:6} mirrors, F12, replay and still: {digest}",
                flush=True,
            )
            assert digest not in seen
            seen.add(digest)
    assert checkpoint.read_bytes() == origin


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("binary", type=Path)
    parser.add_argument("pack", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        with keyboard_desktop(root, root) as env:
            exercise(args.binary.resolve(), args.pack.resolve(), root, env)
