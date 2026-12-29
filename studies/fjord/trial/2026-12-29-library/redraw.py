"""Re-render the complete short shots where encoded pictures differed between kits."""

import argparse
import csv
import subprocess
import sys
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from replay_pixels import COLUMNS, blocks

SIZE = 1920, 1080
STRIDE = SIZE[0] * SIZE[1] * 4
FPS = 30
SHOTS = (
    "cove-shore",
    "runoff-moving",
    "sunlit-point-moving",
    "sunlit-point-shore",
    "02-narrows-moving",
    "passage-soft-shore",
)


def draw(kit, cut, dest):
    player = kit / "Studio" / "player"
    title = kit / cut["programme"]
    scene = title / "scenes" / (cut["shot"] + ".json")
    args = [
        player / "fjord",
        "--pack",
        player / "Fjord.pack",
        "record",
        "--replay",
        scene,
        "--size",
        "1920x1080",
        "--from-launch",
        "--at",
        str(int(cut["launch"]) / FPS),
        "--fps",
        str(FPS),
        "--frames",
        cut["frames"],
    ]
    with dest.open("xb") as stream:
        subprocess.run(args, stdout=stream, check=True)
    if dest.stat().st_size != int(cut["frames"]) * STRIDE:
        raise ValueError("Incomplete recording")
    with (
        Image.open(title / "pictures" / (cut["shot"] + ".png")) as still,
        dest.open("rb") as source,
    ):
        source.seek(STRIDE * (int(cut["picture"]) - int(cut["start"])))
        raw = Image.frombytes("RGBA", SIZE, source.read(STRIDE)).convert("RGB")
        return int(still.convert("RGB").tobytes() == raw.tobytes())


def run(before, after, output):
    with (HERE / "edits.csv").open() as source:
        cuts = {r["shot"]: r for r in csv.DictReader(source) if r["shot"] in SHOTS}
    output.mkdir()
    with (output / "redraw.csv").open("x", newline="") as table:
        writer = csv.writer(table, lineterminator="\n")
        writer.writerow((*COLUMNS, "earlier_png_match", "revised_png_match"))
        for name in SHOTS:
            cut = cuts[name]
            directory = output / name
            directory.mkdir()
            paths = [directory / "earlier.rgba", directory / "revised.rgba"]
            pics = []
            for kit, dest in zip((before, after), paths, strict=True):
                pics.append(draw(kit, cut, dest))
            shape = (*SIZE, FPS, int(cut["frames"]) // FPS, FPS)
            with paths[0].open("rb") as a, paths[1].open("rb") as b:
                rows = list(blocks((a, b), name, shape))
            for row in rows:
                writer.writerow((*row, *pics))
            table.flush()
            print(
                name,
                sum(r[7] for r in rows),
                "changed frames,",
                sum(r[8] for r in rows),
                "pixels, peak",
                max(r[9] for r in rows),
                "PNG matches",
                pics,
                flush=True,
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("earlier", type=Path)
    parser.add_argument("revised", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.earlier, args.revised, args.output)
