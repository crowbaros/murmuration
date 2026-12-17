import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path

import cv2 as cv
import numpy as np

from builds import sha
from shots import PANELS
from walls import compare

from .theatre import page, theatre
from .visits import RATE, VISITS

SIZES = {
    "portrait": ("Portrait", (1440, 2560)),
    "uhd": ("4K", (3840, 2160)),
    "wide": ("Ultrawide", (3440, 1440)),
    "super": ("32∶9", (5120, 1440)),
    "eight": ("8K", (7680, 4320)),
}
SPLIT = {
    "dual": ("Dual 4K", ["Left", "Right"]),
    "triple": ("Triple 4K", ["Left", "Centre", "Right"]),
    "bezel": ("Dual 4K with a gap", ["Left", "Right"]),
    "uneven": ("4K and portrait", ["Landscape", "Portrait"]),
    "stacked": ("Stacked 4K", ["Upper", "Lower"]),
}
MOMENTS = {
    "climb": ("Lift", "A ribbon rises from the dark side of the ridge."),
    "wings": (
        "The Great Crow",
        "Look for the light under the brow and the parting of the long feathers.",
    ),
    "feather": (
        "The Witness",
        "The Witness crosses the flock’s course. A single cyan feather turns towards the light.",
    ),
    "face": (
        "The Awakening",
        "The flock holds a gaze for an instant. Look between the wings for a glint of sky.",
    ),
    "pines": (
        "The headland",
        "The camera reaches the evergreens. Beyond the branches, a second flock crosses the far ridge.",
        "The camera stays on shore. Watch the far ridge emerge as the mist thins.",
    ),
}


def layouts():
    sizes = {
        key: {"title": title, "size": list(size), "panels": [], "names": []}
        for key, (title, size) in SIZES.items()
    }
    for key, (title, names) in SPLIT.items():
        size, panels = PANELS["mixed" if key == "uneven" else key]
        sizes[key] = {
            "title": title,
            "size": list(size),
            "panels": list(map(list, panels)),
            "names": names,
        }
    return sizes


def moments():
    marks = {}
    for key, (title, *text) in MOMENTS.items():
        ((visit, frame),) = (
            (v, f) for v in VISITS for label, f in v.marks if title == label
        )
        marks[key] = {
            "title": title,
            "movie": visit.name,
            "frame": frame,
            "at": visit.moment + frame / RATE,
            "moment": visit.moment,
            "seed": visit.shot(False)["seed"],
            "text": [text[0], text[-1]],
        }
    return marks


def shots():
    visits = {v.name: v for v in VISITS}
    sizes = layouts()
    for key, mark in moments().items():
        for fixed in (False, True):
            movie = visits[mark["movie"]].shot(fixed)
            for tag, layout in sizes.items():
                w, h = layout["size"]
                name = f"{key}-{tag}" + ("-shore" if fixed else "")
                shot = {k: movie[k] for k in ("cue", "seed", "moment", "locked")}
                shot.update(width=w, height=h, at=mark["frame"] / RATE)
                yield name, shot, layout["panels"]


def cyan(image):
    b, g, r = (channel.astype(np.int16) for channel in cv.split(image))
    y, x = np.where(
        (r < 100) & (b - r > 42) & (g - r > 24) & ((g - r) * 5 > (b - r) * 3)
    )
    if x.size == 0:
        raise ValueError("No cyan pixels in the Witness view")
    return {
        "blue": x.size,
        "centre": [round(float(x.mean()), 1), round(float(y.mean()), 1)],
    }


