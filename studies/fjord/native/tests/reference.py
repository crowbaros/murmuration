import argparse
import importlib
import json
import subprocess
import sys
from pathlib import Path

import cv2 as cv
import numpy as np

SHOTS = [
    ("great", 691, 9.6),
    ("awakening", 1083, 22.8),
    ("encounter", 691, 34.3),
    ("gathering", 590, 41),
    ("landing", 1275, 21.7),
    ("lookout", 387108, 5.65),
    ("profile", 387108, 3.1666666666666665),
    ("crosswind", 1200, 58.35),
    ("treeline", 1186, 24.82),
    ("divide", 990, 75.5),
    ("falls", 1080, 116.83),
    ("narrows", 1040, 116.31),
    ("cove", 28940, 46.48),
    ("eclipse", 7632, 10),
    ("passage", 691, 8),
]


def render(args, cue, moment, at, split):
    file = args.output / (("pair-" if split else "") + cue + ".png")
    invoke = [
        args.binary.resolve(),
        "still",
        "--pack",
        args.pack,
        "--cue",
        cue,
        "--moment",
        str(moment),
        "--at",
        str(at),
        "--size",
        "1920x1080",
        "--output",
        file,
    ]
    if split:
        invoke.extend(["--panels", "817x1080+0+0,1103x1080+817+0"])
    subprocess.run(invoke, check=True, timeout=90)
    return cv.imread(str(file))


def verify(args):
    cv.setNumThreads(2)
    sys.path.insert(0, str(args.scene.resolve() / "source/river"))
    camera = importlib.import_module("scope").Scope(1920, 1080)
    args.output.mkdir(parents=True, exist_ok=True)
    results = {}
    try:
        for cue, moment, at in SHOTS:
            frame = camera.fetch(at, moment, cue, 9801)
            camera.paint(frame)
            reference = camera.read()
            assert cv.imwrite(str(args.output / f"reference-{cue}.png"), reference)
            single = render(args, cue, moment, at, False)
            pair = render(args, cue, moment, at, True)
            delta = cv.absdiff(reference, single)
            seams = cv.absdiff(single, pair).max(axis=2)
            error = float(delta.mean())
            fraction = float(np.mean(delta.max(axis=2) > 12))
            edge = seams[:, 809:825]
            results[cue] = {
                "mean": error,
                "over_12": fraction,
                "seam_mean": float(edge.mean()),
                "seam_peak": int(edge.max()),
                "pair_over_5": float(np.mean(seams > 5)),
            }
            print(cue, results[cue], flush=True)
            assert error < 0.6 and fraction < 0.01, cue
            assert edge.mean() < 0.25 and np.mean(seams > 5) < 0.001, cue
    finally:
        camera.close()
    (args.output / "reference.json").write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("binary", "pack", "scene", "output"):
        parser.add_argument(name, type=Path)
    verify(parser.parse_args())
