"""Compare F12 with the last picture on each private Wayland surface."""

import argparse
import json
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path

from wayland import keyboard_desktop, stop, wait


def decode(png):
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    pos = 8
    chunks = set()
    while pos < len(png):
        chunks.add(png[pos + 4 : pos + 8])
        pos += 12 + int.from_bytes(png[pos : pos + 4], "big")
    assert pos == len(png)
    assert {b"IHDR", b"sRGB", b"IDAT", b"IEND"} <= chunks
    assert chunks <= {b"IHDR", b"sRGB", b"IDAT", b"IEND", b"gAMA", b"cHRM"}
    return subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-xerror",
            "-i",
            "pipe:0",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-",
        ],
        input=png,
        timeout=10,
    )


def exercise(binary, pack, root, env):
    left, right = "HEADLESS-1", "HEADLESS-2"

    def selection(lines):
        marks = [
            json.loads(s.removeprefix("snapshot="))
            for s in lines
            if s.startswith("snapshot=")
        ]
        assert len(marks) <= 1
        return marks[0] if marks else None

    def command(*args):
        # An independent still builds fresh pipelines before drawing.
        # Give it the same allowance as the Studio comparison.
        timeout = 120 if args[:2] == (binary, "still") else 8
        return subprocess.check_output(args, env=env, timeout=timeout)

    def sway(action):
        command("swaymsg", "-q", action)

    def key(name, *, shift=False):
        keys = ["-k", name]
        if shift:
            keys = ["-M", "shift", *keys, "-m", "shift"]
        command("wtype", "-s", "150", *keys, "-s", "150")

    def pixels(output):
        ppm = command("grim", "-t", "ppm", "-o", output, "-")
        header, _, maximum, rgb = ppm.split(b"\n", 3)
        assert header == b"P6" and maximum == b"255"
        return rgb

    calendar = (
        "--moment",
        "5376900",
        "--sky",
        "local",
        "--flock",
        "1024",
        "--weather",
        "fair",
        "--natural",
        "--highlights",
        "61",
    )

    @contextmanager
    def watch(*args, paused=True, quiet=False, opening=calendar):
        log = root / "player.log"
        with log.open("w") as reports, tempfile.TemporaryFile() as image:
            player = subprocess.Popen(
                [
                    binary,
                    "watch",
                    "--pack",
                    pack,
                    "--ready" if quiet else "--stats",
                    *(["--paused"] if paused else []),
                    *opening,
                    *args,
                ],
                env=env,
                stdout=image,
                stderr=reports,
                stdin=subprocess.PIPE,
            )
            try:
                if opening == calendar:
                    player.stdin.write(b"[62,-6]\n")
                if "--hold-shot" not in args:
                    player.stdin.close()

                def ready():
                    assert player.poll() is None, log.read_text()[-400:]
                    if quiet:
                        return "ready\n" in log.read_text()
                    return "panel=0 frame=1 " in log.read_text()

                wait(ready, "no first picture", timeout=30)
                sway('[app_id="murmuration"] focus')

                def finish(name="F12"):
                    if name:
                        key(name)
                    assert player.wait(timeout=10) == 0
                    image.seek(0)
                    return image.read()

                yield player, finish
            finally:
                stop(player)
                player.stdin.close()

    sway(f"output {left} mode 1024x576@60Hz scale 1 pos 0 0")
    sway(f"output {right} mode 1024x768@75Hz scale 1 pos 1024 0")
    # Studio needs to know when to hide its window. After that the launcher
    # may be busy. Keep its small status pipe unread until after dismissal.
    with tempfile.TemporaryFile() as still:
        player = subprocess.Popen(
            [
                binary,
                "watch",
                "--pack",
                pack,
                "--ready",
                "--snapshot",
                "--snapshot-mark",
                "--paused",
                "--natural",
                "--weather",
                "changing",
                "--moment",
                "383600",
                "--from-launch",
                "--at",
                "1200",
                "--flock",
                "16",
                "--mirror",
                "--size",
                "1024x576",
            ],
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=still,
            stderr=subprocess.PIPE,
            pipesize=4096,
        )
        try:

            def showing():
                if player.poll() is not None:
                    raise AssertionError(player.stderr.read()[-300:])
                return any(pixels(left)) and any(pixels(right))

            wait(showing, "no picture with a quiet launcher", timeout=30)
            sway(f"focus output {right}")
            # 128 changes can fill a small pipe with status messages. The
            # picture stays paused and at the same brightness throughout.
            changes = ["-k", "Down", "-k", "Up"] * 64
            command("wtype", "-s", "150", *changes, "-s", "150", "-k", "F12")
            assert player.wait(timeout=8) == 0
            lines = player.stderr.read().splitlines()
            assert lines.count(b"ready") == 1
            mark = selection([s.decode() for s in lines])
            assert mark["mark"] == "20:00:00"
            lead = [row for row in lines if row.startswith(b"lead=")]
            assert 1 < len(lead) <= 101
            assert lead[0] == b"lead=0 total=72000"
            assert lead[-1] == b"lead=72000 total=72000"
            assert lines.index(lead[-1]) < lines.index(b"ready")
            assert not any(
                row.startswith((b"panel=", b"paused=", b"exit ")) for row in lines
            )
            still.seek(0)
            assert decode(still.read())
            print("One readiness report across both screens, even with a busy launcher")
        finally:
            stop(player)
            player.stderr.close()

    with watch(
        "--idle",
        "--ignore-pointer-motion",
        "--span",
        "--screen-mm",
        f"{left},0,0,512,288",
        "--screen-mm",
        f"{right},524,20,320,240",
        "--stop-after",
        "15",
        paused=False,
        quiet=True,
    ) as (_, finish):
        wait(lambda: any(pixels(left)) and any(pixels(right)), "missing idle panorama")
        sway(f"focus output {right}")
        assert finish() == b""
        assert (root / "player.log").read_text() == "ready\n"
        print(
            "An idle panorama signals readiness once and F12 returns without a picture"
        )
    with watch("--snapshot", "--mirror", "--size", "1024x576") as (_, finish):
        wait(lambda: any(pixels(left)), "missing mirror")
        first = pixels(left)
        key("Right")
        wait(lambda: pixels(left) != first, "seek did not move the flight")
        source = pixels(left)
        bars = bytes(1024 * 96 * 3)
        wait(lambda: pixels(right) == bars + source + bars, "mirror did not settle")
        sway(f"focus output {right}")
        assert decode(finish()) == source
        assert max(source) <= 155
        print(
            "The mirrored snapshot after a seek has no bars and respects the highlight limit"
        )
    with watch("--snapshot", "--span") as (_, finish):
        sway(f"focus output {right}")
        wait(lambda: any(pixels(right)), "missing right view")
        source = pixels(right)
        assert len(source) == 1024 * 768 * 3
        assert decode(finish()) == source
        print("A snapshot matches the focused panorama panel, without private metadata")
    mirror = ("--snapshot", "--mirror", "--size", "1024x576", "--locked")

    def check_light(cue, weather, *, saved):
        # A local request and a saved choice must reach the same part of
        # the render path as the still, on both sides of the mirror.
        scene = root / f"{cue}.json"
        original = ("--cue", cue, "--weather", weather, "--highlights", "61")
        soft = ("--soft-light",)
        settings = (*original, *soft) if saved else original
        scene.write_bytes(command(binary, "scene", "--pack", pack, *settings))
        sample = ("--at", "13")
        still = (
            binary,
            "still",
            "--pack",
            pack,
            *original,
            *sample,
            "--locked",
            "--size",
            "1024x576",
        )
        before, after = root / f"{cue}.png", root / f"{cue}-soft.png"
        command(*still, "--output", before)
        command(*still, *soft, "--output", after)
        expected = decode(after.read_bytes())
        assert expected != decode(before.read_bytes())
        opening = ("--replay", scene, *sample, *(() if saved else soft))
        with watch(*mirror, opening=opening) as (_, finish):
            wait(lambda: pixels(left) == expected, "wrong light on the mirror")
            bars = bytes(1024 * 96 * 3)
            wait(lambda: pixels(right) == bars + expected + bars, "wrong second view")
            assert decode(finish()) == expected
            assert max(expected) <= 155
        print(f"Softer light in {cue} matches both mirrors, F12 and the still")

    check_light("eclipse", "fair", saved=False)
    check_light("passage", "clearing", saved=True)

    # Rejoin a changing flock at frame 271 of After rain. The launch
    # picture and camera changes use the very same birds as the stills.
    rain = root / "After rain.json"
    rain.write_bytes(
        command(
            binary,
            "scene",
            "--pack",
            pack,
            "--moment",
            "383600",
            "--natural",
            "--flock",
            "2048",
            "--weather",
            "cycle",
            "--weather-minute",
            "240",
        )
    )
    late = ("--replay", rain, "--from-launch", "--at", str(271 / 30))
    views = []
    for camera in ((), ("--locked",)):
        shot = root / f"rain-{len(views)}.png"
        command(
            binary,
            "still",
            "--pack",
            pack,
            *late,
            *camera,
            "--size",
            "1024x576",
            "--output",
            shot,
        )
        views.append(decode(shot.read_bytes()))
    moving, fixed = views
    assert moving != fixed
    with watch(
        "--mirror", "--snapshot", "--size", "1024x576", opening=late, quiet=True
    ) as (_, finish):
        bars = bytes(1024 * 96 * 3)
        for i, expected in enumerate((moving, fixed, moving)):
            if i:
                key("c")
            wait(lambda rgb=expected: pixels(left) == rgb, "wrong paused wingbeat")
            wait(
                lambda rgb=expected: pixels(right) == bars + rgb + bars,
                "wrong wingbeat on second mirror",
            )
        assert decode(finish()) == moving
        assert selection((root / "player.log").read_text().splitlines()) is None
    marked = root / "Turn.json"
    marked.write_bytes(
        command(binary, "scene", "--pack", pack, "--replay", rain, "--mark", "0:09:01")
    )
    with watch(
        "--mirror",
        "--snapshot",
        "--size",
        "1024x576",
        opening=("--replay", marked, "--at-mark"),
        paused=False,  # Only the explicit request to join at the mark holds the pose.
        quiet=True,
    ) as (_, finish):
        wait(lambda: pixels(left) == moving, "the saved mark missed frame 271")
        wait(lambda: pixels(right) == bars + moving + bars, "wrong marked mirror")
        key("space")
        wait(lambda: pixels(left) != moving, "the paused visit did not resume")
        assert finish("Escape") == b""
    print(
        "Frame 271 matches both cameras and F12, then Space resumes from the saved mark"
    )

    # An explicit step is one 30 fps world frame even at a slower playback
    # speed. Several key presses may reach the player before the next draw.
    def after_rain(frame, *, shore=False):
        path = root / f"after-{frame}-{int(shore)}.png"
        command(
            binary,
            "still",
            "--pack",
            pack,
            "--replay",
            rain,
            *(["--locked"] if shore else []),
            "--from-launch",
            "--at",
            str(frame / 30),
            "--size",
            "1024x576",
            "--output",
            path,
        )
        return decode(path.read_bytes())

    def marked_frame():
        report = selection(log.read_text().splitlines())
        assert report and not report["fixed"] and report["speed"] == 37
        minutes, seconds, frame = map(int, report["mark"].split(":"))
        assert 0 <= seconds < 60 and 0 <= frame < 30
        return (60 * minutes + seconds) * 30 + frame

    next_frame, later = after_rain(272), after_rain(284)
    assert len({moving, next_frame, later}) == 3
    marked_visit = (
        "--mirror",
        "--snapshot",
        "--snapshot-mark",
        "--size",
        "1024x576",
        "--speed",
        "37",
    )
    log = root / "player.log"
    first = after_rain(241)
    first_fixed = after_rain(241, shore=True)
    with watch(*marked_visit, opening=late, quiet=True) as (_, finish):
        wait(lambda: pixels(left) == moving, "wrong start before returning to shore")
        for action, expected in [
            ("BackSpace", first),
            ("c", first_fixed),
            ("End", fixed),
            ("c", moving),
            ("BackSpace", first),
        ]:
            key(action)
            wait(
                lambda rgb=expected: pixels(left) == rgb, f"wrong frame after {action}"
            )
            wait(
                lambda rgb=expected: pixels(right) == bars + rgb + bars,
                f"second mirror missed {action}",
            )
        assert decode(finish()) == first and marked_frame() == 241
    print("Changing cameras keeps both ends of a paused second and its F12 time")

    previous, between = after_rain(270), after_rain(270.5)
    assert between not in (moving, previous)
    with watch(*marked_visit, opening=late, quiet=True) as (_, finish):
        wait(lambda: pixels(left) == moving, "wrong start for a half step")
        # wtype builds a keymap with a single symbol per key. Send the
        # logical characters the US layout produces with Shift held.
        for action, expected in [
            ("less", between),
            ("greater", moving),
            ("less", between),
        ]:
            key(action)
            wait(lambda rgb=expected: pixels(left) == rgb, f"missed {action}")
            wait(
                lambda rgb=expected: pixels(right) == bars + rgb + bars,
                "second mirror missed a half frame",
            )
        assert decode(finish()) == between
        report = selection(log.read_text().splitlines())
        assert report["mark"] == "0:09:00.50" and report["speed"] == 37
    print("Half steps match a fresh still in both mirrors, F12 and its time")

    with watch(*marked_visit, opening=late, quiet=True) as (_, finish):
        wait(lambda: pixels(left) == moving, "wrong start for a marked picture")
        sway(f"focus output {right}")
        wait(lambda: pixels(right) == bars + moving + bars, "missing second mirror")
        # The key can arrive before or after the next submission. Report
        # the time of the image we returned, never the last key we handled.
        command("wtype", "-s", "150", "-k", "period", "-k", "F12")
        png = decode(finish(None))
        mark = selection(log.read_text().splitlines())
        assert mark["mark"] in ("0:09:01", "0:09:02")
        assert png == (moving if mark["mark"] == "0:09:01" else next_frame)
        assert not mark["fixed"] and mark["speed"] == 37

    path = root / "new-frame.png"
    command(
        binary,
        "still",
        "--pack",
        pack,
        "--flock",
        "2048",
        "--moment",
        "383600",
        "--natural",
        "--weather",
        "cycle",
        "--weather-minute",
        "240",
        "--locked",
        "--framing",
        "125,60,50",
        "--dim",
        "--speed",
        "25",
        "--from-launch",
        "--at",
        str(272 / 30),
        "--size",
        "1024x576",
        "--output",
        path,
    )
    framed = decode(path.read_bytes())
    with watch(*marked_visit, opening=late, quiet=True) as (_, finish):
        wait(lambda: pixels(left) == moving, "wrong start before zoom")
        for name in ("c", "Page_Up", "d", "Down", "period"):
            key(name)
        key("Right", shift=True)
        wait(lambda: pixels(left) == framed, "wrong crop or time")
        assert decode(finish()) == framed
        assert selection(log.read_text().splitlines()) == {
            "mark": "0:09:02",
            "fixed": True,
            "framing": [125, 60, 50],
            "dim": True,
            "speed": 25,
        }
    with watch(*marked_visit, opening=late, quiet=True) as (_, finish):
        wait(lambda: pixels(left) == moving, "wrong start before resuming")
        key("space")
        wait(lambda: pixels(left) != moving, "flight did not resume")
        key("space")
        held = pixels(left)
        key("comma")
        wait(lambda: pixels(left) != held, "no earlier frame after resuming")
        png = decode(finish())
        resumed = marked_frame()
        assert resumed > 271 and png == after_rain(resumed)
    print("F12 after a second pause matches an independent recording frame")

    after = (
        "--flock",
        "2048",
        "--moment",
        "383600",
        "--natural",
        "--weather",
        "cycle",
        "--weather-minute",
        "240",
    )
    with watch(
        *marked_visit, "--hold-shot", opening=after, quiet=True, paused=False
    ) as (_, finish):
        # F12 during motion must finish even with the control pipe still open.
        # Only a submitted pause can lend a time or a flock to another view.
        running = pixels(left)
        wait(lambda: pixels(left) != running, "the ordinary visit did not play")
        assert decode(finish())
        assert selection(log.read_text().splitlines()) is None
        assert "shot-ready" not in log.read_text()
    print("F12 in motion returns a picture on its own")
    with watch(
        *marked_visit, "--hold-shot", opening=after, quiet=True, paused=False
    ) as (player, finish):
        # Start in motion. Let a full second pass on the world clock, then
        # step back through the second that just played, including both mirrors.
        command("wtype", "-s", "3000", "-k", "space", "-s", "250")
        held = pixels(left)
        key("BackSpace")
        wait(lambda: pixels(left) != held, "could not reach the previous second")
        earlier = pixels(left)
        wait(lambda: pixels(right) == bars + earlier + bars, "missed the first frame")
        key("period")
        wait(lambda: pixels(left) not in (earlier, held), "did not step into the turn")
        key("End")
        wait(lambda: pixels(left) == held, "could not return to the pause")
        wait(lambda: pixels(right) == bars + held + bars, "missed the last frame")
        command("wtype", "-s", "100", *(["-k", "comma"] * 30))
        wait(lambda: pixels(left) == earlier, "jump and 30 steps disagree")
        wait(lambda: pixels(right) == bars + pixels(left) + bars, "different mirrors")
        key("F12")
        wait(lambda: "shot-ready\n" in log.read_text(), "no flock after live playback")
        index = marked_frame()
        path = root / "from-playback.png"
        request = {"size": "1024x576", "locked": False, "output": str(path)}
        player.stdin.write(json.dumps(request).encode() + b"\n")
        player.stdin.close()
        assert decode(finish(None)) == decode(path.read_bytes()) == after_rain(index)
        assert after_rain(index + 30) == held
    print("The last second of playback and the held F12 export match both frames")
    after = (*after, "--from-launch", "--at", str(271 / 30))
    with watch(
        *marked_visit,
        "--hold-shot",
        "--adaptive",
        "--follow-power",
        "--stop-after",
        "30",
        opening=after,
        quiet=True,
    ) as (player, finish):
        wait(lambda: pixels(left) == moving, "wrong start for a held visit")
        key("period")
        wait(lambda: pixels(left) == next_frame, "step before holding missed the turn")
        key("F12")
        wait(lambda: "shot-ready\n" in log.read_text(), "no flock after dismissal")
        assert player.poll() is None
        wait(
            lambda: b'"murmuration"' not in command("swaymsg", "-rt", "get_tree"),
            "window still present during export",
        )
        assert selection(log.read_text().splitlines())["mark"] == "0:09:02"
        for n, expected in enumerate((next_frame, later)):
            path = root / f"export-{n}.png"
            request = {"size": "1024x576", "locked": False, "output": str(path)}
            if n:
                request["advance_to"] = "0:09:14"
            player.stdin.write(json.dumps(request).encode() + b"\n")
            player.stdin.flush()
            wait(
                lambda n=n: log.read_text().count("shot-ready\n") == n + 2,
                "missing export after F12",
            )
            assert decode(path.read_bytes()) == expected
        player.stdin.close()
        assert decode(finish(None)) == next_frame
        lines = log.read_text().splitlines()
        assert lines.count("ready") == 1 and lines.count("shot-forward") == 3
        advances = [s for s in lines if s.startswith("lead=0 total=")]
        # A fractional air-clock tick rounds up in the progress estimate.
        # The second approach spans just twelve frames after the step.
        assert len(advances) == 2 and advances[-1] in {
            "lead=0 total=24",
            "lead=0 total=25",
        }, advances
    assert previous != moving
    with watch(*marked_visit, "--hold-shot", opening=after, quiet=True) as (
        player,
        finish,
    ):
        wait(lambda: pixels(left) == moving, "wrong opening before stepping back")
        key("comma")
        wait(lambda: pixels(left) == previous, "the first step back missed frame 270")
        sway(f"focus output {right}")
        wait(lambda: pixels(right) == bars + previous + bars, "wrong earlier pose")
        command("wtype", "-s", "100", *(["-k", "period"] * 14))
        wait(lambda: pixels(left) == later, "the flight changed after stepping back")
        earliest = after_rain(254)
        key("BackSpace")
        wait(lambda: pixels(left) == earliest, "the first available frame did not move")
        key("End")
        wait(lambda: pixels(left) == later, "End lost a step beyond the original pause")
        command("wtype", "-s", "100", *(["-k", "comma"] * 14))
        wait(lambda: pixels(right) == bars + previous + bars, "missed a backward step")
        wait(
            lambda: pixels(left) == previous, "the two mirrors did not return together"
        )
        key("F12")
        wait(lambda: "shot-ready\n" in log.read_text(), "lost the earlier flock")
        assert selection(log.read_text().splitlines())["mark"] == "0:09:00"
        path = root / "from-earlier.png"
        request = {
            "size": "1024x576",
            "locked": False,
            "advance_to": "0:09:01",
            "output": str(path),
        }
        player.stdin.write(json.dumps(request).encode() + b"\n")
        player.stdin.close()
        assert decode(finish(None)) == previous
        assert decode(path.read_bytes()) == moving
    print("Both mirrors return fourteen steps and the earlier flock flies on after F12")
    with watch(*marked_visit, "--hold-shot", opening=after, quiet=True) as (_, finish):
        wait(lambda: pixels(left) == moving, "wrong start before leaving the mark")
        key("space")
        wait(lambda: pixels(left) != moving, "flight did not resume before F12")
        assert decode(finish())
        assert "shot-ready" not in log.read_text()
    print("F12 releases both windows and keeps the flock for two exports until EOF")

    with watch(
        "--mirror", "--snapshot", "--size", "1024x576", "--speed", "37", opening=late
    ) as (_, finish):
        wait(lambda: pixels(left) == moving, "wrong start at 37%")
        key("period")
        wait(lambda: pixels(left) == next_frame, "one step missed frame 272")
        sway(f"focus output {right}")
        command("wtype", "-s", "100", *(["-k", "period"] * 12))
        wait(lambda: pixels(right) == bars + later + bars, "missed a step on the right")
        wait(lambda: pixels(left) == later, "missed a step on the left")
        assert decode(finish()) == later
        print(
            "A single step and twelve quick steps keep both mirrors and F12 on the same bird"
        )

    with watch(*mirror, "--framing", "150,100,40") as (_, finish):
        wait(lambda: any(pixels(left)), "missing preset frame")
        expected = pixels(left)
        key("period")
        wait(lambda: pixels(left) != expected, "preset frame did not advance")
        advanced = pixels(left)
        assert decode(finish()) == advanced
    with watch(*mirror) as (_, finish):
        wait(lambda: any(pixels(left)), "missing fixed mirror")
        original = pixels(left)
        key("Left", shift=True)
        assert pixels(left) == original, "panning at full frame sought backward"
        key("Page_Up")
        wait(lambda: pixels(left) != original, "paused magnification did not change")
        key("Page_Down")
        wait(lambda: pixels(left) == original, "lost the original frame")
        key("Page_Up")
        key("Page_Up")
        for _ in range(6):
            key("Right", shift=True)
        key("Up", shift=True)
        wait(lambda: pixels(left) == expected, "different pose from preset framing")
        bars = bytes(1024 * 96 * 3)
        wait(lambda: pixels(right) == bars + expected + bars, "stale mirror crop")
        key("period")
        wait(lambda: pixels(left) == advanced, "single step lost the paused crop")
        wait(lambda: pixels(right) == bars + advanced + bars, "stale cropped step")
        assert decode(finish()) == advanced
        print("Paused zoom and pan keep matching a fixed view after a step")
    with watch("--snapshot", "--span", "--fps", "30", paused=False) as (_, finish):
        sway(f"focus output {right}")
        log = root / "player.log"
        wait(lambda: "frame=60 " in log.read_text(), "no continuous flight")
        key("space")
        wait(lambda: "paused=true" in log.read_text(), "flight did not pause")
        original = pixels(right)
        other = pixels(left)
        key("Page_Up")
        wait(
            lambda: pixels(right) != original and pixels(left) != other,
            "unchanged panorama",
        )
        zoomed = pixels(right)
        key("Home")
        wait(
            lambda: pixels(right) == original and pixels(left) == other, "pose changed"
        )
        key("Page_Up")
        wait(lambda: pixels(right) == zoomed, "could not return to the same crop")
        assert decode(finish()) == zoomed
        print(
            "A moving panorama pauses, reframes and returns to exactly the same birds"
        )
    with watch(
        "--snapshot",
        "--span",
        "--screen-mm",
        f"{left},0,0,512,288",
        "--screen-mm",
        f"{right},524,20,320,240",
    ) as (_, finish):
        wait(lambda: any(pixels(right)), "missing measured panel")
        log = (root / "player.log").read_text()
        assert "measured=true" in log and "wall=2701x922" in log
        sway(f"focus output {left}")
        original = pixels(left)
        assert len(original) == 1024 * 576 * 3 and any(original)
        key("Page_Up")
        wait(lambda: pixels(left) != original, "unchanged measured view")
        zoomed = pixels(left)
        assert decode(finish()) == zoomed
        print("F12 keeps native pixels on the lower-density side of a measured gap")
    with watch("--snapshot", "--span", "--show-on", left) as (player, finish):
        sway(f"focus output {right}")
        key("F12")
        assert player.poll() is None and not any(pixels(right))
        sway(f"focus output {left}")
        assert finish("Escape") == b""
        print("A black panel cannot take a snapshot and Escape emits no picture")
    with watch("--fullscreen") as (player, finish):
        key("F12")
        assert player.poll() is None
        assert finish("Escape") == b""
        print("F12 does nothing until snapshot output is requested")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("pack", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        with keyboard_desktop(root, root) as env:
            exercise(args.binary.resolve(), args.pack.resolve(), root, env)
