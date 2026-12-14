import argparse
import csv
import hashlib
import importlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager, nullcontext
from pathlib import Path

from shots import series

HERE = Path(__file__).resolve().parent
GODOT = HERE.parent / "godot"
sys.path.insert(0, str(HERE.parent / "native/tests"))
wayland = importlib.import_module("wayland")
FIELDS = "power.draw,temperature.gpu,utilization.gpu,memory.used,clocks.current.graphics,clocks_event_reasons.sw_thermal_slowdown,clocks_event_reasons.hw_thermal_slowdown"


def sha(path):
    with path.open("rb") as data:
        return hashlib.file_digest(data, "sha256").hexdigest()


def scene_hash():
    digest = hashlib.sha256()
    for pattern in (
        "*.gd",
        "*.tscn",
        "project.godot",
        "*.gdextension",
        "runtime/*.spv",
        "runtime/layout.json",
    ):
        for path in sorted(GODOT.glob(pattern)):
            digest.update(path.relative_to(GODOT).as_posix().encode() + b"\0")
            digest.update(bytes.fromhex(sha(path)))
    return digest.hexdigest()


def godot_command(exe, pack, job, *, manual_draw=False, project=GODOT):
    flags = ("--disable-render-loop", "--disable-vsync") if manual_draw else ()
    return [
        exe,
        *flags,
        "--path",
        project,
        "--display-driver",
        "wayland",
        "--rendering-driver",
        "vulkan",
        "--render-thread",
        "safe",
        "--audio-driver",
        "Dummy",
        "--",
        pack,
        job,
    ]


def read_gpu():
    query = subprocess.run(
        [
            "nvidia-smi",
            "-i",
            "0",
            "--query-gpu=" + FIELDS,
            "--format=csv,noheader,nounits",
        ],
        check=True,
        capture_output=True,
        text=True,
        timeout=4,
    )
    return [cell.strip() for cell in query.stdout.strip().split(",")]


def resident(pid):
    try:
        with Path(f"/proc/{pid}/status").open() as status:
            for line in status:
                if line.startswith("VmRSS:"):
                    return int(line.split()[1])
    except (FileNotFoundError, ProcessLookupError):
        return None
    return None


@contextmanager
def sensors(path):
    with path.open("w") as log:
        writer = csv.writer(log)
        writer.writerow(
            [
                "seconds",
                "rss_kib",
                "watts",
                "celsius",
                "utilization",
                "board_mib",
                "clock_mhz",
                "software_thermal",
                "hardware_thermal",
            ]
        )
        start = time.monotonic()

        def sample(pid=None):
            values = read_gpu()
            writer.writerow(
                [
                    f"{time.monotonic() - start:.4f}",
                    resident(pid) if pid else "",
                    *values,
                ]
            )
            log.flush()

        yield sample


def baseline(folder, seconds):
    print("Ambient GPU", seconds, "s", flush=True)
    with sensors(folder / "ambient.csv") as sample:
        start = time.monotonic()
        for index in range(seconds):
            sample()
            time.sleep(max(0, start + index + 1 - time.monotonic()))


