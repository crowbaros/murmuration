"""Check mpv's pictures and Studio requests against the individual recordings."""

import argparse
import sys
from pathlib import Path

from check_viewer import launch, test_editor
from long_visit import FPS
from selections import HERE, included_films, programme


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


def compare(folder, light, weather=False, last=False):
    command = [sys.executable, "-BS", HERE / "review_selections.py"]
    if light:
        command.append("--light")
    if weather:
        command.append("--weather")
    if last:
        command.append("--last")
    if folder:
        folder = folder.absolute()
        command.append(folder)
        scenes = folder / "scenes"
    else:
        scenes = included_films(last=last, weather=weather)
    _, selection = programme(
        light=light, weather=weather, last=last, excerpts=not folder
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

        if last:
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
    group.add_argument("--light", action="store_true")
    group.add_argument("--weather", action="store_true")
    group.add_argument("--last", action="store_true")
    args = parser.parse_args()
    if not args.folder and not (args.light or args.weather or args.last):
        parser.error("Choose a Ten flights folder or use --light, --weather or --last")
    compare(**vars(args))
