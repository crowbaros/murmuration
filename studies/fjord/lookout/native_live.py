import argparse
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from choreography import CAMERAS, SECONDS
from live import delivery
from native_take import MOMENT, shot
from shoot import dimensions, wayland, windows

sys.path.append(str(Path(__file__).resolve().parents[1] / "trial"))
from builds import sha
from report import rows


def command(binary, pack, directory, track, settle, cap):
    take = shot(track)
    flags = [
        binary,
        "--pack",
        pack,
        "--cue",
        take["cue"],
        "--moment",
        str(take["moment"]),
        "--seed",
        str(take["seed"]),
        "--at",
        str(-settle),
        "--span",
        "--stats",
        "--fps",
        str(cap),
        "--timings",
        directory / "windows.csv",
        "--feedback",
        directory / "feedback.csv",
    ]
    if take["locked"]:
        flags.append("--locked")
    return flags


def review(folder, modes, settle, cap):
    timing = folder / "timing"
    table = timing / "windows.csv"
    _, _, answers = windows.measured_panels(
        table, modes, settle, SECONDS, timing / "feedback.csv"
    )
    events = list(rows(table))
    first = float(events[0]["world_s"])
    if (
        not MOMENT - settle <= first < MOMENT - settle + 0.5
        or float(events[-1]["world_s"]) < MOMENT + SECONDS
    ):
        raise ValueError("Incomplete live shot")
    clip = [r for r in events if MOMENT <= float(r["world_s"]) < MOMENT + SECONDS]
    mode = modes[0]["current_mode"]
    for row in clip:
        if int(row["width"]) != mode["width"] or int(row["height"]) != mode["height"]:
            raise ValueError("Unexpected live viewport")
    return {
        "detail": sorted({r["detail"] for r in clip}),
        "maximum_paths": max(int(r["paths"]) for r in clip),
        **delivery(clip, cap, answers, origin=MOMENT),
    }


def trial(args):
    if not 1 <= args.settle <= 600 or not 0 <= args.ambient <= 600:
        raise ValueError(
            "Use a positive settling period and at most 600 seconds per interval"
        )
    folder = args.output.resolve()
    timing = folder / "timing"
    binary = args.binary.resolve(strict=True)
    pack = args.pack.resolve(strict=True)
    meta = {
        "track": args.track,
        "fps": args.cap,
        "settle_s": args.settle,
        "duration_s": SECONDS,
        "moment": MOMENT,
        "binary": sha(binary),
        "pack": sha(pack),
    }
    cmd = command(binary, pack, timing, args.track, args.settle, args.cap)
    opts = SimpleNamespace(
        warmup=args.settle,
        seconds=SECONDS,
        sensors=bool(args.ambient),
        baseline=args.ambient,
    )
    folder.mkdir(parents=True)
    timing.mkdir()
    with TemporaryDirectory() as tmp, wayland.desktop(Path(tmp), folder) as env:
        modes = windows.configure(env, [(*args.size, 60, 1)])
        meta["mode"] = modes[0]
        data = windows.watch(
            cmd, env, folder / "runtime.log", ["panel=0 frame=1 "], opts
        )
    if sha(binary) != meta["binary"] or sha(pack) != meta["pack"]:
        raise ValueError("Inputs changed during live shot")
    data.update(review(folder, modes, args.settle, args.cap))
    with (folder / "live.json").open("x") as f:
        json.dump({**meta, **data}, f, indent=2, allow_nan=False)
        f.write("\n")
    p = data["presentation"]
    print(
        f"{p['presented']} frames presented in {SECONDS} s, {p['within_125_pct']:.3f}% of intervals within 125% of budget"
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    for arg in ("binary", "pack", "output"):
        cli.add_argument(arg, type=Path)
    cli.add_argument("--settle", type=int, default=60)
    cli.add_argument("--ambient", type=int, default=0)
    cli.add_argument("--cap", type=int, choices=(30, 60), default=60)
    cli.add_argument("--track", choices=CAMERAS, default="moving")
    cli.add_argument("--size", type=dimensions, default="3840x1600")
    trial(cli.parse_args())
