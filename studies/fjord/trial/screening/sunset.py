import argparse
import os
from pathlib import Path

from builds import sha
from gaze_panels import DESKS
from live_wall import portrait_panel
from shots import SUNSET

from . import horizons, witness
from .theatre import page

SINGLE = {
    "full": ("1080p", (1920, 1080)),
    "quad": ("QHD", (2560, 1440)),
    "uhd": ("4K", (3840, 2160)),
    "five": ("5K", (5120, 2880)),
    "eight": ("8K", (7680, 4320)),
    "film": ("Cinema", (3840, 1600)),
    "ultrawide": ("Ultrawide", (3440, 1440)),
    "continuous": ("32∶9", (5120, 1440)),
    "upright": ("Portrait", (1440, 2560)),
    "square": ("Square", (2160, 2160)),
}
JOINED = {
    "dual": "Dual 4K",
    "triple": "Triple 4K",
    "bezel": "Dual 4K with a gap",
    "wall": "Four 4K panels",
    "stacked": "Stacked 4K",
    "gap": "Stacked 4K with a gap",
    "mixed": "4K and portrait",
    "desk": "Landscape and portrait",
    "reverse": "Portrait and landscape",
    "scaled": "4K and tall portrait",
    "upper": "High portrait and 4K",
    "centre": "5K between portraits",
    "super": "Two 32∶9 panels",
    "tall": "Stacked portraits",
    "unequal": "Unequal widths",
    "odd": "Off-centre split",
    "odd4k": "Wider left panel",
    "edge": "Wider right panel",
}
MARKS = {
    "look": (
        "The Witness",
        1104,
        "The bill drops just below the line of the eyes.",
        "Watch the cyan feather just above the rock.",
    ),
    "answer": (
        "The flock",
        7989,
        "Follow the dark line above each eye to the top of the bill.",
        "Look for a low brow above the water. The rock is empty.",
    ),
}


def layouts():
    sizes = {
        key: dict(title=title, size=list(size), panels=[], names=[])
        for key, (title, size) in SINGLE.items()
    }
    desks = dict(DESKS)
    for key, split in (("odd4k", 3841), ("edge", 3839)):
        desks[key] = (7680, 2160), ((0, 0, split, 2160), (split, 0, 7680 - split, 2160))
    for key, title in JOINED.items():
        size, panels = desks[key]
        boxes = [(x, y, x + w, y + h) for x, y, w, h in panels]
        sizes[key] = dict(
            title=title,
            size=list(size),
            panels=list(map(list, panels)),
            portrait=portrait_panel(size, boxes),
            names=[f"Panel {i + 1}" for i in range(len(panels))],
        )
    return sizes


def moments():
    return {
        key: dict(
            title=title,
            frame=n,
            moment=0,
            at=SUNSET + n / 60,
            seed=9801,
            text=[moving, fixed],
        )
        for key, (title, n, moving, fixed) in MARKS.items()
    }


def shots():
    scene = witness.answer()
    sizes = layouts()
    for key, mark in moments().items():
        for view in scene.cameras:
            for tag, layout in sizes.items():
                width, height = layout["size"]
                name = f"{key}-{tag}" + ("-shore" if view.fixed else "")
                shot = dict(
                    cue=view.cue,
                    moment=mark["moment"],
                    seed=mark["seed"],
                    at=mark["at"],
                    width=width,
                    height=height,
                    locked=view.fixed,
                )
                if layout["panels"]:
                    shot["portrait_area"] = layout["portrait"]
                yield name, shot, layout["panels"]


def gallery(output, binary, pack):
    marks, sizes = moments(), layouts()
    builds = horizons.render_set(
        output / "displays/answer", binary, pack, shots(), marks, sizes
    )
    capture = os.access(output / "Capture", os.X_OK)
    if capture and (
        sha(output / "Fjord.pack") != builds["pack"]
        or sha(output / "fjord") != builds["native"]
    ):
        raise ValueError("Capture needs the same native player and scene pack")
    page(
        output,
        "horizons.html",
        "Sunset Horizons.html",
        dict(marks=marks, sizes=sizes, fps=60),
        related=[("The Almanac.html", "The Almanac")],
        films=(output / "The Answer.html").is_file(),
        capture=capture,
        sunset=True,
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description="Compare two looks on 28 layouts")
    cli.add_argument("output", type=Path)
    cli.add_argument("--binary", type=Path, required=True)
    cli.add_argument("--pack", type=Path, required=True)
    args = cli.parse_args()
    gallery(args.output, args.binary, args.pack)
