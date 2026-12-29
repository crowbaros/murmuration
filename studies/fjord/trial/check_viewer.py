"""Compare mpv's paused camera switches with the four files decoded alone."""

import argparse
import hashlib
import json
import os
import select
import shutil
import socket
import subprocess
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

HERE = Path(__file__).resolve().parent
SAMPLES = HERE.parent / "native/evidence/flight/2026-12-27-evening"
VIEWS = ("open-shore", "open-moving", "evening-shore", "evening-moving")
SHORT = (0, 37, 186, 330, 359)
PASSAGES = tuple(t * 30 for t in (180, 360, 540, 780, 960))
CROSSINGS = (1680, 13816, 24510, 28359, 31809)
SPECTACLES = (
    (1709, "passage"),
    (7304, "plume"),
    (13707, "still"),
    (20472, "great"),
    (24490, "last"),
    (34634, "inversion"),
)
FIGURES = tuple(frame for frame, _ in SPECTACLES)
LONG = tuple(
    sorted(
        (
            0,
            1710,
            17100,
            24660,
            28317,
            35999,
            *FIGURES,
            *PASSAGES,
            *CROSSINGS,
        )
    )
)


class Player:
    def __init__(self, stream, image):
        self.stream = stream
        self.image = image
        self.receive(restart=True)

    def receive(self, reply=False, restart=False):
        data = None
        while reply or restart:
            line = self.stream.readline()
            if not line:
                raise RuntimeError("mpv closed the comparison early")
            event = json.loads(line)
            if event.get("event") == "playback-restart":
                # The new track ID and time can appear while the old picture
                # is still on screen. Wait for the decoder to finish the seek.
                restart = False
            if event.get("request_id") == 1:
                if event["error"] != "success":
                    raise RuntimeError(event["error"])
                data = event.get("data")
                reply = False
        return data

    def send(self, *args, restart=False):
        message = json.dumps({"command": args, "request_id": 1}) + "\n"
        self.stream.write(message.encode())
        self.stream.flush()
        return self.receive(reply=True, restart=restart)

    def get(self, name):
        return self.send("get_property", name)

    def bound(self, key, action):
        return any(
            b["key"] == key and action in b["cmd"] for b in self.get("input-bindings")
        )

    def wait_binding(self, key, action):
        # The first restart can arrive before Lua's file-loaded handler
        # has finished registering keys for the available tracks.
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if self.bound(key, action):
                return
            time.sleep(0.02)
        raise RuntimeError(f"The viewer did not bind {key} to {action}")

    def jump(self, text):
        self.send("keypress", "j")
        self.wait_binding("ENTER", "console/")
        for key in text:
            self.send("keypress", key)
        self.send("keypress", "ENTER", restart=True)

    def picture(self, frame):
        assert self.get("pause")
        assert abs(self.get("time-pos") * 30 - frame) < 0.01
        self.image.unlink(missing_ok=True)
        self.send("screenshot-to-file", str(self.image), "video")
        return hashlib.sha256(self.image.read_bytes()).digest()


@contextmanager
def launch(folder, view=None, *, studio=None, viewer=None, wayland=None):
    mpv = shutil.which("mpv")
    if not mpv:
        raise RuntimeError("Install mpv with Lua support")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        # Put test flags before the viewer's end-of-options marker. Nothing
        # from mpv goes to a screen, speaker, listening socket or user profile.
        shim = root / "mpv"
        shim.write_text(
            '#!/bin/sh\nexec "$PLAYER" --input-ipc-client=fd://"$CHANNEL" '
            "--vo=null --ao=null --hwdec=no --vd-lavc-threads=3 "
            '--screenshot-png-compression=0 "$@"\n'
        )
        shim.chmod(0o700)
        command = list(viewer) if viewer else [HERE / "review_visit", folder]
        if studio:
            command.extend(["--studio", studio])
        if view is not None:
            command = [
                shim,
                "--no-config",
                "--no-load-scripts",
                "--no-autoload-files",
                "--no-osc",
                "--no-audio",
                "--no-sub",
                "--pause",
                "--keep-open=yes",
                "--",
                folder / f"{view}.mp4",
            ]
        parent, child = socket.socketpair()
        with parent, child:
            parent.settimeout(20)
            env = {
                "HOME": tmp,
                "PATH": os.pathsep.join((tmp, os.defpath)),
                "XDG_RUNTIME_DIR": tmp,
                "PLAYER": str(Path(mpv).resolve()),
                "CHANNEL": str(child.fileno()),
                "LC_ALL": "C.UTF-8",
            }
            if wayland is not None:
                # The film remains on null outputs. Allow the Studio launched
                # from it to open a window on the test compositor only.
                if not wayland.is_absolute() or not wayland.is_socket():
                    raise ValueError("Expected a private Wayland socket")
                env.update(
                    WAYLAND_DISPLAY=str(wayland),
                    GDK_BACKEND="wayland",
                    GSK_RENDERER="cairo",
                    GSETTINGS_BACKEND="memory",
                    GTK_A11Y="none",
                    DBUS_SESSION_BUS_ADDRESS=f"unix:path={root}/unused",
                )
            with subprocess.Popen(
                command,
                env=env,
                pass_fds=(child.fileno(),),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
            ) as process:
                child.close()
                try:
                    with parent.makefile("rwb") as stream:
                        yield Player(stream, root / "frame.png")
                    parent.close()
                    assert process.wait(timeout=8) == 0
                finally:
                    if process.poll() is None:
                        process.kill()


