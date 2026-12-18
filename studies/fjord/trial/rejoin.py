import argparse
import json
import math
import subprocess
import tempfile
import time
from dataclasses import asdict, dataclass
from pathlib import Path

from PIL import Image, ImageChops

import unreal_player
from builds import player_builds, sha
from controls import EPOCH, keys
from live_wall import compare
from measure import players, wayland
from opening import SIZE, snapshot
from playback import READY, launch, prepared
from report import rows
from shots import DUSK, SUNSET
from windows import configure


@dataclass(frozen=True)
class Bookmark:
    name: str
    cue: str
    moment: float
    at: float
    controls: tuple = ()

    def options(self, engine, paused=True):
        times = {"moment": self.moment, "at": self.at}
        flags = self.controls + (("paused",) if paused else ())
        if engine == "unreal":
            return [f"-Fjord{k.title()}={v}" for k, v in times.items()] + [
                "-Fjord" + k.title() for k in flags
            ]
        return [f"--{k}={v}" for k, v in times.items()] + ["--" + k for k in flags]


BOOKMARKS = (
    Bookmark("moonlight", "", 91280, 812),
    Bookmark("gaze", "awakening", 1083, 22 + 49 / 60),
    Bookmark("both-eyes", "gaze", DUSK, 14),
    Bookmark("catchlight", "catchlight", DUSK, 12),
    Bookmark("look", "answer", SUNSET, 18.4),
    Bookmark("look-shore", "lookout", 0, SUNSET + 18.4, ("locked",)),
    Bookmark("answer", "answer", SUNSET, 133.15),
    Bookmark("approach", "great", 691, -5.25, ("locked",)),
    Bookmark("ordinary", "", 4880, 84, ("locked", "natural", "dim")),
    Bookmark("bank", "gathering", 590, 38, ("gentle",)),
    Bookmark("return", "encounter", 691, 698.5, ("locked",)),
)


def timeline(times, mark):
    origin = mark.moment + mark.at
    if not times or not all(map(math.isfinite, times)):
        raise ValueError("Missing or invalid frame times")
    if abs(times[0] - origin) > 1e-6:
        raise ValueError("Did not open on the bookmark")
    moves = [t for t in times if t > origin + 1e-6]
    if (
        len(moves) < 6
        or times != sorted(times)
        or moves[0] - origin > 0.15
        or not 0.12 < moves[-1] - origin < 2
    ):
        raise ValueError("Flight failed to resume from the held frame")
    return {
        "first_s": times[0],
        "held_frames": len(times) - len(moves),
        "first_step_s": moves[0] - origin,
        "last_s": times[-1],
    }


def exercise(env, folder, command, engine, release):
    log = folder / "runtime.log"
    start = time.time() - EPOCH
    with (
        log.open("w") as output,
        subprocess.Popen(command, env=env, stdout=output, stderr=output) as player,
    ):

        def ready():
            if player.poll() is not None:
                raise RuntimeError("The player closed before the bookmark")
            return READY[engine] in log.read_text()

        try:
            wayland.wait(ready, "No live scene", timeout=60)
            ready_at = time.time() - EPOCH
            runtime = Path(env["XDG_RUNTIME_DIR"])
            time.sleep(0.5)
            with snapshot(env, runtime) as held:
                if held.size != SIZE:
                    raise ValueError("Wrong output dimensions")
                held.save(folder / "held.png", compress_level=1)
                time.sleep(0.5)
                with snapshot(env, runtime) as second:
                    if ImageChops.difference(held, second).getbbox():
                        raise ValueError("Movement while paused")
            keys(env, *release)
            end = time.time() - EPOCH
            keys(env, "Escape")
            if player.wait(timeout=12):
                raise RuntimeError("The player failed to close")
        finally:
            wayland.stop(player)
    return log.read_text(), (start, ready_at, end)


def hold(args, engine, name, cue, flags, release):
    folder = args.output / name / engine
    folder.mkdir()
    samples = folder / "samples"
    if engine == "native":
        samples.mkdir()
    command = launch(args, engine, cue, samples, "hd") + flags
    with (
        tempfile.TemporaryDirectory() as tmp,
        wayland.desktop(Path(tmp), folder) as env,
    ):
        configure(env, [(*SIZE, args.hz, 1)])
        if engine == "unreal":
            env = unreal_player.environment(env, fullscreen=True)
        text, wall = exercise(env, folder, command, engine, release)
    if engine == "unreal":
        unreal_player.verify(text, sha(args.pack))
    stamps = [float(row["world_s"]) for row in rows(samples / "windows.csv")]
    return folder, prepared(text), stamps, wall


def clock_check(stamps, start, ready, end):
    speed = 0.48
    if not stamps or not all(map(math.isfinite, stamps)):
        raise ValueError("No valid gentle flight timestamps")
    if not start * speed - 0.01 <= stamps[0] <= ready * speed + 0.1:
        raise ValueError("Gentle flight opened at the wrong world time")
    if not any(691 <= t < 692 for t in stamps) or abs(stamps[-1] - end * speed) > 1:
        raise ValueError("Gentle flight failed to return to the world clock")
    return {
        "opened_before_ready_s": ready * speed - stamps[0],
        "return_error_s": stamps[-1] - end * speed,
    }


def gentle(args, engine):
    flags = (
        ["-FjordGentle", "-FjordPaused"]
        if engine == "unreal"
        else ["--gentle", "--paused"]
    )
    _, pipelines, stamps, wall = hold(args, engine, "clock", "", flags, ("1", "0"))
    return {"engine": engine, "pipelines": pipelines, **clock_check(stamps, *wall)}


def take(args, engine, mark, reference):
    folder, pipelines, stamps, _ = hold(
        args, engine, mark.name, mark.cue, mark.options(engine), ("space",)
    )
    with Image.open(reference) as picture, Image.open(folder / "held.png") as held:
        result = compare(picture.convert("RGB"), held, (0, 0, *SIZE))
    return {
        "engine": engine,
        "pipelines": pipelines,
        **timeline(stamps, mark),
        **result,
    }


def render(args, mark):
    reference = args.output / mark.name / "reference.png"
    reference.parent.mkdir()
    command = [args.binary, "still", "--pack", args.pack, "--output", reference]
    if mark.cue:
        command += ["--cue", mark.cue]
    subprocess.run(
        command + mark.options("native", paused=False), check=True, timeout=60
    )
    return reference


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    for key in ("binary", "pack", "godot", "output"):
        cli.add_argument(key, type=lambda s: Path(s).resolve())
    cli.add_argument("--unreal", type=lambda s: Path(s).resolve())
    options = cli.parse_args()
    options.hz = 60
    options.output.mkdir(parents=True)
    results = {**player_builds(options), "bookmarks": []}
    for mark in BOOKMARKS:
        reference = render(options, mark)
        for engine in players(options.unreal):
            result = take(options, engine, mark, reference)
            print(mark.name, result, flush=True)
            results["bookmarks"].append({**asdict(mark), **result})
            (options.output / "summary.json").write_text(
                json.dumps(results, indent=2) + "\n"
            )
    (options.output / "clock").mkdir()
    results["gentle"] = []
    for engine in players(options.unreal):
        result = gentle(options, engine)
        print("clock", result, flush=True)
        results["gentle"].append(result)
        (options.output / "summary.json").write_text(
            json.dumps(results, indent=2) + "\n"
        )
