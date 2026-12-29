import argparse
import json
import math
import subprocess
import tempfile
import time
from collections import Counter
from itertools import pairwise
from pathlib import Path

from measure import baseline, sample_for, sha, wayland
from report import cadence, distribution, live_sensors, rows
from shots import DESK_PANELS, SIZES

BASELINE_LAYOUTS = {
    "uhd": (60, [(3840, 2160, 60, 1)], []),
    "5k": (60, [(*SIZES["5k"], 60, 1.25)], ["--adaptive"]),
    "pair": (60, [(3840, 2160, 60, 1), (3840, 2160, 60, 1)], ["--adaptive"]),
    "odd4k": (60, [(3841, 2160, 60, 1), (3839, 2160, 60, 1)], ["--adaptive"]),
    "desk": (60, [(w, h, 60, 1) for _, _, w, h in DESK_PANELS], ["--adaptive"]),
    "mixed": (120, [(1920, 1080, 60, 1), (1440, 900, 75, 1.25)], ["--adaptive"]),
    "fast": (120, [(1920, 1080, 120, 1)], []),
    "solo144": (144, [(1440, 900, 144, 1.25)], ["--adaptive"]),
    "mixed120": (120, [(1920, 1080, 60, 1), (1440, 900, 120, 1.25)], ["--adaptive"]),
    "mixed144": (144, [(1920, 1080, 60, 1), (1440, 900, 144, 1.25)], ["--adaptive"]),
    "unscaled144": (144, [(1920, 1080, 60, 1), (1440, 900, 144, 1)], ["--adaptive"]),
    "gentle": (30, [(1920, 1080, 60, 1)], ["--gentle", "--dim"]),
    "ultrawide": (60, [(5120, 1440, 60, 1)], ["--adaptive"]),
    "triple": (60, [(3840, 2160, 60, 1)] * 3, ["--adaptive"]),
    "stacked": (60, [(3840, 2160, 60, 1)] * 2, ["--adaptive"]),
    "portrait": (60, [(3840, 2160, 60, 1.5), (1440, 2560, 60, 1.25)], ["--adaptive"]),
    "8k": (60, [(7680, 4320, 60, 1)], ["--adaptive"]),
}

LAYOUTS = {
    **BASELINE_LAYOUTS,
    "hd": (60, [(1920, 1080, 60, 1)], ["--adaptive"]),
    "hdpair": (60, [(1920, 1080, 60, 1), (1920, 1080, 120, 1)], ["--adaptive"]),
    "qhd": (60, [(2560, 1440, 60, 1)], ["--adaptive"]),
    "wide": (60, [(3440, 1440, 60, 1)], ["--adaptive"]),
    "doublewide": (60, [(7680, 2160, 60, 1)], ["--adaptive"]),
}


def configure(env, outputs, *, layout=None):
    def sway(*args):
        data = subprocess.check_output(["swaymsg", "-r", *args], env=env, timeout=5)
        return json.loads(data)

    for _ in range(2, len(outputs)):
        if not all(r["success"] for r in sway("-t", "command", "--", "create_output")):
            raise RuntimeError("Failed to add virtual output")
    left = top = 0
    positions = []
    for i, (w, h, hz, scale) in enumerate(outputs, 1):
        if layout == "desk":
            left, top = DESK_PANELS[i - 1][:2]
        positions.append((left, top))
        cmd = f"output HEADLESS-{i} mode {w}x{h}@{hz}Hz scale {scale} pos {left} {top}"
        if not all(r["success"] for r in sway("-t", "command", "--", cmd)):
            raise RuntimeError(cmd)
        if layout == "stacked":
            top += round(h / scale)
        else:
            left += round(w / scale)
    if len(outputs) == 1 and not all(
        r["success"] for r in sway("-t", "command", "--", "output HEADLESS-2 disable")
    ):
        raise RuntimeError("Failed to disable second virtual output")
    actual = [v for v in sway("-t", "get_outputs") if v["active"]]
    if len(actual) != len(outputs):
        raise ValueError("Unexpected number of outputs")
    measured = [
        {k: v[k] for k in ("current_mode", "scale", "transform", "rect")}
        for v in sorted(actual, key=lambda a: (a["rect"]["x"], a["rect"]["y"]))
    ]
    for (w, h, hz, scale), position, record in zip(
        outputs, positions, measured, strict=True
    ):
        mode = record["current_mode"]
        rect = record["rect"]
        if (mode["width"], mode["height"], mode["refresh"], record["scale"]) != (
            w,
            h,
            round(hz * 1000),
            scale,
        ) or (rect["x"], rect["y"]) != position:
            raise ValueError("Compositor did not apply layout")
    return measured


