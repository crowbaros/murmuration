import argparse
import json
import re
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

from PIL import Image

from choreography import CAMERAS, FPS, shot
from engine import HERE, PROJECT, check_log, editor, flags, settings

sys.path.append(str(HERE.parent / "trial"))
import unreal_player
import windows
from measure import wayland


def dimensions(value):
    size = re.fullmatch(r"([1-9][0-9]*)x([1-9][0-9]*)", value)
    if not size:
        raise argparse.ArgumentTypeError("Expected WIDTHxHEIGHT")
    width, height = map(int, size.groups())
    if width * 5 != height * 12:
        raise argparse.ArgumentTypeError("Use a 12:5 camera")
    return width, height


def verify(out, size, count):
    report = check_log(out / "game.log")
    if re.findall(r"Lookout complete (\d+)", report) != [str(count)]:
        raise RuntimeError("Incomplete recording")
    if not all(
        f"Lookout {setting} " in report
        for setting in (
            "r.ScreenPercentage",
            "r.ReflectionMethod",
            "r.DynamicGlobalIlluminationMethod",
        )
    ):
        raise RuntimeError("Missing render settings")
    for i in range(count):
        with Image.open(out / f"{i:06}.png") as im:
            if im.size != size or im.format != "PNG":
                raise ValueError(f"Check frame {i}")
            im.verify()
    return re.findall(r"LogTemp: Display: Lookout (.+)", report)


def run(cmd, env, out, prepare):
    start = time.monotonic()
    progress = start
    last = 0
    with (
        (out / "game.log").open("x") as sink,
        subprocess.Popen(cmd, env=env, stdout=sink, stderr=sink) as proc,
    ):
        try:
            while proc.poll() is None:
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    now = time.monotonic()
                    n = sum(1 for _ in out.glob("*.png"))
                    if n > last:
                        progress = now
                        last = n
                        print(f"Saving pictures · {n}", flush=True)
                    if not last and now - start > 7200:
                        raise TimeoutError(
                            "Editor failed to start or compile the scene"
                        )
                    if last and now - progress > 300:
                        raise TimeoutError("No new pictures for five minutes")
            if proc.returncode:
                raise RuntimeError("Editor failed. See game.log")
        finally:
            wayland.stop(proc)
    if prepare:
        check_log(out / "game.log")


@contextmanager
def display(args, out, *, live=False):
    binary = editor(args.engine)
    build = args.build.resolve()
    project = build / PROJECT
    if (
        not project.is_file()
        or not (project.parent / "Content/Vigil/TheShore.umap").is_file()
    ):
        raise ValueError("Build the Lookout project first")
    common = flags(build, args.jobs)
    if live and args.threaded:
        common.remove("-norenderthread")
    w, h = args.size
    prepare = not live and args.prepare
    scene = "/Engine/Maps/Entry" if prepare else "/Game/Vigil/TheShore"
    cmd = [
        binary,
        project,
        scene,
        "-game",
        *common,
        "-vulkan",
        "-sm6",
        "-sdlvideodriver=wayland",
        "-fullscreen",
        *(["-VSync", "-vulkanpresentmode=2"] if live else ["-NoVSync"]),
        "-NoThreadTimeout",
        f"-ResX={w}",
        f"-ResY={h}",
        "-NoLoadingScreen",
        "-NoTextureStreaming",
        "-NoTimeouts",
    ]
    profile = settings(build)
    with tempfile.TemporaryDirectory() as tmp, wayland.desktop(Path(tmp), out) as env:
        modes = windows.configure(env, [(w, h, 60, 1)])
        options = unreal_player.environment(
            {
                **profile,
                **{
                    k: env[k]
                    for k in (
                        "WAYLAND_DISPLAY",
                        "XDG_RUNTIME_DIR",
                        "WLR_BACKENDS",
                        "XDG_SESSION_TYPE",
                    )
                },
            }
        )
        yield cmd, options, modes


def film(args):
    if args.warm < 6:
        raise ValueError("Use at least six warmup frames")
    out = args.target.resolve()
    out.mkdir(parents=True)
    if args.prepare:
        flags = ["-ExecCmds=Quit"]
    else:
        shot(
            out / "exposure.txt", args.track, args.at, args.rate, args.count, args.steps
        )
        flags = [
            f"-LookoutOutput={out}",
            f"-LookoutCount={args.count}",
            f"-LookoutWarmup={args.warm}",
            f"-LookoutSteps={args.steps}",
        ]
    with display(args, out) as (cmd, options, _):
        run([*cmd, *flags], options, out, args.prepare)
    if args.prepare:
        return
    data = verify(out, args.size, args.count)
    with (out / "pictures.json").open("x") as manifest:
        json.dump(
            {
                "size": args.size,
                "at": args.at,
                "track": args.track,
                "warmup": args.warm,
                "rate": args.rate,
                "count": args.count,
                "steps": args.steps,
                "review": data,
            },
            manifest,
            indent=2,
        )
        manifest.write("\n")
    print(f"Verified {args.count} pictures", flush=True)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("engine", type=Path)
    cli.add_argument("build", type=Path)
    cli.add_argument("target", type=Path)
    cli.add_argument("--warm", type=int, default=180)
    cli.add_argument("--steps", type=int, default=2)
    cli.add_argument("--count", type=int, default=1)
    cli.add_argument("--at", type=float, default=0)
    cli.add_argument("--rate", type=float, default=FPS)
    cli.add_argument("--track", choices=CAMERAS, default="moving")
    cli.add_argument("--size", type=dimensions, default="3840x1600")
    cli.add_argument("--jobs", type=int, default=6)
    cli.add_argument("--prepare", action="store_true")
    film(cli.parse_args())


if __name__ == "__main__":
    main()
