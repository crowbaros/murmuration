"""Watch the six visits in either camera. Press ? for keys."""

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

# Title, scene, seconds in film, seconds from launch, mark from launch.
SHOTS = (
    ("Inlet", "Inlet", 10, 64, 67),
    ("The Divide", "Ridge", 8, 94, 97),
    ("Dark water", "Dusk", 9, 8, 12),
    ("White ribbon", "Waterfall", 9, 308, 312),
    ("Sunset", "Sunset", 12, 304, 313),
    ("Low sun", "Return", 12, 179, 185),
)


def cuts():
    start = 0
    for title, scene, seconds, first, mark in SHOTS:
        end = start + 60 * seconds
        yield {
            "title": title,
            "scene": scene,
            "start": start,
            "end": end,
            "first": first,
            "mark": start + 60 * (mark - first),
        }
        start = end


# These twelve takes matched the earlier player before encoding. Keep the
# recorded scenes as the default for launchers without a bundled player.
PASSAGE = "54322239e940d8877fbe687aef87d9e788ea006e"


def studio_launcher(path):
    # The bundled launcher looks for its files beside the invoked path.
    # Preserve the chosen name for independent wrappers.
    target = path.resolve(strict=True)
    if (target.parent / "player/edition.json").is_file():
        return target
    return path.absolute()


def flight(path):
    scene = json.loads(path.read_bytes())
    if not isinstance(scene, dict) or not all(
        isinstance(scene.get(k), str) and scene[k] for k in ("pack", "flight")
    ):
        raise ValueError(f"Check the Studio scene {path.name}")
    return scene["pack"], scene["flight"]


def half_frames(studio):
    """Earlier kits and independent launchers take whole world frames."""
    clock = studio.parent / "timebase.json"
    if not (studio.parent / "player/edition.json").is_file() or not clock.is_file():
        return False
    return json.loads(clock.read_bytes()) == {"fps": 30, "subframes": 100}


def scenes_for(studio):
    folder = HERE / "scenes"
    edition = studio.parent / "player/edition.json"
    if not edition.is_file():
        return folder
    pair = json.loads(edition.read_bytes())
    if not isinstance(pair, dict) or not pair.get("revision"):
        raise ValueError("Check the Studio player edition")

    # The same flight can be built at a later revision. The sixth visit
    # uses the seasonal renderer, which has its own flight identifier.
    openings = studio.parent / "scenes"
    probes = (("divide", "Ridge"), ("spring-thaw", "Return"))
    if not any((openings / f"{name}.json").exists() for name, _ in probes):
        return folder / "passage" if pair.get("revision") == PASSAGE else folder
    offered = [flight(openings / f"{name}.json") for name, _ in probes]
    for choice in (folder, folder / "passage"):
        recorded = [flight(choice / f"{shot}-Moving.json") for _, shot in probes]
        if recorded == offered and all(
            pack == pair.get("Fjord.pack") for pack, _ in offered
        ):
            return choice
    raise ValueError("Choose a Studio kit matching the inlet films or omit --studio")


def locate(path):
    """Return only the camera and frame of a known, recorded scene."""
    # Use the checkout's scene reader. No filename or command from the
    # document reaches mpv or Studio.
    studio = HERE.parents[3] / "studio"
    if not (studio / "scene.py").is_file():
        raise ValueError("Use --scene from the Murmuration checkout")
    sys.path.insert(0, str(studio))
    try:
        from scene import Scene, capture_time
    finally:
        sys.path.pop(0)

    if not path.is_file() or path.stat().st_size > 8192:
        raise ValueError("Choose a small scene saved from the inlet film")
    data = path.read_bytes()
    scene = Scene.from_opening(data)
    if not scene.mark:
        raise ValueError("Choose a scene with a saved time")
    offset = capture_time(scene.mark)
    frame = round(offset * 60)
    if frame / 60 != offset:
        raise ValueError("This time falls between film frames. Open it in Studio.")
    camera = "Shore" if scene.fixed else "Moving"
    saved = json.loads(data)
    del saved["mark"]
    # Compare every field, including the pack and flight. JSON distinguishes
    # booleans from integers even though Python considers True equal to 1.
    wanted = json.dumps(saved, sort_keys=True)
    for cut in cuts():
        n = cut["start"] + frame - 60 * cut["first"]
        if cut["start"] <= n < cut["end"]:
            for folder in (HERE / "scenes", HERE / "scenes/passage"):
                file = folder / f"{cut['scene']}-{camera}.json"
                candidate = json.loads(file.read_bytes())
                del candidate["mark"]
                if json.dumps(candidate, sort_keys=True) == wanted:
                    return camera, n
    raise ValueError("This view or time is outside the inlet film. Open it in Studio.")


def check_files(scenes, *, reopen=False):
    # The launcher, film names and routes come from this script. The manifest
    # only checks that the local recordings and scenes still belong together.
    pins = {
        line[66:]: line[:64] for line in (HERE / "SHA256SUMS").read_text().splitlines()
    }
    folders = ("scenes", "scenes/passage") if reopen else ()
    if scenes and not reopen:
        folders = (scenes.relative_to(HERE).as_posix(),)
    for camera in ("Moving", "Shore"):
        paths = [f"{camera}.mp4"]
        for folder in folders:
            paths.extend(f"{folder}/{c['scene']}-{camera}.json" for c in cuts())
        for name in paths:
            with (HERE / name).open("rb") as source:
                if hashlib.file_digest(source, "sha256").hexdigest() != pins.get(name):
                    raise ValueError(f"Check the copy of {name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    start = parser.add_mutually_exclusive_group()
    start.add_argument(
        "--shore", action="store_true", help="Open with the camera held still"
    )
    start.add_argument(
        "--scene", type=Path, help="Open on the exact picture saved in Studio"
    )
    parser.add_argument(
        "--studio", type=Path, help="Enable the handoff to this trusted Studio launcher"
    )
    args = parser.parse_args()
    plan = {"cuts": list(cuts())}
    try:
        scenes = None
        if args.studio:
            if not args.studio.is_file() or not os.access(args.studio, os.X_OK):
                parser.error("Choose an executable Studio launcher")
            studio = studio_launcher(args.studio)
            scenes = scenes_for(studio)
            plan.update(
                studio=str(studio), scenes=str(scenes), exact=half_frames(studio)
            )
        check_files(scenes, reopen=args.scene is not None)
        first, frame = ("Shore" if args.shore else "Moving"), 0
        if args.scene:
            first, frame = locate(args.scene)
            plan.setdefault("exact", True)
    except (OSError, ValueError, OverflowError, RecursionError) as error:
        parser.error(str(error))
    other = "Shore" if first == "Moving" else "Moving"
    command = [
        "mpv",
        "--no-config",
        "--no-load-scripts",
        "--no-autoload-files",
        "--no-osc",
        "--no-audio",
        "--no-sub",
        "--pause",
        "--keep-open=yes",
        "--osd-level=0",
        "--vid=1",
        f"--start={frame / 60:.6f}",
        "--title=One minute on the inlet · The Fjord",
        f"--script={HERE / 'watch.lua'}",
        f"--external-file={HERE / other}.mp4",
        "--",
        str(HERE / f"{first}.mp4"),
    ]
    try:
        os.execvpe(
            "mpv", command, dict(os.environ, MURMURATION_MINUTE=json.dumps(plan))
        )
    except FileNotFoundError:
        parser.error("Install mpv with Lua support")


if __name__ == "__main__":
    main()