def feedback_log(path, submitted):
    answered = {}
    groups = {}
    for row in rows(path):
        key = (int(row["panel"]), int(row["frame"]), int(row["submission"]))
        if key in answered or key not in submitted:
            raise ValueError("Duplicate or unknown presentation callback")
        if row["status"] == "presented":
            tick = int(row["relative_ns"])
            refresh = int(row["refresh_ns"])
            flags = int(row["flags"])
            if min(flags, refresh) < 0:
                raise ValueError("Invalid presentation data")
            answered[key] = (tick, refresh, flags)
            groups.setdefault(key[2], []).append(tick)
        elif row["status"] == "discarded" and not any(
            row[k] for k in ("relative_ns", "refresh_ns", "flags")
        ):
            answered[key] = None
        else:
            raise ValueError("Invalid presentation callback")
    return answered, groups


def presented_frames(window, feedback):
    answered, _ = feedback
    for row in window:
        key = (int(row["panel"]), int(row["frame"]), int(row["submission"]))
        if key not in answered:
            raise ValueError("Missing presentation callback during measurement")
        result = answered[key]
        if result is None:
            continue
        time, period, kind = result
        yield row, time, period, kind


def presentation(window, hz, feedback):
    _, groups = feedback
    presented = []
    refresh = set()
    flags = Counter()
    skew = []
    for row, tick, period, kind in presented_frames(window, feedback):
        presented.append((int(row["frame"]), tick))
        refresh.add(period)
        flags[kind] += 1
        peers = groups[int(row["submission"])]
        if len(peers) > 1:
            skew.append((max(peers) - min(peers)) / 1e6)
    intervals = [
        (frame, (time - previous) / 1e6)
        for (_, previous), (frame, time) in pairwise(presented)
    ]
    return {
        "presented": len(presented),
        "discarded": len(window) - len(presented),
        "refresh_ns": sorted(refresh),
        "flags": dict(sorted(flags.items())),
        "shared_presentations": len(skew),
        "presentation_skew_ms": distribution(skew),
        **cadence(intervals, hz),
    }


def measured_panels(stamps, modes, warmup, seconds, feedback):
    panels = [[] for _ in modes]
    times = {}
    shares = Counter()
    submitted = set()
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
        submitted.add((index, frame, batch))
        panel.append(row)
    if not all(panels):
        raise ValueError("No frames for one or more views")
    start = max(float(p[0]["elapsed_ms"]) for p in panels) + 1000 * warmup
    end = start + seconds * 1000
    measured = []
    callbacks = feedback_log(feedback, submitted) if feedback else None
    for i, panel in enumerate(panels):
        window = [r for r in panel if start <= float(r["elapsed_ms"]) < end]
        if len(window) < 2 or float(panel[-1]["elapsed_ms"]) < end:
            raise ValueError(f"Incomplete interval on panel {i}")
        sizes = sorted({(int(r["width"]), int(r["height"])) for r in window})
        mode = modes[i]["current_mode"]
        if sizes != [(mode["width"], mode["height"])]:
            raise ValueError(f"Panel {i} rendered at unexpected size")
        measured.append(window)
    return measured, shares, callbacks


def review(stamps, modes, cap, warmup, seconds, feedback=None):
    measured, shares, callbacks = measured_panels(
        stamps, modes, warmup, seconds, feedback
    )
    results = []
    for mode, window in zip(modes, measured, strict=True):
        hz = mode["current_mode"]["refresh"] / 1000
        intervals = [(int(r["frame"]), float(r["interval_ms"])) for r in window[1:]]
        results.append(
            {
                "mode": mode,
                "shared_frames": sum(shares[int(r["submission"])] > 1 for r in window),
                "detail": sorted({r["detail"] for r in window}),
                "maximum_paths": max(int(r["paths"]) for r in window),
                "first_world_s": float(window[0]["world_s"]),
                "last_world_s": float(window[-1]["world_s"]),
                **cadence(intervals, min(cap, hz)),
            }
        )
        if callbacks is not None:
            results[-1]["presentation"] = presentation(window, min(cap, hz), callbacks)
    return results


def direction(moment, natural, cue=None):
    flags = ["--cue", cue] if cue else []
    if moment is not None:
        if not math.isfinite(moment) or abs(moment) >= 1e10:
            raise ValueError("Invalid world time")
        flags.extend(["--moment", str(moment)])
    elif not cue:
        flags = ["--cue", "gathering", "--at", "27"]
    if natural:
        flags.append("--natural")
    return flags


def live_options(parser, warmup):
    parser.add_argument("--seconds", type=int, default=60)
    parser.add_argument("--warmup", type=int, default=warmup)
    parser.add_argument("--sensors", action="store_true")
    parser.add_argument("--baseline", type=int, default=60)
    args = parser.parse_args()
    if args.seconds < 1 or args.warmup < 0 or args.baseline < 1:
        parser.error("Invalid duration")
    return args


