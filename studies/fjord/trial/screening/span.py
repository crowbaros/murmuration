import argparse
import json
from dataclasses import dataclass, replace
from pathlib import Path

from PIL import Image

from builds import sha

from . import capture, theatre, witness

CANVAS = (2784, 1536)
LANDSCAPE = (0, 0, 1920, 1080)
BANK = ((90, 150, 64), (150, 270, 128), (270, 330, 64))


@dataclass(frozen=True)
class Desk(witness.Scene):
    def shot(self, view):
        return dict(super().shot(view), portrait_area=list(LANDSCAPE))


def takes():
    visit = witness.LONG_RETURN[0]
    for build in ("original", "span"):
        for key, (frame, title), centre in (
            ("great", visit.cameras[0].marks[-1], 480),
            ("still", visit.later[-1], 210),
        ):
            cameras = tuple(
                replace(
                    view,
                    name=f"{build}-{key}-{view.key}",
                    cue="",
                    marks=((centre, title),),
                    caption="",
                    exposures=8,
                )
                for view in visit.cameras
            )
            checks = {0, centre - 1, centre, centre + 1, centre * 2 - 1}
            checks.update(range(30, centre * 2, visit.rate))
            scene = Desk(
                key=key,
                title=title,
                moment=visit.moment,
                start=visit.start + (frame - centre) / visit.rate,
                frames=centre * 2,
                rate=visit.rate,
                section=visit.section,
                checks=tuple(sorted(checks)),
                cameras=cameras,
                size=CANVAS,
                sampling=BANK if key == "still" else (),
            )
            for view in cameras:
                yield build, scene, view


def players(root):
    builds = {}
    for build, _, view in takes():
        info = json.loads((root / "films" / (view.name + ".json")).read_text())
        player = info["executable"]
        if builds.setdefault(build, player) != player:
            raise ValueError(f"Mixed players for {build}")
    if builds["original"] == builds["span"]:
        raise ValueError("The comparison needs two distinct players")
    if (root / "fjord").is_file() and sha(root / "fjord") != builds["span"]:
        raise ValueError("The local player differs from the Full span recordings")
    return builds


def gallery(root, pack):
    builds = players(root)
    if (root / "Fjord.pack").is_file() and sha(root / "Fjord.pack") != pack:
        raise ValueError("The local player has a different pack")
    clips = {}
    (root / "thumbs").mkdir(exist_ok=True)
    for _, scene, view in takes():
        clip = witness.camera(root, scene, view, pack)
        (still,) = clip["stills"]
        poster = f"stills/{view.name}.webp"
        with Image.open(root / still["full"]) as image:
            image.convert("RGB").save(root / poster, quality=94, method=6)
        clips[view.name] = {
            "film": clip["movie"],
            "poster": poster,
            "still": still["full"],
            "frames": scene.frames,
            "peak": still["n"],
            "start": scene.start,
        }
    edition = {"players": builds, "pack": pack, "clips": clips}
    (root / "checks" / "span.json").write_text(json.dumps(edition, indent=2) + "\n")
    theatre.page(root, "span.html", "Full span.html", clips)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("output", type=Path)
    cli.add_argument("--pack", type=Path, required=True)
    cli.add_argument("--binary", type=Path)
    cli.add_argument("--windward", type=Path)
    cli.add_argument("--codec", choices=["libx264", "h264_nvenc"], default="libx264")
    cli.add_argument("--assemble", action="store_true")
    args = cli.parse_args()
    args.pack = args.pack.resolve(strict=True)
    args.output = args.output.resolve()
    if not args.assemble:
        if not (args.binary and args.windward):
            cli.error("Specify --binary and --windward for recording")
        binaries = {
            "original": args.windward.resolve(strict=True),
            "span": args.binary.resolve(strict=True),
        }
        if sha(binaries["original"]) == sha(binaries["span"]):
            cli.error("Use the Windward player and the current player")
        for name in ("logs", "films", "stills", "checks"):
            (args.output / name).mkdir(parents=True, exist_ok=True)
        args.engine = "native"
        for build, scene, view in takes():
            args.binary = binaries[build]
            capture.record(
                args, witness.Take(scene, view), view.fixed, None, section=scene.section
            )
            witness.confirm(args, scene, view)
    gallery(args.output, sha(args.pack))


if __name__ == "__main__":
    main()