@contextmanager
def test_editor():
    """Collect the editor arguments without opening Studio or writing media."""
    with tempfile.TemporaryDirectory() as tmp:
        launcher = Path(tmp) / "Test Studio"
        launcher.write_text('#!/bin/sh\nprintf "%s\\0" "$@" > "$0.pipe"\n')
        launcher.chmod(0o700)
        pipe = launcher.with_suffix(".pipe")
        os.mkfifo(pipe)
        with pipe.open("r+b", buffering=0) as stream:

            def expect(scene, task, mark):
                want = b"\0".join(
                    (os.fsencode(scene), f"--{task}-at".encode(), mark.encode(), b"")
                )
                received = b""
                while len(received) < len(want):
                    assert select.select([stream], [], [], 5)[0]
                    received += stream.read(len(want) - len(received))
                assert received == want

            yield launcher, expect
            assert not select.select([stream], [], [], 0)[0]


def timecode(frame):
    seconds, sub = divmod(frame, 30)
    return f"{seconds // 60}:{seconds % 60:02}:{sub:02}"


def guides(folder, player, pack):
    """Cross-check the six stops against the actual four openings in Studio."""
    for view in VIEWS:
        command = [
            player,
            "scene",
            "--replay",
            folder / f"{view}.json",
            "--spectacle-times",
        ]
        if pack:
            command.extend(["--pack", pack])
        report = json.loads(subprocess.check_output(command, timeout=30))
        moments = [
            {"name": name, "mark": timecode(frame)}
            for frame, name in SPECTACLES
            if view.startswith("evening")
            and (name != "last" or view.endswith("moving"))
        ]
        assert report == {"fps": 30, "moments": moments}, (view, report)
        print(f"{view} · {len(moments)} spectacle times matched")


