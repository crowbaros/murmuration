import argparse
import json
import math
import shutil
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from scipy.spatial.transform import Rotation

from check_loft import CAMERAS, vector
from choreography import BLINKS, FPS, SECONDS, framing, membrane
from live import delivery
from loft_take import flags, verify_log
from plumage import pose
from shoot import dimensions

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent / "trial"))
from builds import sha
from measure import baseline, sample_for, wayland
from report import live_sensors, rows
from windows import configure, measured_panels, presented_frames


def prepare(project, observer, destination):
    if destination.resolve().is_relative_to(project.resolve()):
        raise ValueError("Keep the test copy outside the editor project")
    if (
        not (project / "Lookout.tscn").is_file()
        or not (project / ".godot/imported").is_dir()
    ):
        raise ValueError("Build the editable scene first")
    if (project / ".godot/extension_list.cfg").exists():
        raise ValueError("Start with an uninstrumented study")
    destination.mkdir(parents=True)
    app = destination / "Lookout"
    shutil.copytree(
        project, app, ignore=shutil.ignore_patterns("editor", "shader_cache", "*.tmp")
    )
    (app / "runtime").mkdir()
    shutil.copyfile(observer, app / "runtime/libfjord_godot.so")
    shutil.copyfile(HERE.parent / "godot/fjord.gdextension", app / "fjord.gdextension")
    shutil.copyfile(HERE / "loft_live.gd", app / "tools/live.gd")
    (app / ".godot/extension_list.cfg").write_text("res://fjord.gdextension\n")
    files = {
        str(f.relative_to(app)): sha(f)
        for f in sorted(app.rglob("*"))
        if f.is_file() and ".godot" not in f.relative_to(app).parts
    }
    (destination / "inputs.json").write_text(json.dumps(files, indent=2) + "\n")


def motion(track, events, readings):
    samples = np.array(readings, dtype=float)
    if samples.shape != (len(events), 12) or not np.isfinite(samples).all():
        raise ValueError("Incomplete Godot gesture")
    if not np.array_equal(samples[:, 0], [float(row["world_s"]) for row in events]):
        raise ValueError("Unmatched pose and draw times")
    times = np.clip(samples[:, 0], 0, SECONDS)
    lenses = [framing(t, track) for t in times]
    positions = vector([v.eye for v in lenses])
    reference = Rotation.from_euler(
        "xyz", [pose(t)["Gaze"][0] for t in times], degrees=True
    )
    head = Rotation.from_quat(samples[:, 1:5])
    frame = np.arange(SECONDS * FPS + 1) / FPS
    lid = np.interp(times, frame, [membrane(i) for i in frame])
    errors = {
        "angle_deg": np.rad2deg((reference.inv() * head).magnitude()),
        "blink": abs(samples[:, 5] - lid),
        "water_s": abs(samples[:, 6] - times),
        "lens_deg": abs(
            samples[:, 7]
            - np.rad2deg(2 * np.arctan(18 / np.array([v.focal for v in lenses])))
        ),
        "focus_mm": 1000
        * abs(samples[:, 8] - 0.046 - np.array([v.focus for v in lenses]) / 100),
        "position_mm": 1000 * np.linalg.norm(samples[:, 9:12] - positions, axis=1),
    }
    limits = {
        "angle_deg": 0.05,
        "blink": 0.00003,
        "water_s": 0.000002,
        "lens_deg": 0.0002,
        "focus_mm": 0.015,
        "position_mm": 0.015,
    }
    peak = {k: float(v.max()) for k, v in errors.items()}
    for key, value in peak.items():
        if value > limits[key]:
            raise ValueError(f"Check Godot {key} at {value:g}")
    return {
        "maximum_errors": peak,
        "yaw_span_deg": float(np.ptp(head.as_euler("xyz", degrees=True)[:, 2])),
        "drawn_blinks": int((samples[:, 5] > 0.5).sum()),
    }


def lid_samples(clip, readings, feedback):
    times = [
        float(row["world_s"])
        for row, *_ in presented_frames(clip, feedback)
        if readings[int(row["frame"]) - 1][5] > 0.5
    ]
    return [sum(abs(t - c) < 0.15 for t in times) for c in BLINKS]


def check_surface(text, mode):
    size = f"{mode['width']}x{mode['height']}"
    reports = [line for line in text.splitlines() if line.startswith("Window ")]
    if reports != [f"Window {size} · Vulkan {size}"]:
        raise ValueError("Check the Godot window and Vulkan surface sizes")


