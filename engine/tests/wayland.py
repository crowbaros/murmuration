import argparse
import csv
import json
import os
import re
import select
import signal
import subprocess
import tempfile
import time
from contextlib import contextmanager
from itertools import pairwise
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


@contextmanager
def desktop(runtime, log_dir):
    env = {
        **os.environ,
        "XDG_RUNTIME_DIR": str(runtime),
        "WLR_BACKENDS": "headless",
        "WLR_HEADLESS_OUTPUTS": "2",
        "WLR_RENDERER": "gles2",
        "XDG_SESSION_TYPE": "wayland",
    }
    for key in ("DISPLAY", "WAYLAND_DISPLAY", "WAYLAND_SOCKET", "SWAYSOCK", "I3SOCK"):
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
            yield env
        finally:
            stop(sway)


@contextmanager
def keyboard_desktop(runtime, log_dir):
    # Headless Sway otherwise loses its only keyboard between wtype calls.
    # A busy client can miss a whole press before it even binds the seat.
    with desktop(runtime, log_dir) as env:
        keyboard = subprocess.Popen(["wtype", "-s", "600000"], env=env)
        try:
            yield env
            assert keyboard.poll() is None, "the test keyboard disconnected"
        finally:
            stop(keyboard)


def idle_sessions(binary, pack, dest, env, sway, visible, press):
    args = [binary, "watch", "--desktop-v1", "--pack", pack, "--stats"]
    state = Path(env["XDG_RUNTIME_DIR"]) / "weather"
    args.extend(["--state", state])
    eco = b"murmuration/1 start eco fixed=1 gentle=0 dim=1 natural=0\n"
    balanced = b"murmuration/1 start balanced fixed=0 gentle=1 dim=0 natural=1\n"

    # A stale start already in the pipe at exec must never open the scene.
    read_fd, write_fd = os.pipe()
    with os.fdopen(read_fd, "rb") as reader, os.fdopen(write_fd, "wb") as writer:
        writer.write(eco)
        writer.flush()
        stale = subprocess.run(
            args, check=True, stdin=reader, capture_output=True, env=env, timeout=4
        )
        assert not stale.stdout and not stale.stderr

    @contextmanager
    def session(label, status=0):
        path = dest / f"desktop-{label}.log"
        with (
            path.open("w") as log,
            subprocess.Popen(
                args,
                env=env,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=log,
                bufsize=0,
            ) as player,
        ):
            try:
                assert select.select([player.stdout], [], [], 3)[0], "missing greeting"
                assert player.stdout.read(64) == b"murmuration/1 ready\n"
                assert not visible()
                yield player, path.read_text
                assert player.wait(timeout=4) == status
                assert not player.stdout.read(1)
                wait(lambda: visible() == 0, f"{label} left a window")
            finally:
                stop(player)

    with session("timeout", status=1) as (player, reports):
        player.stdin.write(eco[:-1])
    assert "content=" not in reports() and "timed out" in reports()

    with session("invalid", status=1) as (player, reports):
        player.stdin.write(eco.replace(b"/1", b"/2"))
    assert "content=" not in reports()

    with session("queued") as (player, reports):
        player.stdin.write(eco + b"stop\n")
    assert "content=" not in reports()

    assert not state.exists(), "invalid start wrote a checkpoint"
    for label in ("startup", "startup-byte"):
        with session(label) as (player, reports):
            player.stdin.write(balanced)
            wait(lambda: "decoded_ms=" in reports(), "pack not ready")
            if label == "startup":
                player.stdin.close()
            else:
                player.stdin.write(b"?")
        assert "prepared pipelines=" not in reports(), "finished a cancelled load"
        assert "outputs=" not in reports() and "frame=" not in reports()
        assert not state.exists(), "cancelled startup wrote a checkpoint"

    steps = 0
    for action in ("stop", "eof", "unexpected", "key"):
        with session(action) as (player, reports):
            player.stdin.write(eco if action == "stop" else balanced)
            wait(
                lambda: (
                    visible() == 2
                    and all(f"panel={i} frame=1 " in reports() for i in (0, 1))
                ),
                "idle panorama",
            )
            assert "wall=3840x1350" in reports()
            assert (
                "target_ms=33.33333" if action == "stop" else "target_ms=16.66667"
            ) in reports()
            assert (
                "steering=1024 " if action == "stop" else "steering=2048 "
            ) in reports()
            if action == "stop":
                sway("output * power off")
                time.sleep(0.6)
                player.stdin.write(b"stop\n")
            elif action == "eof":
                player.stdin.close()
            elif action == "unexpected":
                player.stdin.write(b"?")  # No newline to unblock a line reader.
            else:
                sway('[app_id="murmuration"] focus')
                press("a")
        (checkpoint,) = state.glob("*.json")
        saved = json.loads(checkpoint.read_text())["clock"]["simulation_steps"]
        assert saved >= steps
        steps = saved
        if action == "stop":
            sway("output * power on")
    assert steps > 0, "no weather checkpoint progress across visits"
    print(
        "desktop v1 startup, cancellation, blanked stop and dismissal passed",
        flush=True,
    )


