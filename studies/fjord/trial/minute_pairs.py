import argparse
import csv
import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image

from builds import sha


def ranges(pairs):
    spans = []
    for start in sorted({i for pair in pairs for i in pair}):
        if spans and spans[-1][1] >= start:
            spans[-1] = (spans[-1][0], start + 61)
        else:
            spans.append((start, start + 61))
    return spans


def sample(args, case, start, end):
    width, height = case["width"], case["height"]
    reduced = width // 10, height // 10
    request = [
        args.binary,
        "record",
        "--pack",
        args.pack,
        "--size",
        f"{width}x{height}",
        "--moment",
        str(start),
        "--seed",
        "9801",
        "--fps",
        "1",
        "--frames",
        str(end - start),
        *["--" + flag for flag in ("natural", "locked") if case["options"].get(flag)],
    ]
    pictures = {}
    with subprocess.Popen(request, stdout=subprocess.PIPE) as player:
        try:
            for second in range(start, end):
                data = player.stdout.read(width * height * 4)
                if len(data) != width * height * 4:
                    raise ValueError("Missing full-size picture")
                frame = Image.frombytes("RGBA", (width, height), data)
                pixels = frame.convert("RGB").resize(reduced, Image.Resampling.BOX)
                pictures[second] = (hashlib.sha256(data).digest(), np.asarray(pixels))
            if player.stdout.read(1) or player.wait(timeout=30):
                raise ValueError("Unexpected end of recording")
        finally:
            if player.poll() is None:
                player.kill()
    return pictures


def compare(pictures, first, second):
    if second - first < 60:
        raise ValueError("The two minutes must be separate")

    def window(start):
        stamps, views = zip(*(pictures[start + i] for i in range(61)), strict=True)
        return stamps, np.array(views, dtype=np.float32)

    left, a = window(first)
    right, b = window(second)
    delta = a - b
    change = np.diff(delta, axis=0)
    return {
        "first_s": first,
        "second_s": second,
        "identical_frames": sum(
            x == y for x, y in zip(left[1:], right[1:], strict=True)
        ),
        "identical_changes": int(np.count_nonzero(~change.any(axis=(1, 2, 3)))),
        "picture_rmse": round(
            float(np.sqrt(np.mean(delta[1:] ** 2, dtype=np.float64))), 7
        ),
        "change_rmse": round(float(np.sqrt(np.mean(change**2, dtype=np.float64))), 7),
    }


def inspect(args, case):
    pairs = case["together"]["examples"]
    if not pairs:
        raise ValueError("This view has no matching minutes to compare")
    pictures = {}
    for start, end in ranges(pairs):
        pictures.update(sample(args, case, start, end))
    rows = []
    for first, second in pairs:
        item = compare(pictures, first, second)
        print(args.view, item)
        rows.append({"view": args.view, **item})
        sheet = np.concatenate(
            [
                np.concatenate([pictures[t + i][1] for i in (1, 30, 60)], axis=1)
                for t in (first, second)
            ]
        )
        Image.fromarray(sheet).save(args.output / f"{first}-{second}.png")
    with (args.output / "pairs.csv").open("x", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    identities = {
        "executable": sha(args.binary),
        "pack": sha(args.pack),
        "survey": sha(args.survey),
        "frames": len(pictures),
    }
    (args.output / "identity.json").write_text(json.dumps(identities, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("binary", "pack", "survey", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--view", default="portrait")
    args = parser.parse_args()
    results = json.loads(args.survey.read_text())["results"]
    if args.view not in results:
        parser.error("Choose a view in the minute survey")
    args.output.mkdir(parents=True)
    inspect(args, results[args.view])
