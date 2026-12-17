import argparse
import json
import math
import subprocess
import tempfile
import time
from datetime import UTC, datetime
from itertools import groupby, pairwise
from pathlib import Path

import numpy as np
from PIL import Image

import unreal_player
from builds import player_builds, sha
from measure import players, wayland
from opening import SIZE, grab, reduced
from playback import MOMENTS, READY, launch, prepared
from report import rows
from windows import configure

EPOCH = datetime(2026, 1, 1, tzinfo=UTC).timestamp()
SEQUENCE = {
    "2": "gathering",
    "1": "encounter",
    "4": "gaze",
    "e": "eclipse",
    "5": "catchlight",
    "6": "answer",
    "l": "landing",
}
VIEWS = {
    "moving": (),
    "dim": ("--dim",),
    "shore": ("--locked",),
    "ordinary": ("--locked", "--natural"),
    "gentle": ("--locked", "--natural", "--gentle"),
}


def held_time(times, now):
    if not times or not all(map(math.isfinite, times)):
        raise ValueError("Invalid live samples")
    count, instant = max((len(list(group)), t) for t, group in groupby(times))
    if count < 6 or abs(instant - MOMENTS["awakening"] - 22.8) > 1.5:
        raise ValueError("Expected the held turn in The Awakening")
    jumps = [b for a, b in pairwise(times) if abs(b - a) > 5]
    expected = [MOMENTS[k] for k in SEQUENCE.values()]
    if len(jumps) != len(expected) + 1 or any(
        not start <= tick < start + 1
        for tick, start in zip(jumps[:-1], expected, strict=True)
    ):
        raise ValueError("Unexpected sequence of cues")
    if abs(times[-1] - now) > 2:
        raise ValueError("Did not return to the world clock")
    return instant


def keys(env, *names):
    events = [v for key in names for v in ("-s", "200", "-k", key)]
    subprocess.run(["wtype", *events, "-s", "360"], check=True, env=env, timeout=6)


def perform(env, folder, log, player, marker):
    def ready():
        if player.poll() is not None:
            raise RuntimeError("Flight stopped before the turn")
        return marker in log.read_text()

    def sample(name):
        image = grab(env, Path(env["XDG_RUNTIME_DIR"]))
        Image.fromarray(image.astype("uint8")).save(folder / (name + ".png"))
        return image

    wayland.wait(ready, "No live scene", timeout=60)
    time.sleep(22.45)
    keys(env, "space")
    pictures = {"moving": sample("moving")}
    time.sleep(0.35)
    second = sample("hold")
    for name, controls in (
        ("dim", "d"),
        ("shore", "dc"),
        ("ordinary", "n"),
        ("gentle", "m"),
        ("restored", "mnc"),
    ):
        keys(env, *controls)
        pictures[name] = sample(name)
    keys(env, "space")
    time.sleep(0.55)
    flying = sample("resumed")
    keys(env, *SEQUENCE, "0")
    now = time.time() - EPOCH
    keys(env, "Escape")
    if player.wait(timeout=12):
        raise RuntimeError("Live player failed to exit")
    still = pictures["moving"]
    drift = max(
        float(np.abs(image - still).mean()) for image in (second, pictures["restored"])
    )
    if drift > 0.15 or np.abs(flying - still).mean() < 0.5:
        raise ValueError("Failed to hold, restore or resume the shot")
    return pictures, now, drift


def agreement(reference, picture):
    error = np.abs(reference - picture)
    if error.mean() > 1.5 or (error.max(axis=2) > 12).mean() >= 0.01:
        raise ValueError("Live and offline pictures differ")
    return {"mean_rgb": round(float(error.mean()), 6), "peak": int(error.max())}


def compare(args, folder, pictures, instant):
    base = [
        args.binary,
        "still",
        "--pack",
        args.pack,
        "--cue",
        "awakening",
        "--at",
        str(instant - MOMENTS["awakening"]),
    ]
    result = {}
    for name, flags in VIEWS.items():
        path = folder / ("reference-" + name + ".png")
        subprocess.run([*base, "--output", path, *flags], check=True, timeout=60)
        with Image.open(path) as source:
            result[name] = agreement(reduced(source), pictures[name])
    return result


def take(args, engine):
    folder = args.output / engine
    folder.mkdir()
    samples = folder / "samples"
    if engine == "native":
        samples.mkdir()
    log = folder / "runtime.log"
    cmd = launch(args, engine, "awakening", samples, "hd")
    with (
        tempfile.TemporaryDirectory() as tmp,
        wayland.desktop(Path(tmp), folder) as env,
        log.open("w") as writer,
    ):
        configure(env, [(*SIZE, args.hz, 1)])
        if engine == "unreal":
            env = unreal_player.environment(env, fullscreen=True)
        with subprocess.Popen(cmd, env=env, stdout=writer, stderr=writer) as player:
            try:
                pictures, now, drift = perform(env, folder, log, player, READY[engine])
            finally:
                wayland.stop(player)
    text = log.read_text()
    if engine == "unreal":
        unreal_player.verify(text, sha(args.pack))
    pipelines = prepared(text)
    times = [float(row["world_s"]) for row in rows(samples / "windows.csv")]
    instant = held_time(times, now)
    result = compare(args, folder, pictures, instant)
    return {
        "engine": engine,
        "world_s": instant,
        "pipelines": pipelines,
        "drift": drift,
        "pictures": result,
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    for key in ("binary", "pack", "godot", "output"):
        cli.add_argument(key, type=lambda s: Path(s).resolve())
    cli.add_argument("--unreal", type=lambda s: Path(s).resolve())
    options = cli.parse_args()
    options.hz = 60
    options.output.mkdir(parents=True)
    results = {
        **player_builds(options),
        "runs": [],
    }
    for engine in players(options.unreal):
        result = take(options, engine)
        print(result, flush=True)
        results["runs"].append(result)
        (options.output / "summary.json").write_text(
            json.dumps(results, indent=2) + "\n"
        )
