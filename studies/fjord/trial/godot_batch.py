import subprocess
import time
from pathlib import Path

from measure import wayland


def isolated(env):
    if env.get("WLR_BACKENDS") != "headless":
        return False
    root = Path(env.get("XDG_RUNTIME_DIR", ""))
    socket = Path(env.get("SWAYSOCK", ""))
    return (
        root.is_absolute()
        and socket.parent == root
        and socket.is_socket()
        and (root / "config").is_file()
        and (root / "config").read_text() == wayland.CONFIG
    )


def output_rate(env, rate):
    subprocess.run(
        [
            "swaymsg",
            "-s",
            env["SWAYSOCK"],
            "-q",
            f"output HEADLESS-1 mode 1920x1080@{rate}Hz",
        ],
        env=env,
        check=True,
        timeout=4,
    )


def run_batch(command, *, env, stdout, count, timeout):
    stdout.flush()
    offset = stdout.tell()
    deadline = time.monotonic() + timeout
    marker = f"completed {count}".encode()

    def complete():
        with Path(stdout.name).open("rb") as log:
            log.seek(offset)
            data = log.read()
        return marker in data.splitlines() and b"ERROR" not in data

    def remaining():
        left = deadline - time.monotonic()
        if left <= 0:
            raise subprocess.TimeoutExpired(command, timeout)
        return left

    def wait(player):
        while True:
            left = remaining()
            try:
                return player.wait(timeout=min(1, left))
            except subprocess.TimeoutExpired:
                if complete():
                    break
        if "--disable-render-loop" not in command or not isolated(env):
            return player.wait(timeout=remaining())
        try:
            return player.wait(timeout=min(2, remaining()))
        except subprocess.TimeoutExpired:
            remaining()
        print(
            "Waiting for Godot exit, refreshing private output", file=stdout, flush=True
        )
        try:
            output_rate(env, 75)
            return player.wait(timeout=remaining())
        finally:
            output_rate(env, 60)

    with subprocess.Popen(command, env=env, stdout=stdout, stderr=stdout) as player:
        try:
            code = wait(player)
        finally:
            wayland.stop(player)
    if code:
        raise subprocess.CalledProcessError(code, command)
    if not complete():
        raise RuntimeError("Incomplete Godot capture")
