#!/usr/bin/env python3
import argparse
import math
import os
import sys
from pathlib import Path

import unreal_player

CONTROLS = ("locked", "dim", "gentle", "natural", "paused")


def options(engine, cues, argv):
    parser = argparse.ArgumentParser(
        prog=engine,
        description="The Fjord · Press 0 for live flight, Space to pause, Esc to close.",
        allow_abbrev=False,
    )
    choices = ["clock", *cues]
    group = parser.add_mutually_exclusive_group()
    group.add_argument("flight", nargs="?", choices=choices)
    group.add_argument("--cue", choices=choices)
    parser.add_argument("--fullscreen", action="store_true")
    parser.add_argument(
        "--fps", type=int, default=60, choices=[30, 60, 75, 90, 120, 144]
    )
    parser.add_argument(
        "--moment", type=float, help="World seconds at the start of a visit"
    )
    parser.add_argument("--at", type=float, default=0.0, help="Offset in world seconds")
    for name in CONTROLS:
        parser.add_argument("--" + name, action="store_true")
    if engine == "Native":
        parser.add_argument("--span", action="store_true")
    args = parser.parse_args(argv)
    for v in (args.at, args.moment):
        if v is not None and not (math.isfinite(v) and abs(v) < 1e10):
            parser.error(
                "Use a finite time within ten billion seconds of the world origin"
            )
    return args


def command(folder, engine, args):
    times = {"at": args.at}
    if args.moment is not None:
        times["moment"] = args.moment
    cue = (
        args.flight or args.cue or ("clock" if args.moment is not None else "encounter")
    )
    if cue == "clock":
        cue = ""
    pack = folder / "Fjord.pack"
    flags = [k for k in CONTROLS if getattr(args, k)]
    if engine == "Unreal":
        game = (folder / "FjordTrial").resolve(strict=True)
        profile = folder / "settings" / engine
        return [
            *unreal_player.command(game, pack, profile, (1280, 720)),
            "-fullscreen" if args.fullscreen else "-windowed",
            "-VSync",
            "-vulkanpresentmode=2",
            f"-FjordFPS={args.fps}",
            *([f"-FjordCue={cue}"] if cue else []),
            *[f"-Fjord{k.title()}={v}" for k, v in times.items()],
            *["-Fjord" + k.title() for k in flags],
        ]
    settings = [f"--{k}={v}" for k, v in times.items()] + ["--" + k for k in flags]
    fullscreen = ["--fullscreen"] if args.fullscreen else []
    if engine == "Godot":
        return [
            (folder / "godot").resolve(strict=True),
            "--path",
            folder / "scene",
            "--display-driver",
            "wayland",
            "--rendering-driver",
            "vulkan",
            "--render-thread",
            "safe",
            "--audio-driver",
            "Dummy",
            "--max-fps",
            str(args.fps),
            *fullscreen,
            "--",
            pack,
            *(["--cue=" + cue] if cue else []),
            *settings,
        ]
    if engine == "Native":
        return [
            folder / "fjord",
            "--pack",
            pack,
            "--fps",
            str(args.fps),
            *(["--cue", cue] if cue else []),
            *settings,
            *fullscreen,
            *(["--span"] if args.span else []),
        ]
    raise ValueError("Open Native, Godot or Unreal")


def main():
    folder = Path(__file__).resolve().parent
    engine = Path(sys.argv[0]).name
    args = options(engine, (folder / "cues.txt").read_text().split(), sys.argv[1:])
    cmd = command(folder, engine, args)
    profile = folder / "settings" / engine
    profile.mkdir(exist_ok=True, parents=True)
    os.environ.update(
        HOME=str(profile),
        XDG_CONFIG_HOME=str(profile / "config"),
        XDG_DATA_HOME=str(profile / "data"),
        XDG_CACHE_HOME=str(profile / "cache"),
    )
    if engine == "Unreal":
        os.environ.update(
            SDL_VIDEO_DRIVER="wayland",
            SDL_VIDEODRIVER="wayland",
            SDL_AUDIODRIVER="dummy",
        )
    os.chdir(folder)
    os.execv(cmd[0], cmd)


if __name__ == "__main__":
    main()
