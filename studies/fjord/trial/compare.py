import argparse
import importlib
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import cv2 as cv
import numpy as np

import unreal_player
import walls
from builds import sha
from godot_batch import run_batch
from measure import godot_command, wayland

reference = importlib.import_module("reference")


def captures(dest):
    for cue, moment, at in reference.SHOTS:
        for split in (False, True):
            name = reference.filename(cue, moment, split)
            shot = {
                "cue": cue or "",
                "at": at,
                "moment": moment,
                "png": str(dest / name),
            }
            if not cue:
                shot["portrait_area"] = list(reference.PORTRAIT)
            if split:
                shot["panels"] = [[0, 0, 817, 1080], [817, 0, 1103, 1080]]
            yield shot


def check(folder, engine="godot"):
    results = {}
    for shot in captures(folder / engine):
        path = Path(shot["png"])
        a = cv.imread(str(folder / path.name))
        b = cv.imread(str(path))
        if a is None or b is None or a.shape != b.shape or a.shape != (1080, 1920, 3):
            raise ValueError(f"Missing or incompatible images for {path.name}")
        d = cv.absdiff(a, b)
        count = int(np.sum(d.max(axis=2) > 12))
        mean = float(d.mean())
        results[path.stem] = {
            "mean": mean,
            "peak": int(d.max()),
            "pixels_over_12": count,
        }
        if mean >= 0.6 or count >= 0.01 * d.shape[0] * d.shape[1]:
            raise AssertionError(f"{path.name} diverges between engines")
    (folder / f"{engine}-metrics.json").write_text(json.dumps(results, indent=2) + "\n")
    worst = max(results, key=lambda n: results[n]["mean"])
    print(engine, "highest mean RGB difference", worst, results[worst]["mean"])


def check_panels(folder, engine):
    pictures = folder if engine == "native" else folder / engine
    results = {}
    for shot in captures(pictures):
        if "panels" not in shot:
            continue
        tiled = Path(shot["png"])
        whole = tiled.with_name(tiled.name.removeprefix("pair-"))
        try:
            results[whole.stem] = walls.compare(
                cv.imread(str(whole)),
                cv.imread(str(tiled)),
                (1920, 1080),
                shot["panels"],
            )
        except (AssertionError, ValueError) as error:
            raise AssertionError(f"{engine} {whole.name}: {error}") from error
    (folder / f"{engine}-panels.json").write_text(json.dumps(results, indent=2) + "\n")
    print(
        engine,
        "highest channel difference at the join",
        max(r["edge"] for r in results.values()),
    )


def capture(args):
    reference.verify(args)
    dest = args.output / "godot"
    dest.mkdir()
    jobs = args.output / "captures.json"
    shots = list(captures(dest))
    jobs.write_text(json.dumps(shots, indent=2) + "\n")
    command = godot_command(args.godot, args.pack, jobs, manual_draw=True)
    with (
        tempfile.TemporaryDirectory() as tmp,
        wayland.desktop(Path(tmp), args.output) as env,
        (args.output / "runtime.log").open("w") as log,
    ):
        run_batch(command, stdout=log, env=env, count=len(shots), timeout=240)
    if args.unreal:
        dest = args.output / "unreal"
        dest.mkdir()
        jobs = args.output / "unreal.json"
        shots = list(captures(dest))
        jobs.write_text(json.dumps(shots, indent=2) + "\n")
        runtime = dest / "runtime.log"
        with (
            tempfile.TemporaryDirectory() as tmp,
            wayland.desktop(Path(tmp), dest) as env,
            runtime.open("w") as log,
        ):
            subprocess.run(
                unreal_player.capture(args.unreal, args.pack, jobs),
                stdout=log,
                stderr=log,
                env=unreal_player.environment(env),
                check=True,
                timeout=240,
            )
        unreal_player.verify(runtime.read_text(), sha(args.pack), [1] * len(shots))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("output", type=Path)
    for option in ("binary", "pack", "scene"):
        cli.add_argument("--" + option, type=Path)
    cli.add_argument("--godot", type=Path, default=shutil.which("godot"))
    cli.add_argument("--check-only", action="store_true")
    cli.add_argument("--unreal", type=lambda value: Path(value).resolve())
    args = cli.parse_args()
    args.output = args.output.resolve()
    cv.setNumThreads(2)
    if not args.check_only:
        if not all((args.binary, args.pack, args.scene, args.godot)):
            cli.error("Specify --binary, --pack, --scene and --godot")
        args.output.mkdir(parents=True)
        args.pack = args.pack.resolve()
        capture(args)
    check_panels(args.output, "native")
    check(args.output)
    check_panels(args.output, "godot")
    if args.unreal or (args.output / "unreal").is_dir():
        check(args.output, "unreal")
        check_panels(args.output, "unreal")
