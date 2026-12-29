"""Run a warmed Open Sky visit on a private UHD output, with or without an encode."""

import argparse
import csv
import subprocess
from pathlib import Path

import inlet
from inlet_report import costs, describe

ORDER = [
    "quiet-1",
    "busy-1",
    "busy-2",
    "quiet-2",
    "quiet-3",
    "busy-3",
    "busy-long",
    "quiet-long",
]
FILM = Path(__file__).resolve().parents[1] / "2026-12-29-inlet/Moving.mp4"


def encode(seconds):
    # Bound the lifetime even if the trial is interrupted. Use software only
    # and discard the encoded stream so the job writes no movie to disk.
    command = [
        "timeout",
        "--kill-after=3",
        str(seconds + 180),
        "nice",
        "-n",
        "10",
        "ffmpeg",
        "-nostdin",
        "-loglevel",
        "error",
        "-stream_loop",
        "-1",
        "-threads",
        "2",
        "-i",
        FILM,
        "-an",
        "-filter_threads",
        "1",
        "-vf",
        "scale=1920:1080",
        "-c:v",
        "libx264",
        "-threads",
        "24",
        "-preset",
        "medium",
        "-f",
        "null",
        "-",
    ]
    return subprocess.Popen(command)


def cpu():
    with Path("/proc/stat").open() as f:
        # Guest ticks are already included in user and nice.
        ticks = list(map(int, f.readline().split()[1:9]))
    return sum(ticks), ticks[3] + ticks[4]


def run(binary, pack, root, name):
    flags = "--take open --layout uhd --cap 60 --pressure --sensors --diagnostics"
    output = root / name
    args = inlet.options([str(binary), str(pack), str(output), *flags.split()])
    # Preserve the filmed launch and its weather. Only the scoring window
    # changes. The flock keeps steering for the full first minute.
    args.warmup = 60
    args.moment += args.warmup
    args.seconds = 1200 if name.endswith("-long") else 300
    job = encode(args.seconds) if name.startswith("busy-") else None
    try:
        before, idle_before = cpu()
        inlet.run(args)
        after, idle_after = cpu()
        if job and job.poll() is not None:
            raise RuntimeError("Background encode stopped before playback ended")
    finally:
        if job:
            inlet.wayland.stop(job)
    # Catch missing or late sensor readings before moving on to the next pair.
    print(costs(output, describe(output)))
    total, idle = after - before, idle_after - idle_before
    with (root / "activity.csv").open("a", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        if not stream.tell():
            writer.writerow(
                ["visit", "total_ticks", "idle_and_iowait_ticks", "busy_pct"]
            )
        writer.writerow([name, total, idle, round(100 * (total - idle) / total, 4)])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("pack", type=Path)
    parser.add_argument("root", type=Path)
    parser.add_argument("visit", choices=ORDER)
    args = parser.parse_args()
    run(args.binary, args.pack, args.root, args.visit)
