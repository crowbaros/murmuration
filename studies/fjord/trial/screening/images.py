import argparse
import importlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

import unreal_player
from builds import sha
from godot_batch import run_batch
from measure import godot_command, wayland

from .shots import FILMS, FOLLOW_STILLS, MOONLIT_STILL, PLATES, RATE

SIZE = (3840, 2160)
TURNS = {
    "encounter": (14.95, 23.15, 18.8),
    "great": (15.52, 23.78, 19.6),
    "awakening": (17.96, 27.08, 22.8),
}


def track(points, width):
    height = width * 9 // 16
    radius = 36
    weights = np.exp(-0.5 * (np.arange(-radius, radius + 1) / 14.25) ** 2)
    weights /= weights.sum()
    centres = np.asarray(points)
    half = np.asarray([width, height]) / 2
    corners = (
        np.stack(
            [
                np.convolve(
                    np.pad(column, (radius, radius), mode="edge"), weights, mode="valid"
                )
                for column in centres.T
            ],
            axis=1,
        )
        - half
    )
    positions = np.clip(corners, 0, np.asarray(SIZE) - 2 * half)
    if not np.isfinite(positions).all() or np.any(
        np.abs(np.diff(positions, axis=0)) > [6.2, 4.9]
    ):
        raise ValueError("Camera crop jumps during a turn")
    return np.rint(positions * 10).astype(int).ravel().tolist()


def centre(subject, tracks, shot, face):
    group = next(g for g in shot["flocks"] if g["uWind"][1] == (8 if face else 1))
    uv, _ = tracks.positions(shot["common"], group)
    pts = uv * SIZE

    def median(mask):
        return np.median(pts[mask[: len(pts)]], axis=0)

    if face:
        eyes = (
            median(subject.eye & (subject.y > 0))
            + median(subject.eye & (subject.y < 0))
        ) / 2
        return eyes + [0.226, 0.192] * (median(subject.bill) - eyes)
    eye = median(subject.socket)
    return eye + [0.29, 0.252] * (median(subject.tip) - eye)


def turns(scene):
    sys.path.insert(0, str(scene / "source/river"))
    subject = importlib.import_module("awakening_check")
    camera = subject.Scope(640, 360)
    try:
        tracks = subject.Tracks(camera)
        camera.size = SIZE
        for film in FILMS:
            if film.name not in TURNS:
                continue
            start, stop, peak = TURNS[film.name]
            first, last = round(start * RATE), round(stop * RATE)
            face = film.name == "awakening"
            width = 1360 if face else 864
            crop = {
                "begin": first,
                "end": last,
                "peak": round(peak * RATE),
                "width": width,
            }
            for locked in (False, True):
                locations = []
                for f in range(first - 36, last + 37):
                    shot = camera.fetch(
                        film.start + f / RATE,
                        film.moment,
                        film.cue,
                        9801,
                        locked=locked,
                    )
                    locations.append(centre(subject, tracks, shot, face))
                path = track(locations, width)
                crop["fixed" if locked else "moving"] = path[72:-72]
            yield film.name, crop
    finally:
        camera.close()


def series_name(plates):
    if MOONLIT_STILL in plates:
        return "moonlit"
    if plates == FOLLOW_STILLS:
        return "follow"
    return "plates"


def unreal_stills(args, plates):
    folder = args.output / "stills"
    folder.mkdir(exist_ok=True)
    jobs = []
    for plate in plates:
        picture = folder / (plate.name + "-unreal.png")
        if picture.exists():
            raise FileExistsError(picture.name)
        jobs.append(
            {
                "cue": plate.cue,
                "moment": plate.moment,
                "at": plate.at,
                "seed": 9801,
                "width": SIZE[0],
                "height": SIZE[1],
                "png": str(picture),
            }
        )
    name = series_name(plates)
    report = args.output / "logs" / (name + "-unreal.log")
    with (
        tempfile.TemporaryDirectory() as tmp,
        wayland.desktop(Path(tmp), args.output / "logs") as env,
        report.open("w") as log,
    ):
        path = Path(tmp) / "shots.json"
        path.write_text(json.dumps(jobs))
        subprocess.run(
            unreal_player.capture(args.unreal, args.pack, path),
            stdout=log,
            stderr=log,
            env=unreal_player.environment(env),
            check=True,
            timeout=180,
        )
    unreal_player.verify(report.read_text(), sha(args.pack), [1] * len(jobs))


