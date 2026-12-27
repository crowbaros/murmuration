"""Check the two measured panoramas against a continuous flight and a whole film."""

import argparse
import csv
import json
import math
import subprocess
from pathlib import Path

import numpy as np

COUNT = 480
LEAD = 540
PANELS = ["--panels", "1440x810+0+120,600x960+1500+0"]
CUT = ["--at", "18", "--from-launch", "--frames", str(COUNT)]


def tracks(command, start, length):
    data = subprocess.check_output(command, timeout=240)
    result = []
    for frame, row in enumerate(data.splitlines()):
        scene = json.loads(row)
        if (
            scene["frame"] != frame
            or abs(scene["time"] - 383600 - (start + frame) / 30) > 1e-6
        ):
            raise ValueError("Flight clock changed")
        (bank,) = [b for b in scene["bands"] if b["kind"] == 9]
        if bank["count"] != 2048 or bank["seed"][0] != 9801:
            raise ValueError("Unexpected flock")
        samples = {i: (x, y, tag) for i, _, _, _, x, y, tag in bank["samples"]}
        if len(samples) != 12:
            raise ValueError("Missing bird")
        result.append(samples)
    if len(result) != length:
        raise ValueError("Incomplete track")
    return result


def region(x, y):
    if 0 <= x < 480 and 40 <= y < 310:
        return "L"
    if 500 <= x < 700 and 0 <= y < 320:
        return "R"
    if 480 <= x < 500 and 40 <= y < 310:
        return "-"
    return None


def follow(command, camera):
    cut = tracks(command + CUT, LEAD, COUNT)
    continuous = tracks(command + ["--frames", "1080"], 0, 1080)
    if cut != continuous[LEAD : LEAD + COUNT]:
        raise ValueError("Cut changed a sampled bird")
    with Path(__file__).with_name("crossing.csv").open() as source:
        rows = [r for r in csv.DictReader(source) if r["camera"] == camera]
    for to, start in [("R", "L"), ("L", "R")]:
        steps = [r for r in rows if r["to"] == to]
        first, last = (int(steps[i]["frame"]) for i in (0, -1))
        if len(steps) != last - first + 1 or len(steps) < 3:
            raise ValueError("Incomplete crossing")
        for i, row in enumerate(steps, first):
            bird = int(row["bird"])
            u, v, tag = cut[i][bird]
            x, y = 700 * u, 320 * v
            expected = start if i == first else to if i == last else "-"
            if (
                bird != 1197
                or tag != cut[0][bird][2]
                or int(row["frame"]) != i
                or not region(x, y) == row["region"] == expected
                or not math.isclose(x, float(row["x_mm"]), abs_tol=0.0000051)
                or not math.isclose(y, float(row["y_mm"]), abs_tol=0.0000051)
            ):
                raise ValueError(f"Crossing changed at frame {i}")
        print(camera, start, "to", to, first, last, "gap", len(steps) - 2)


def compare(command, camera):
    lit = np.zeros((960, 2100), dtype=bool)
    lit[120:930, :1440] = True
    lit[:, 1500:] = True
    hist = np.zeros(256, dtype=np.int64)
    a = np.empty((960, 2100, 4), dtype=np.uint8)
    b = np.empty_like(a)
    with (
        subprocess.Popen(command + PANELS, stdout=subprocess.PIPE) as tiles,
        subprocess.Popen(command, stdout=subprocess.PIPE) as whole,
    ):
        try:
            for i in range(COUNT):
                if (
                    tiles.stdout.readinto(a) != a.nbytes
                    or whole.stdout.readinto(b) != b.nbytes
                ):
                    raise ValueError(f"Short film at frame {i}")
                if a[~lit, :3].any():
                    raise ValueError(f"Lit gap at frame {i}")
                different = lit & (
                    a.view(np.uint32)[:, :, 0] != b.view(np.uint32)[:, :, 0]
                )
                if different.any():
                    rgb = np.subtract(
                        a[different, :3], b[different, :3], dtype=np.int16
                    )
                    hist += np.bincount(np.abs(rgb).max(axis=1), minlength=256)
            for player in (tiles, whole):
                if player.stdout.read(1) or player.wait(timeout=20):
                    raise ValueError("Unexpected recording output")
        finally:
            for player in (tiles, whole):
                if player.poll() is None:
                    player.kill()
    print(
        camera, COUNT * int(lit.sum()), "lit pixels", int(hist[1:].sum()), "different"
    )
    print(
        "Maximum RGB difference per pixel",
        {i: int(n) for i, n in enumerate(hist) if i and n},
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("player", type=Path)
    parser.add_argument("pack", type=Path)
    parser.add_argument("--tracks-only", action="store_true")
    args = parser.parse_args()
    for name in ("moving", "shore"):
        flags = [
            "--pack",
            args.pack,
            "--moment",
            "383600",
            "--weather",
            "clearing",
            "--flock",
            "2048",
            "--seed",
            "9801",
            "--natural",
            "--fps",
            "30",
            "--size",
            "2100x960",
            "--portrait-area",
            "1440x810+0+120",
        ]
        if name == "shore":
            flags.extend(["--locked", "--framing", "150,40,62"])
        follow([args.player.resolve(), "track", *flags, *PANELS], name)
        if not args.tracks_only:
            compare([args.player.resolve(), "record", *flags, *CUT], name)
