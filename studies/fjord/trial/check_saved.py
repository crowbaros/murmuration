"""Open the 80 short-film illustrations as saved scenes in a complete Review kit."""

import argparse
import json
import tempfile
from pathlib import Path

from check_handoff import selected
from check_viewer import VIEWS, launch, timecode
from long_visit import FPS
from selection_kit import GUIDES
from selections import films_for


def pictures(kit):
    # Find complete flights independently in the checked recording metadata.
    flights = {
        view: json.loads((kit / "evening" / f"{view}.json").read_bytes())
        for view in VIEWS
    }
    for name in GUIDES:
        if name == "evening":
            continue
        for film in films_for(name)[1]:
            for chapter, cut in enumerate(film.cuts):
                stem = cut.opening.name
                source = kit / name / "scenes" / f"{stem}.json"
                cut.check_scene(source)
                scene = json.loads(source.read_bytes())
                scene.pop("mark", None)
                instant = cut.first + cut.picture
                uncut = [k for k, opening in flights.items() if scene == opening]
                scene["mark"] = timecode(instant)
                if uncut:
                    (key,) = uncut
                    yield stem, scene, "evening", key, instant
                else:
                    frame = chapter * FPS * film.seconds + cut.picture
                    yield stem, scene, name, film.name, frame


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


def check(kit):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "Saved wingbeat #3.json"
        for stem, scene, name, view, frame in pictures(kit):
            path.write_text(json.dumps(scene))
            compare(kit, path, name, view, frame)
            print(stem, scene["mark"], name, view, frame, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kit", type=Path)
    check(parser.parse_args().kit.resolve(strict=True))
