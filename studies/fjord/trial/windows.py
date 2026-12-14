import argparse
import json
import math
import subprocess
import tempfile
from collections import Counter
from pathlib import Path

from measure import sha, wayland
from report import cadence, rows

LAYOUTS = {
    "uhd": (60, [(3840, 2160, 60, 1)], []),
    "pair": (60, [(3840, 2160, 60, 1), (3840, 2160, 60, 1)], ["--adaptive"]),
    "mixed": (120, [(1920, 1080, 60, 1), (1440, 900, 75, 1.25)], ["--adaptive"]),
    "fast": (120, [(1920, 1080, 120, 1)], []),
    "gentle": (30, [(1920, 1080, 60, 1)], ["--gentle", "--dim"]),
}


def configure(env, outputs):
    def sway(*args):
        data = subprocess.check_output(["swaymsg", "-r", *args], env=env, timeout=5)
        return json.loads(data)

    left = 0
    for i, (w, h, hz, scale) in enumerate(outputs, 1):
        cmd = f"output HEADLESS-{i} mode {w}x{h}@{hz}Hz scale {scale} pos {left} 0"
        if not all(r["success"] for r in sway("-t", "command", "--", cmd)):
            raise RuntimeError(cmd)
        left += round(w / scale)
    if len(outputs) == 1 and not all(
        r["success"] for r in sway("-t", "command", "--", "output HEADLESS-2 disable")
    ):
        raise RuntimeError("Failed to disable second virtual output")
    actual = [v for v in sway("-t", "get_outputs") if v["active"]]
    if len(actual) != len(outputs):
        raise ValueError("Unexpected number of outputs")
    measured = [
        {k: v[k] for k in ("current_mode", "scale", "transform")}
        for v in sorted(actual, key=lambda a: a["rect"]["x"])
    ]
    for (w, h, _, scale), record in zip(outputs, measured, strict=True):
        mode = record["current_mode"]
        if (mode["width"], mode["height"], record["scale"]) != (w, h, scale):
            raise ValueError("Compositor did not apply layout")
    return measured


def review(stamps, modes, cap, warmup, seconds):
    panels = [[] for _ in modes]
    times = {}
    shares = Counter()
    for row in rows(stamps):
        index = int(row["panel"])
        if not 0 <= index < len(modes):
            raise ValueError("Unexpected panel")
        panel = panels[index]
        frame = int(row["frame"])
        batch = int(row["submission"])
        tick = float(row["world_s"])
        if not math.isfinite(tick) or times.setdefault(batch, tick) != tick:
            raise ValueError("Different world times within one submission")
        if panel:
            prior = panel[-1]
            elapsed = float(row["elapsed_ms"]) - float(prior["elapsed_ms"])
            if (
                frame != int(prior["frame"]) + 1
                or batch <= int(prior["submission"])
                or tick <= float(prior["world_s"])
                or not math.isclose(elapsed, float(row["interval_ms"]), abs_tol=0.002)
            ):
                raise ValueError(f"Inconsistent stamps on panel {index} at {frame}")
        shares[batch] += 1
        panel.append(row)
    if not all(panels):
        raise ValueError("No frames for one or more views")
    start = max(float(p[0]["elapsed_ms"]) for p in panels) + 1000 * warmup
    end = start + seconds * 1000
    results = []
    for i, panel in enumerate(panels):
        window = [r for r in panel if start <= float(r["elapsed_ms"]) < end]
        if len(window) < 2 or float(panel[-1]["elapsed_ms"]) < end:
            raise ValueError(f"Incomplete interval on panel {i}")
        sizes = sorted({(int(r["width"]), int(r["height"])) for r in window})
        mode = modes[i]["current_mode"]
        hz = mode["refresh"] / 1000
        if sizes != [(mode["width"], mode["height"])]:
            raise ValueError(f"Panel {i} rendered at unexpected size")
        intervals = [(int(r["frame"]), float(r["interval_ms"])) for r in window[1:]]
        results.append(
            {
                "mode": modes[i],
                "shared_frames": sum(shares[int(r["submission"])] > 1 for r in window),
                "detail": sorted({r["detail"] for r in window}),
                "maximum_paths": max(int(r["paths"]) for r in window),
                "first_world_s": float(window[0]["world_s"]),
                "last_world_s": float(window[-1]["world_s"]),
                **cadence(intervals, min(cap, hz)),
            }
        )
    return results


def exercise(args, folder, layout, env):
    cap, outputs, extra = LAYOUTS[layout]
    modes = configure(env, outputs)
    table = folder / "windows.csv"
    log_path = folder / "runtime.log"
    cmd = [
        args.binary,
        "--pack",
        args.pack,
        "--cue",
        "gathering",
        "--at",
        "27",
        "--span",
        "--stats",
        "--fps",
        str(cap),
        "--timings",
        table,
        *extra,
    ]
    with (
        log_path.open("w") as log,
        subprocess.Popen(cmd, env=env, stderr=log) as player,
    ):
        try:
            wayland.wait(
                lambda: all(
                    f"panel={i} frame=1 " in log_path.read_text()
                    for i in range(len(outputs))
                ),
                "Missing initial frame",
                timeout=30,
            )
            try:
                player.wait(timeout=args.seconds + args.warmup + 0.6)
            except subprocess.TimeoutExpired:
                subprocess.run(
                    ["wtype", "-s", "150", "-k", "Escape", "-s", "150"],
                    env=env,
                    check=True,
                    timeout=5,
                )
            if player.wait(timeout=5):
                raise RuntimeError("Presentation trial did not close cleanly")
        finally:
            wayland.stop(player)
    return {
        "cap": cap,
        "extra": extra,
        "panels": review(table, modes, cap, args.warmup, args.seconds),
    }


def main():
    parser = argparse.ArgumentParser()
    for key in ("binary", "pack", "output"):
        parser.add_argument(key, type=Path)
    parser.add_argument(
        "--layouts", nargs="+", choices=list(LAYOUTS), default=list(LAYOUTS)
    )
    parser.add_argument("--seconds", type=int, default=60)
    parser.add_argument("--warmup", type=int, default=10)
    args = parser.parse_args()
    if args.seconds < 1 or args.warmup < 0:
        parser.error("Invalid duration")
    args.binary = args.binary.resolve()
    args.pack = args.pack.resolve()
    args.output = args.output.resolve()
    args.output.mkdir(parents=True)
    result = {
        "pack": sha(args.pack),
        "executable": sha(args.binary),
        "seconds": args.seconds,
        "warmup": args.warmup,
        "layouts": {},
    }
    for layout in args.layouts:
        folder = args.output / layout
        folder.mkdir()
        print(layout, flush=True)
        with (
            tempfile.TemporaryDirectory() as tmp,
            wayland.desktop(Path(tmp), folder) as env,
        ):
            run = exercise(args, folder, layout, env)
        result["layouts"][layout] = run
        for panel in run["panels"]:
            print(
                panel["mode"],
                panel["interval_ms"],
                round(panel["within_125_pct"], 3),
                flush=True,
            )
        (args.output / "summary.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