def watch(cmd, env, log_path, markers, args):
    duration = args.warmup + args.seconds
    if args.sensors:
        baseline(log_path.parent, args.baseline)
    with (
        log_path.open("w") as log,
        subprocess.Popen(cmd, env=env, stdout=log, stderr=log) as player,
    ):
        try:
            wayland.wait(
                lambda: (
                    player.poll() is not None
                    or all(key in log_path.read_text() for key in markers)
                ),
                "Missing initial frame",
                timeout=30,
            )
            deadline = time.monotonic() + duration + 0.6
            if args.sensors:
                sample_for(log_path.parent / "sensors.csv", duration, player)
            try:
                player.wait(timeout=max(0, deadline - time.monotonic()))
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
    if args.sensors:
        return live_sensors(log_path.parent, args.warmup, args.seconds)
    return {}


def refresh_option(parser):
    parser.add_argument(
        "--refresh",
        type=float,
        nargs="+",
        help="Virtual rates in panel order, in Hz to three decimal places",
    )


def settings(layout, cap=None, refresh=None):
    default_cap, outputs, extra = LAYOUTS[layout]
    if cap is None:
        cap = default_cap
    if not 1 <= cap <= 360:
        raise ValueError("Use a frame cap of 1 to 360 fps")
    if refresh is not None:
        if len(refresh) != len(outputs) or not all(
            1 <= hz <= 360 and hz == round(hz, 3) for hz in refresh
        ):
            raise ValueError(
                f"Use one refresh rate of 1 to 360 Hz per output in {layout}, "
                "to three decimal places"
            )
        outputs = [
            (w, h, hz, scale)
            for (w, h, _, scale), hz in zip(outputs, refresh, strict=True)
        ]
    return cap, outputs, extra


def exercise(args, folder, layout, env, flight, *, cap=None, refresh=None):
    cap, outputs, extra = settings(layout, cap, refresh)
    modes = configure(env, outputs, layout=layout)
    table = folder / "windows.csv"
    feedback = folder / "feedback.csv" if args.feedback else None
    log_path = folder / "runtime.log"
    cmd = [
        args.binary,
        "--pack",
        args.pack,
        *flight,
        "--span",
        "--stats",
        "--fps",
        str(cap),
        "--timings",
        table,
        *extra,
    ]
    if feedback:
        cmd.extend(["--feedback", feedback])
    markers = [f"panel={i} frame=1 " for i in range(len(outputs))]
    readings = watch(cmd, env, log_path, markers, args)
    return {
        **readings,
        "cap": cap,
        "extra": extra,
        "panels": review(table, modes, cap, args.warmup, args.seconds, feedback),
    }


def main():
    parser = argparse.ArgumentParser()
    for key in ("binary", "pack", "output"):
        parser.add_argument(key, type=Path)
    parser.add_argument(
        "--layouts", nargs="+", choices=list(LAYOUTS), default=list(BASELINE_LAYOUTS)
    )
    parser.add_argument("--feedback", action="store_true")
    parser.add_argument("--cap", type=int, help="Override the player cap in fps")
    refresh_option(parser)
    parser.add_argument(
        "--moment", type=float, help="Start the flight at this world time"
    )
    parser.add_argument(
        "--cue", help="Choose a flight or a lens, such as gaze or catchlight"
    )
    parser.add_argument("--natural", action="store_true", help="Omit spectacles")
    args = live_options(parser, warmup=10)
    try:
        flight = direction(args.moment, args.natural, args.cue)
        for layout in args.layouts:
            settings(layout, args.cap, args.refresh)
    except ValueError as error:
        parser.error(str(error))
    args.binary = args.binary.resolve()
    args.pack = args.pack.resolve()
    args.output = args.output.resolve()
    args.output.mkdir(parents=True)
    result = {
        "pack": sha(args.pack),
        "executable": sha(args.binary),
        "seconds": args.seconds,
        "warmup": args.warmup,
        "flight": flight,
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
            run = exercise(
                args, folder, layout, env, flight, cap=args.cap, refresh=args.refresh
            )
        result["layouts"][layout] = run
        for panel in run["panels"]:
            print(
                panel["mode"],
                panel["interval_ms"],
                round(panel["within_125_pct"], 3),
                flush=True,
            )
            if "presentation" in panel:
                values = panel["presentation"]
                print(
                    "presented",
                    values["presented"],
                    "discarded",
                    values["discarded"],
                    "within",
                    round(values["within_125_pct"], 3),
                    "p99",
                    values["interval_ms"]["p99"],
                    flush=True,
                )
        (args.output / "summary.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
