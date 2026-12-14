import argparse
import json
import os
import subprocess
import tempfile
import time
from pathlib import Path

CONFIG = """
xwayland disable
default_border none
focus_follows_mouse no
output HEADLESS-1 mode 1920x1080@60Hz pos 0 0
output HEADLESS-2 mode 1440x900@75Hz scale 1.25 pos 1920 0
"""


def wait(check, label, timeout=8):
    until = time.monotonic() + timeout
    while time.monotonic() < until:
        if check():
            return
        time.sleep(0.04)
    raise AssertionError(label)


def stop(player):
    if player.poll() is None:
        player.terminate()
        try:
            player.wait(timeout=4)
        except subprocess.TimeoutExpired:
            player.kill()
            player.wait()


def test(runtime, binary, pack, log_dir):
    env = {
        **os.environ,
        "XDG_RUNTIME_DIR": str(runtime),
        "WLR_BACKENDS": "headless",
        "WLR_HEADLESS_OUTPUTS": "2",
        "WLR_RENDERER": "gles2",
        "XDG_SESSION_TYPE": "wayland",
    }
    for key in ("DISPLAY", "WAYLAND_DISPLAY", "SWAYSOCK", "I3SOCK"):
        env.pop(key, None)
    config = runtime / "config"
    config.write_text(CONFIG)
    with (log_dir / "sway.log").open("w") as sway_log:
        sway = subprocess.Popen(
            ["sway", "-c", config], env=env, stdout=sway_log, stderr=sway_log
        )
        try:

            def socket(pattern):
                return next((p for p in runtime.glob(pattern) if p.is_socket()), None)

            wait(
                lambda: socket("wayland-*") and socket("sway-ipc.*"),
                "no isolated compositor",
            )
            env.update(
                WAYLAND_DISPLAY=socket("wayland-*").name,
                SWAYSOCK=str(socket("sway-ipc.*")),
            )
            exercise(binary, pack, log_dir, env)
        finally:
            stop(sway)


def exercise(binary, pack, dest, env):
    def command(*args):
        return subprocess.check_output(args, env=env, text=True, timeout=5)

    def sway(action):
        reply = json.loads(command("swaymsg", "-t", "command", "-r", "--", action))
        assert all(r["success"] for r in reply), reply

    def visible():
        def visit(node):
            return int(
                node.get("app_id") == "murmuration" and node.get("visible", False)
            ) + sum(
                visit(n) for n in node.get("nodes", []) + node.get("floating_nodes", [])
            )

        return visit(json.loads(command("swaymsg", "-t", "get_tree", "-r")))

    def press(key):
        command("wtype", "-s", "150", "-k", key, "-s", "150")

    common = [binary, "--pack", pack, "--stats", "--cue", "gathering", "--at", "28"]
    path = dest / "span.log"

    def reports():
        return path.read_text()

    def trial(action, outputs, check):
        start = len(reports())
        sway(action)
        wait(lambda: visible() == outputs and check(reports()[start:]), action)
        print(action, outputs, "visible", flush=True)

    with path.open("w") as log:
        player = subprocess.Popen([*common, "--span"], env=env, stderr=log)
        try:
            wait(
                lambda: (
                    visible() == 2
                    and "frame=60 " in reports()
                    and "wall=3840x1350" in reports()
                ),
                "mixed opening",
            )
            trial(
                "output HEADLESS-2 transform 90", 2, lambda t: "size: [900, 1440]" in t
            )
            trial("output HEADLESS-1 scale 1.5", 2, lambda t: "wall=3960x1728" in t)
            trial(
                "output HEADLESS-2 disable",
                1,
                lambda t: "outputs=1" in t and "wall=1920x1080" in t,
            )
            trial(
                "output HEADLESS-2 enable",
                2,
                lambda t: "outputs=2" in t and "wall=3960x1728" in t,
            )
            trial(
                "output HEADLESS-2 unplug",
                1,
                lambda t: "outputs=1" in t and "wall=1920x1080" in t,
            )
            trial(
                "create_output", 2, lambda t: "outputs=2" in t and "panel=1 frame=" in t
            )
            time.sleep(1.3)
            sway("output * power off")
            time.sleep(0.6)
            frozen = reports()
            time.sleep(2.2)
            assert frozen == reports(), "render reports while blanked"
            trial(
                "output * power on",
                2,
                lambda t: "panel=0 frame=" in t and "panel=1 frame=" in t,
            )
            sway('[app_id="murmuration"] focus')
            for key in ("space", "space", "g", "Escape"):
                press(key)
            assert player.wait(timeout=4) == 0
            assert "paused=true" in reports() and "cue=great" in reports()
        finally:
            stop(player)
    with (dest / "idle.log").open("w") as log:
        player = subprocess.Popen([*common, "--idle"], env=env, stderr=log)
        try:
            wait(lambda: visible() == 1, "preview unavailable")
            sway('[app_id="murmuration"] focus')
            press("a")
            assert player.wait(timeout=3) == 0
            wait(lambda: visible() == 0, "idle dismissal")
        finally:
            stop(player)
    with (dest / "failure.log").open("w") as log:
        player = subprocess.Popen([*common, "--idle"], env=env, stderr=log)
        try:
            wait(lambda: visible() == 1, "no window before failure")
            player.kill()
            player.wait(timeout=4)
            wait(lambda: visible() == 0, "window left after renderer failure")
        finally:
            stop(player)
    print("controls, dismissal and compositor recovery passed", flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("binary", type=Path)
    cli.add_argument("pack", type=Path)
    cli.add_argument("logs", type=Path)
    args = cli.parse_args()
    args.logs.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        test(Path(d), args.binary.resolve(), args.pack.resolve(), args.logs)
