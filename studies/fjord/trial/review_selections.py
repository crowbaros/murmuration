"""Compare cameras, sound, weather or lighting at the same frame."""

import argparse
import json
import os
import re
import subprocess
from pathlib import Path

from long_visit import FPS
from selections import HERE, gallery_options, included_films, programme


def view(film, scenes, light, *, uncut=False):
    """Only this edit list supplies scene paths, labels and launch times."""
    cuts = []
    for cut in film.cuts:
        item = {
            "first": cut.first,
            "picture": cut.picture,
            "title": cut.label or cut.opening.title,
        }
        if scenes:
            path = scenes / f"{cut.opening.name}.json"
            cut.check_scene(path)
            item["scene"] = str(path)
        if uncut and (track := cut.uncut) is not None:
            item["uncut"] = track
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


def launch(
    folder=None,
    *,
    light=False,
    weather=False,
    last=False,
    passage=False,
    gallery=None,
    studio=None,
    uncut=None,
    from_cut=None,
):
    excerpts = folder is None
    if uncut is not None and (excerpts or not studio):
        raise ValueError("Use a Review kit to open the uncut film")
    title, selection = programme(
        light=light,
        weather=weather,
        last=last,
        passage=passage,
        gallery=gallery,
        excerpts=excerpts,
    )
    included = included_films(
        last=last, weather=weather, passage=passage, gallery=gallery
    )
    folder = (folder or included).absolute()
    scenes = None
    if studio:
        if not studio.is_file() or not os.access(studio, os.X_OK):
            raise ValueError("Choose an executable Studio launcher")
        scenes = folder if excerpts else folder / "scenes"

    films = list(selection)
    first = films[0]
    start = first.cuts[0].picture / FPS if light else None
    if from_cut is not None:
        if excerpts or not re.fullmatch(r"[1-8]:[0-9]{5}", from_cut):
            raise ValueError("Invalid film position")
        track, frame = map(int, from_cut.split(":"))
        if track > len(films) or frame >= first.seconds * len(first.cuts) * FPS:
            raise ValueError("Position outside the film")
        # Decode the requested camera first. A track switch after opening
        # can briefly display the other camera or the first frame.
        first = films[track - 1]
        start = f"{frame / FPS:.6f}"
    views = {}
    for film in films:
        path = folder / f"{film.name}.mp4"
        if not path.is_file():
            raise ValueError(f"Missing {path.name}")
        film.check(path)
        views[film.name] = view(film, scenes, light, uncut=uncut is not None)
    # Overwrite any inherited plan. Never look for a launcher, script or
    # command in the directory of media, or accept one from a scene.
    plan = {
        "views": views,
        "fps": FPS,
        "length": first.seconds * FPS,
        "count": len(first.cuts),
        "light": light,
    }
    if studio:
        plan["studio"] = str(studio.absolute())
    if uncut is not None:
        # The kit owns this private directory for one player invocation.
        # Never open an existing file or look for a destination in a scene.
        slot = uncut.absolute() / "position"
        slot.touch(mode=0o600, exist_ok=False)
        plan["uncut"] = str(slot)
    if weather:
        plan["weather"] = 3
    if first.mixes:
        plan["mixes"] = first.mixes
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
    if studio and os.environ.get("MURMURATION_PROGRAMMES"):
        command.append(f"--script={HERE / 'review_programmes.lua'}")
    if first.mixes:
        # Without a seekable packet cache mpv can reset time-pos to zero
        # when enabling audio on the last picture, even with that picture held.
        command.append("--demuxer-seekable-cache=yes")
    if start is not None:
        command.append(f"--start={start}")
    for film in films:
        if film is not first:
            command.append(f"--external-file={folder / film.name}.mp4")
    command.extend(["--", str(folder / f"{first.name}.mp4")])
    os.execvpe("mpv", command, dict(os.environ, MURMURATION_EDIT=json.dumps(plan)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "folder", type=Path, nargs="?", help="Full recordings for one programme"
    )
    group = parser.add_mutually_exclusive_group()
    gallery_options(group, excerpts=True)
    group.add_argument(
        "--light",
        action="store_true",
        help="Compare lighting. Omit the folder to use the included clips.",
    )
    group.add_argument(
        "--weather",
        action="store_true",
        help="Compare visits before, during and after rain. Omit the folder for excerpts.",
    )
    group.add_argument(
        "--last",
        action="store_true",
        help="Watch The Last Bird. Omit the folder to use the included films.",
    )
    group.add_argument(
        "--passage",
        action="store_true",
        help="Compare water, wind and wings in The Passage. Press M for sound.",
    )
    parser.add_argument("--studio", type=Path, help="Trusted Studio launcher")
    parser.add_argument("--uncut", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--from-cut", help=argparse.SUPPRESS)
    args = parser.parse_args()
    try:
        launch(**vars(args))
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.error(str(error))
