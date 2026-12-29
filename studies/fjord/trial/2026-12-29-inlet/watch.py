"""Watch the six visits in either camera. Press ? for keys."""

import argparse
import hashlib
import json
import os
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


def scenes_for(studio):
    folder = HERE / "scenes"
    edition = studio.parent / "player/edition.json"
    if edition.is_file():
        pair = json.loads(edition.read_bytes())
        if not isinstance(pair, dict):
            raise ValueError("Check the Studio player edition")
        if pair.get("revision") == PASSAGE:
            return folder / "passage"
    return folder


def check_files(scenes):
    # The launcher, film names and routes come from this script. The manifest
    # only checks that the local recordings and scenes still belong together.
    pins = {
        line[66:]: line[:64] for line in (HERE / "SHA256SUMS").read_text().splitlines()
    }
    for camera in ("Moving", "Shore"):
        paths = [f"{camera}.mp4"]
        if scenes:
            folder = scenes.relative_to(HERE).as_posix()
            paths.extend(f"{folder}/{c['scene']}-{camera}.json" for c in cuts())
        for name in paths:
            with (HERE / name).open("rb") as source:
                if hashlib.file_digest(source, "sha256").hexdigest() != pins.get(name):
                    raise ValueError(f"Check the copy of {name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--shore", action="store_true", help="Open with the camera held still"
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
            scenes = scenes_for(args.studio)
            plan.update(studio=str(args.studio.absolute()), scenes=str(scenes))
        check_files(scenes)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    first, other = ("Shore", "Moving") if args.shore else ("Moving", "Shore")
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
        "--start=0",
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