def review(directory, modes, camera, settle, cap):
    table = directory / "timing/windows.csv"
    _, _, answers = measured_panels(
        table, modes, settle, SECONDS, directory / "timing/feedback.csv"
    )
    events = list(rows(table))
    log = (directory / "godot.log").read_text()
    verify_log(log, camera, len(events))
    check_surface(log, modes[0]["current_mode"])
    if (
        not math.isclose(float(events[0]["world_s"]), -settle)
        or float(events[-1]["world_s"]) < SECONDS
    ):
        raise ValueError("Missing the opening or closing hold")
    mode = modes[0]["current_mode"]
    for n, row in enumerate(events, 1):
        if (
            int(row["frame"]) != n
            or int(row["submission"]) != n
            or int(row["width"]) != mode["width"]
            or int(row["height"]) != mode["height"]
            or int(row["paths"]) != 0
        ):
            raise ValueError(f"Inconsistent Godot frame {n}")
    readings = json.loads((directory / "gesture.json").read_text())
    performance = motion(CAMERAS[camera], events, readings)
    clip = [row for row in events if 0 <= float(row["world_s"]) < SECONDS]
    return {
        "gesture": performance,
        "presented_lid_samples": lid_samples(clip, readings, answers),
        **delivery(clip, cap, answers),
    }


def observe(cmd, env, output, settle, ambient):
    with (
        (output / "godot.log").open("x") as stream,
        subprocess.Popen(cmd, env=env, stdout=stream, stderr=stream) as process,
    ):
        try:
            started = time.monotonic()
            while not (output / "timing/windows.csv").exists():
                if process.poll() is not None or time.monotonic() - started > 180:
                    raise RuntimeError("No frame timings. Check godot.log")
                time.sleep(0.02)
            if ambient:
                sample_for(output / "sensors.csv", settle + SECONDS, process)
            if process.wait(timeout=settle + SECONDS + 60):
                raise RuntimeError("Godot exited unsuccessfully. Check godot.log")
        finally:
            wayland.stop(process)
    return time.monotonic() - started


def trial(args):
    if not 1 <= args.settle <= 600 or not 0 <= args.ambient <= 600:
        raise ValueError(
            "Use a positive settling period and at most 600 seconds per interval"
        )
    build = args.build.resolve()
    study = build / "Lookout"
    sources = json.loads((build / "inputs.json").read_text())
    for source, key in sources.items():
        if sha(study / source) != key:
            raise ValueError("Changed study inputs")
    output = args.output.resolve()
    output.mkdir(parents=True)
    request = output / "job.json"
    job = {
        "camera": args.camera,
        "output": str(output),
        "settle": args.settle,
        "cap": args.cap,
    }
    request.write_text(json.dumps(job) + "\n")
    binary = args.godot.resolve(strict=True)
    cmd = flags(binary, study, args.size, request, "tools/live.gd")
    meta = {
        "track": CAMERAS[args.camera],
        "fps": args.cap,
        "settle_s": args.settle,
        "duration_s": SECONDS,
        "engine": sha(binary),
        "sources": sha(build / "inputs.json"),
        "observer": sources["runtime/libfjord_godot.so"],
    }
    with TemporaryDirectory() as runtime, wayland.desktop(Path(runtime), output) as env:
        modes = configure(env, [(*args.size, FPS, 1)])
        env.pop("DBUS_SESSION_BUS_ADDRESS", None)
        for key in (
            "HOME",
            "XDG_CONFIG_HOME",
            "XDG_DATA_HOME",
            "XDG_STATE_HOME",
            "XDG_CACHE_HOME",
        ):
            folder = build / "profile" / key
            folder.mkdir(parents=True, exist_ok=True)
            env[key] = str(folder)
        if args.ambient:
            baseline(output, args.ambient)
        meta["process_s"] = observe(cmd, env, output, args.settle, args.ambient)
    data = review(output, modes, args.camera, args.settle, args.cap)
    if args.ambient:
        data.update(live_sensors(output, args.settle, SECONDS))
    data.update(meta, mode=modes[0])
    (output / "live.json").write_text(
        json.dumps(data, indent=2, allow_nan=False) + "\n"
    )
    p = data["presentation"]
    print(
        f"{p['presented']} presentations, {p['within_125_pct']:.3f}% within 125% of budget"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="action", required=True)
    stage = sub.add_parser("prepare")
    stage.add_argument("project", type=Path)
    stage.add_argument("observer", type=Path)
    stage.add_argument("destination", type=Path)
    timed = sub.add_parser("trial")
    timed.add_argument("godot", type=Path)
    timed.add_argument("build", type=Path)
    timed.add_argument("output", type=Path)
    timed.add_argument("--camera", choices=CAMERAS, default="Approach")
    timed.add_argument("--size", type=dimensions, default="3840x1600")
    timed.add_argument("--cap", type=int, choices=(30, 60), default=60)
    timed.add_argument("--settle", type=int, default=60)
    timed.add_argument("--ambient", type=int, default=0)
    args = parser.parse_args()
    if args.action == "prepare":
        prepare(args.project, args.observer, args.destination)
    else:
        trial(args)
