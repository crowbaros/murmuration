"""Compare the time and memory for five views of the same held flight on Linux."""

import argparse
import csv
import select
import subprocess
import sys
from dataclasses import replace
from pathlib import Path
from time import monotonic

from builds import sha
from inlet import process_counters
from measure import resident, wayland

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "studio"))
from scene import Scene, command


def views(season):
    flight = Scene(light="Last light", weather="Changing", speed=25, season=season)
    finder = (flight.viewfinder(), "960x540")
    moving = (flight, "640x360")
    return (finder, moving, (replace(flight, fixed=True), "1920x1080"), moving, finder)


def ready(pipe, start, timeout=120):
    """Time through the end of the PNG and renderer teardown, before inspection."""
    buffer = bytearray()
    while True:
        remaining = start + timeout - monotonic()
        if remaining <= 0 or not select.select([pipe], [], [], remaining)[0]:
            raise TimeoutError("Timed out waiting for a preview")
        data = pipe.read1(4096)
        if not data:
            raise ValueError("Player stopped before the picture was ready")
        buffer.extend(data)
        if b"shot-ready" in buffer.split(b"\n")[:-1]:
            return round((monotonic() - start) * 1000, 3)
        if len(buffer) > 65536:
            raise ValueError("Unexpected volume of preview diagnostics")


def take(player, pack, season, offset, folder):
    folder.mkdir()
    choices = views(season)
    scene, size = choices[0]
    first = scene.still(folder / "0.png", offset, size=size)
    args = command(player, pack, [*first, "--hold-shot"])
    rows = []
    cpu = 0
    start = monotonic()
    with subprocess.Popen(
        args, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE
    ) as child:
        try:
            for index, (scene, size) in enumerate(choices):
                path = folder / f"{index}.png"
                if index:
                    request = scene.retake(path, size)
                    start = monotonic()
                    child.stdin.write(request)
                    child.stdin.flush()
                elapsed = ready(child.stderr, start)
                total, peak = process_counters(child.pid)
                rss = resident(child.pid)
                if not rss or not path.stat().st_size:
                    raise ValueError("Missing picture or memory sample")
                rows.append(
                    {
                        "view": index,
                        "size": size,
                        "camera": "fixed" if scene.fixed else "moving",
                        "ready_ms": elapsed,
                        "cpu_ms": round(1000 * (total - cpu), 3),
                        "waiting_kib": rss,
                        "peak_kib": peak,
                        "png_sha256": sha(path),
                    }
                )
                cpu = total
            child.stdin.close()
            if child.wait(timeout=10):
                raise ValueError("Player failed at the end of a preview")
        finally:
            wayland.stop(child)
    return rows


def compare(reference, candidate, pack, output, repeats):
    if repeats < 1:
        raise ValueError("Choose at least one repeat")
    names = {"reference": reference, "candidate": candidate}
    builds = {name: sha(path) for name, path in names.items()}
    content = sha(pack)
    output.mkdir()
    expected = {}
    with (output / "previews.csv").open("x", newline="") as log:
        writer = None
        for run in range(repeats):
            for i, (season, offset) in enumerate((("Original", 0), ("Winter", 19.5))):
                order = list(names)
                if (i + run) % 2:
                    order.reverse()
                for name in order:
                    label = f"{run + 1}-{season.lower()}-{name}"
                    print(label, flush=True)
                    rows = take(names[name], pack, season, offset, output / label)
                    for row in rows:
                        key = (season, row["size"], row["camera"])
                        if (
                            expected.setdefault(key, row["png_sha256"])
                            != row["png_sha256"]
                        ):
                            raise ValueError(
                                f"Picture changed at {label} view {row['view']}"
                            )
                        line = dict(
                            repeat=run + 1,
                            season=season,
                            offset_s=offset,
                            player=name,
                            **row,
                            player_sha256=builds[name],
                            pack_sha256=content,
                        )
                        if writer is None:
                            writer = csv.DictWriter(log, line, lineterminator="\n")
                            writer.writeheader()
                        writer.writerow(line)
                    log.flush()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("reference", "candidate", "pack", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()
    compare(**vars(args))
