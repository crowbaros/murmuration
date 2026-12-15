import argparse
import io
import json
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

import numpy as np
from PIL import Image

import unreal_player
from builds import GODOT, scene_hash, sha, unreal_build
from measure import godot_command, order, players, wayland
from windows import configure

SIZE = (1920, 1080)


def reduced(image):
    if image.size != SIZE:
        raise ValueError(f"Unexpected opening size {image.size}")
    rgb = image.convert("RGB").resize((240, 135), Image.Resampling.BOX)
    return np.asarray(rgb, dtype=np.int16)


def landscape(pixels, reference):
    if not pixels.any():
        return None
    error = float(np.abs(pixels - reference).mean())
    if error > 1.5:
        raise ValueError(f"Unexpected picture before Blue hour, mean error {error:.2f}")
    return round(error, 5)


def grab(env, runtime):
    display = Path(env["WAYLAND_DISPLAY"])
    if (
        env.get("WLR_BACKENDS") != "headless"
        or Path(env["XDG_RUNTIME_DIR"]) != runtime
        or display.parent != Path(".")
        or not (runtime / display).is_socket()
    ):
        raise ValueError("Expected the private compositor")
    data = subprocess.check_output(
        ["grim", "-t", "ppm", "-o", "HEADLESS-1", "-"], env=env, timeout=5
    )
    with Image.open(io.BytesIO(data)) as image:
        return reduced(image)


def observe(command, folder, cache, reference, unreal_pack=None):
    folder.mkdir()
    with (
        tempfile.TemporaryDirectory() as tmp,
        wayland.desktop(Path(tmp), folder) as env,
        (folder / "runtime.log").open("w") as log,
    ):
        configure(env, [(*SIZE, 60, 1)])
        if grab(env, Path(tmp)).any():
            raise ValueError("Non-black empty compositor")
        settings = {
            **env,
            "XDG_CACHE_HOME": str(cache / "cache"),
            "XDG_CONFIG_HOME": str(cache / "config"),
            "XDG_DATA_HOME": str(cache / "data"),
            "__GL_SHADER_DISK_CACHE_PATH": str(cache / "driver"),
        }
        if unreal_pack:
            settings = unreal_player.environment(settings)
        lower = count = 0
        start = time.monotonic()
        with subprocess.Popen(command, env=settings, stdout=log, stderr=log) as player:
            try:
                while True:
                    before = time.monotonic() - start
                    if before > 60 or player.poll() is not None:
                        raise RuntimeError("No opening picture")
                    pixels = grab(env, Path(tmp))
                    after = time.monotonic() - start
                    count += 1
                    if pixels.any():
                        Image.fromarray(pixels.astype(np.uint8)).save(
                            folder / "first.png"
                        )
                        error = landscape(pixels, reference)
                        break
                    lower = before
                subprocess.run(
                    ["wtype", "-s", "150", "-k", "Escape", "-s", "150"],
                    env=env,
                    check=True,
                    timeout=5,
                )
                if player.wait(timeout=10):
                    raise RuntimeError("Viewer did not close cleanly")
            finally:
                wayland.stop(player)
    log = (folder / "runtime.log").read_text()
    if unreal_pack:
        unreal_player.verify(log, unreal_pack)
    counts = re.findall(r"\bpipelines=(\d+)", log)
    if len(counts) != 2 or counts[0] != counts[1] or counts[0] == "0" or "ERROR" in log:
        raise ValueError("Invalid pipeline preparation or runtime error")
    return {
        "pipelines": int(counts[0]),
        "last_black_begin_ms": round(1000 * lower, 3),
        "first_picture_end_ms": round(1000 * after, 3),
        "observations": count,
        "mean_error": error,
    }


def command(args, engine, cache):
    if engine == "unreal":
        return unreal_player.live(
            args.unreal, args.pack, cache / "profile", SIZE, "encounter", 60
        )
    if engine == "native":
        return [
            args.binary,
            "--pack",
            args.pack,
            "--span",
            "--stats",
            "--cue",
            "encounter",
        ]
    project = cache / "project"
    (project / ".godot").mkdir(parents=True)
    for pattern in (
        "*.gd",
        "*.tscn",
        "*.gdextension",
        "project.godot",
        ".godot/extension_list.cfg",
    ):
        for source in GODOT.glob(pattern):
            shutil.copyfile(source, project / source.relative_to(GODOT))
    shutil.copytree(GODOT / "runtime", project / "runtime")
    cmd = godot_command(args.godot, args.pack, "--cue=encounter", project=project)
    return [cmd[0], "--fullscreen", "--max-fps", "60", *cmd[1:]]


def run(args):
    root = args.output
    root.mkdir(parents=True)
    reference = root / "opening.png"
    subprocess.run(
        [
            args.binary,
            "still",
            "--pack",
            args.pack,
            "--cue",
            "encounter",
            "--output",
            reference,
        ],
        check=True,
        timeout=60,
    )
    with Image.open(reference) as source:
        target = reduced(source)
    results = {
        "pack": sha(args.pack),
        "native": sha(args.binary),
        "godot": sha(args.godot),
        "bridge": sha(GODOT / "runtime/libfjord_godot.so"),
        "project": scene_hash(),
        "reference": sha(reference),
        "runs": [],
    }
    if args.unreal:
        results["unreal"] = unreal_build(args.unreal)
    engines = players(args.unreal)
    for i in range(args.repeat):
        for engine in order(engines, i):
            with tempfile.TemporaryDirectory() as tmp:
                cache = Path(tmp)
                (cache / "driver").mkdir()
                cmd = command(args, engine, cache)
                for state in ("fresh", "reuse"):
                    folder = root / f"{i + 1}-{engine}-{state}"
                    data = observe(
                        cmd,
                        folder,
                        cache,
                        target,
                        results["pack"] if engine == "unreal" else None,
                    )
                    print(folder.name, data, flush=True)
                    results["runs"].append(
                        {"repeat": i + 1, "engine": engine, "cache": state, **data}
                    )
                    (root / "summary.json").write_text(
                        json.dumps(results, indent=2) + "\n"
                    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    for key in ("binary", "pack", "godot", "output"):
        cli.add_argument(key, type=Path)
    cli.add_argument("--repeat", type=int, default=3)
    cli.add_argument("--unreal", type=lambda value: Path(value).resolve())
    args = cli.parse_args()
    if args.repeat < 1:
        cli.error("Use a positive number of repetitions")
    args.pack = args.pack.resolve()
    run(args)
