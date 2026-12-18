"""Record and summarise offscreen 4K Fjord frames on the native Vulkan player."""

import argparse
import csv
import lzma
import math
import re
import subprocess
from pathlib import Path

from inlet_report import QUANTILES, table
from report import distribution, rows

FRAMES = 720
COLUMNS = [
    "frame",
    "world_s",
    "elapsed_ms",
    "interval_ms",
    "work_ms",
    "plan_ms",
    "submit_ms",
    "gpu_ms",
    "paths",
    "draws",
    "buffer_w",
    "buffer_h",
    "detail",
]
SHOTS = {
    **{
        f"bank-{n}": (n, 383600, "--natural --moment 383600 --weather fair")
        for n in (0, 1024, 2048, 4096, 8192)
    },
    "great": (2048, 694.6, "--cue great --at 3.6"),
    "eclipse": (2048, 7635.6, "--cue eclipse --at 3.6"),
    "passage": (2048, 694.6, "--cue passage --at 3.6"),
    "witness": (2048, 719, "--cue encounter --at 28"),
    "gathering": (2048, 617, "--cue gathering --at 27"),
    "stillness": (2048, 694.6, "--cue still --at 3.6"),
    "opening": (2048, 165900, "--moment 165900"),
}


def capture(destination, binary, pack):
    destination.mkdir(parents=True)
    for case, (birds, _, flags) in SHOTS.items():
        args = (
            f"--uncapped --fps 60 --warmup 120 --frames {FRAMES} "
            f"--size 3840x2160 --seed 9801 --flock {birds} {flags}"
        )
        with (
            (destination / f"{case}.csv").open("xb") as timings,
            (destination / f"{case}.log").open("xb") as log,
        ):
            subprocess.run(
                [binary, "bench", "--pack", pack, *args.split()],
                stdout=timings,
                stderr=log,
                check=True,
            )


def combine(source):
    for case, (_, start, _) in SHOTS.items():
        log = (source / f"{case}.log").read_text()
        launch = re.search(
            r"backend=Vulkan loaded_ms=([\d.]+) samples=4 canvas=3840x2160 "
            r"views=1 fps=0 seed=9801 start=([\d.]+)",
            log,
        )
        if not launch or float(launch[2]) != start or " frames=120\n" not in log:
            raise ValueError(f"Unexpected run settings for {case}")
        for row in rows(source / f"{case}.csv"):
            yield {"case": case, "loaded_ms": launch[1], **row}


def summarize(case, records, frames=FRAMES):
    birds, start, _ = SHOTS[case]
    if len(records) != frames:
        raise ValueError(f"Incomplete run for {case}")
    loaded = float(records[0]["loaded_ms"])
    if not math.isfinite(loaded) or loaded <= 0:
        raise ValueError(f"Invalid load time for {case}")
    spans = {k: [] for k in ("cpu", "gpu", "work")}
    elapsed = 0
    paths = []
    for n, row in enumerate(records):
        current = float(row["elapsed_ms"])
        interval = float(row["interval_ms"])
        if (
            int(row["frame"]) != n
            or int(row["paths"]) < 0
            or int(row["draws"]) <= 0
            or not math.isfinite(current)
            or float(row["loaded_ms"]) != loaded
            or not math.isclose(
                float(row["world_s"]), start + n / 60, rel_tol=0, abs_tol=1e-6
            )
            or not math.isclose(current - elapsed, interval, rel_tol=0, abs_tol=0.002)
            or interval <= 0
            or (row["buffer_w"], row["buffer_h"], row["detail"])
            != ("3840", "2160", "Full")
        ):
            raise ValueError(f"Inconsistent {case} frame {n}")
        elapsed = current
        paths.append(int(row["paths"]))
        plan, submit, gpu, work = (
            float(row[k + "_ms"]) for k in ("plan", "submit", "gpu", "work")
        )
        if not all(math.isfinite(x) and x >= 0 for x in (plan, submit, gpu, work)):
            raise ValueError(f"Invalid {case} timing at frame {n}")
        spans["cpu"].append(plan + submit)
        spans["gpu"].append(gpu)
        spans["work"].append(work)
    result = {
        "case": case,
        "steering": birds,
        "frames": frames,
        "start_s": start,
        "loaded_ms": loaded,
        "min_paths": min(paths),
        "max_paths": max(paths),
        "fps": round(1000 * frames / elapsed, 3),
        "work_over_60hz": sum(ms > 1000 / 60 for ms in spans["work"]),
    }
    for name, values in spans.items():
        spread = distribution(values)
        for q in QUANTILES:
            result[f"{name}_{q}_ms"] = spread[q]
    return result


def report(source, output, archive=False):
    groups = {name: [] for name in SHOTS}
    if archive:
        data = list(combine(source))
    else:
        with lzma.open(source, "rt", newline="") as f:
            data = list(csv.DictReader(f))
    for row in data:
        groups[row["case"]].append(row)
    summary = [summarize(name, items) for name, items in groups.items()]
    output.mkdir(parents=True)
    table(output / "uncapped.csv", summary)
    if archive:
        with lzma.open(output / "frames.csv.xz", "xt", newline="") as f:
            writer = csv.DictWriter(
                f, ["case", "loaded_ms", *COLUMNS], lineterminator="\n"
            )
            writer.writeheader()
            writer.writerows(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--capture", nargs=2, metavar=("PLAYER", "PACK"), type=Path)
    parser.add_argument("--archive", action="store_true")
    args = parser.parse_args()
    if args.capture:
        capture(args.source, *args.capture)
    report(args.source, args.output, archive=args.archive or bool(args.capture))
