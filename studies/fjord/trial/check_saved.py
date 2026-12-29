"""Check the saved scenes or illustrated moments in a relocated Review kit."""

import argparse
import json
import tempfile
from pathlib import Path

from check_handoff import selected
from check_viewer import VIEWS, launch, timecode
from long_visit import FLOCK_TAKES, FPS
from selection_kit import GUIDES
from selections import films_for


def recordings(kit):
    """Index the actual JSON files independently of the launcher's scene lookup."""
    if (kit / "evening").is_dir():
        for view in VIEWS:
            path = kit / "evening" / f"{view}.json"
            yield (
                json.loads(path.read_bytes()),
                "evening",
                view,
                0,
                FLOCK_TAKES["evening"].seconds * FPS,
                0,
            )
    for name in GUIDES:
        if name == "evening" or not (kit / name).is_dir():
            continue
        for film in films_for(name)[1]:
            length = film.seconds * FPS
            for chapter, cut in enumerate(film.cuts):
                path = kit / name / "scenes" / f"{cut.opening.name}.json"
                cut.check_scene(path)
                scene = json.loads(path.read_bytes())
                scene.pop("mark", None)
                yield scene, name, film.name, cut.first, length, chapter * length


def expected(index, scene):
    from scene import capture_time

    opening = scene.copy()
    mark = capture_time(opening.pop("mark", "0"))
    frame = round(mark * FPS)
    assert frame / FPS == mark
    # Ten flights and the longer programmes can carry the same instant.
    for recorded, name, view, start, length, base in index:
        if recorded == opening and start <= frame < start + length:
            return name, view, base + frame - start
    raise AssertionError("Missing recording for this Studio scene")


def pictures(kit):
    for name in GUIDES:
        if name == "evening" or not (kit / name).is_dir():
            continue
        for film in films_for(name)[1]:
            for cut in film.cuts:
                stem = cut.opening.name
                source = kit / name / "scenes" / f"{stem}.json"
                scene = json.loads(source.read_bytes())
                scene["mark"] = timecode(cut.first + cut.picture)
                yield f"{name}/{stem}", scene


def studio_files(kit):
    studio = kit / "Studio"
    for group in ("scenes", "moments", "guide"):
        for path in sorted((studio / group).rglob("*.json")):
            yield str(path.relative_to(studio)), json.loads(path.read_bytes())


def compare(kit, path, name, view, frame):
    folder = kit / name
    with launch(folder, view) as player:
        player.send("seek", frame / FPS, "absolute+exact", restart=True)
        direct = player.picture(frame)
    with launch(kit, viewer=[kit / "Review", "--scene", path]) as player:
        assert not player.get("seeking") and selected(player, view)
        assert Path(player.get("path")) == folder / f"{view}.mp4"
        picture = player.picture(frame)
        assert picture == direct, (name, view, frame)
        player.wait_binding("Ctrl+t", "watch")
        for _ in range(2):
            player.send("keypress", "c", restart=True)
        assert selected(player, view) and player.picture(frame) == direct
    return direct


def check(kit, studio):
    index = list(recordings(kit))
    cases = list(studio_files(kit) if studio else pictures(kit))
    if not cases:
        raise ValueError("Choose a kit with short films or use --studio")
    if studio and len(cases) != 104:
        raise ValueError("Expected the full Studio scene library")
    with tempfile.TemporaryDirectory() as tmp:
        for label, scene in cases:
            name, view, frame = expected(index, scene)
            if studio:
                path = kit / "Studio" / label
            else:
                path = Path(tmp) / "Saved wingbeat #3.json"
                path.write_text(json.dumps(scene))
            compare(kit, path, name, view, frame)
            print(label, scene.get("mark", "0:00:00"), name, view, frame, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kit", type=Path)
    parser.add_argument(
        "--studio",
        action="store_true",
        help="Use all 104 files from Studio in a complete kit",
    )
    args = parser.parse_args()
    check(args.kit.resolve(strict=True), args.studio)
