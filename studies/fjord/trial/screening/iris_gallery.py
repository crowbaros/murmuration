import argparse
import json
from pathlib import Path

import numpy as np

from builds import sha

from . import audit, capture, iris, theatre, witness

TITLE = "Inside the gaze"
ANGLES = {
    "brow": (
        "Both eyes",
        "Watch the bill drop between the eyes. The birds under the brow keep flying, even through the blink.",
    ),
    "glint": (
        "Catchlight",
        "Follow the light into one eye. It breaks into separate wings. As the flock turns, look for it in the other eye.",
    ),
    "shore": (
        "From shore",
        "Stay on the rock. Follow the ragged edge below the eye as it unwinds over the mountains.",
    ),
}
LABELS = ("Dusk", "First eye", "The gaze", "Blink", "Far eye", "Turn", "Release")


def verify(root, angle):
    movie = root / "films" / f"{angle}.mp4"
    note = json.loads((root / "checks" / f"{angle}.json").read_text())
    size = (note["format"]["width"], note["format"]["height"])
    checks = note["checks"]
    if (
        note["angle"] != angle
        or note["source"] != sha(Path(iris.__file__))
        or note["start"] != iris.world_time(0)
        or note["speed"] != 1 / iris.SLOW
        or note["shutter"] != iris.SHUTTER
        or note["samples"] not in (4, 8, 12, 16)
        or note["survey"] != iris.SURVEY.tolist()
        or not 0 < note["smallest"] <= note["largest"]
        or not 0 < note["max_gop_frames"] <= iris.RATE
        or set(checks) != {str(n) for n in iris.SAMPLES}
        or any(
            not (0 <= r["mean"] < 3 and r["mean"] < r["nearest"])
            for r in checks.values()
        )
        or note["format"] != capture.verify(movie, size, iris.COUNT)
        or any(note[k] != v for k, v in audit.describe(movie, iris.COUNT).items())
    ):
        raise ValueError(f"Check the recording and its timestamps for {angle}")
    iris.guide(np.asarray(note["eyes"]))
    return note


def camera(root, angle, note, size):
    label, caption = ANGLES[angle]
    return {
        "key": angle,
        "name": label,
        "locked": angle == "shore",
        "caption": caption,
        "movie": f"films/{angle}.mp4",
        "cue": "",
        "stills": [
            witness.picture(
                root, angle, n, title, note["checks"][str(n)]["sha256"], size
            )
            for n, title in zip(iris.MARKS, LABELS, strict=True)
        ],
        "later": [],
        "sampling": [],
        "samples": note["samples"],
        "shutter": iris.SHUTTER,
    }


def verify_scene(scene, note):
    for key, folder in (("inputs", "source/river"), ("assets", "drafts/river")):
        if not note[key]:
            raise ValueError(f"Missing {key} for the recorded scene")
        for name, expected in note[key].items():
            source = scene / folder / name
            if source.name != name or not source.is_file() or sha(source) != expected:
                raise ValueError(f"Recording differs from scene at {name}")


def gallery(root, scene=None):
    notes = {key: verify(root, key) for key in iris.ANGLES}
    first = notes["brow"]
    for note in notes.values():
        for key in ("format", "inputs", "assets", "samples", "codec"):
            if first[key] != note[key]:
                raise ValueError(f"Different {key} between cameras")
        if not np.allclose(note["eyes"], first["eyes"], rtol=0, atol=1e-6):
            raise ValueError("The eyes follow different paths")
    if scene is not None:
        verify_scene(scene, first)
    size = (first["format"]["width"], first["format"]["height"])
    (root / "thumbs").mkdir(exist_ok=True)
    shot = {
        "title": TITLE,
        "moment": 0,
        "start": iris.world_time(0),
        "rate": iris.SLOW * iris.RATE,
        "frames": iris.COUNT,
        "size": size,
        "panels": [],
        "cameras": [camera(root, angle, note, size) for angle, note in notes.items()],
    }
    theatre.page(
        root,
        "witness.html",
        TITLE + ".html",
        {"turn": shot},
        title=TITLE,
        renderer="OpenGL · EGL",
        liveLabel="Continue live at full speed in the wide view ↗",
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("output", type=Path)
    cli.add_argument(
        "--scene",
        type=Path,
        help="Check all recorded files against this prepared scene",
    )
    args = cli.parse_args()
    gallery(args.output, args.scene)