def capture(args, plates):
    folder = args.output / "stills"
    folder.mkdir(exist_ok=True)
    for plate in plates:
        for name in ("native", "godot", "cycles"):
            path = folder / f"{plate.name}-{name}.png"
            if path.exists():
                raise FileExistsError(path.name)
    jobs = []
    for s in plates:
        common = {"cue": s.cue, "moment": s.moment, "at": s.at, "seed": 9801}
        cmd = [args.binary, "still", "--pack", args.pack, "--size", "3840x2160"]
        for field, value in common.items():
            if value != "":
                cmd.extend(["--" + field, str(value)])
        subprocess.run(
            [*cmd, "--output", folder / (s.name + "-native.png")],
            check=True,
            timeout=90,
        )
        jobs.append(
            {
                **common,
                "width": 3840,
                "height": 2160,
                "png": str(folder / (s.name + "-godot.png")),
            }
        )
        if s.cue == "encounter" and args.cycles:
            shutil.copyfile(
                args.cycles / "frames" / (s.name + "-16x9.png"),
                folder / (s.name + "-cycles.png"),
            )
    with (
        tempfile.TemporaryDirectory() as tmp,
        wayland.desktop(Path(tmp), args.output / "logs") as env,
    ):
        path = Path(tmp) / "shots.json"
        path.write_text(json.dumps(jobs))
        name = series_name(plates)
        report = args.output / "logs" / (name + ".log")
        with report.open("w") as log:
            run_batch(
                godot_command(args.godot, args.pack, path, manual_draw=True),
                stdout=log,
                count=len(jobs),
                env=env,
                timeout=180,
            )
    if args.cycles:
        (args.output / "films").mkdir(exist_ok=True)
        dest = args.output / "films/cycles.mp4"
        if dest.exists():
            raise FileExistsError(dest.name)
        shutil.copyfile(args.cycles / "fjord-4k.mp4", dest)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("output", type=Path)
    cli.add_argument("--scene", type=Path)
    cli.add_argument("--unreal", type=lambda value: Path(value).resolve())
    cli.add_argument("--cycles", type=Path)
    for key in ("binary", "godot", "pack"):
        cli.add_argument("--" + key, type=Path)
    subject = cli.add_mutually_exclusive_group()
    subject.add_argument(
        "--follow",
        action="store_true",
        help="Only the four close views of the flock at dusk",
    )
    subject.add_argument(
        "--moonlit", action="store_true", help="Only the open flight under the Moon"
    )
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--eyes-only", action="store_true")
    mode.add_argument("--unreal-only", action="store_true")
    args = cli.parse_args()
    args.output = args.output.resolve()
    (args.output / "logs").mkdir(parents=True, exist_ok=True)
    extra = args.moonlit or args.follow
    if extra and (args.eyes_only or args.cycles):
        cli.error("The additional stills have no crop track or Cycles reference")
    plates = PLATES
    if args.moonlit:
        plates = [MOONLIT_STILL]
    if args.follow:
        plates = FOLLOW_STILLS
    if args.unreal_only:
        if not args.unreal or not args.pack:
            cli.error("Supply --unreal and --pack to draw Unreal stills")
        args.pack = args.pack.resolve()
        unreal_stills(args, plates)
        return
    if not args.scene and not extra:
        cli.error("Supply --scene to compute eye tracks")
    if not args.eyes_only:
        for key in ("binary", "godot", "pack"):
            if not getattr(args, key):
                cli.error("Supply --binary, --pack and --godot to draw stills")
            setattr(args, key, getattr(args, key).resolve())
        capture(args, plates)
        if args.unreal:
            unreal_stills(args, plates)
    if extra:
        return
    data = dict(turns(args.scene.resolve()))
    (args.output / "eyes.json").write_text(
        json.dumps(data, separators=(",", ":")) + "\n"
    )
    print("Turns", list(data))


if __name__ == "__main__":
    main()