def check_diagnostics(path, frames):
    """A deferred result belongs to exactly one submission, even during a pause."""
    with path.open() as stream:
        rows = list(csv.DictReader(stream))
    by_id = {row["submission"]: row for row in rows}
    assert len(by_id) == len(rows)
    assert float(by_id["1"]["callback_ms"]) == 0
    assert all(float(row["callback_ms"]) >= 0 for row in rows)
    assert by_id.keys() == {frame["submission"] for frame in frames}
    # These visits start a live steering bank, including its look-ahead step.
    assert int(by_id["1"]["steering_steps"]) == 1
    for frame in frames:
        row = by_id[frame["submission"]]
        assert row["world_s"] == frame["world_s"]
        assert row["detail"] == frame["detail"]
        assert row["gpu_ms"] == "nan" or float(row["gpu_ms"]) >= 0
        assert 0 <= float(row["steering_ms"]) <= float(row["scene_ms"])
        assert 0 <= int(row["steering_steps"]) <= 8
        if row["views"] == "0":
            assert row["paths"] == row["draws"] == "0" and row["gpu_ms"] == "nan"
            assert row["steering_steps"] == "0" and float(row["steering_ms"]) == 0


def exercise(binary, pack, dest, env, desktop_only=False):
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

    idle_sessions(binary, pack, dest, env, sway, visible, press)
    if desktop_only:
        return

    common = [
        binary,
        "--pack",
        pack,
        "--stats",
        "--cue",
        "gathering",
        "--at",
        "28",
        "--flock",
        "2048",
    ]
    times = dest / "span.csv"

    def reports():
        return path.read_text()

    def trial(action, outputs, check):
        start = len(reports())
        sway(action)
        wait(lambda: visible() == outputs and check(reports()[start:]), action)
        if outputs == 1:
            spans = re.findall(r"wall=(\d+x\d+)", reports()[start:])
            assert spans == ["1920x1080"], (action, spans)
        print(action, outputs, "visible", flush=True)

    path = dest / "held.log"
    held = dest / "held.csv"
    held_trace = dest / "held-phases.csv"
    with path.open("w") as log:
        player = subprocess.Popen(
            [*common, "--span", "--paused", "--timings", held, "--diagnostics", held_trace],
            env=env,
            stderr=log,
        )
        try:
            wait(
                lambda: (
                    visible() == 2
                    and all(f"panel={n} frame=1 " in reports() for n in (0, 1))
                ),
                "paused opening",
            )
            time.sleep(0.6)
            for top in (120, 520, 0):
                trial(
                    f"output HEADLESS-2 pos 1920 {top}",
                    2,
                    lambda text, top=top: (
                        f"rect: [2400, {top * 5 // 4}, 1440, 900]" in text
                    ),
                )
                time.sleep(0.6)
            press("Escape")
            assert player.wait(timeout=4) == 0
        finally:
            stop(player)
    with held.open() as stamps:
        pictures = list(csv.DictReader(stamps))
    check_diagnostics(held_trace, pictures)
    assert len({row["world_s"] for row in pictures}) == 1
    for panel in ("0", "1"):
        order = [int(r["frame"]) for r in pictures if r["panel"] == panel]
        assert 4 <= len(order) <= 7 and order == list(range(1, len(order) + 1)), order
    assert reports().count("outputs=2") == 1
    assert set(re.findall(r"steering=2048 tick=(\d+)", reports())) == {"0"}
    print("paused picture follows output position without advancing", flush=True)

    path = dest / "span.log"
    trace = dest / "span-phases.csv"
    with path.open("w") as log:
        launched = time.monotonic()
        player = subprocess.Popen(
            [
                *common, "--span", "--adaptive", "--fps", "120",
                "--timings", times, "--diagnostics", trace,
            ],
            env=env,
            stderr=log,
        )
        try:
            wait(
                lambda: (
                    visible() == 2
                    and "frame=60 " in reports()
                    and "wall=3840x1350" in reports()
                ),
                "mixed opening",
            )
            spans = re.findall(r"wall=(\d+x\d+)", reports())
            assert set(spans) == {"3840x1350"}, ("opening composition changed", spans)
            sway("output HEADLESS-2 power off")
            time.sleep(0.6)
            one_start = time.monotonic()
            time.sleep(1.3)
            one_end = time.monotonic()
            trial("output HEADLESS-2 power on", 2, lambda t: "panel=1 frame=" in t)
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
            blank_start = time.monotonic()
            frozen = reports()
            time.sleep(2.2)
            blank_end = time.monotonic()
            assert frozen == reports(), "render reports while blanked"
            trial(
                "output * power on",
                2,
                lambda t: "panel=0 frame=" in t and "panel=1 frame=" in t,
            )
            sway('[app_id="murmuration"] focus')
            # Deliver the key entirely during a stall, as can happen while
            # the driver restores both outputs. Only stop our own player.
            player.send_signal(signal.SIGSTOP)
            try:
                status = os.waitpid(player.pid, os.WUNTRACED)[1]
                assert os.WIFSTOPPED(status)
                press("space")
            finally:
                player.send_signal(signal.SIGCONT)
            wait(lambda: "paused=true" in reports(), "pause")
            time.sleep(0.4)
            freeze_start = time.monotonic()
            time.sleep(0.7)
            freeze_end = time.monotonic()
            for key in ("space", "g", "Escape"):
                press(key)
            assert player.wait(timeout=4) == 0
            assert "paused=true" in reports() and "cue=great" in reports()
            ticks = list(map(int, re.findall(r"steering=2048 tick=(\d+)", reports())))
            assert ticks == sorted(ticks) and ticks[-1] > 60, ticks
            counts = re.findall(r"\bpipelines=(\d+)", reports())
            assert len(counts) == 2 and counts[0] == counts[1] != "0", (
                "created a scene pipeline during playback",
                counts,
            )
            with times.open() as stamps:
                rows = list(csv.DictReader(stamps))
            check_diagnostics(trace, rows)
            primary = [int(row["frame"]) for row in rows if row["panel"] == "0"]
            assert primary == list(range(1, len(primary) + 1)), (
                "recreated the surviving window during hotplug",
                primary.count(1),
            )
            pause = re.search(r"paused=true .* submissions=(\d+)", reports())
            assert pause
            flight = [
                float(row["world_s"])
                for row in rows
                if row["panel"] == "0" and int(row["submission"]) <= int(pause[1])
            ]
            assert all(a < b for a, b in pairwise(flight)), (
                "repeated or reversed the flight during hotplug"
            )
            # The frame 60 diagnostic can arrive before the timing buffer
            # flushes. Read the opening sizes from the completed recording.
            opening = {}
            sizes = set()
            for row in rows:
                if launched + float(row["elapsed_ms"]) / 1000 >= one_start:
                    break
                sizes.add((row["panel"], row["width"], row["height"]))
                opening.setdefault(row["submission"], []).append(row["panel"])
            assert sizes == {("0", "1920", "1080"), ("1", "1440", "900")}, sizes
            shared = [panels for panels in opening.values() if len(panels) == 2]
            assert shared and all(panels == ["1", "0"] for panels in shared), (
                "the 75 Hz window should present first in a shared submission"
            )
            for panel in ("0", "1"):
                ticks = [
                    launched + float(row["elapsed_ms"]) / 1000
                    for row in rows
                    if row["panel"] == panel
                ]
                awake = any(one_start <= t <= one_end for t in ticks)
                assert awake == (panel == "0"), (
                    "unexpected work during single-output sleep"
                )
                for start, end in (
                    (blank_start, blank_end),
                    (freeze_start, freeze_end),
                ):
                    assert ticks[0] < start < end < ticks[-1]
                    assert not any(start <= t <= end for t in ticks), panel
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

    for output in json.loads(command("swaymsg", "-t", "get_outputs", "-r")):
        if output["active"] and output["name"] != "HEADLESS-1":
            sway(f"output {output['name']} disable")
    sway("output HEADLESS-1 mode 3840x2160@60Hz transform 90 scale 1.25")
    path = dest / "portrait.log"
    times = dest / "portrait.csv"
    with path.open("w") as log:
        player = subprocess.Popen(
            [*common, "--fullscreen", "--timings", times], env=env, stderr=log
        )
        try:
            wait(
                lambda: visible() == 1 and "frame=60 " in reports(), "portrait opening"
            )
            press("Escape")
            assert player.wait(timeout=4) == 0
        finally:
            stop(player)
    with times.open() as stamps:
        opening = list(csv.DictReader(stamps))
    assert opening[0]["frame"] == "1"
    sizes = {(row["width"], row["height"]) for row in opening}
    assert sizes == {("2160", "3840")}, ("fullscreen composition changed", sizes)
    print("fullscreen portrait from the first frame passed", flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("binary", type=Path)
    cli.add_argument("pack", type=Path)
    cli.add_argument("logs", type=Path)
    cli.add_argument("--desktop-v1-only", action="store_true")
    args = cli.parse_args()
    args.logs.mkdir(parents=True, exist_ok=True)
    with (
        tempfile.TemporaryDirectory() as d,
        keyboard_desktop(Path(d), args.logs) as environment,
    ):
        exercise(
            args.binary.resolve(),
            args.pack.resolve(),
            args.logs,
            environment,
            args.desktop_v1_only,
        )
