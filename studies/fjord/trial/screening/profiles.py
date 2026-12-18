import argparse
import hashlib
import importlib
import json
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

import cv2
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter1d

from builds import sha

from . import audit, capture, theatre, witness

VISIT = witness.LONG_RETURN[0]
SIZE = (1280, 720)
GRID = tuple(side * 2 for side in SIZE)
GLANCES = tuple(VISIT.cameras[0].marks[i][0] for i in (2, -1))
SURVEY = 6 * VISIT.rate
MID = 4 * VISIT.rate
COUNT = 2 * MID
STARTS = tuple(n - MID for n in GLANCES)
CHECKS = sorted({*range(0, COUNT, VISIT.rate), MID - 1, MID + 1, COUNT - 1})
EYE = (0.38, 0.41)
FILM = "films/one-and-many.mp4"
POSTER = "stills/one-and-many.png"
TITLE = "One and Many.html"
REPORT = "checks/one-and-many.json"


@dataclass(frozen=True)
class Turn:
    eye: np.ndarray
    bill: np.ndarray
    length: float


def witness_face(air, context):
    roost = (air.OUT / "roost.bin").read_bytes()
    points = np.frombuffer(
        roost, air.POINT, offset=8, count=int.from_bytes(roost[:4], "little")
    )
    shape = np.fromfile(air.OUT / "unfold.bin", air.AIRSTREAM)
    kind = points["type"] % 32
    eye = (kind == 5) & (points["where"][:, 1] < 0)
    bill = (kind == 11) & (points["where"][:, 0] > 10350)
    chosen = eye | bill
    if not eye.any() or not bill.any() or len(shape) != len(points):
        raise ValueError("Could not find the near eye and bill of the Witness")
    return air.Projection(context, points[chosen], shape[chosen]), eye[chosen]


def survey(scope, view, index, face, swarm, atlas):
    centre = GLANCES[index]
    points = []
    projection, near_eye = face
    for n in range(centre - SURVEY, centre + SURVEY):
        plan = witness.instant(VISIT.shot(view), n)
        shot = scope.fetch(
            plan["at"],
            plan["moment"],
            plan["cue"] or None,
            plan["seed"],
            locked=view.fixed,
            portrait=[0, 0, 0.5, 1],
        )
        if index:
            (group,) = (f for f in shot["flocks"] if f["uWind"][1] == 1)
            xy, depth = swarm.positions(shot["common"], group)
            relevant = (atlas.socket | atlas.tip)[: len(xy)]
            if np.any(depth[relevant] <= 0):
                raise ValueError(f"Flock behind the camera at {n}")
            eye, bill = xy[atlas.socket[: len(xy)]], xy[atlas.tip[: len(xy)]]
        else:
            if not shot["vigil"] or shot["vigil"]["uLookout"][0] != 1:
                raise ValueError(f"Witness missing at {n}")
            xy, _ = projection.project(shot)
            eye, bill = xy[near_eye], xy[~near_eye]
        if not len(eye) or not len(bill):
            raise ValueError(f"Missing landmarks at {n}")
        pair = np.stack([np.median(p, axis=0) for p in (eye, bill)]) * VISIT.size
        if n == centre:
            tip = (
                float(np.quantile(np.vstack([eye, bill])[:, 0], [0.975])[0])
                * VISIT.size[0]
            )
            length = float(tip - pair[0, 0])
        points.append(pair)
    locations = np.asarray(points)
    return Turn(locations[:, 0], locations[:, 1], length)


