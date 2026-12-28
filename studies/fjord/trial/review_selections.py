"""Compare Ten flights or the two lighting treatments at the same frame."""

import argparse
import json
import os
import subprocess
from pathlib import Path

from long_visit import FPS
from selections import HERE, SAMPLES, lighting, ten_flights


def view(film, scenes, light):
    """Only this edit list supplies scene paths, labels and launch times."""
    cuts = []
    for cut in film.cuts:
        item = {"first": cut.first, "picture": cut.picture, "title": cut.opening.title}
        if scenes:
            path = scenes / f"{cut.opening.name}.json"
            cut.check_scene(path)
            item["scene"] = str(path)
        cuts.append(item)

    scene = film.cuts[0].opening.scene
    label = "From shore" if scene.fixed else "Moving camera"
    if light:
        cue, treatment, camera = film.name.split("-")
        other = "moving" if scene.fixed else "shore"
        alternate = "original" if scene.soft_light else "soft"
        label += "  ·  " + ("Softer light" if scene.soft_light else "Original light")
        switches = {
            "c": f"{cue}-{treatment}-{other}",
            "l": f"{cue}-{alternate}-{camera}",
            "e": f"eclipse-{treatment}-{camera}",
            "p": f"passage-{treatment}-{camera}",
        }
    else:
        switches = {"c": "Moving" if scene.fixed else "Shore"}
    return {"cuts": cuts, "label": label, "switches": switches}


def launch(folder=None, *, light=False, studio=None):
    if not folder and not light:
        raise ValueError("Choose a Ten flights folder or use --light for the clips")
    excerpts = folder is None
    folder = (folder or SAMPLES).absolute()
    scenes = None
    if studio:
        if not studio.is_file() or not os.access(studio, os.X_OK):
            raise ValueError("Choose an executable Studio launcher")
        scenes = folder if excerpts else folder / "scenes"

    films = list(lighting(excerpts=excerpts) if light else ten_flights())
    first = films[0]
    views = {}
    for film in films:
        path = folder / f"{film.name}.mp4"
        if not path.is_file():
            raise ValueError(f"Missing {path.name}")
        film.check(path)
        views[film.name] = view(film, scenes, light)
    # Overwrite any inherited plan. Never look for a launcher, script or
    # command in the directory of media, or accept one from a scene.
    plan = {
        "views": views,
        "fps": FPS,
        "length": first.seconds * FPS,
        "count": len(first.cuts),
    }
    if studio:
        plan["studio"] = str(studio.absolute())
    title = "Light through the flock" if light else "Ten flights"
    command = [
        "mpv",
        "--no-config",
        "--no-load-scripts",
        "--no-autoload-files",
        "--no-audio",
        "--no-sub",
        "--pause",
        "--keep-open=yes",
        "--no-osc",
        "--osd-level=0",
        "--vid=1",
        f"--title=The Fjord · {title}",
        f"--script={HERE / 'review_selections.lua'}",
    ]
    if light:
        command.append(f"--start={first.cuts[0].picture / FPS}")
    for film in films[1:]:
        command.append(f"--external-file={folder / film.name}.mp4")
    command.extend(["--", str(folder / f"{first.name}.mp4")])
    os.execvpe("mpv", command, dict(os.environ, MURMURATION_EDIT=json.dumps(plan)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "folder", type=Path, nargs="?", help="Recordings made with render_selections.py"
    )
    parser.add_argument(
        "--light",
        action="store_true",
        help="Compare lighting. Omit the folder to use the included clips.",
    )
    parser.add_argument("--studio", type=Path, help="Trusted Studio launcher")
    args = parser.parse_args()
    try:
        launch(args.folder, light=args.light, studio=args.studio)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.error(str(error))
