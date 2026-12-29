"""Measure rapid changes along ripple crests before encoding the pictures."""

import argparse
import csv
import hashlib
import subprocess
from pathlib import Path

import numpy as np

# Moment, elapsed seconds, optional directed flight.
SHOTS = {
    "Inlet": (383600, 67, None),
    "Sunset": (1150, 0, None),
    "Moon": (7632, 35, None),
    "Moonlight": (7632, 35, None),
    "Cove": (28940, 23, "cove"),
    "Crosswind": (383600, 56, "crosswind"),
    "Bank": (383600, 53, "crosswind"),
    "Descent": (1150, 121, None),
    "Wind": (691, 38, None),
}
SIZES = ("816x459", "1920x1080", "3840x2160")
RATE = 240


def panel(width, height, view, fixed):
    # Each panel is a crop at the resolution of the full film. The
    # camera, depth of field and reflection buffers stay in that film.
    left, top, bottom, columns = 0.30, 0.90, 1, 9
    if view == "Moonlight":
        left = 0.54
    if view in ("Cove", "Descent") and not fixed:
        left, top, bottom, columns = 0.405, 0.79, 0.88, 6
    if view in ("Bank", "Crosswind"):
        if fixed:
            left, top, bottom = 0.368, 0.71, 0.91
        elif view == "Bank":
            left, top = 0.35, 0.911
        else:
            left, top, bottom = 0.348, 0.545, 0.759
    if view == "Wind" and not fixed:
        left, top = 0.17, 0.907
    pitch = round(width / 34)
    y = round(height * top)
    return round(width * left), y, pitch * columns, round(height * bottom) - y, pitch


def spectrum(data):
    # Rows stay separate. Subtract each strip's own mean before tapering
    # both ends. A one-second record gives bins a hertz apart.
    assert len(data) == RATE
    window = np.hanning(RATE)
    signal = (data - data.mean(0)) * window[:, None, None]
    transform = np.fft.rfft(signal, axis=0)
    power = np.square(abs(transform)).mean(axis=(1, 2)) / (RATE * (window @ window))
    power[1:-1] *= 2  # Include the negative frequencies once.
    return power


def metrics(data, power):
    def error(k):
        midpoint = 0.5 * (data[: -2 * k] + data[2 * k :])
        return float(np.abs(data[k:-k] - midpoint).mean())

    return {
        "step60": error(RATE // 120),
        "step30": error(RATE // 60),
        "above30": float(np.sqrt(power[31:].sum())),
        "above15": float(np.sqrt(power[16:].sum())),
        "above3": float(np.sqrt(power[4:].sum())),
        "half": float(np.abs(data[: RATE // 2] - data[RATE // 2 :]).mean()),
    }


def render(player, pack, view, fixed, width, height):
    moment, start, cue = SHOTS[view]
    x, y, w, h, pitch = panel(width, height, view, fixed)
    cmd = [
        player,
        "record",
        "--pack",
        pack,
        "--size",
        f"{width}x{height}",
        "--panels",
        f"{w}x{h}+{x}+{y}",
        "--panel-size",
        f"{w}x{h}",
        "--flock",
        "0",
        "--weather",
        "changing",
        "--seed",
        "9801",
        "--moment",
        str(moment),
        "--at",
        str(start),
        "--fps",
        str(RATE),
        "--frames",
        str(RATE),
    ]
    cmd += ["--cue", cue] if cue else ["--natural"]
    if fixed:
        cmd.append("--locked")
    data = subprocess.check_output(cmd, timeout=180)
    frames = np.frombuffer(data, "u1").reshape(RATE, h, w, 4)
    assert frames[..., 3].min() == 255
    strips = np.empty((RATE, h, w // pitch), "f")
    stats = []
    # Work in 8-bit display luma, before chroma subsampling and compression.
    weights = np.array([0.2126, 0.7152, 0.0722], "f")
    for j, frame in enumerate(frames):
        light = frame[..., :3].astype("f") @ weights
        strips[j] = light.reshape(h, -1, pitch).mean(-1)
        stats.append(
            (
                light.mean(),
                np.abs(np.diff(light, axis=0)).mean(),
                np.abs(np.diff(light, axis=1)).mean(),
                light.max(),
            )
        )
    mean, across, along, _ = np.mean(stats, axis=0)
    power = spectrum(strips)
    return {
        "view": view,
        "camera": "shore" if fixed else "moving",
        "width": width,
        "height": height,
        "samples": RATE,
        "mean": float(mean),
        "across": float(across),
        "along": float(along),
        "peak": float(max(p for _, _, _, p in stats)),
        **metrics(strips, power),
        "rgba": hashlib.sha256(data).hexdigest(),
    }, power


def write(folder, results):
    folder.mkdir()
    with (
        (folder / "samples.csv").open("x", newline="") as samples,
        (folder / "power.csv").open("x", newline="") as bins,
    ):
        table = None
        waves = csv.writer(bins, lineterminator="\n")
        waves.writerow(["view", "camera", "width", "height", *range(RATE // 2 + 1)])
        for row, power in results:
            if table is None:
                table = csv.DictWriter(samples, list(row), lineterminator="\n")
                table.writeheader()
            table.writerow(
                {k: round(v, 6) if isinstance(v, float) else v for k, v in row.items()}
            )
            key = [row[k] for k in ("view", "camera", "width", "height")]
            waves.writerow([*key, *(f"{v:.11g}" for v in power)])
            print(*key, "above 30 Hz", round(float(row["above30"]), 3), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("player", type=Path)
    parser.add_argument("pack", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--views", choices=SHOTS, nargs="+", default=list(SHOTS))
    parser.add_argument("--sizes", choices=SIZES, nargs="+", default=SIZES)
    args = parser.parse_args()
    write(
        args.destination,
        (
            render(
                args.player.resolve(),
                args.pack,
                view,
                fixed,
                *map(int, size.split("x")),
            )
            for size in args.sizes
            for view in args.views
            for fixed in (False, True)
        ),
    )


if __name__ == "__main__":
    main()
