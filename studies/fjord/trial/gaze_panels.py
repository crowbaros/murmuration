import argparse
import csv
import hashlib
import json
import math
import re
import subprocess
from dataclasses import dataclass
from itertools import product
from pathlib import Path

from builds import sha
from live_wall import reference_flags
from screening.witness import AWAKENING
from shots import DESK_PANELS, DESK_SIZE, PAIR, PANELS, SUNSET

START = AWAKENING[0].start
RATE = AWAKENING[0].rate
FIRST = 638
FRAMES = 367
CAMERAS = ("moving", "fixed", "shore")
FACE = {"eyes": [820, 820], "brows": 2120, "bill": 6680}
DESKS = {
    **PANELS,
    "desk": (DESK_SIZE, DESK_PANELS),
    "reverse": (DESK_SIZE, ((0, 0, 1440, 2560), (1504, 1480, 1920, 1080))),
    "odd": ((1920, 1080), ((0, 0, 817, 1080), (817, 0, 1103, 1080))),
    "unequal": ((3840, 1350), ((0, 0, 2400, 1350), (2400, 0, 1440, 1350))),
    "scaled": ((5568, 3072), (PAIR[0], (3840, 0, 1728, 3072))),
    "upper": ((6400, 3200), ((0, 0, 2400, 3200), (2560, 0, 3840, 2160))),
    "super": ((10240, 1440), ((0, 0, 5120, 1440), (5120, 0, 5120, 1440))),
    "tall": ((1080, 3840), ((0, 0, 1080, 1920), (0, 1920, 1080, 1920))),
    "gap": ((3840, 4536), (PAIR[0], (0, 2376, 3840, 2160))),
    "centre": (
        (9728, 4096),
        ((0, 0, 2304, 4096), (2304, 608, 5120, 2880), (7424, 0, 2304, 4096)),
    ),
    "wall": ((7680, 4320), (*PAIR, (0, 2160, 3840, 2160), (3840, 2160, 3840, 2160))),
}


@dataclass(frozen=True)
class Turn:
    start: float
    first: int
    cue: str = ""

    def at(self, frame):
        return self.start + (self.first + frame) / RATE


DUSK = Turn(START, FIRST)
ANSWER = Turn(SUNSET, 7787, "answer")


def command(name, camera, framed, turn=DUSK):
    size, panels = DESKS[name]
    boxes = [(x, y, x + w, y + h) for x, y, w, h in panels]
    controls = reference_flags(size, boxes)
    args = [
        "track",
        "--moment",
        "0",
        "--at",
        str(turn.at(0)),
        "--fps",
        str(RATE),
        "--frames",
        str(FRAMES),
        "--panels",
        ",".join(f"{w}x{h}+{x}+{y}" for x, y, w, h in panels),
        *controls[:2],
    ]
    if camera == "shore":
        args.extend(["--cue", "lookout"])
    elif camera == "moving" and turn.cue:
        args.extend(["--cue", turn.cue])
    if camera != "moving":
        args.append("--locked")
    if framed:
        args.extend(controls[2:])
    return args


def counts(face):
    values = (*face["eyes"], face["brows"], face["bill"])
    if len(values) != 4 or any(type(n) is not int or n < 0 for n in values):
        raise ValueError("Invalid feature count")
    return values


def summarize(rows, panels, turn=DUSK):
    total = counts(FACE)
    held = set(range(1, panels + 1))
    incomplete = missing = eyes = peak = 0
    identity = None
    camera = []
    for n, row in enumerate(rows):
        time = turn.at(n)
        if row["frame"] != n or not math.isclose(
            row["time"], time, rel_tol=0, abs_tol=1e-7
        ):
            raise ValueError("Unexpected frame or world time")
        (bank,) = [band for band in row["bands"] if band["kind"] == 8]
        points = bank["samples"]
        if len(bank["seed"]) != 4 or not all(map(math.isfinite, bank["seed"])):
            raise ValueError("Invalid flock seed")
        if any(len(p) != 7 or not all(map(math.isfinite, p)) for p in points):
            raise ValueError("Invalid path observation")
        paths = [(point[0], point[-1]) for point in points]
        signature = bank["seed"], paths
        if identity is None:
            identity = signature
        if (
            len(paths) != 12
            or len({i for i, _ in paths}) != 12
            or any(type(i) is not int or not 0 <= i < 38170 for i, _ in paths)
            or signature != identity
            or bank["count"] != 38170
        ):
            raise ValueError("The flock changed identity")
        gaze = bank["gaze"]
        world = tuple(gaze["world"])
        if len(world) != 4 or not all(map(math.isfinite, world)) or min(world[2:]) <= 0:
            raise ValueError("Invalid camera rectangle")
        camera.append(world)
        if counts(gaze["total"]) != total or len(gaze["views"]) != panels:
            raise ValueError("Unexpected anatomy or display count")
        faces = [counts(face) for face in gaze["views"]]
        lost = [
            limit - sum(parts) for limit, parts in zip(total, zip(*faces), strict=True)
        ]
        if min(lost) < 0:
            raise ValueError("More feature birds than the scene contains")
        whole = {i for i, visible in enumerate(faces, 1) if visible == total}
        held &= whole
        incomplete += not whole
        missing += sum(lost[:2]) > 0
        eyes = max(eyes, sum(lost[:2]))
        peak = max(peak, sum(lost))
    if len(rows) != FRAMES:
        raise ValueError("Incomplete turn")
    return {
        "frames": len(rows),
        "whole_panel": next(iter(held), 0),
        "incomplete_frames": incomplete,
        "lost_eye_frames": missing,
        "most_eyes_lost": eyes,
        "most_features_lost": peak,
        "camera_frames": len(set(camera)),
        "camera_sha256": hashlib.sha256(json.dumps(camera).encode()).hexdigest(),
        "identity": identity,
    }


