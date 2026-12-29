"""Check the 60 fps pictures and both Studio time formats in mpv without a window."""

import json
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from check_viewer import launch, test_editor, timecode

from watch import HERE, cuts

CAMERAS = ("Moving", "Shore")
VIEWER = [sys.executable, "-BS", HERE / "watch.py"]


def samples(cut):
    a, m, b = cut["start"], cut["mark"], cut["end"]
    return a, a + 1, m - 1, m, m + 1, b - 2, b - 1


def jump(player, n):
    player.send("seek", n / 60, "absolute+exact", restart=True)


def press(player, key):
    player.send("keypress", key, restart=True)


def limits(player, cut=None):
    expected = (cut["start"] / 60, cut["end"] / 60) if cut else ("no", "no")
    until = time.monotonic() + 3
    while time.monotonic() < until:
        if tuple(player.get(f"ab-loop-{key}") for key in "ab") == expected:
            return
        time.sleep(0.01)
    raise AssertionError(f"Expected loop {expected}")


def references():
    pictures = {}
    for camera in CAMERAS:
        with launch(HERE, camera) as player:
            for cut in cuts():
                for n in samples(cut):
                    jump(player, n)
                    # Player.picture takes thirtieths, including half frames.
                    pictures[camera, n] = player.picture(n / 2)
    return pictures


def check(player, pictures, camera, n):
    assert player.get("pause") and player.get("aid") is False
    assert player.picture(n / 2) == pictures[camera, n], (camera, n)


@contextmanager
def editor(passage, exact):
    with test_editor() as (launcher, expect):
        if passage:
            player = launcher.parent / "player"
            player.mkdir()
            edition = HERE.parents[1] / "native/evidence/pair/2026-12-29-passage.json"
            record = json.loads(edition.read_bytes())
            record["revision"] = "b" * 40
            (player / "edition.json").write_text(json.dumps(record))
            if exact:
                (launcher.parent / "timebase.json").write_text(
                    json.dumps({"fps": 30, "subframes": 100})
                )
            openings = launcher.parent / "scenes"
            openings.mkdir()
            for name, shot in (("divide", "Ridge"), ("spring-thaw", "Return")):
                scene = HERE / f"scenes/passage/{shot}-Moving.json"
                (openings / f"{name}.json").write_bytes(scene.read_bytes())
            alias = launcher.parent / "Links" / "Studio #2"
            alias.parent.mkdir()
            alias.symlink_to(launcher)
            launcher = alias
        yield launcher, expect


def routes(pictures, passage=False, exact=False):
    scenes = HERE / "scenes"
    if passage:
        scenes = scenes / "passage"
    actions = {"Ctrl+t": "watch", "ENTER": "still", "Ctrl+s": "still", "Ctrl+r": "clip"}
    count = 0
    with (
        editor(passage, exact) as (launcher, expect),
        launch(HERE, viewer=VIEWER, studio=launcher) as player,
    ):
        player.wait_binding("Ctrl+t", "watch")
        for cut in cuts():
            for n in samples(cut):
                stamp = timecode(cut["first"] * 30 + (n - cut["start"]) // 2)
                if exact and (n - cut["start"]) % 2:
                    stamp += ".50"
                jump(player, n)
                for camera in CAMERAS:
                    check(player, pictures, camera, n)
                    path = scenes / f"{cut['scene']}-{camera}.json"
                    for key, action in actions.items():
                        player.send("keypress", key)
                        expect(path, action, stamp)
                        count += 1
                    check(player, pictures, camera, n)
                    press(player, "c")
                check(player, pictures, "Moving", n)
    assert count == 336
    print(
        count,
        "Studio requests for",
        scenes.relative_to(HERE),
        "exact" if exact else "legacy",
    )


def reopen(pictures):
    """Check the first displayed picture, before a seek could hide a wrong start."""
    count = 0
    with TemporaryDirectory() as temp, editor(True, True) as (launcher, expect):
        path = Path(temp) / "A saved moment.json"
        for cut in cuts():
            for camera in CAMERAS:
                name = f"{cut['scene']}-{camera}.json"
                data = json.loads((HERE / "scenes" / name).read_bytes())
                for n in (cut["start"], cut["mark"] + 1, cut["end"] - 1):
                    frame = cut["first"] * 60 + n - cut["start"]
                    stamp = timecode(frame // 2) + (".50" if frame % 2 else "")
                    path.write_text(json.dumps(dict(data, mark=stamp)))
                    with launch(
                        HERE, viewer=VIEWER + ["--scene", path], studio=launcher
                    ) as player:
                        player.wait_binding("Ctrl+t", "watch")
                        check(player, pictures, camera, n)
                        player.send("keypress", "Ctrl+t")
                        expect(HERE / "scenes/passage" / name, "watch", stamp)
                        press(player, "c")
                        other = "Moving" if camera == "Shore" else "Shore"
                        check(player, pictures, other, n)
                    count += 1
    print(count, "saved scenes opened on the right picture in both views")


def controls(pictures):
    for camera, args in zip(CAMERAS, ([], ["--shore"]), strict=True):
        with launch(HERE, viewer=VIEWER + args) as player:
            player.wait_binding("c", "camera")
            assert not player.bound("Ctrl+t", "watch")
            check(player, pictures, camera, 0)
            for number, cut in enumerate(cuts(), 1):
                mark = cut["mark"]
                for key, n in [
                    (str(number), mark),
                    (",", mark - 1),
                    (".", mark),
                    ("r", cut["start"]),
                    ("p", mark),
                ]:
                    press(player, key)
                    check(player, pictures, camera, n)
                for key in ("?", "i"):
                    player.send("keypress", key)
                    check(player, pictures, camera, mark)
        print(camera, "starts paused and selects all six visits")


def loops(pictures):
    with launch(HERE, viewer=VIEWER) as player:
        player.wait_binding("l", "loop-shot")
        player.send("keypress", "l")
        for number, cut in enumerate(cuts(), 1):
            press(player, str(number))
            limits(player, cut)
            press(player, "c")
            check(player, pictures, "Shore", cut["mark"])
            limits(player, cut)
            press(player, "c")
            check(player, pictures, "Moving", cut["mark"])
            jump(player, cut["end"] - 2)
            player.send("keypress", "SPACE", restart=True)
            player.send("set_property", "pause", True)
            n = round(player.get("time-pos") * 60)
            assert cut["start"] <= n < cut["start"] + 60
            limits(player, cut)
        player.send("keypress", "l")
        limits(player)
    print("All six shots repeat from the right cut")


if __name__ == "__main__":
    reference = references()
    assert len(reference) == 84
    print(len(reference), "frames decoded directly")
    controls(reference)
    routes(reference)
    routes(reference, passage=True)
    routes(reference, passage=True, exact=True)
    reopen(reference)
    loops(reference)
