import argparse
import csv
import json
import subprocess
from pathlib import Path

from builds import sha
from report import summarize
from shots import Shot

SHOTS = (
    Shot("pass", "", 91280, 984.5, warmup=120),
    Shot("shore", "", 91280, 984.5, locked=True, warmup=120),
    Shot("bank", "gathering", 590, 38, warmup=120),
)
LOOKOUT = tuple(
    Shot(
        name,
        "profile" if name == "detail" else "lookout",
        387108,
        0,
        size=(3840, 1600),
        locked=name == "fixed",
        frames=720,
        warmup=120,
    )
    for name in ("moving", "fixed", "detail")
)
PAIRS = 6


def order():
    for pair in range(PAIRS):
        names = ("trial", "feathered")
        for name in reversed(names) if pair % 2 else names:
            yield pair + 1, name


def check(shot, row, expected):
    if row["gpu_samples"] != shot.frames:
        raise ValueError("Expected one GPU timestamp pair per frame")
    if row["buffers"] != [shot.size] or row["detail"] != [
        {"frame": 0, "detail": "Full"}
    ]:
        raise ValueError("The view must stay at native resolution and full detail")
    if expected is not None and row["sequence"] != expected:
        raise ValueError("The two players did not draw the same flight")
    return row["sequence"]


def compare(folder, builds, shots=SHOTS):
    for shot in shots:
        expected = None
        for pair, name in order():
            binary, pack = builds[name]
            take = folder / f"{shot.name}-{pair}-{name}"
            take.mkdir()
            with (
                (take / "frames.csv").open("x") as frames,
                (take / "runtime.log").open("x") as log,
            ):
                subprocess.run(
                    [binary, "bench", "--pack", pack, *shot.native()],
                    check=True,
                    stdout=frames,
                    stderr=log,
                    timeout=120,
                )
            meta = {"shot": shot.request(), "observed_start_s": None, "wall_s": None}
            row = summarize(take, meta, None)
            expected = check(shot, row, expected)
            print(take.name, row["gpu_ms"]["median"], row["work_ms"]["p99"], flush=True)
            yield {
                "shot": shot.name,
                "pair": pair,
                "art": name,
                "frames": shot.frames,
                "warmup": shot.warmup,
                "intervals": row["intervals"],
                "paths_min": row["paths"][0],
                "paths_max": row["paths"][1],
                "over_budget": row["over_budget"],
                "over_125": row["over_125"],
                **{
                    f"{p}_{key}": t
                    for key in ("gpu_ms", "work_ms", "interval_ms")
                    for p, t in row[key].items()
                },
                "frame_plan_sha256": expected,
            }


def identifiers(builds):
    return {
        name: {"executable": sha(binary), "pack": sha(pack)}
        for name, (binary, pack) in builds.items()
    }


def main():
    parser = argparse.ArgumentParser()
    for name in ("trial", "trial_pack", "feathered", "feathered_pack", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument(
        "--lookout",
        action="store_true",
        help="follow the turn through all three lenses",
    )
    args = parser.parse_args()
    builds = {
        "trial": (args.trial, args.trial_pack),
        "feathered": (args.feathered, args.feathered_pack),
    }
    before = identifiers(builds)
    args.output.mkdir(parents=True)
    (args.output / "builds.json").write_text(json.dumps(before, indent=2) + "\n")
    records = list(compare(args.output, builds, LOOKOUT if args.lookout else SHOTS))
    if before != identifiers(builds):
        raise ValueError("Player or pack changed during the run")
    with (args.output / "plumage.csv").open("x", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=records[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


if __name__ == "__main__":
    main()