def editors(folder):
    """Verify all shortcuts at the beginning, middle and end of each take."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        films = root / "Four views"
        films.mkdir()
        for name in VIEWS:
            (films / f"{name}.mp4").symlink_to((folder / f"{name}.mp4").resolve())
            (films / f"{name}.json").write_text("{}")
        with (
            test_editor() as (launcher, expect),
            launch(films, studio=launcher) as player,
        ):
            player.wait_binding("ENTER", "edit")
            player.wait_binding("Ctrl+t", "watch")
            player.wait_binding("g", "next-spectacle")
            player.send("keypress", "g", restart=True)
            player.send("keypress", "l")
            player.wait_binding("p", "repeat-picture")
            player.send("keypress", ".", restart=True)
            player.send("keypress", "Ctrl+r")
            expect(films / "open-shore.json", "clip", "0:57:00")
            player.send("keypress", "p", restart=True)
            player.send("keypress", "Ctrl+t")
            expect(films / "open-shore.json", "watch", "0:56:29")
            player.send("keypress", "l")
            if player.bound("j", "jump"):
                player.jump("816.333")
                player.send("keypress", "ENTER")
                expect(films / "open-shore.json", "still", "13:36:10")
            for frame in (0, 1, 1710, 13816, 31809, 35999):
                player.send("seek", frame / 30, "absolute+exact", restart=True)
                mark = timecode(frame)
                for key, index in (("c", 1), ("s", 3), ("c", 2), ("s", 0)):
                    player.send("keypress", key, restart=True)
                    scene = films / f"{VIEWS[index]}.json"
                    for shortcut, task in (
                        ("ENTER", "still"),
                        ("Ctrl+s", "still"),
                        ("Ctrl+r", "clip"),
                        ("Ctrl+t", "watch"),
                    ):
                        player.send("keypress", shortcut)
                        expect(scene, task, mark)
                        assert player.get("pause")
                        assert abs(player.get("time-pos") * 30 - frame) < 0.01
        print(
            "All four scenes reached the still, clip and Watch editors at six timecodes"
        )


def repeat_check(player, expected):
    """Keep a chosen picture on all four tracks while the turn repeats."""
    player.wait_binding("l", "repeat-turn")

    def press(key):
        player.send("keypress", key, restart=True)

    def limits(start):
        # mpv reports seconds with decimal precision. Compare frame numbers.
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            lo, hi = (player.get(f"ab-loop-{key}") for key in "ab")
            if start is None:
                if lo == hi == "no" and not player.bound("p", "repeat-picture"):
                    return
            elif (
                lo != "no"
                and hi != "no"
                and abs(lo * 30 - start) < 0.01
                and abs(hi * 30 - start - 360) < 0.01
                and player.bound("p", "repeat-picture")
            ):
                return
            time.sleep(0.01)
        raise AssertionError(f"Unexpected repeat interval {lo} to {hi} for {start}")

    def wrap(start):
        player.send("keypress", "SPACE", restart=True)
        player.send("set_property", "pause", True)
        frame = round(player.get("time-pos") * 30)
        assert start <= frame < start + 30, (frame, start)
        limits(start)

    player.send("keypress", "l")
    limits(0)
    assert player.picture(0) == expected["open-shore", 0]
    press(",")
    assert round(player.get("time-pos") * 30) == 359
    press(".")
    assert player.picture(0) == expected["open-shore", 0]
    press(",")
    wrap(0)
    press("g")
    frame = FIGURES[0]
    limits(frame - 180)
    for key, view in (("c", 1), ("s", 3), ("c", 2), ("s", 0)):
        press(".")
        press(key)
        limits(frame - 180)
        press("p")
        assert player.picture(frame) == expected[VIEWS[view], frame]
    if player.bound("j", "jump"):
        player.jump("17:40.3")
        limits(31809 - 180)
        assert player.picture(31809) == expected["open-shore", 31809]
    press("PGUP")
    limits(None)
    press("r")
    player.send("keypress", "l")
    limits(round(player.get("time-pos") * 30) - 180)
    player.send("seek", 0, "absolute+exact", restart=True)
    limits(None)
    player.send("seek", 35999 / 30, "absolute+exact", restart=True)
    player.send("keypress", "l")
    limits(35640)
    press(".")
    assert round(player.get("time-pos") * 30) == 35640
    press("p")
    assert player.picture(35999) == expected["open-shore", 35999]
    wrap(35640)
    player.send("keypress", "l")
    limits(None)
    player.send("seek", 0, "absolute+exact", restart=True)
    print("A twelve-second repeat kept the chosen frame and wrapped at both ends")


def compare(folder, frames):
    expected = {}
    for view in VIEWS:
        with launch(folder, view) as player:
            for frame in frames:
                player.send("seek", frame / 30, "absolute+exact", restart=True)
                expected[view, frame] = player.picture(frame)

    with launch(folder) as player:
        for frame in frames:
            player.send("seek", frame / 30, "absolute+exact", restart=True)
            assert player.picture(frame) == expected[VIEWS[0], frame]
            for key, index in (("c", 1), ("s", 3), ("c", 2), ("s", 0)):
                player.send("keypress", key, restart=True)
                view = VIEWS[index]
                assert player.picture(frame) == expected[view, frame], (view, frame)
            print(f"All four views matched at frame {frame}")
        player.send("seek", 0, "absolute+exact", restart=True)
        if frames == LONG:
            assert len(player.get("chapter-list")) == 13
            repeat_check(player, expected)
            if player.bound("j", "jump"):
                for key, view, text, frame in (
                    ("s", "evening-shore", "13:36:10", 24490),
                    ("c", "evening-moving", "816.333", 24490),
                    ("s", "open-moving", "17:40.3", 31809),
                    ("c", "open-shore", "19:59:29", 35999),
                ):
                    player.send("keypress", key, restart=True)
                    player.jump(text)
                    assert player.picture(frame) == expected[view, frame]
                player.jump("0")
                assert player.picture(0) == expected["open-shore", 0]
                print("Typed times match the separate films in all four views")
            else:
                print("Time entry unavailable without mp.input")
            for key, chapter in (("PGDWN", 1), ("PGUP", 0)):
                player.send("keypress", key, restart=True)
                assert player.get("chapter") == chapter
            player.send("keypress", "c", restart=True)
            player.send("keypress", "s", restart=True)
            for key, stops in (("r", PASSAGES), ("b", CROSSINGS), ("g", FIGURES)):
                player.send("seek", 0, "absolute+exact", restart=True)
                for button, targets in (
                    (key, (*stops, stops[0])),
                    (key.upper(), reversed(stops)),
                ):
                    for frame in targets:
                        player.send("keypress", button, restart=True)
                        assert (
                            player.picture(frame) == expected["evening-moving", frame]
                        )
                print(f"{key.upper()} stops match in both directions including wrap")
            player.send("keypress", "s", restart=True)
            player.send("keypress", "c", restart=True)
            player.send("seek", 0, "absolute+exact", restart=True)
        player.send("keypress", "SPACE")
        assert not player.get("pause")
        player.send("keypress", "s", restart=True)
        assert not player.get("pause")
        if frames == LONG:
            player.send("keypress", "g", restart=True)
            assert player.picture(FIGURES[0]) == expected["evening-shore", FIGURES[0]]
        else:
            assert not player.bound("g", "next-spectacle")
            assert not player.bound("j", "jump")
            assert not player.bound("l", "repeat-turn")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "films", type=Path, nargs="?", help="Full films instead of the excerpts"
    )
    parser.add_argument(
        "--player", type=Path, help="Check the full films' spectacle times"
    )
    parser.add_argument("--pack", type=Path)
    args = parser.parse_args()
    if args.pack and not args.player:
        parser.error("--pack needs --player")
    if args.player:
        if not args.films:
            parser.error("Specify the folder of four full films and scenes")
        guides(args.films, args.player.resolve(), args.pack)
    compare(
        args.films.resolve() if args.films else SAMPLES, LONG if args.films else SHORT
    )
    if args.films:
        editors(args.films.resolve())
