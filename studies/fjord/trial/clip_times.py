"""Time a still from The Last Bird with and without keeping the recording's flock."""

import argparse
import csv
import hashlib
import lzma
import subprocess
from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path
from time import monotonic

from builds import sha
from long_visit import FPS, SIZE, probe_file, verify_timeline
from measure import resident, wayland
from preview_times import ready
from scene import command
from selections import DEPARTURE, last_bird


def views(film):
    (cut,) = film.cuts
    scene = cut.opening.scene
    return (
        ("later", scene, cut.picture + 1),
        ("earlier", scene, cut.picture - 1),
        ("other", replace(scene, fixed=not scene.fixed), cut.picture),
    )


def expected():
    pictures = {}
    for film in last_bird():
        with lzma.open(DEPARTURE / (film.name + ".csv.xz"), "rt") as data:
            for row in csv.DictReader(data):
                pictures[film.name, int(row["frame"])] = row["flight_sha256"]
    return pictures


def verify(folder, film, pictures):
    verify_timeline(probe_file(folder / "clip.mp4"), 12, [], SIZE)
    for step, scene, index in views(film):
        camera = "Shore" if scene.fixed else "Moving"
        pixels = subprocess.check_output(
            [
                "ffmpeg",
                "-v",
                "error",
                "-nostdin",
                "-i",
                folder / (step + ".png"),
                "-f",
                "rawvideo",
                "-pix_fmt",
                "rgba",
                "-",
            ],
            timeout=30,
        )
        if hashlib.sha256(pixels).hexdigest() != pictures[camera, index]:
            raise ValueError(f"Picture differs in {camera} at frame {index + 1}")


def take(player, pack, folder, film, keep):
    folder.mkdir()
    (cut,) = film.cuts
    scene = cut.opening.scene
    size = "1920x1080"
    at = cut.first / FPS
    movie = folder / "clip.mp4"
    clip = scene.clip(movie, at, 12, size=size)
    times = []

    with ExitStack() as stack:

        def start_held(args):
            child = stack.enter_context(
                subprocess.Popen(
                    command(player, pack, [*args, "--hold-shot"]),
                    stdin=subprocess.PIPE,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                )
            )
            stack.callback(wayland.stop, child)
            return child

        def timing(name, path, start, child):
            elapsed = (
                ready(child.stderr, start, 600)
                if child
                else round((monotonic() - start) * 1000, 3)
            )
            rss = resident(child.pid) if child else 0
            if not path.stat().st_size or rss is None:
                raise ValueError("Missing preview or process sample")
            times.append(
                {
                    "step": name,
                    "ready_ms": elapsed,
                    "waiting_kib": rss,
                    "sha256": sha(path),
                }
            )

        start = monotonic()
        if keep:
            child = start_held(clip)
        else:
            child = None
            subprocess.run(
                command(player, pack, clip),
                capture_output=True,
                check=True,
                timeout=600,
            )
        timing("clip", movie, start, child)
        for name, camera, frame in views(film):
            path = folder / (name + ".png")
            target = (cut.first + frame) / FPS
            start = monotonic()
            if child is None:
                child = start_held(camera.still(path, target, size=size))
            else:
                key = "advance_to" if at < target else "rewind_to"
                child.stdin.write(camera.retake(path, size, **{key: target}))
                child.stdin.flush()
            timing(name, path, start, child)
            at = target
        child.stdin.close()
        if child.wait(timeout=10):
            raise ValueError("Player stopped after the final still")
    return times


def compare(player, pack, output, repeats):
    if repeats < 1:
        raise ValueError("Choose at least one repeat")
    pictures = expected()
    binary, content = sha(player), sha(pack)
    output.mkdir()
    with (output / "timings.csv").open("x", newline="") as log:
        writer = None
        for run in range(repeats):
            for i, film in enumerate(last_bird()):
                (cut,) = film.cuts
                cut.check_scene(DEPARTURE / (film.name + ".json"))
                first = bool((i + run) % 2)
                for keep in (first, not first):
                    method = "held" if keep else "fresh"
                    label = f"{run + 1}-{film.name}-{method}"
                    print(label, flush=True)
                    folder = output / label
                    times = take(player, pack, folder, film, keep)
                    for row in times:
                        line = dict(
                            repeat=run + 1,
                            camera=film.name,
                            method=method,
                            **row,
                            player_sha256=binary,
                            pack_sha256=content,
                        )
                        if writer is None:
                            writer = csv.DictWriter(log, line, lineterminator="\n")
                            writer.writeheader()
                        writer.writerow(line)
                    log.flush()
                    verify(folder, film, pictures)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("player", "pack", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--repeats", type=int, default=3)
    compare(**vars(parser.parse_args()))
