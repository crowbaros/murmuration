import argparse
import hashlib
import io
import json
import re
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

from measure import sha

START = 4880
VISITS = {"first": START, "day": START + 86400, "week": START + 7 * 86400}
SECONDS = 1200
WIDTH, HEIGHT = 768, 432
COLUMNS, ROWS = 5, 3
LENGTH = COLUMNS * ROWS
SIZE = (COLUMNS * WIDTH, ROWS * HEIGHT)
MODES = {
    "open": [],
    "quiet": ["--natural"],
    "shore": ["--locked"],
    "still": ["--locked", "--natural"],
}


def sheet(stream):
    strip = Image.new("RGB", SIZE)
    size = 2 * WIDTH, 2 * HEIGHT
    for n in range(LENGTH):
        frame = stream.read(size[0] * size[1] * 4)
        if len(frame) != size[0] * size[1] * 4:
            raise ValueError("Truncated clock preview")
        image = Image.frombytes("RGBA", size, frame).convert("RGB")
        tile = image.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
        strip.paste(tile, (n % COLUMNS * WIDTH, n // COLUMNS * HEIGHT))
    encoded = io.BytesIO()
    strip.save(encoded, "WEBP", quality=88, method=3)
    return encoded.getvalue()


def record(binary, pack, path, flags, start, seconds):
    command = [
        binary,
        "record",
        "--pack",
        pack,
        "--size",
        f"{2 * WIDTH}x{2 * HEIGHT}",
        "--moment",
        str(start),
        "--seed",
        "9801",
        "--fps",
        "1",
        "--frames",
        str(seconds),
        *flags,
    ]
    files = []
    with subprocess.Popen(command, stdout=subprocess.PIPE) as player:
        try:
            for _ in range(seconds // LENGTH):
                data = sheet(player.stdout)
                digest = hashlib.sha256(data).hexdigest()
                target = path / (digest + ".webp")
                if not target.exists():
                    target.write_bytes(data)
                files.append(digest)
            if player.stdout.read(1) or player.wait(timeout=30):
                raise RuntimeError("Unexpected clock recording")
        finally:
            if player.poll() is None:
                player.kill()
    return files


def read_visit(path, pack, start):
    data = json.loads((path / "index.json").read_text())
    if data["pack"] != pack or data["start"] != start or data["seconds"] != SECONDS:
        raise ValueError("Clock and films differ")
    sets = data["sheets"]
    if sets.keys() != MODES.keys() or any(
        len(s) * LENGTH != SECONDS for s in sets.values()
    ):
        raise ValueError("Incomplete clock")
    for digest in {key for group in sets.values() for key in group}:
        if not re.fullmatch(r"[a-f0-9]{64}", digest):
            raise ValueError("Invalid clock sheet name")
        file = path / (digest + ".webp")
        if sha(file) != digest:
            raise ValueError("Damaged clock sheet")
        with Image.open(file) as img:
            if img.format != "WEBP" or img.size != SIZE:
                raise ValueError("Wrong clock sheet size")
            img.load()
    return data


def load(root, pack):
    path = root / "clock"
    data = read_visit(path, pack, START)
    returns = {
        name: read_visit(path / name, pack, start)
        for name, start in VISITS.items()
        if name != "first" and (path / name).exists()
    }
    return {
        **data,
        "returns": returns,
        "columns": COLUMNS,
        "rows": ROWS,
        "width": WIDTH,
        "height": HEIGHT,
    }


def capture(root, binary, pack, visit="first"):
    root.mkdir(parents=True, exist_ok=True)
    target = root / "clock"
    digest = sha(pack)
    start = VISITS[visit]
    if visit != "first":
        read_visit(target, digest, START)
        target /= visit
    if target.exists():
        raise FileExistsError("This visit is already recorded")
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        path = Path(tmp) / "clock"
        path.mkdir()
        data = {
            "pack": digest,
            "executable": sha(binary),
            "start": start,
            "seconds": SECONDS,
            "sheets": {},
        }
        for key, flags in MODES.items():
            print(visit, key, flush=True)
            data["sheets"][key] = record(binary, pack, path, flags, start, SECONDS)
        (path / "index.json").write_text(json.dumps(data, indent=2) + "\n")
        read_visit(path, digest, start)
        path.rename(target)


def preview_error(reference, joined):
    def pixels(path):
        with Image.open(path) as image:
            if image.size != SIZE:
                raise ValueError("Mismatched clock sheet dimensions")
            data = np.asarray(image.convert("RGB"), dtype=np.int16)
        return data.reshape(ROWS, HEIGHT, COLUMNS, WIDTH, 3)

    delta = np.abs(pixels(reference) - pixels(joined))
    mean = delta.mean(axis=(1, 3, 4))
    outside = (delta.max(axis=4) > 12).mean(axis=(1, 3))
    return float(mean.max()), int(delta.max()), float(outside.max())


def verify(root, binary, pack, visit):
    start = VISITS[visit]
    path = root / "clock"
    if visit != "first":
        path /= visit
    data = read_visit(path, sha(pack), start)
    checks = []
    with tempfile.TemporaryDirectory() as tmp:
        for key, flags in MODES.items():
            for second in (975, 75, 1185, 600):
                moment = start + second
                (digest,) = record(binary, pack, Path(tmp), flags, moment, LENGTH)
                expected = data["sheets"][key][second // LENGTH]
                mean, peak, outside = 0.0, 0, 0.0
                if digest != expected:
                    mean, peak, outside = preview_error(
                        path / (expected + ".webp"), Path(tmp) / (digest + ".webp")
                    )
                if mean >= 1 or outside >= 0.001:
                    raise ValueError(
                        f"{visit} {key} differs at world second {moment}, mean {mean}, fraction over 12 {outside}"
                    )
                checks.append(
                    {
                        "visit": visit,
                        "mode": key,
                        "world_s": moment,
                        "frames": LENGTH,
                        "same_bytes": digest == expected,
                        "worst_mean": mean,
                        "peak": peak,
                        "worst_fraction_over_12": outside,
                    }
                )
    return checks


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("output", type=Path)
    cli.add_argument("--binary", required=True, type=Path)
    cli.add_argument("--pack", required=True, type=Path)
    cli.add_argument("--visit", choices=list(VISITS), default="first")
    cli.add_argument(
        "--verify",
        action="store_true",
        help="Check direct returns against the recorded visit",
    )
    args = cli.parse_args()
    if args.verify:
        checks = verify(args.output, args.binary, args.pack, args.visit)
        print(json.dumps(checks, indent=2))
    else:
        capture(args.output, args.binary, args.pack, args.visit)
