import argparse
import json
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

from builds import sha

from .theatre import page

MARKS = ("look", "middle", "answer")
SIZE = (3840, 1600)
RATE = 60


def calendar():
    path = Path(__file__).with_name("year.mjs")
    result = json.loads(subprocess.check_output(["node", path], timeout=240))
    if not result["pairs"] or result["rate"] != RATE:
        raise ValueError("Expected a year with at least one answer at 60 Hz")
    return result


def still(pair, mark, fixed):
    camera = "shore" if fixed else "flight"
    name = f"{pair['index']}-{mark}-{camera}"
    return name, {
        "width": SIZE[0],
        "height": SIZE[1],
        "moment": 0,
        "at": pair[mark] / RATE,
        "seed": 9801,
        "cue": "lookout" if fixed else "answer",
        "locked": fixed,
    }


def draw(binary, pack, request, target):
    command = [
        binary,
        "still",
        "--pack",
        pack,
        "--size",
        f"{request['width']}x{request['height']}",
        "--output",
        target,
    ]
    for option in ("seed", "cue", "moment", "at"):
        command.extend(["--" + option, str(request[option])])
    if request["locked"]:
        command.append("--locked")
    subprocess.run(command, timeout=120, check=True)


def picture(source, thumb):
    with Image.open(source) as image:
        if image.size != SIZE or image.format != "PNG":
            raise ValueError(f"Wrong native picture at {source.stem}")
        image = image.convert("RGB")
        image.thumbnail((960, 400), Image.Resampling.LANCZOS)
        image.save(thumb, quality=90, method=6)
    return {"png": sha(source), "webp": sha(thumb)}


def render(output, binary, pack, identity, requests):
    with tempfile.TemporaryDirectory(dir=output) as tmp:
        folder = Path(tmp)
        pictures = {}
        for name, shot in requests.items():
            file = folder / (name + ".png")
            draw(binary, pack, shot, file)
            pictures[name] = dict(shot=shot, **picture(file, file.with_suffix(".webp")))
        index = dict(**identity, pictures=pictures)
        (folder / "index.json").write_text(json.dumps(index, indent=2) + "\n")
        folder.rename(output / "almanac")


def verify(folder, identity, requests):
    index = json.loads((folder / "index.json").read_text())
    pictures = index.pop("pictures")
    if index != identity or pictures.keys() != requests.keys():
        raise ValueError("The flight calendar, picture list or build changed")
    for name, shot in requests.items():
        item = pictures[name]
        if item["shot"] != shot or any(
            sha(folder / f"{name}.{kind}") != item[kind] for kind in ("png", "webp")
        ):
            raise ValueError(f"Changed picture or request at {name}")


def make(output, schedule, binary, pack, *, assemble=False):
    identity = dict(schedule=schedule, native=sha(binary), pack=sha(pack))
    requests = dict(
        still(pair, mark, fixed)
        for pair in schedule["pairs"]
        for mark in MARKS
        for fixed in (False, True)
    )
    if len(requests) != len(schedule["pairs"]) * len(MARKS) * 2:
        raise ValueError("Duplicate visit in the flight calendar")
    output.mkdir(parents=True, exist_ok=True)
    folder = output / "almanac"
    if not assemble and not folder.exists():
        render(output, binary, pack, identity, requests)
    verify(folder, identity, requests)
    page(
        output,
        "almanac.html",
        "The Almanac.html",
        schedule,
        related=[
            ("The Answer.html", "The film"),
            ("Sunset Horizons.html", "Sunset Horizons"),
        ],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Find the year's answering flocks")
    parser.add_argument("output", type=Path)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--pack", type=Path, required=True)
    parser.add_argument("--assemble", action="store_true")
    args = parser.parse_args()
    make(args.output, calendar(), args.binary, args.pack, assemble=args.assemble)
