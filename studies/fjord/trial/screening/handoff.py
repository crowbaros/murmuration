import argparse
import json
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image

from builds import sha

from .build import frame_at
from .shots import LIBRARY, RATE, renderers

BOOKMARKS = (
    ("watch", True, 41910),
    ("watch", False, 12900),
    ("watch", True, 67860),
    ("great", False, 300),
    ("awakening", False, 1368),
    ("catchlight", False, 720),
    ("catchlight", False, 966),
    ("catchlight", True, 720),
    ("gaze", False, 840),
    ("gaze", False, 922),
    ("gaze", True, 840),
    ("encounter", False, 2058),
    ("landing", False, 1302),
    ("gathering", True, 1050),
    ("moonlit", False, 1440),
    ("moonlit", True, 1440),
    ("moonlit", False, 12060),
    ("moonlit", True, 12060),
    ("wide-gaze", False, 588),
    ("wide-gaze", True, 588),
    ("wide-great", False, 696),
    ("wide-great", True, 696),
    ("wide-pass", False, 439),
    ("wide-pass", True, 437),
    ("stacked-pass", False, 442),
    ("stacked-pass", True, 442),
    ("mixed-bank", False, 600),
    ("mixed-bank", True, 600),
)


def still_command(args, film, fixed, index, path):
    if not 0 <= index < film.frames:
        raise ValueError("Bookmark outside recording")
    shot = film.shot(fixed)
    width, height = shot.get("canvas", [shot["width"], shot["height"]])
    command = [
        args.binary,
        "still",
        "--pack",
        args.pack,
        "--moment",
        str(film.moment),
        "--at",
        str(round(film.start + index / RATE, 8)),
        "--size",
        f"{width}x{height}",
        "--output",
        path,
    ]
    if film.cue:
        command.extend(["--cue", film.cue])
    if fixed:
        command.append("--locked")
    if film.layout:
        panels = ",".join(f"{w}x{h}+{x}+{y}" for x, y, w, h in shot["panels"])
        command.extend(["--panels", panels])
    return command


def difference(still, video, crop=None):
    if crop:
        x, y, w, h = crop
        if x < 0 or y < 0 or x + w > still.width or y + h > still.height:
            raise ValueError("Panel outside canvas")
        still = still.crop((x, y, x + w, y + h))
    if still.size != video.size:
        raise ValueError("Mismatched picture sizes")

    def reduce(image):
        size = (image.width // 4, image.height // 4)
        rgb = image.convert("RGB").resize(size, Image.Resampling.BOX)
        return np.asarray(rgb, dtype=np.int16)

    delta = np.abs(reduce(still) - reduce(video))
    mean = float(delta.mean())
    fraction = float((delta.max(axis=2) > 12).mean())
    if mean >= 2 or fraction >= 0.02:
        raise ValueError(
            f"Bookmark diverges, mean {mean:.4f}, fraction over 12 {fraction:.5f}"
        )
    return {
        "mean": round(mean, 6),
        "peak": int(delta.max()),
        "fraction_over12": round(fraction, 7),
    }


def review(args):
    catalog = json.loads((args.screening / "catalog.json").read_text())
    included = {row["id"] for row in catalog["film"]}
    films = {film.name: film for film in LIBRARY}
    digest = sha(args.pack)
    for name, fixed, index in BOOKMARKS:
        if name not in included:
            continue
        film = films[name]
        dest = args.output / f"{film.stem('native', fixed)}-{index}.png"
        subprocess.run(
            still_command(args, film, fixed, index, dest), check=True, timeout=90
        )
        stamp = sha(dest)
        with Image.open(dest) as picture:
            for view in film.windows or renderers(args.screening, film):
                if film.windows and view == "native":
                    continue
                movie = args.screening / "films" / (film.stem(view, fixed) + ".mp4")
                record = json.loads(movie.with_suffix(".json").read_text())
                if record["pack"] != digest or record["shot"] != film.shot(fixed, view):
                    raise ValueError("Wrong flight in " + movie.name)
                result = difference(
                    picture, frame_at(movie, index), film.windows.get(view)
                )
                print(movie.name, index, result, flush=True)
                yield {
                    "film": movie.stem,
                    "frame": index,
                    "world_time": round(film.moment + film.start + index / RATE, 8),
                    "still_sha256": stamp,
                    **result,
                }


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("screening", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--binary", required=True, type=Path)
    cli.add_argument("--pack", required=True, type=Path)
    args = cli.parse_args()
    args.output.mkdir(parents=True)
    frames = list(review(args))
    if not frames:
        cli.error("No matching bookmarks in this screening")
    report = {"executable": sha(args.binary), "pack": sha(args.pack), "checks": frames}
    (args.output / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
