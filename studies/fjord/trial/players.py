import argparse
import json
import os
import shutil
import subprocess
from pathlib import Path

from builds import GODOT, player_builds

HERE = Path(__file__).resolve().parent


def sources():
    for pattern in (
        "*.gd",
        "*.tscn",
        "project.godot",
        "*.gdextension",
        "runtime/*.spv",
        "runtime/layout.json",
        "runtime/libfjord_godot.so",
        ".godot/extension_list.cfg",
    ):
        paths = sorted(GODOT.glob(pattern))
        if not paths:
            raise ValueError("Build the Godot project before preparing launchers")
        yield from paths


def prepare(args):
    players = {"Native": args.binary, "Godot": args.godot}
    if args.unreal:
        players["Unreal"] = args.unreal
    for name, path in players.items():
        if not path.is_file() or not os.access(path, os.X_OK):
            raise ValueError(f"Expected an executable for {name}")
    stamps = player_builds(args)
    inputs = list(sources())
    names = subprocess.check_output(
        [
            "node",
            "--input-type=module",
            "-e",
            "import {cues} from './transport.mjs'; console.log(Object.values(cues).join(' '))",
        ],
        cwd=HERE.parents[2] / "worlds/fjord/source/river",
        text=True,
    )
    stage = args.output / ".players"
    args.output.mkdir(parents=True)
    stage.mkdir()
    for p in inputs:
        target = stage / "scene" / p.relative_to(GODOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(p, target)
    shutil.copyfile(args.pack, stage / "Fjord.pack")
    shutil.copy2(args.binary, stage / "fjord")
    shutil.copyfile(HERE / "unreal_player.py", stage / "unreal_player.py")
    shutil.copyfile(HERE / "play.py", stage / "play.py")
    (stage / "play.py").chmod(0o755)
    (stage / "godot").symlink_to(args.godot.resolve())
    if args.unreal:
        (stage / "FjordTrial").symlink_to(args.unreal.resolve())
    (stage / "cues.txt").write_text(names)
    (stage / "builds.json").write_text(json.dumps(stamps, indent=2) + "\n")
    for name in players:
        (args.output / name).symlink_to(".players/play.py")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for key in ("binary", "pack", "godot", "output"):
        parser.add_argument(key, type=Path)
    parser.add_argument("--unreal", type=Path)
    prepare(parser.parse_args())
