"""Check the cut to Long evening against the four recordings decoded alone."""

import argparse
import json
from pathlib import Path

from check_handoff import keys, selected
from check_programmes import NAMES, menu
from check_viewer import VIEWS, launch, test_editor, timecode
from long_visit import FPS
from selections import programme


def matches(kit):
    """Read the installed scenes independently of the viewer's track mapping."""
    visits = {
        view: json.loads((kit / "evening" / f"{view}.json").read_bytes())
        for view in VIEWS
    }
    for name, options in (
        ("quiet", {"gallery": "quiet"}),
        ("ten", {}),
        ("last", {"last": True}),
    ):
        if not (kit / name).is_dir():
            continue
        for film in programme(**options)[1]:
            for chapter, cut in enumerate(film.cuts, 1):
                path = kit / name / "scenes" / f"{cut.opening.name}.json"
                cut.check_scene(path)
                scene = json.loads(path.read_bytes())
                scene.pop("mark", None)
                views = [view for view, opening in visits.items() if opening == scene]
                if views:
                    (view,) = views
                    yield name, film, chapter, view


def originals(folder, frames):
    pictures = {}
    for view in VIEWS:
        with launch(folder, view) as player:
            for frame in sorted(frames):
                player.send("seek", frame / FPS, "absolute+exact", restart=True)
                pictures[view, frame] = player.picture(frame)
    return pictures


def follow(kit, name, film, chapter, view, offset, pictures):
    cut = film.cuts[chapter - 1]
    start = (chapter - 1) * film.seconds * FPS
    frame = cut.first + offset
    with launch(kit, viewer=[kit / "Review", name]) as player:
        player.wait_binding("u", "uncut")
        for key in keys(name, film, chapter):
            player.send("keypress", key, restart=True)
        if len(film.cuts) > 1:
            player.send("keypress", "l")
        if offset != cut.picture:
            player.send("seek", (start + offset) / FPS, "absolute+exact", restart=True)
        assert selected(player, film.name)
        player.picture(start + offset)
        player.send("keypress", "u", restart=True)
        # The first decoded picture must already be the cut, even before
        # the viewer has finished setting up its keyboard shortcuts.
        assert not player.get("seeking")
        assert player.picture(frame) == pictures[view, frame], (view, frame)
        player.wait_binding("s", "spectacles")
        assert Path(player.get("path")) == kit / "evening" / f"{view}.mp4"
        assert player.get("ab-loop-a") == player.get("ab-loop-b") == "no"
        assert not player.bound("u", "uncut")
        index = VIEWS.index(view)
        assert selected(player, view)
        for key, delta in (("c", 1), ("s", 2), ("c", 1), ("s", 2)):
            player.send("keypress", key, restart=True)
            index ^= delta
            expected = VIEWS[index]
            assert selected(player, expected), (expected, frame)
            assert player.picture(frame) == pictures[expected, frame], (expected, frame)

        # The menu returns to a fresh programme, never the old loop or cue.
        if offset == cut.picture and player.bound("TAB", "programmes"):
            menu(player)
            for key in NAMES[name]:
                player.send("keypress", key)
            player.send("keypress", "ENTER", restart=True)
            player.wait_binding("u", "uncut")
            assert Path(player.get("path")).parent == kit / name
            assert selected(player, "Moving" if name == "last" else "Shore")
            assert player.get("ab-loop-a") == player.get("ab-loop-b") == "no"
            player.picture(0)
    print(f"{name} · {film.name} {chapter} · {view} · {timecode(frame)}")


def zoom(kit):
    with launch(kit, viewer=[kit / "Review", "ten"]) as player:
        player.wait_binding("u", "uncut")
        for key in "6p":
            player.send("keypress", key, restart=True)
        frame = 66 * FPS
        picture = player.picture(frame)
        player.send("keypress", "u")
        for key in "cc":
            player.send("keypress", key, restart=True)
        assert selected(player, "Shore") and player.picture(frame) == picture
    print("Ten flights · the closer view stayed above the waterfall")


def editors(kit, positions):
    folder = kit / "evening"
    script = kit / "Tools/studies/fjord/trial/review_visit"
    for view, frame in positions.items():
        position = f"{VIEWS.index(view) + 1}:{frame:05d}"
        with test_editor() as (studio, expect):
            viewer = ["sh", script, folder, "--studio", studio, "--from-cut", position]
            with launch(folder, viewer=viewer) as player:
                player.wait_binding("Ctrl+t", "watch")
                for key, task in (
                    ("ENTER", "still"),
                    ("Ctrl+r", "clip"),
                    ("Ctrl+t", "watch"),
                ):
                    player.send("keypress", key)
                    expect(folder / f"{view}.json", task, timecode(frame))
                    assert selected(player, view)
    print(
        f"Passed the uncut position to all three Studio actions in {len(positions)} views"
    )


def check(kit, edges):
    cases = []
    positions = {}
    for name, film, chapter, view in matches(kit):
        cut = film.cuts[chapter - 1]
        offsets = (0, cut.picture, film.seconds * FPS - 1) if edges else (cut.picture,)
        for offset in offsets:
            cases.append((name, film, chapter, view, offset))
        positions[view] = cut.first + cut.picture
    if not cases:
        raise ValueError("Choose a kit with Long evening and a matching short film")
    frames = {
        film.cuts[chapter - 1].first + offset for _, film, chapter, _, offset in cases
    }
    pictures = originals(kit / "evening", frames)
    if (kit / "ten").is_dir():
        zoom(kit)
    for case in cases:
        follow(kit, *case, pictures)
    editors(kit, positions)
    print(f"Matched {len(cases)} cuts and positions in all four views")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kit", type=Path, help="Trusted selection_kit.py output")
    parser.add_argument(
        "--edges", action="store_true", help="Also try the first and last frames"
    )
    args = parser.parse_args()
    check(args.kit.resolve(strict=True), args.edges)
