"""Check mpv's pictures and Studio requests against the individual recordings."""

import argparse
import sys
import time
from pathlib import Path

from check_viewer import launch, test_editor
from long_visit import FPS
from selections import HERE, gallery_options, included_films, programme


def originals(folder, films):
    frames = set()
    for film in films:
        length = film.seconds * FPS
        for i, cut in enumerate(film.cuts):
            frames.update(
                i * length + n
                for n in (0, cut.picture - 1, cut.picture, cut.picture + 1, length - 1)
            )
    expected = {}
    for name in (f.name for f in films):
        with launch(folder, name) as player:
            for n in sorted(frames):
                player.send("seek", n / FPS, "absolute+exact", restart=True)
                expected[name, n] = player.picture(n)
    return expected


def sound_check(player, films, press, check):
    """Stay on the same frame and hear the selected camera's mix only on request."""
    moving, shore = films
    mark = moving.cuts[0].picture
    last = moving.seconds * FPS - 1

    def mix(film, track):
        selected = [t for t in player.get("track-list") if t["selected"]]
        assert sorted(t["type"] for t in selected) == ["audio", "video"]
        for stream in selected:
            if stream["type"] == "audio":
                assert stream["ff-index"] == track
            name = stream.get("external-filename") or player.get("path")
            assert Path(name).stem == film.name
        assert player.get("current-ao") == "null"

    player.wait_binding("m", "sound")
    check(moving, 0, "Ctrl+t")
    assert player.get("aid") is False
    player.send("keypress", "5")
    press("p")
    check(moving, mark, "Ctrl+r")
    assert player.get("aid") is False
    press("m")
    mix(moving, 5)
    for track in range(1, 6):
        press(str(track))
        for film in films:
            mix(film, track)
            check(film, mark, "Ctrl+r")
            press("c")
    press(",")
    check(moving, mark - 1, "ENTER")
    press("c")
    press(".")
    press(".")
    check(shore, mark + 1, "Ctrl+s")
    player.send("seek", last / FPS, "absolute+exact", restart=True)
    press("c")
    check(moving, last, "Ctrl+t")
    mix(moving, 5)
    # mpv's native track cycling keys must stay inside the active camera.
    press("SHARP")
    mix(moving, 1)
    check(moving, last, "Ctrl+r")
    press("m")
    assert player.get("aid") is False
    press("m")
    mix(moving, 1)
    check(moving, last, "Ctrl+t")
    press("_")
    mix(shore, 1)
    check(shore, last, "ENTER")
    press("_")
    press("r")
    player.send("keypress", "SPACE")
    press("2")
    press("c")
    mix(shore, 2)
    assert not player.get("pause")
    press("p")
    check(shore, mark, "Ctrl+t")
    press("m")
    press("c")
    assert player.get("aid") is False
    check(moving, mark, "ENTER")


def repeat_check(player, films, press, check):
    """Loop one chapter through a camera switch, then let the film continue."""
    shore, moving = films
    frames = shore.seconds * FPS
    final = len(shore.cuts) - 1
    player.wait_binding("l", "repeat-shot")

    def limits(part):
        values = (
            ("no", "no")
            if part is None
            else (
                part * shore.seconds,
                (part + 1) * shore.seconds,
            )
        )
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            if tuple(player.get(f"ab-loop-{key}") for key in "ab") == values:
                return
            time.sleep(0.01)
        raise AssertionError(f"Wrong loop boundaries for chapter {part}")

    def play_across_end(part):
        # Exercise the actual mpv loop at a cut and at the end of the file.
        player.send("keypress", "SPACE", restart=True)
        player.send("set_property", "pause", True)
        position = round(player.get("time-pos") * FPS)
        assert part * frames <= position < part * frames + FPS, (part, position)

    press("1")
    player.send("keypress", "l")
    limits(0)
    check(shore, 0, "Ctrl+t")
    if player.bound("g", "choose-picture"):
        # Choosing a picture from the list transfers the repeat to that
        # chapter and keeps the camera, even when the other track is first.
        player.send("keypress", "g")
        player.wait_binding("ENTER", "console/")
        assert player.get("pause")
        player.send("keypress", "DOWN")
        press("ENTER")
        limits(1)
        check(shore, frames + shore.cuts[1].picture, "Ctrl+t")
        press("c")
        player.send("keypress", "g")
        player.wait_binding("ENTER", "console/")
        player.send("keypress", "UP")
        press("ENTER")
        limits(0)
        check(moving, moving.cuts[0].picture, "Ctrl+t")
        press("c")
        press("r")
    press(",")
    check(shore, frames - 1, "Ctrl+r")
    play_across_end(0)
    press("r")
    press(",")
    press(".")
    check(shore, 0, "ENTER")
    press("PGUP")
    limits(final)
    press("c")
    check(moving, final * frames, "ENTER")
    limits(final)
    press(",")
    check(moving, (final + 1) * frames - 1, "Ctrl+t")
    play_across_end(final)
    press("2")
    limits(1)
    press("p")
    check(moving, frames + moving.cuts[1].picture, "Ctrl+t")
    if player.bound("w", "weather"):
        # The illustration falls at a different time in After rain.
        press("r")
        press(",")
        for part in (2, 0, 1):
            press("w")
            limits(part)
            check(moving, (part + 1) * frames - 1, "Ctrl+t")
    player.send("keypress", "l")
    limits(None)
    press("r")
    press(",")
    check(moving, frames - 1, "Ctrl+r")
    press("c")


