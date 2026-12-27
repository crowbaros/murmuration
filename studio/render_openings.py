"""Rebuild the illustrated opening collection in an empty review directory."""

import argparse
import hashlib
import subprocess
from pathlib import Path

from openings import ARTWORK
from scene import Scene


def write_scene(native, item, folder):
    """Keep the same replay check for review folders and gallery artwork."""
    path = folder / f"{item.name}.json"
    data = subprocess.check_output([*native, *item.scene.opening()], timeout=30)
    with path.open("xb") as out:
        out.write(data)
    if (
        Scene.from_opening(data) != item.scene
        or subprocess.check_output([*native, "scene", "--replay", path], timeout=30) != data
    ):
        raise ValueError(f"The player changed the opening for {item.title}")
    return path


def render(player, pack, folder):
    folder.mkdir(mode=0o700)
    native = [player.absolute(), "--pack", pack.absolute()]
    sums = []
    for item in ARTWORK:
        path = write_scene(native, item, folder)
        still = path.with_suffix(".png")
        subprocess.run(
            [
                *native,
                "still",
                "--replay",
                path,
                "--size",
                "1920x1080",
                "--from-launch",
                "--at",
                str(item.second),
                "--output",
                still,
            ],
            check=True,
        )
        picture = folder / item.picture.name
        subprocess.run(
            [
                "magick",
                still,
                "-filter",
                "Lanczos",
                "-resize",
                "960x540",
                "-sampling-factor",
                "4:4:4",
                "-strip",
                "-quality",
                "91",
                picture,
            ],
            check=True,
        )
        digest = hashlib.sha256(picture.read_bytes()).hexdigest()
        sums.append(f"{digest}  {picture.name}\n")
        print(f"{item.title} · {item.second:g} s · {digest}")
    (folder / "SHA256SUMS").write_text("".join(sums))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("player", type=Path)
    parser.add_argument("pack", type=Path)
    parser.add_argument("output", type=Path, help="new directory for the pictures and scenes")
    args = parser.parse_args()
    render(args.player, args.pack, args.output)