def draw(binary, pack, target, shot, panels):
    width, height = size = shot["width"], shot["height"]
    command = [
        binary,
        "still",
        "--pack",
        pack,
        "--size",
        f"{width}x{height}",
        "--moment",
        str(shot["moment"]),
        "--at",
        str(shot["at"]),
        "--seed",
        str(shot["seed"]),
    ]
    if shot.get("cue"):
        command.extend(["--cue", shot["cue"]])
    if "portrait_area" in shot:
        x, y, w, h = shot["portrait_area"]
        command.extend(["--portrait-area", f"{w}x{h}+{x}+{y}"])
    if shot["locked"]:
        command.append("--locked")
    whole = target.with_name("continuous.png")
    if panels:
        subprocess.run([*command, "--output", whole], check=True, timeout=150)
        crops = ",".join(f"{w}x{h}+{x}+{y}" for x, y, w, h in panels)
        command.extend(["--panels", crops])
    subprocess.run([*command, "--output", target], check=True, timeout=150)
    image = cv.imread(str(target))
    if image is None or image.shape != (height, width, 3) or image.std() <= 5:
        raise ValueError(f"Missing or invalid native frame at {target.stem}")
    result = {"bytes": target.stat().st_size, "sha256": sha(target)}
    if panels:
        result["seams"] = compare(cv.imread(str(whole)), image, size, panels)
        result["whole"] = sha(whole)
        whole.unlink()
    if target.stem.startswith("feather-"):
        result.update(cyan(image))
    return result


def check(folder, builds, requests, record):
    if any(record[k] != v for k, v in builds.items()) or set(record["frames"]) != set(
        requests
    ):
        raise ValueError("Expected the same native build, pack and layout set")
    for name, expected in requests.items():
        saved = record["frames"][name]
        path = folder / (name + ".png")
        if (
            any(saved[k] != v for k, v in expected.items())
            or path.stat().st_size != saved["bytes"]
            or sha(path) != saved["sha256"]
        ):
            raise ValueError(f"Picture or framing changed at {name}")


def pictures(output, binary, pack):
    return render_set(
        output / "displays/world", binary, pack, shots(), moments(), layouts()
    )


def render_set(folder, binary, pack, entries, marks, sizes):
    builds = {"native": sha(binary), "pack": sha(pack)}
    identity = dict(**builds, marks=marks, sizes=sizes)
    requests = {
        name: {
            "shot": shot,
            "boxes": boxes,
            "executable": builds["native"],
            "pack": builds["pack"],
        }
        for name, shot, boxes in entries
    }
    if folder.exists():
        saved = json.loads((folder / "frames.json").read_text())
        check(folder, identity, requests, saved)
    else:
        folder.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=folder.parent) as tmp:
            root = Path(tmp)
            frames = {}
            for name, request in requests.items():
                result = draw(
                    binary,
                    pack,
                    root / (name + ".png"),
                    request["shot"],
                    request["boxes"],
                )
                frames[name] = {**request, **result}
                print(name, flush=True)
            saved = dict(**identity, frames=frames)
            check(root, identity, requests, saved)
            (root / "frames.json").write_text(
                json.dumps(saved, indent=2, ensure_ascii=False) + "\n"
            )
            root.rename(folder)
    return builds


def gallery(output, films):
    player = output / "Capture"
    capture = player.is_file() and os.access(player, os.X_OK)
    live = output / "Fly"
    fly = live.is_file() and os.access(live, os.X_OK)
    if capture or fly:
        record = json.loads((output / "displays/world/frames.json").read_text())
        if sha(output / "Fjord.pack") != record["pack"]:
            raise ValueError("Local players need the gallery’s scene pack")
    data = {"marks": moments(), "sizes": layouts(), "fps": RATE}
    page(output, "sightlines.html", "Sightlines.html", data, capture=capture, fly=fly)
    page(
        output,
        "horizons.html",
        "Horizons.html",
        data,
        films=films,
        capture=capture,
    )


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("output", type=Path)
    cli.add_argument("--binary", type=Path, required=True)
    cli.add_argument("--pack", type=Path, required=True)
    cli.add_argument("--films", action="store_true")
    args = cli.parse_args()
    output = args.output.resolve()
    builds = pictures(
        output, args.binary.resolve(strict=True), args.pack.resolve(strict=True)
    )
    if args.films:
        theatre(output, builds, moments())
    gallery(output, args.films)


if __name__ == "__main__":
    main()
