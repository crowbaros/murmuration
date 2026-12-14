import argparse
import hashlib
import io
import json
import re
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

from measure import sha

START = 4880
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


def record(binary, pack, path, flags):
    command = [
        binary,
        "record",
        "--pack",
        pack,
        "--size",
        f"{2 * WIDTH}x{2 * HEIGHT}",
        "--moment",
        str(START),
        "--seed",
        "9801",
        "--fps",
        "1",
        "--frames",
        str(SECONDS),
        *flags,
    ]
    files = []
    with subprocess.Popen(command, stdout=subprocess.PIPE) as player:
        try:
            for _ in range(SECONDS // LENGTH):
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


def load(root, pack):
    path = root / "clock"
    data = json.loads((path / "index.json").read_text())
    if data["pack"] != pack or data["start"] != START or data["seconds"] != SECONDS:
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
    return {**data, "columns": COLUMNS, "rows": ROWS, "width": WIDTH, "height": HEIGHT}


def capture(root, binary, pack):
    root.mkdir(parents=True, exist_ok=True)
    if (root / "clock").exists():
        raise FileExistsError("Use a new output directory for this clock")
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        path = Path(tmp) / "clock"
        path.mkdir()
        data = {
            "pack": sha(pack),
            "executable": sha(binary),
            "start": START,
            "seconds": SECONDS,
            "sheets": {},
        }
        for key, flags in MODES.items():
            print(key, flush=True)
            data["sheets"][key] = record(binary, pack, path, flags)
        (path / "index.json").write_text(json.dumps(data, indent=2) + "\n")
        load(Path(tmp), data["pack"])
        path.rename(root / "clock")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("output", type=Path)
    cli.add_argument("--binary", required=True, type=Path)
    cli.add_argument("--pack", required=True, type=Path)
    args = cli.parse_args()
    capture(args.output, args.binary, args.pack)
