import argparse
import json
import subprocess
from pathlib import Path

import cv2 as cv
import numpy as np

from shots import PAIR, PANELS, UHD

CASES = {
    "offset": (
        (1920, 1080),
        ((0, 0, 817, 1080), (817, 0, 1103, 523), (823, 529, 1097, 551)),
        "profile",
        3.1666666666666665,
    ),
    "uhd": (UHD, ((0, 0, 1920, 2160), (1920, 0, 1920, 2160)), "great", 9.6),
    "dual": (*PANELS["dual"], "awakening", 22.8),
    "triple": (*PANELS["triple"], "great", 9.6),
    "stacked": (*PANELS["stacked"], "passage", 10.36),
    "landscape-portrait": (*PANELS["mixed"], "gathering", 40),
    "eight": (
        (7680, 4320),
        (*PAIR, (0, 2160, 3840, 2160), (3840, 2160, 3840, 2160)),
        "encounter",
        34.3,
    ),
    "focus": (
        (5120, 1440),
        ((0, 0, 2543, 1440), (2543, 0, 2577, 1440)),
        "crosswind",
        58.35,
    ),
    "outliers": (
        (6144, 2560),
        ((0, 0, 3072, 2560), (3072, 0, 3072, 2560)),
        "alongside",
        12.17,
    ),
    "bezel": (*PANELS["bezel"], "great", 9.6),
}


def compare(whole, tiled, size, panels):
    width, height = size
    for image in (whole, tiled):
        if (
            image is None
            or image.shape != (height, width, 3)
            or image.dtype != np.uint8
        ):
            raise ValueError("Missing image or unexpected pixel format")
    diff = cv.absdiff(whole, tiled).max(axis=2)
    covered = np.zeros_like(diff, dtype=bool)
    edges = np.zeros_like(covered)
    for x, y, w, h in panels:
        if x < 0 or y < 0 or x + w > width or y + h > height or w < 8 or h < 8:
            raise ValueError("Invalid panel bounds")
        view = covered[y : y + h, x : x + w]
        if view.any():
            raise ValueError("Overlapping panels")
        view[:] = True
        edge = edges[y : y + h, x : x + w]
        if x > 0:
            edge[:, :8] = True
        if y > 0:
            edge[:8, :] = True
        if x + w < width:
            edge[:, -8:] = True
        if y + h < height:
            edge[-8:, :] = True
    if not edges.any():
        raise ValueError("Missing panel boundary")
    if tiled[~covered].any():
        raise AssertionError("A gap contains scene pixels")
    pixels, boundary = diff[covered], diff[edges]
    result = {
        "mean": float(pixels.mean()),
        "peak": int(pixels.max()),
        "over5": int(np.count_nonzero(pixels > 5)),
        "px": len(pixels),
        "edge": int(boundary.max()),
        "edge_avg": float(boundary.mean()),
        "edge_over5": int(np.count_nonzero(boundary > 5)),
        "edge_px": len(boundary),
    }
    if boundary.mean() >= 0.25 or result["edge_over5"] >= 0.001 * len(boundary):
        raise AssertionError(f"Panel seam diverges: {result}")
    if result["over5"] >= 0.001 * len(pixels):
        raise AssertionError(f"Tiled scene diverges: {result}")
    return result


def verify(args):
    results = {}
    for name, (size, panels, cue, at) in CASES.items():
        whole = args.output / f"{name}-whole.png"
        tiled = args.output / f"{name}.png"
        canvas = f"{size[0]}x{size[1]}"
        crops = ",".join(f"{w}x{h}+{x}+{y}" for x, y, w, h in panels)
        if not args.check_only:
            cmd = [
                args.binary.resolve(),
                "still",
                "--pack",
                args.pack,
                "--size",
                canvas,
                "--cue",
                cue,
                "--at",
                str(at),
            ]
            for path, extra in ((whole, []), (tiled, ["--panels", crops])):
                subprocess.run(
                    [*cmd, *extra, "--output", path], check=True, timeout=120
                )
        results[name] = {
            "size": canvas,
            "panels": crops,
            "cue": cue,
            "at": at,
            **compare(cv.imread(str(whole)), cv.imread(str(tiled)), size, panels),
        }
        print(name, results[name], flush=True)
    return results


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("output", type=Path)
    cli.add_argument("--binary", type=Path)
    cli.add_argument("--pack", type=Path)
    cli.add_argument("--check-only", action="store_true")
    args = cli.parse_args()
    cv.setNumThreads(2)
    if not args.check_only:
        if not args.binary or not args.pack:
            cli.error("Specify --binary and --pack")
        args.output.mkdir(parents=True)
    results = verify(args)
    if not args.check_only:
        (args.output / "results.json").write_text(json.dumps(results, indent=2) + "\n")
