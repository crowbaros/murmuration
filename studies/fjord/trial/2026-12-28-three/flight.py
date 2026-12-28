"""Run one silent three-screen trial on a new private headless Sway desktop."""

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

import screen_visit
from builds import sha
from measure import wayland
from screen_compare import measure, read_visit
from separation import separation
from windows import configure

# Left landscape, portrait at 125%, right landscape. Both landscapes are
# 1920 x 1080 at scale one. Keep the same top edges for every visit.
MODES = ((1920, 1080, 1), (900, 1440, 1.25), (1920, 1080, 1))
PAIRS = (
    # Rates in millihertz, camera and which executable starts the pair.
    ((59_940, 119_880, 60_000), "moving", "reference"),
    ((60_000, 119_880, 59_940), "moving", "grouped"),
    ((119_880, 59_940, 60_000), "fixed", "grouped"),
    ((60_000, 59_940, 119_880), "fixed", "reference"),
    ((59_940, 119_880, 50_000), "moving", "reference"),
    ((50_000, 119_880, 59_940), "moving", "grouped"),
)


def settings(number):
    rates, camera, first = PAIRS[(number - 1) // 2]
    variant = (
        first if number % 2 else "grouped" if first == "reference" else "reference"
    )
    outputs = [
        (w, h, rate / 1000, scale)
        for (w, h, scale), rate in zip(MODES, rates, strict=True)
    ]
    return variant, camera, outputs


def check(folder, pair, number, length, *, hitches=None, timelines=None):
    variant, camera, outputs = settings(number)
    path, meta, labels = read_visit(folder, pair)
    expected = [
        {
            "current_mode": {"width": w, "height": h, "refresh": round(rate * 1000)},
            "scale": scale,
        }
        for w, h, rate, scale in outputs
    ]
    if (
        meta["modes"] != expected
        or meta["declared"]["display"] != "virtual"
        or meta["declared"]["gpu"] != "discrete"
        or meta["declared"]["length"] != length
        or labels
        != {
            "Profile": "Balanced",
            "Power": "unknown",
            "Camera": camera,
            "Spectacles": "off",
        }
    ):
        raise ValueError(f"Different flight settings for visit {number}")
    tracks = [] if timelines is None else timelines
    panels, [whole], costs, _ = measure(
        path, meta, timelines=tracks, gap_ms=8, hitches=hitches
    )
    for p in panels:
        if p["steering"] != 2048 or p["cap"] != 60:
            raise ValueError("Unexpected bird count or frame cap")
    gaps = {
        "all": whole,
        "1-2": separation(*tracks, threshold_ms=8, between=(1, 2)),
        "2-3": separation(*tracks, threshold_ms=8, between=(2, 3)),
    }
    return variant, camera, panels, gaps, costs


def fly(args):
    variant, camera, outputs = settings(args.number)
    binary = args.player.resolve(strict=True)
    pack = args.pack.resolve(strict=True)
    destination = args.output.absolute()
    if destination.exists() or destination.is_symlink():
        raise FileExistsError("Choose a new visit folder")
    pair = sha(binary), sha(pack)
    length = "check" if args.check else "five"
    print(f"Visit {args.number} · {variant} · {camera} · {length}", flush=True)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        with wayland.desktop(root, root) as env:
            if (
                env["WLR_BACKENDS"] != "headless"
                or Path(env["SWAYSOCK"]).parent != root
            ):
                raise RuntimeError("Missing the private Wayland desktop")
            configure(env, outputs)
            subprocess.run(
                [
                    sys.executable,
                    "-BSu",
                    screen_visit.__file__,
                    binary,
                    pack,
                    destination,
                    "--display",
                    "virtual",
                    "--gpu",
                    "discrete",
                    "--profile",
                    "balanced",
                    "--length",
                    length,
                    "--natural",
                    *(["--locked"] if camera == "fixed" else []),
                ],
                env=env,
                check=True,
                timeout=450,
            )
    if pair != (sha(binary), sha(pack)):
        raise ValueError("Player or pack changed during the visit")
    _, _, panels, gaps, _ = check(destination, pair, args.number, length)
    print("Targets", [(p["target_min_ms"], p["target_max_ms"]) for p in panels])
    for name, gap in gaps.items():
        print(
            f"{name} · mean {gap['mean_ms']:.3f} ms · p99 {gap['p99_ms']:.3f} ms"
            f" · same {gap['same_pct']:.2f}% · over 8 ms {gap['gaps']['apart_pct']:.2f}%"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("player", type=Path)
    parser.add_argument("pack", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("number", type=int, choices=range(1, 2 * len(PAIRS) + 1))
    parser.add_argument("--check", action="store_true", help="ten-second setup only")
    fly(parser.parse_args())