def measure(args, job, engine, env):
    dest = args.output / engine / job.name
    dest.mkdir(parents=True, exist_ok=True)
    table = dest / "frames.csv"
    request = job.godot()
    meta = {"engine": engine, "shot": request, "pack": sha(args.pack)}
    if engine == "native":
        cmd = [args.binary, "bench", "--pack", args.pack, *job.native()]
        meta["executable"] = sha(args.binary)
    else:
        request_file = dest / "job.json"
        request_file.write_text(json.dumps([{**request, "csv": str(table)}]))
        cmd = godot_command(args.godot, args.pack, request_file)
        meta["executable"] = sha(args.godot)
        meta["bridge"] = sha(GODOT / "runtime/libfjord_godot.so")
        meta["project"] = scene_hash()
    print(
        engine, job.name, job.size, "frames", job.frames, "warm", job.warmup, flush=True
    )
    budget = job.frames + job.warmup
    timeout = max(120, 80 + budget / job.fps * 1.8)
    origin = None
    completed = None
    table.touch()
    with (
        (dest / "runtime.log").open("w") as log,
        table.open("w") if engine == "native" else nullcontext(log) as output,
    ):
        with subprocess.Popen(cmd, env=env, stdout=output, stderr=log) as player:
            try:
                with sensors(dest / "sensors.csv") as sample:
                    start = time.monotonic()
                    next_sample = start
                    while player.poll() is None:
                        now = time.monotonic()
                        if now - start > timeout:
                            raise TimeoutError(job.name)
                        if (
                            engine == "godot"
                            and completed is None
                            and now - start > (budget / job.fps if job.paced else 5)
                            and "completed 1" in (dest / "runtime.log").read_text()
                        ):
                            completed = now
                        if completed and now - completed > 15:
                            raise TimeoutError(f"Godot did not exit after {job.name}")
                        if origin is None and table.stat().st_size > 112:
                            origin = now - start
                        if args.sensors and now >= next_sample:
                            sample(player.pid)
                            next_sample += 1
                        pause = 0.05 if origin is None else 0.5
                        if args.sensors:
                            pause = min(
                                pause, max(0.001, next_sample - time.monotonic())
                            )
                        try:
                            player.wait(timeout=pause)
                        except subprocess.TimeoutExpired:
                            pass
                    meta["wall_s"] = time.monotonic() - start
                    meta["observed_start_s"] = origin
            finally:
                wayland.stop(player)
        if player.returncode:
            raise RuntimeError(f"{engine} {job.name} exited with {player.returncode}")
    output = (dest / "runtime.log").read_text()
    if "ERROR" in output or meta["pack"] not in output:
        raise RuntimeError(f"{engine} {job.name} reported an error")
    with table.open() as rows:
        if sum(1 for _ in rows) != job.frames + 1:
            raise ValueError(f"{engine} failed to capture {job.frames} frames")
    (dest / "record.json").write_text(json.dumps(meta, indent=2) + "\n")


def run(args, env):
    engines = ["native", "godot"] if args.engine == "both" else [args.engine]
    plan = {s.name: s.godot() for suite in args.suite for s in series(suite)}
    (args.output / "plan.json").write_text(
        json.dumps({"engines": engines, "shots": plan}, indent=2) + "\n"
    )
    if args.sensors and args.baseline:
        baseline(args.output, args.baseline)
    for suite in args.suite:
        for i, job in enumerate(series(suite)):
            for engine in reversed(engines) if i % 2 else engines:
                measure(args, job, engine, env)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--binary", required=True, type=Path)
    parser.add_argument("--pack", required=True, type=Path)
    parser.add_argument("--engine", default="both", choices=("native", "godot", "both"))
    parser.add_argument("--godot", type=Path, default=shutil.which("godot"))
    parser.add_argument(
        "--suite",
        nargs="+",
        choices=("smoke", "matrix", "sustained", "thermal", "power"),
        default=["smoke"],
    )
    parser.add_argument("--sensors", action="store_true")
    parser.add_argument("--baseline", type=int, default=60)
    args = parser.parse_args()
    if len(set(args.suite)) != len(args.suite) or (
        "smoke" in args.suite and "matrix" in args.suite
    ):
        parser.error("Choose suites with distinct shot names")
    if args.baseline < 0:
        parser.error("Baseline duration must be non-negative")
    args.binary = args.binary.resolve()
    args.pack = args.pack.resolve()
    args.output = args.output.resolve()
    if args.engine != "native" and not args.godot:
        parser.error("--godot is required for this run")
    if args.godot:
        args.godot = args.godot.resolve()
    args.output.mkdir(parents=True, exist_ok=False)
    if args.engine == "native":
        run(args, os.environ)
    else:
        with (
            tempfile.TemporaryDirectory() as tmp,
            wayland.desktop(Path(tmp), args.output) as env,
        ):
            run(args, env)


if __name__ == "__main__":
    main()
