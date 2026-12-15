import argparse
import json
import re
import tempfile
from itertools import product
from pathlib import Path

import unreal_player
from builds import GODOT, scene_hash, sha, unreal_build
from measure import godot_command, order, players, wayland
from shots import SHOTS, SIZES
from windows import configure, review, watch

CUES = ("encounter", "gathering", "passage", "awakening", "eclipse", "landing")
MOMENTS = {shot.cue: shot.moment for shot in SHOTS if shot.cue in CUES}


def launch(args, engine, cue, output, size="uhd"):
    if engine == "unreal":
        return unreal_player.live(
            args.unreal,
            args.pack,
            output.parent / "profile",
            SIZES[size],
            cue,
            args.hz,
            output,
        )
    if engine == "godot":
        cmd = godot_command(args.godot, args.pack, "--cue=" + cue)
        return [
            cmd[0],
            "--fullscreen",
            "--max-fps",
            str(args.hz),
            *cmd[1:],
            "--feedback=" + str(output),
        ]
    return [
        args.binary,
        "--pack",
        args.pack,
        "--span",
        "--stats",
        "--fps",
        str(args.hz),
        "--cue",
        cue,
        "--timings",
        output / "windows.csv",
        "--feedback",
        output / "feedback.csv",
    ]


def validate(panel, log, cue, warmup, seconds):
    pipelines = re.findall(r"\bpipelines=(\d+)", log)
    if len(pipelines) != 2 or pipelines[0] != pipelines[1] or pipelines[0] == "0":
        raise ValueError("Missing or inconsistent pipeline counts")
    if "ERROR" in log or "Validation Error" in log or panel["detail"] != ["Full"]:
        raise ValueError("Unexpected rendering error or detail")
    start = MOMENTS[cue] + warmup
    if any(
        abs(measured - expected) > 0.25
        for measured, expected in (
            (panel["first_world_s"], start),
            (panel["last_world_s"], start + seconds),
        )
    ):
        raise ValueError("Unexpected stretch of world time")
    return int(pipelines[0])


def take(args, engine, cue, size):
    case = args.output / f"{cue}-{size}-{engine}"
    case.mkdir()
    folder = case / "samples"
    if engine == "native":
        folder.mkdir()
    cmd = launch(args, engine, cue, folder, size)
    log = case / "runtime.log"
    marker = {
        "godot": "live (",
        "native": "panel=0 frame=1 ",
        "unreal": "Fjord window ",
    }[engine]
    with tempfile.TemporaryDirectory() as tmp, wayland.desktop(Path(tmp), case) as env:
        modes = configure(env, [(*SIZES[size], args.hz, 1)])
        if engine == "unreal":
            env = unreal_player.environment(env)
        watch(cmd, env, log, [marker], args.seconds + args.warmup)
    if engine == "unreal":
        unreal_player.verify(log.read_text(), sha(args.pack))
    (panel,) = review(
        folder / "windows.csv",
        modes,
        args.hz,
        args.warmup,
        args.seconds,
        folder / "feedback.csv",
    )
    count = validate(panel, log.read_text(), cue, args.warmup, args.seconds)
    result = panel["presentation"]
    print(
        case.name,
        "presented",
        result["presented"],
        "discarded",
        result["discarded"],
        "within",
        round(result["within_125_pct"], 3),
        "p99",
        result["interval_ms"]["p99"],
        flush=True,
    )
    return {
        "engine": engine,
        "cue": cue,
        "size": size,
        "pipelines": count,
        "panel": panel,
    }


def run(args):
    args.output.mkdir(parents=True)
    summary = {
        "pack": sha(args.pack),
        "native": sha(args.binary),
        "godot": sha(args.godot),
        "bridge": sha(GODOT / "runtime/libfjord_godot.so"),
        "project": scene_hash(),
        "seconds": args.seconds,
        "warmup": args.warmup,
        "hz": args.hz,
        "runs": [],
    }
    if args.unreal:
        summary["unreal"] = unreal_build(args.unreal)
    engines = players(args.unreal)
    for i, (size, cue) in enumerate(product(args.sizes, args.cues)):
        for engine in order(engines, i):
            summary["runs"].append(take(args, engine, cue, size))
            (args.output / "summary.json").write_text(
                json.dumps(summary, indent=2) + "\n"
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for key in ("binary", "pack", "godot", "output"):
        parser.add_argument(key, type=lambda value: Path(value).resolve())
    parser.add_argument("--unreal", type=lambda value: Path(value).resolve())
    parser.add_argument("--sizes", nargs="+", choices=list(SIZES), default=["uhd"])
    parser.add_argument(
        "--cues",
        nargs="+",
        choices=CUES,
        default=CUES[:3],
    )
    parser.add_argument("--hz", type=int, choices=[30, 60, 75, 120, 144], default=60)
    parser.add_argument("--warmup", type=int, default=3)
    parser.add_argument("--seconds", type=int, default=60)
    options = parser.parse_args()
    if options.seconds < 1 or options.warmup < 0:
        parser.error("Invalid duration")
    run(options)
