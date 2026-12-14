import argparse
import json
import os
import subprocess
import tempfile
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

from measure import measure, wayland
from report import report
from shots import BANK

BANDS = [37000, 32000, 31000]


def projection(reference, records, layers):
    if len(reference) != 25:
        raise ValueError("Expected 25 samples of the original bank")
    identity = None
    centres = []
    for i, (original, row) in enumerate(zip(reference, records, strict=True)):
        groups = [b for b in row["bands"] if b["shape"] == 8]
        if [b["count"] for b in groups] != BANDS * layers:
            raise ValueError("Incorrect bank population")
        first = [b for b in original["bands"] if b["shape"] == 8]
        others = [b for b in original["bands"] if b["shape"] != 8]
        if (
            groups[:3] != first
            or [b for b in row["bands"] if b["shape"] != 8] != others
        ):
            raise ValueError("Original flight changed")
        if row["frame"] != i or row["time"] != 628 + i / 4:
            raise ValueError("Unexpected bank time")
        if len({tuple(b["seed"]) for b in groups}) != len(groups) or len(
            {tuple(b["samples"][0]) for b in groups}
        ) != len(groups):
            raise ValueError("Repeated seed or position")
        sample = [(b["seed"], [(s[0], s[-1]) for s in b["samples"]]) for b in groups]
        if identity is None:
            identity = sample
        elif identity != sample:
            raise ValueError("Lost a sampled identity")
        centres.append(sum(b["centres"] for b in groups))
    return {
        "min_centres": min(centres),
        "max_centres": max(centres),
        "identities": sum(len(samples) for _, samples in identity),
    }


def probe(args, folder, layers, env):
    path = folder / "track.jsonl"
    original = args.output / "sweep-1/track.jsonl"
    command = [
        args.binary,
        "track",
        "--pack",
        args.pack,
        "--size",
        "3840x2160",
        "--cue",
        "gathering",
        "--at",
        "38",
        "--frames",
        "25",
        "--fps",
        "4",
    ]
    with path.open("x") as output:
        subprocess.run(command, env=env, stdout=output, timeout=180, check=True)
    base = [json.loads(line) for line in original.read_text().splitlines()]
    frames = [json.loads(line) for line in path.read_text().splitlines()]
    result = projection(base, frames, layers)
    (folder / "projection.json").write_text(json.dumps(result, indent=2) + "\n")
    print(layers, result, flush=True)


def godot_take(opts, job, variable):
    for attempt in range(2):
        try:
            with (
                tempfile.TemporaryDirectory() as tmp,
                wayland.desktop(Path(tmp), opts.output) as env,
            ):
                measure(opts, job, "godot", {**env, **variable})
            return
        except TimeoutError:
            if attempt:
                raise
            (opts.output / "godot").rename(opts.output / "incomplete")
            print("Godot timeout, repeating with a fresh process", flush=True)


def run(args, layers, reverse):
    folder = args.output / f"{args.series}-{layers}"
    folder.mkdir(parents=True)
    paced = args.series.startswith("hold")
    job = (
        replace(BANK, at=10, frames=3600, warmup=3600, paced=True)
        if paced
        else replace(BANK, warmup=120)
    )
    opts = SimpleNamespace(
        binary=args.binary,
        pack=args.pack,
        godot=args.godot,
        output=folder,
        sensors=args.sensors,
    )
    engines = ["native", "godot"]
    if reverse:
        engines.reverse()
    plan = {"engines": engines, "shots": {job.name: job.godot()}, "banks": layers}
    (folder / "plan.json").write_text(json.dumps(plan, indent=2) + "\n")
    variable = {"FJORD_BANKS": str(layers)}
    if not paced:
        probe(args, folder, layers, {**os.environ, **variable})
    for engine in engines:
        if engine == "godot":
            godot_take(opts, job, variable)
        else:
            measure(opts, job, engine, {**os.environ, **variable})
    summary = report(folder)
    if paced or layers > 1:
        base = json.loads((args.output / "sweep-1/summary.json").read_text())
        if base["builds"] != summary["builds"]:
            raise ValueError("The baseline and trial used different builds")
    for engine, result in summary["shots"][job.name]["results"].items():
        lo, hi = result["paths"]
        birds = sum(BANDS) * layers
        if not birds <= lo <= hi < birds + 500:
            raise ValueError("Population outside the trial range")
        if result["buffers"] != [BANK.size] or result["detail"] != [
            {"frame": 0, "detail": "Full"}
        ]:
            raise ValueError("Render quality changed")
        print(
            layers,
            engine,
            round(result["average_fps"], 3),
            round(result["within_125_pct"], 3),
            result["interval_ms"],
            flush=True,
        )
    (folder / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("binary", type=Path)
    cli.add_argument("godot", type=Path)
    cli.add_argument("pack", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("series", choices=["sweep", "hold-1", "hold-2", "hold-3"])
    cli.add_argument("counts", type=int, nargs="+")
    cli.add_argument("--sensors", action="store_true")
    args = cli.parse_args()
    for name in ("binary", "godot", "pack", "output"):
        setattr(args, name, getattr(args, name).resolve())
    if any(not 1 <= n <= 128 for n in args.counts):
        cli.error("Choose between one and 128 banks")
    if len(set(args.counts)) != len(args.counts):
        cli.error("Choose distinct bank counts")
    if (args.series != "sweep" or args.counts[0] != 1) and not (
        args.output / "sweep-1/summary.json"
    ).is_file():
        cli.error("Start with sweep 1 for the original population")
    for index, count in enumerate(args.counts):
        run(args, count, (index + (args.series == "hold-2")) % 2)