def compare(folder, light, weather=False, last=False, passage=False, gallery=None):
    command = [sys.executable, "-BS", HERE / "review_selections.py"]
    if light:
        command.append("--light")
    if weather:
        command.append("--weather")
    if last:
        command.append("--last")
    if passage:
        command.append("--passage")
    if gallery:
        command.append(f"--{gallery}")
    if folder:
        folder = folder.absolute()
        command.append(folder)
        scenes = folder / "scenes"
    else:
        scenes = included_films(
            last=last, weather=weather, passage=passage, gallery=gallery
        )
    _, selection = programme(
        light=light,
        weather=weather,
        last=last,
        passage=passage,
        gallery=gallery,
        excerpts=not folder,
    )
    films = list(selection)
    folder = folder or scenes
    expected = originals(folder, films)
    with (
        test_editor() as (studio, expect),
        launch(folder, viewer=command, studio=studio) as player,
    ):
        player.wait_binding("ENTER", "edit")
        player.wait_binding("Ctrl+t", "watch")

        def press(key):
            player.send("keypress", key, restart=True)

        def check(film, frame, key):
            assert player.picture(frame) == expected[film.name, frame]
            part, offset = divmod(frame, film.seconds * FPS)
            cut = film.cuts[part]
            seconds, sub = divmod(cut.first + offset, FPS)
            mark = f"{seconds // 60}:{seconds % 60:02}:{sub:02}"
            player.send("keypress", key)
            kind = {"Ctrl+r": "clip", "Ctrl+t": "watch"}.get(key, "still")
            expect(scenes / f"{cut.opening.name}.json", kind, mark)
            assert player.get("pause")

        if passage:
            sound_check(player, films, press, check)
        elif last:
            player.wait_binding("p", "picture")
            for film, other in zip(films, reversed(films), strict=True):
                check(film, 0, "Ctrl+r")
                press("p")
                check(film, 180, "Ctrl+r")
                press("c")
                check(other, 180, "Ctrl+t")
                press("c")
                check(film, 180, "Ctrl+t")
                press(",")
                check(film, 179, "ENTER")
                press(".")
                press(".")
                check(film, 181, "Ctrl+s")
                player.send("seek", 899 / FPS, "absolute+exact", restart=True)
                press(".")
                check(film, 899, "Ctrl+t")
                press("c")
                check(other, 899, "ENTER")
                press("r")
        elif light:
            # Visit all eight tracks, changing only one choice at a time.
            route = (
                ("c", 1),
                ("l", 3),
                ("c", 2),
                ("e", 6),
                ("c", 7),
                ("l", 5),
                ("c", 4),
                ("p", 0),
            )
            check(films[0], films[0].cuts[0].picture, "ENTER")
            for frame in (0, films[0].cuts[0].picture, films[0].seconds * FPS - 1):
                player.send("seek", frame / FPS, "absolute+exact", restart=True)
                for key, index in route:
                    press(key)
                    check(films[index], frame, "Ctrl+r")
                    check(films[index], frame, "Ctrl+t")
            for key, index in route:
                press(key)
                press("a")
                check(films[index], films[index].cuts[0].picture, "Ctrl+s")
        else:
            shore, moving = films
            length = shore.seconds * FPS
            for i, cut in enumerate(shore.cuts):
                start = i * length
                press(str((i + 1) % 10))
                for film in (shore, moving):
                    check(film, start, "Ctrl+r")
                    press("p")
                    check(film, start + cut.picture, "ENTER")
                    check(film, start + cut.picture, "Ctrl+t")
                    press(",")
                    check(film, start + cut.picture - 1, "Ctrl+s")
                    press(".")
                    press(".")
                    check(film, start + cut.picture + 1, "Ctrl+r")
                    press("r")
                    press("c")
                press("PGDWN")
                check(shore, (i + 1) % len(shore.cuts) * length, "ENTER")
                press("PGUP")
                press(",")
                check(shore, max(0, start - 1), "Ctrl+r")
            if weather:
                player.wait_binding("w", "weather")
                for film in (shore, moving):
                    # Carry the last wingbeat, not just the start of a chapter.
                    player.send(
                        "seek", (length - 1) / FPS, "absolute+exact", restart=True
                    )
                    for part in (1, 2, 0):
                        press("w")
                        check(film, (part + 1) * length - 1, "ENTER")
                        check(film, (part + 1) * length - 1, "Ctrl+t")
                    press("c")
            end = length * len(shore.cuts) - 1
            player.send("seek", end / FPS, "absolute+exact", restart=True)
            press(".")
            press("c")
            check(moving, end, "ENTER")
            check(moving, end, "Ctrl+t")
            press("c")
            repeat_check(player, films, press, check)

        player.send("seek", 0, "absolute+exact", restart=True)
        player.send("keypress", "SPACE")
        press("c")
        assert not player.get("pause")
        press("a" if light else "p")
        assert player.get("pause")
    print(f"Pictures and editor requests matched across {len(films)} films")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?")
    group = parser.add_mutually_exclusive_group()
    gallery_options(group, excerpts=True)
    group.add_argument("--light", action="store_true")
    group.add_argument("--weather", action="store_true")
    group.add_argument("--last", action="store_true")
    group.add_argument("--passage", action="store_true")
    args = parser.parse_args()
    try:
        compare(**vars(args))
    except ValueError as error:
        parser.error(str(error))