def study(args, turn=DUSK):
    records = []
    controls = {}
    identity = None
    for name, camera, framed in product(DESKS, CAMERAS, (False, True)):
        mode = "panel" if framed else "canvas"
        path = args.output / f"{name}-{camera}-{mode}.jsonl"
        flags = command(name, camera, framed, turn)
        if not args.check_only:
            with path.open("xb") as out:
                subprocess.run(
                    [args.binary, *flags, "--pack", args.pack],
                    check=True,
                    stdout=out,
                    timeout=180,
                )
        with path.open() as stream:
            stats = summarize(
                [json.loads(line) for line in stream], len(DESKS[name][1]), turn
            )
        birds = stats.pop("identity")
        if identity is None:
            identity = birds
        if birds != identity:
            raise ValueError(f"Different flock at {path.name}")
        if camera != "moving" and stats["camera_frames"] != 1:
            raise ValueError(f"The fixed camera moved at {path.name}")
        if not framed:
            controls[name, camera] = stats["camera_sha256"]
        elif camera == "fixed" or (camera == "moving" and not turn.cue):
            if controls[name, camera] != stats["camera_sha256"]:
                raise ValueError(f"Framing the flock moved the camera at {path.name}")
        records.append(
            dict(layout=name, camera=camera, framing=mode, **stats, sha256=sha(path))
        )
        print(name, camera, mode, stats, flush=True)
    return records


def metadata(table, turn=DUSK):
    return {
        "first": turn.first,
        "frames": FRAMES,
        "rate": RATE,
        "start": turn.start,
        **({"cue": turn.cue} if turn.cue else {}),
        "table": sha(table),
        "layouts": DESKS,
        "cameras": CAMERAS,
    }


def verify_manifest(record, table, turn=DUSK):
    info = json.loads(record.read_text())
    for key in ("native", "pack"):
        value = info.pop(key, None)
        if not isinstance(value, str) or not re.fullmatch("[0-9a-f]{64}", value):
            raise ValueError(f"Missing or invalid {key} digest")
    if info != json.loads(json.dumps(metadata(table, turn))):
        raise ValueError("The layout, timing or results table differs from the study")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--pack", type=Path)
    parser.add_argument("--check-only", action="store_true")
    parser.add_argument(
        "--answer", action="store_true", help="Measure the sunset turn in The Answer"
    )
    args = parser.parse_args()
    turn = ANSWER if args.answer else DUSK
    record = args.output / "gaze.json"
    table = args.output / "gaze.csv"
    if args.check_only:
        verify_manifest(record, table, turn)
    else:
        if not args.binary or not args.pack:
            parser.error("Supply --binary and --pack to measure the flight")
        args.binary = args.binary.resolve(strict=True)
        args.pack = args.pack.resolve(strict=True)
        inputs = {"native": sha(args.binary), "pack": sha(args.pack)}
        args.output.mkdir(parents=True)
    rows = study(args, turn)
    if args.check_only:
        with table.open() as stream:
            expected = [{k: str(v) for k, v in row.items()} for row in rows]
            if list(csv.DictReader(stream)) != expected:
                raise ValueError("The projections differ from the results table")
    else:
        if inputs != {"native": sha(args.binary), "pack": sha(args.pack)}:
            raise ValueError("The binary or pack changed during the study")
        with table.open("x", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        with record.open("x") as stream:
            json.dump({**inputs, **metadata(table, turn)}, stream, indent=2)
            stream.write("\n")
        verify_manifest(record, table, turn)
    if any(not r["whole_panel"] for r in rows if r["framing"] == "panel"):
        raise ValueError("The framed gaze left its panel")


if __name__ == "__main__":
    main()
