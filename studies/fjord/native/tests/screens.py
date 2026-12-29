"""Check the displayed pictures on private, headless Wayland outputs."""

import argparse
import csv
import json
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path

from power import FRAME
from wayland import keyboard_desktop, stop, wait


def exercise(binary, pack, root, env):
    def command(*args):
        return subprocess.check_output(args, env=env, timeout=8)

    def sway(action):
        command("swaymsg", "-q", action)

    def screen(output):
        ppm = command("grim", "-t", "ppm", "-o", output, "-")
        header, size, maximum, pixels = ppm.split(b"\n", 3)
        assert header == b"P6" and maximum == b"255"
        w, h = map(int, size.split())
        assert len(pixels) == w * h * 3
        return w, h, pixels

    def key(name):
        command("wtype", "-s", "150", "-k", name, "-s", "150")

    @contextmanager
    def watch(name, *args, paused=True):
        log = root / f"{name}.log"
        with log.open("w") as reports:
            player = subprocess.Popen(
                [
                    binary,
                    "watch",
                    "--pack",
                    pack,
                    "--stats",
                    *(["--paused"] if paused else []),
                    "--moment",
                    "383600",
                    "--weather",
                    "clearing",
                    "--flock",
                    "1024",
                    "--natural",
                    *args,
                ],
                env=env,
                stderr=reports,
            )
            try:

                def ready():
                    assert player.poll() is None, log.read_text()[-400:]
                    return "panel=0 frame=1 " in log.read_text()

                wait(ready, "no opening frame", timeout=30)
                sway('[app_id="murmuration"] focus')
                yield log
                key("Escape")
                assert player.wait(timeout=8) == 0
            finally:
                stop(player)

    left, right = "HEADLESS-1", "HEADLESS-2"

    # GTK can report the integer buffer scale on a rotated fractional
    # display. Studio needs the same pixel dimensions used by the player.
    def listed():
        screens = json.loads(command(binary, "--list-screens"))
        assert all(set(o) == {"connector", "pixels"} for o in screens)
        return {o["connector"]: o["pixels"] for o in screens}

    assert listed() == {left: [1920, 1080], right: [1440, 900]}
    sway(f"output {right} transform 90")
    wait(lambda: listed().get(right) == [900, 1440], "rotated fractional screen")
    # The left display is 480 × 270 mm and 40 mm lower than the
    # portrait panel. They are separated by 20 mm of unlit bezel.
    # At 4.5 canvas pixels/mm we can specify the two crops independently.
    with watch(
        "reference",
        "--span",
        "--size",
        "3150x1440",
        "--panels",
        "2160x1215+0+180,900x1440+2250+0",
    ) as log:
        wait(lambda: "panel=1 frame=1 " in log.read_text(), "second reference view")
        wait(lambda: all(any(screen(s)[2]) for s in (left, right)), "both references")
        expected = (screen(left), screen(right))
        assert [v[:2] for v in expected] == [(1920, 1080), (900, 1440)]

    def matches():
        return screen(left) == expected[0] and screen(right) == expected[1]

    with watch(
        "measured",
        "--span",
        "--screen-mm",
        f"{right},0,0,200,320",
        "--screen-mm",
        f"{left},-500,40,480,270",
    ) as log:
        wait(lambda: "measured=true" in log.read_text(), "using the measured positions")
        wait(matches, "the measured panorama differs from the two reference crops")
        sway(f"output {right} transform normal")
        wait(
            lambda: "measured=false" in log.read_text(), "automatic layout on rotation"
        )
        wait(lambda: screen(left) != expected[0], "stale crop on a new layout")
        sway(f"output {right} transform 90")
        wait(matches, "measured positions did not return after rotation")
        sway(f"output {right} disable")
        wait(lambda: "outputs=1" in log.read_text(), "removing a measured view")
        wait(lambda: screen(left) != expected[0], "unused space after removal")
        sway(f"output {right} enable transform 90")
        wait(matches, "wrong picture after reconnecting the second view")
        assert left not in log.read_text() and right not in log.read_text()
    print(
        "Both measured panels match explicit crops across a gap, rotation and reconnect"
    )
    sway(f"output {right} transform normal")
    print("The screen list follows a rotated 125% output without opening playback")
    sway(f"output {left} mode 1024x576@60Hz scale 1 pos 0 0")
    sway(f"output {right} mode 1024x768@75Hz scale 1 pos 1024 0")
    # The same 61% ceiling applies throughout a visit. Keep a quarter-speed
    # view of the sun so both copies have a stable white point to sample.
    idle = (
        "--idle",
        "--mirror",
        "--size",
        "1024x576",
        "--locked",
        "--highlights",
        "61",
        "--speed",
        "25",
        "--fps",
        "30",
    )

    def peak(output):
        return max(screen(output)[2])

    with watch("idle-held", *idle):
        wait(lambda: peak(left) == 155, "a paused preview stayed dim")
    with watch("idle-rise", *idle, paused=False) as log:
        wait(lambda: "panel=1 frame=1 " in log.read_text(), "second idle view")
        for output in (left, right):
            wait(lambda output=output: peak(output) > 0, "no idle picture")
            first = peak(output)
            assert 57 <= first < 110, ("idle opening", output, first)
        wait(
            lambda: peak(left) == peak(right) == 155,
            "the idle light must settle independently of flight speed",
            timeout=2,
        )
        sway(f"output {right} disable")
        wait(lambda: "outputs=1" in log.read_text(), "removing the idle copy")
        sway(f"output {right} enable")
        wait(lambda: log.read_text().count("outputs=2") >= 2, "returning the idle copy")
        wait(lambda: peak(right) > 0, "no returning picture")
        assert peak(right) == peak(left) == 155, "hotplug repeated the entrance"
    print("Idle light rises once across both screens and leaves a paused preview alone")

    held = root / "held.csv"
    with watch("mirror", "--mirror", "--size", "1024x576", "--timings", held) as log:
        wait(lambda: "panel=1 frame=1 " in log.read_text(), "second view")
        wait(lambda: any(screen(left)[2]), "empty mirrored flight")
        w, h, picture = screen(left)
        assert (w, h) == (1024, 576)
        border = bytes(1024 * 96 * 3)
        wait(
            lambda: screen(right) == (1024, 768, border + picture + border),
            "mirrored view differs or has incorrect letterbox bars",
        )
        key("Right")
        wait(
            lambda: screen(left)[2] != picture, "seek left both copies paused at launch"
        )
        next_picture = screen(left)[2]
        wait(
            lambda: screen(right)[2] == border + next_picture + border,
            "mirrored views disagree after seek",
        )
        sway(f"output {right} transform 90")
        wait(lambda: "size: [768, 1024]" in log.read_text(), "portrait resize")

        def portrait():
            w, h, data = screen(right)
            if (w, h) != (768, 1024):
                return False
            edge = w * 296 * 3
            return (
                not any(data[:edge])
                and not any(data[-edge:])
                and all(any(data[y * w * 3 : (y + 1) * w * 3]) for y in (296, 727))
            )

        wait(portrait, "portrait copy cropped or stretched the flight")
        assert screen(left)[2] == next_picture
        sway(f"output {right} disable")
        wait(lambda: "outputs=1" in log.read_text(), "removing the copy")
        assert listed() == {left: [1024, 576]}
        assert screen(left)[2] == next_picture
        sway(f"output {right} enable transform normal")
        wait(lambda: log.read_text().count("outputs=2") >= 2, "returning the copy")
        wait(
            lambda: screen(right)[2] == border + next_picture + border,
            "the returning display changed the composition",
        )
        assert screen(left)[2] == next_picture
        key("c")
        wait(
            lambda: screen(left)[2] != next_picture,
            "camera change reused the old picture",
        )
        from_shore = screen(left)[2]
        wait(
            lambda: screen(right)[2] == border + from_shore + border,
            "new camera did not reach the returned mirror",
        )
    with held.open() as src:
        rows = list(csv.DictReader(src))
    renders = {r["submission"] for r in rows if int(r["paths"]) != 0}
    assert len(renders) == 3, (
        "render only at launch, seek and camera change while paused"
    )
    assert any(r["paths"] == "0" for r in rows), "no paused picture reuse"
    print("Both views share the full film through seek, portrait rotation and hotplug")

    timings = root / "mirrored.csv"
    with watch(
        "automatic",
        "--mirror",
        "--fps",
        "30",
        "--adaptive",
        "--highlights",
        "61",
        "--timings",
        timings,
    ) as log:
        wait(lambda: "panel=1 frame=1 " in log.read_text(), "two mirrored views")
        assert "wall=1024x768" in log.read_text()

        def bars():
            w, h, pixels = screen(left)
            rows = [pixels[i * w * 3 : (i + 1) * w * 3] for i in range(h)]
            edge = 128 * 3
            return (
                (w, h) == (1024, 576)
                and 0 < max(pixels) <= 155
                and all(
                    not any(row[:edge])
                    and not any(row[-edge:])
                    and any(row[edge : edge + 3])
                    and any(row[-edge - 3 : -edge])
                    for row in rows
                )
            )

        wait(bars, "automatic mirror lost its side bars or highlight limit")
        # The film size can change without a key press. A stale 4:3 copy
        # will leave side bars on the remaining 16:9 screen.
        sway(f"output {right} disable")

        def wide():
            w, h, pixels = screen(left)
            edge = (h // 2) * w * 3
            return (
                "wall=1024x576" in log.read_text()
                and any(pixels[edge : edge + 3])
                and any(pixels[edge - 3 : edge])
            )

        wait(wide, "automatic mirror retained the removed film size")
        sway(f"output {right} enable")
        wait(bars, "automatic mirror did not recover the larger film")
        sway('[app_id="murmuration"] focus')
        key("space")
        wait(
            lambda: all(f"panel={i} frame=60 " in log.read_text() for i in (0, 1)),
            "both outputs should continue while playing",
            timeout=20,
        )
    with timings.open() as src:
        rows = list(csv.DictReader(src))
    clocks = {}
    for row in rows:
        t = row["world_s"]
        assert clocks.setdefault(row["submission"], t) == t
    for i, height in enumerate((576, 768)):
        sent = [r for r in rows if r["panel"] == str(i)]
        assert len(sent) >= 60 and all(
            (int(r["width"]), int(r["height"])) == (1024, height) for r in sent
        )
        assert float(sent[-1]["world_s"]) > float(sent[0]["world_s"])
    print("The largest screen sets the film, both copies advance on one clock")

    def black(output):
        return not any(screen(output)[2])

    # Selection follows a Wayland output, independent of its current position.
    # The dark surface gets a single clear, never an animated scene.
    timings = root / "selected.csv"
    with watch(
        "selected", "--span", "--show-on", left, "--fps", "30", "--timings", timings
    ) as log:
        wait(
            lambda: "dark=1" in log.read_text() and black(right),
            "dark output was not cleared",
        )
        wait(lambda: screen(left)[2] == picture, "dark screen changed panorama framing")
        assert "wall=1024x576" in log.read_text() and "panel=1 " not in log.read_text()
        sway(f"output {right} pos -1024 0")
        key("Right")
        wait(
            lambda: screen(left)[2] == next_picture,
            "moving the dark screen changed the flight",
        )
        assert black(right)
        sway(f"output {right} transform 90")
        wait(lambda: screen(right)[:2] == (768, 1024) and black(right), "dark portrait")
        sway(f"output {left} disable")
        wait(
            lambda: "outputs=0" in log.read_text() and black(right),
            "last flight removed",
        )
        sway(f"output {left} enable")
        wait(
            lambda: (
                log.read_text().count("outputs=1") >= 2
                and screen(left)[2] == next_picture
            ),
            "the selected screen did not return at the paused pose",
        )
        assert black(right)
        sway("create_output")
        wait(
            lambda: "dark=2" in log.read_text() and black("HEADLESS-3"),
            "unexpected new view",
        )
        before = log.read_text().count("black surface ready")
        assert before >= 2
        sway('[app_id="murmuration"] focus')
        key("space")
        wait(
            lambda: "panel=0 frame=60 " in log.read_text(),
            "selected view did not animate",
            timeout=20,
        )
        assert black(right) and black("HEADLESS-3")
        assert log.read_text().count("black surface ready") == before, (
            "dark display kept drawing"
        )
        sway(f"focus output {right}")
    with timings.open() as src:
        rows = list(csv.DictReader(src))
    assert {r["panel"] for r in rows} == {"0"}
    assert all((int(r["width"]), int(r["height"])) == (1024, 576) for r in rows)
    assert all(name not in log.read_text() for name in (left, right))
    for second in (383600, 383630):
        shots = [
            row
            for row in rows
            if float(row["world_s"]) == second and int(row["paths"]) > 0
        ]
        assert len(shots) == 1, "a dark screen or hotplug redrew the paused panorama"
    print(
        "Only selected views render. The rest stay black through layout changes and hotplug"
    )

    sway(f"output {right} transform normal pos 1024 0")
    with watch(
        "selected-mirror",
        "--mirror",
        "--show-on",
        f"{left},{right}",
        "--size",
        "1024x576",
    ) as log:
        wait(
            lambda: "dark=1" in log.read_text() and black("HEADLESS-3"),
            "new screen should stay black",
        )
        wait(
            lambda: (
                screen(left)[2] == picture
                and screen(right)[2] == border + picture + border
            ),
            "selection changed the two mirrored pictures",
        )
    result = subprocess.run(
        [binary, "watch", "--pack", pack, "--mirror", "--show-on", "NO-OUTPUT"],
        check=False,
        env=env,
        capture_output=True,
        timeout=25,
    )
    assert result.returncode != 0 and b"None of the selected" in result.stderr
    assert b"NO-OUTPUT" not in result.stderr
    print("A missing selection leaves the previous desktop alone")

    sway("output HEADLESS-3 disable")
    check_periods(watch, sway)


def check_periods(watch, sway):
    """Request targets follow the connected views, including after a mode change."""
    normal, slow, fast = "16.66667", "16.68335", "8.34168"
    left = "output HEADLESS-1 mode 1024x576@59.94Hz pos 0 0 scale 1"
    right = "output HEADLESS-2 mode 1024x576@119.88Hz pos 1024 0 scale 1"
    sway(left)
    sway(right)

    def targets(log, *expected, change=None):
        # Keep early callbacks during a transition out of the comparison.
        start = len(log.read_text()) if change else 0
        if change:
            sway(change)

        def settled():
            latest = {}
            for panel, at, _, target, _, tick in FRAME.findall(log.read_text()[start:]):
                latest.setdefault(int(panel), []).append((target, float(at), int(tick)))
            for i, period in enumerate(expected):
                recent = latest.get(i, [])[-2:]
                if [r[0] for r in recent] != [period, period]:
                    return False
                assert recent[1][1] > recent[0][1] and recent[1][2] > recent[0][2]
            return True

        wait(settled, f"expected frame periods {expected}", timeout=15)

    with watch("fractional", "--span", "--fps", "60", paused=False) as log:
        targets(log, slow, slow)
        targets(log, normal, change="output HEADLESS-1 disable")
        targets(log, slow, slow, change="output HEADLESS-1 enable")
        targets(log, "20.00000", normal, change=left.replace("59.94", "50"))
        targets(log, normal, normal, change=left.replace("59.94", "60"))
        targets(log, slow, slow, change=left)
    with watch(
        "one-lit", "--span", "--show-on", "HEADLESS-2", "--fps", "60", paused=False
    ) as log:
        targets(log, normal)
        assert "panel=1 " not in log.read_text()
    with watch("two-rates", "--span", "--fps", "120", paused=False) as log:
        targets(log, slow, fast)
    with watch("fractional-mirror", "--mirror", "--fps", "60", paused=False) as log:
        targets(log, slow, slow)
    print("Fractional requests follow the cap, selection, mode and reconnection")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("pack", type=Path)
    options = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        with keyboard_desktop(root, root) as env:
            exercise(options.binary.resolve(), options.pack.resolve(), root, env)