def frame_head(turn, reference, index):
    if (
        not np.isfinite([reference, turn.length]).all()
        or min(reference, turn.length) <= 0
    ):
        raise ValueError("Invalid length from eye to tip")
    if turn.bill[SURVEY, 0] <= turn.eye[SURVEY, 0]:
        raise ValueError("The bill must point across the inlet")
    focus = gaussian_filter1d(
        turn.eye * 0.81 + turn.bill * 0.19, sigma=22 if index else 36, axis=0
    )
    band = slice(SURVEY - MID, SURVEY + MID)
    frame = np.array(SIZE) / 2
    offsets = np.clip(
        focus[band] + frame * [0.065, 0.072] - frame / 2, 0, VISIT.size - frame
    )
    eye, bill = (((p[band] - offsets) / frame).round(5) for p in (turn.eye, turn.bill))
    offsets = offsets.round(4)
    width = round(VISIT.size[0] * reference / turn.length / 32) * 32
    scale = width / (VISIT.size[0] / 2)
    shape = [width * 2, width * 9 // 16]
    xy = offsets * scale + (eye[MID] * scale / 2 - EYE) * SIZE
    pupil, tip = (
        ((offsets + landmark * frame) * scale - xy) / SIZE for landmark in (eye, bill)
    )
    landmarks = np.vstack([pupil, tip])
    if (
        not np.isfinite(landmarks).all()
        or np.any(landmarks <= 0)
        or np.any(landmarks >= 1)
    ):
        raise ValueError("Eye or bill outside the close view")
    if np.any(xy < 20) or np.any(xy + SIZE + 20 > shape):
        raise ValueError("Close view outside the panorama")
    if np.any(np.abs(np.diff(xy, axis=0)) > 5):
        raise ValueError("Camera would move too fast")
    end = EYE[0] + turn.length * scale / SIZE[0]
    if abs(end - (EYE[0] + reference / frame[0])) > 0.002:
        raise ValueError("Profiles do not agree at the tip of the bill")
    return {
        "tip_x": round(end, 6),
        "shape": shape,
        "portrait": [0, 0, width, shape[1]],
        "xy": xy.round(4).tolist(),
        "eye": pupil.round(6).tolist(),
        "bill": tip.round(6).tolist(),
    }


def lenses(scene):
    sys.path.insert(0, str(scene / "source/river"))
    air = importlib.import_module("air_check")
    atlas = importlib.import_module("awakening_check")
    scope = air.Scope(320, 180)
    try:
        scope.size = VISIT.size
        face = witness_face(air, scope.ctx)
        swarm = atlas.Tracks(scope)
        framing = []
        for view in VISIT.cameras:
            turns = [survey(scope, view, i, face, swarm, atlas) for i in range(2)]
            for i, turn in enumerate(turns):
                framing.append(frame_head(turn, turns[0].length, i))
        return framing
    finally:
        scope.close()


def take(camera, index, framing):
    points = np.array(framing["xy"])
    low = (np.floor((points.min(axis=0) - 12) / 2) * 2).astype(int)
    high = (np.ceil((points.max(axis=0) + SIZE + 12) / 2) * 2).astype(int)
    w, h = framing["shape"]
    begin = STARTS[index]
    shot = capture.interval(VISIT.shot(camera), begin, begin + COUNT)
    shot.update(
        width=w,
        height=h,
        panels=[low.tolist() + (high - low).tolist()],
        portrait_area=framing["portrait"],
    )
    return shot, points - low


def crop(image, origin):
    if np.any(np.asarray(origin) < 0) or np.any(
        np.asarray(origin) + SIZE > image.shape[1::-1]
    ):
        raise ValueError("Close view outside rendered panel")
    x, y = origin
    matrix = np.float64([[1, 0, x], [0, 1, y]])
    result = cv2.warpAffine(
        image,
        matrix,
        SIZE,
        flags=cv2.INTER_LANCZOS4 | cv2.WARP_INVERSE_MAP,
        borderMode=cv2.BORDER_REPLICATE,
    )
    return np.ascontiguousarray(result[:, :, :3])


def tile(grid, position):
    row, col = divmod(position, 2)
    width, height = SIZE
    return grid[
        ..., row * height : (row + 1) * height, col * width : (col + 1) * width, :
    ]


def sources(root, player, pack):
    if not (root / "The Long Return.html").is_file():
        raise ValueError("Build the panorama for The Long Return first")
    binary, content = sha(player), sha(pack)
    for view in VISIT.cameras:
        info = json.loads((root / "films" / (view.name + ".json")).read_text())
        required = {
            "engine": "native",
            "pack": content,
            "executable": binary,
            "shot": VISIT.shot(view),
        }
        if any(info.get(k) != v for k, v in required.items()):
            raise ValueError(f"Recording does not match {view.name}")
    return binary, content


def difference(picture, reference):
    delta = np.abs(picture.astype(np.int16) - reference)
    return {
        "peak": int(delta.max()),
        "mean": round(float(delta.mean()), 7),
        "over12": int((delta.max(axis=2) > 12).sum()),
    }


def record_view(args, position, framing, grid, poster, folder):
    row, index = divmod(position, 2)
    camera = VISIT.cameras[row]
    first = STARTS[index]
    plan, points = take(camera, index, framing)
    name = camera.name + ("-many" if index else "-one")
    _, _, width, height = plan["panels"][0]
    size = ["--panel-size", f"{width}x{height}"]
    raw = tile(grid, position)
    combined = hashlib.sha256()
    marks = set()
    with capture.child(
        capture.native_command(args, plan) + size, stdout=subprocess.PIPE
    ) as process:
        frames = audit.decoded_frames([process.stdout], COUNT, [width * height * 4])
        for n, (data,) in enumerate(frames):
            image = np.frombuffer(data, np.uint8).reshape(height, width, 4)
            part = crop(image, points[n])
            marks.add(hashlib.sha256(part).digest())
            combined.update(part)
            raw[n] = part
        if process.wait(timeout=60) or len(marks) != COUNT:
            raise ValueError(f"Incomplete or repeated frames in {name}")
    survey = []
    for n in CHECKS:
        target = folder / f"{name}-{n}.png"
        original = witness.instant(VISIT.shot(camera), first + n)
        still = dict(plan, at=original["at"], frames=1)
        subprocess.run(
            capture.native_command(args, still, picture=target) + size,
            check=True,
            timeout=120,
        )
        with Image.open(target) as picture:
            if picture.size != (width, height):
                raise ValueError(f"Incorrect panel size in {target.name}")
            sample = crop(np.asarray(picture.convert("RGB")), points[n])
        error = difference(sample, raw[n])
        if error["mean"] >= 0.002 or error["over12"] >= 50:
            raise ValueError(f"Still differs from recorded {name} at {first + n}")
        if n == MID:
            tile(poster, position)[:] = sample
        survey.append(
            {"n": n, "frame": first + n, "digest": sha(target), "comparison": error}
        )
    return name, {
        "position": [row, index],
        "shot": plan,
        "first": first,
        "framing": framing,
        "survey": survey,
        "comparisons": [],
        "sha256": combined.hexdigest(),
    }


def encode(source, film):
    width, height = GRID
    conversion = "scale=in_range=full:out_range=tv:out_color_matrix=bt709:flags=lanczos+accurate_rnd+full_chroma_int,format=yuv420p,setparams=range=tv:color_primaries=bt709:color_trc=iec61966-2-1:colorspace=bt709"
    command = [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-xerror",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-video_size",
        f"{width}x{height}",
        "-framerate",
        str(VISIT.rate),
        "-i",
        source,
        "-an",
        "-map_metadata",
        "-1",
        "-filter_threads",
        "3",
        "-vf",
        conversion,
        "-g",
        str(VISIT.rate),
        "-crf",
        "12",
        "-colorspace",
        "bt709",
        "-color_trc",
        "iec61966-2-1",
        "-color_primaries",
        "bt709",
        "-color_range",
        "tv",
        "-c:v",
        "libx264",
        "-preset",
        "slow",
        "-threads",
        "6",
        "-movflags",
        "+faststart",
        "-video_track_timescale",
        "60000",
        film,
    ]
    subprocess.run(command, check=True, timeout=2100)
    capture.verify(film, GRID, COUNT)
    if audit.describe(film, COUNT)["max_gop_frames"] > VISIT.rate:
        raise ValueError("Keyframes are more than a second apart")


def compare_film(film, grid, views):
    width, height = GRID
    previous = None
    with audit.decode(film, width, height) as stream:
        for n, (data,) in enumerate(
            audit.decoded_frames([stream], COUNT, [width * height * 3])
        ):
            frame = np.frombuffer(data, np.uint8).reshape(height, width, 3)
            for i, name in enumerate(views):
                picture = tile(frame, i)
                if previous is not None and np.array_equal(picture, tile(previous, i)):
                    raise ValueError(f"Repeated frame in {name} at {n}")
                if n in CHECKS:
                    error = difference(picture, tile(grid[n], i))
                    if error["mean"] >= 5:
                        raise ValueError(f"Encoded image differs in {name} at {n}")
                    views[name]["comparisons"].append(dict(frame=n, **error))
            previous = frame


def build(args):
    root = args.output
    binary, content = sources(root, args.binary, args.pack)
    for file in (TITLE, FILM, POSTER, REPORT):
        if (root / file).exists():
            raise FileExistsError(f"Keep the existing {file} or use another screening")
    frames = lenses(args.scene)
    with TemporaryDirectory(dir=root) as tmp:
        folder = Path(tmp)
        for file in (FILM, POSTER, REPORT):
            (folder / file).parent.mkdir()
        width, height = GRID
        source = folder / "together.rgb"
        with source.open("xb") as video:
            os.posix_fallocate(video.fileno(), 0, COUNT * height * width * 3)
        grid = np.memmap(
            source, mode="r+", dtype=np.uint8, shape=(COUNT, height, width, 3)
        )
        poster = np.empty((height, width, 3), dtype=np.uint8)
        views = dict(
            record_view(args, k, lens, grid, poster, folder)
            for k, lens in enumerate(frames)
        )
        grid.flush()
        Image.fromarray(poster).save(folder / POSTER)
        encode(source, folder / FILM)
        compare_film(folder / FILM, grid, views)
        details = {
            "projection": VISIT.size,
            "player": binary,
            "pack": content,
            "fps": VISIT.rate,
            "frames": COUNT,
            "midpoint": MID,
            "dimensions": SIZE,
            "film": sha(folder / FILM),
            "still": sha(folder / POSTER),
            "views": views,
        }
        (folder / REPORT).write_text(
            json.dumps(details, indent=1, allow_nan=False) + "\n"
        )
        theatre.page(
            folder,
            "profiles.html",
            TITLE,
            {
                "frames": COUNT,
                "mid": MID,
                "starts": STARTS,
                "poster": POSTER,
                "movie": FILM,
            },
            credits=(root / "CREDITS.txt").is_file(),
            guide=(root / "README.md").is_file(),
        )
        for file in (FILM, POSTER, REPORT, TITLE):
            dest = root / file
            dest.parent.mkdir(exist_ok=True)
            (folder / file).rename(dest)


def main():
    parser = argparse.ArgumentParser(
        description="Match the gaze of one crow to the head of the flock."
    )
    parser.add_argument("output", type=Path)
    for flag in ("scene", "binary", "pack"):
        parser.add_argument("--" + flag, type=Path, required=True)
    cv2.setNumThreads(2)
    build(parser.parse_args())


if __name__ == "__main__":
    main()
