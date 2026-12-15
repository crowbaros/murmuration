import argparse
import json
import os
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image

from builds import sha

from . import audit, capture, theatre
from .shots import RATE

CHECK_SIZE = 768, 320
SIZE = 3840, 1600


@dataclass(frozen=True)
class Camera:
    name: str
    key: str
    label: str
    cue: str
    fixed: bool
    marks: tuple[tuple[int, str], ...]
    caption: str
    exposures: int = 1


@dataclass(frozen=True)
class Scene:
    key: str
    title: str
    moment: int
    start: float
    frames: int
    rate: int
    section: int
    checks: tuple[int, ...]
    cameras: tuple[Camera, ...]

    @property
    def samples(self):
        positions = set(self.checks)
        for n in range(self.section, self.frames, self.section):
            positions.update((n - 1, n))
        return positions

    def shot(self, view):
        result = {
            "cue": view.cue,
            "moment": self.moment,
            "at": self.start,
            "width": SIZE[0],
            "height": SIZE[1],
            "seed": 9801,
            "locked": view.fixed,
            "fps": self.rate,
            "frames": self.frames,
        }
        if view.exposures > 1:
            result.update(exposures=view.exposures, shutter=126)
        return result


@dataclass(frozen=True)
class Take:
    scene: Scene
    view: Camera
    layout = ""

    @property
    def name(self):
        return self.view.name

    def stem(self, engine, fixed):
        if engine != "native" or fixed != self.view.fixed:
            raise ValueError("Expected the native camera for this take")
        return self.name

    def shot(self, fixed):
        if fixed != self.view.fixed:
            raise ValueError("Wrong camera for this take")
        return self.scene.shot(self.view)


GOLD_CHECKS = (
    0,
    99,
    190,
    339,
    563,
    1153,
    1530,
    2010,
    2076,
    2086,
    2099,
    2110,
    2123,
    2250,
    2860,
)
SKY_CHECKS = GOLD_CHECKS + (4420, 6070, 6460, 6626, 6790, 7180, 7575, 8250, 8639)
STROKE_CHECKS = (
    0,
    144,
    189,
    256,
    290,
    305,
    306,
    312,
    334,
    352,
    380,
    383,
    384,
    385,
    388,
    399,
    418,
    444,
    507,
    558,
    674,
    800,
    899,
)

SKY_MARKS = (
    (0, "The ledge"),
    (339, "The turn"),
    (2076, "Release"),
    (6626, "The Great Crow"),
    (7575, "The visitor"),
)
EMBER_MARKS = (
    (0, "Profile"),
    (339, "A glance"),
    (1530, "Pullback"),
    (2076, "Wings open"),
    (2099, "First beat"),
)
EMBER_SHORE_MARKS = (
    (0, "Profile"),
    (339, "A glance"),
    (1530, "Last light"),
    (2076, "Wings open"),
    (2086, "The wing"),
)
FLIGHT_MARKS = (
    (0, "Poise"),
    (306, "Release"),
    (334, "Lift"),
    (384, "Downstroke"),
    (418, "Cyan"),
)
DETAIL_MARKS = (
    (0, "Poise"),
    (306, "Release"),
    (334, "Lift"),
    (384, "Downstroke"),
    (418, "Light"),
)
SCENES = (
    Scene(
        "sky",
        "A Sky in Its Image",
        387022,
        0,
        8640,
        60,
        720,
        SKY_CHECKS,
        (
            Camera(
                "sky",
                "flight",
                "Moving",
                "lookout",
                False,
                SKY_MARKS,
                "A crow leaves a rock at the edge of the water. A little over a minute later, the entire flock takes its shape.",
                1,
            ),
            Camera(
                "sky-shore",
                "shore",
                "From shore",
                "lookout",
                True,
                SKY_MARKS,
                "Hold the shoreline still. Watch the focus move from the feathers to the distant bank. One bird cuts back across the shape of the flock.",
                1,
            ),
        ),
    ),
    Scene(
        "gold",
        "Last Gold",
        45694,
        0,
        2880,
        60,
        720,
        GOLD_CHECKS,
        (
            Camera(
                "ember",
                "flight",
                "Moving",
                "profile",
                False,
                EMBER_MARKS,
                "The Witness turns towards the inlet. Follow the line of warm light down the shoulder to the single cyan feather.",
                1,
            ),
            Camera(
                "ember-shore",
                "shore",
                "From shore",
                "profile",
                True,
                EMBER_SHORE_MARKS,
                "The lens stays close. For a fraction of a second the near wing fills the picture. Try the same instant in The First Stroke.",
                1,
            ),
        ),
    ),
    Scene(
        "stroke",
        "The First Stroke",
        45694,
        33.75,
        900,
        360,
        120,
        STROKE_CHECKS,
        (
            Camera(
                "flight",
                "flight",
                "Moving",
                "lookout",
                False,
                FLIGHT_MARKS,
                "Two and a half seconds of flight, stretched to fifteen. Watch the toes clear the stone and the feet swing back under the tail.",
                24,
            ),
            Camera(
                "shore",
                "shore",
                "From shore",
                "lookout",
                True,
                FLIGHT_MARKS,
                "Look where the wing meets the shoulder. The wrist follows the shoulder and the long feathers bend into the air.",
                32,
            ),
            Camera(
                "detail",
                "detail",
                "Close",
                "profile",
                True,
                DETAIL_MARKS,
                "The near wing cuts across the light. After the last feather passes, the camera holds the empty space above the lake.",
                64,
            ),
        ),
    ),
)


def return_visit(key, title, start, marks, checks, approach, shore):
    positions = {0, 2999, *checks, *(n for n, _ in marks)}
    return Scene(
        key,
        title,
        0,
        start,
        3000,
        60,
        120,
        tuple(sorted(positions)),
        (
            Camera(key, "flight", "Moving", "", False, marks, approach, 8),
            Camera(
                key + "-shore", "shore", "From shore", "lookout", True, marks, shore, 8
            ),
        ),
    )


RETURNS = (
    return_visit(
        "return",
        "The Return",
        267,
        (
            (0, "Water"),
            (882, "Approach"),
            (1026, "Landing"),
            (1515, "Glance"),
            (2018, "Departure"),
        ),
        [
            561,
            745,
            946,
            980,
            1004,
            1020,
            1032,
            1049,
            1062,
            1118,
            1435,
            1500,
            1566,
            1612,
            1698,
            1950,
            1999,
            2005,
            2006,
            2014,
            2051,
            2065,
            2279,
            2426,
            2780,
        ],
        "Watch the gap in the mountains. One crow banks into the last light, catches the stone and turns to look back over the water.",
        "Stay with the stone. Watch the feet reach forward and the tail fan just before the wings close.",
    ),
    return_visit(
        "moon",
        "Under the Moon",
        25409,
        (
            (0, "Moonrise"),
            (867, "Near"),
            (923, "Touch"),
            (1419, "Preen"),
            (1934, "Release"),
        ),
        [
            295,
            541,
            693,
            808,
            890,
            909,
            917,
            943,
            953,
            995,
            1242,
            1335,
            1401,
            1438,
            1469,
            1555,
            1621,
            1751,
            1905,
            1919,
            1925,
            1953,
            2018,
            2327,
            2800,
        ],
        "As the Moon clears the cloud, the Witness reaches over its shoulder and draws a feather through its bill.",
        "Watch the shoulder rise under the bill. At takeoff, the legs hang in the air for a moment before the feet tuck away.",
    ),
)


def instant(plan, n):
    if not 0 <= n < plan["frames"]:
        raise ValueError("Frame is outside this recording")
    return dict(plan, frames=1, at=plan["at"] + n / plan["fps"])


def motion(frames):
    result = []
    last = None
    for n, image in enumerate(frames):
        if last is not None:
            d = float(np.abs(image.astype(np.int16) - last).mean())
            if d == 0:
                raise ValueError(f"Repeated frame {n}")
            result.append(round(d, 7))
        last = image
    return result


def compare(path, decoded):
    with Image.open(path) as picture:
        if picture.size != SIZE:
            raise ValueError(f"Wrong picture size at {path.name}")
        original = picture.convert("RGB").resize(CHECK_SIZE, Image.Resampling.LANCZOS)
        delta = np.abs(np.array(original, dtype=np.int16) - decoded)
    if delta.mean() >= 3:
        raise ValueError(f"Frame differs at {path.name}")
    return [round(float(delta.mean()), 5), int(delta.max()), sha(path)]


def sample(movie, scene, stills):
    width, height = CHECK_SIZE
    positions = scene.samples
    with audit.decode(movie, width, height) as stream:
        frames = audit.decoded_frames([stream], scene.frames, [width * height * 3])
        for n, (raw,) in enumerate(frames):
            image = np.frombuffer(raw, np.uint8).reshape(height, width, 3)
            if n in positions:
                stills[n] = image
            yield image


def confirm(args, scene, view):
    root = args.output
    movie = root / "films" / (view.name + ".mp4")
    plan = scene.shot(view)
    proof = audit.describe(movie, scene.frames)
    if proof["max_gop_frames"] > RATE:
        raise ValueError(f"Keyframes more than a second apart in {movie.name}")
    stills = {}
    delta = motion(sample(movie, scene, stills))
    proof.update(
        repeated=[],
        largest_step=int(np.argmax(delta)) + 1,
        peak=max(delta),
        median=float(np.median(delta)),
        minimum=min(delta),
        motion=delta,
    )
    proof["parts"] = {}
    with tempfile.TemporaryDirectory(dir=root / "stills") as tmp:
        for n, decoded in stills.items():
            dest = root / "stills" / f"{view.name}-{n}.png"
            new = Path(tmp) / dest.name
            command = capture.native_command(args, instant(plan, n), picture=new)
            with (root / "logs" / f"{dest.stem}.log").open("w") as log:
                subprocess.run(command, stderr=log, stdout=log, check=True, timeout=120)
            detail = compare(new, decoded)
            if dest.exists() and sha(dest) != detail[2]:
                raise ValueError(f"Existing picture differs at {dest.name}")
            proof["parts"][str(n)] = detail
        for new in Path(tmp).glob("*.png"):
            new.replace(root / "stills" / new.name)
    dest = root / "checks" / (view.name + ".json")
    dest.write_text(json.dumps(proof, indent=1) + "\n")
    print(
        view.name,
        scene.frames,
        "frames and",
        len(stills),
        "fresh pictures checked",
        flush=True,
    )


def picture(root, name, frame, label, proof):
    source = root / "stills" / f"{name}-{frame}.png"
    small = root / "thumbs" / f"{source.stem}.webp"
    if sha(source) != proof["parts"][str(frame)][2]:
        raise ValueError(f"Still differs at {source.name}")
    with Image.open(source) as image:
        if image.size != SIZE:
            raise ValueError(f"Unexpected size for {source.name}")
        image.convert("RGB").resize((960, 400), Image.Resampling.LANCZOS).save(
            small, quality=93, method=6
        )
    return {
        "n": frame,
        "name": label,
        "full": str(source.relative_to(root)),
        "thumb": str(small.relative_to(root)),
    }


def camera(root, scene, view, pack):
    movie = root / "films" / (view.name + ".mp4")
    proof = json.loads((root / "checks" / (view.name + ".json")).read_text())
    shot = scene.shot(view)
    valid = capture.finished(
        movie,
        {"engine": "native", "shot": shot, "pack": pack, "sha256": proof["sha256"]},
    )
    if (
        not valid
        or proof["file"] != movie.name
        or proof["frames"] != scene.frames
        or proof["repeated"]
        or not 0 < proof["max_gop_frames"] <= RATE
        or set(proof["parts"]) != {str(n) for n in scene.samples}
        or any(not 0 <= entry[0] < 3 for entry in proof["parts"].values())
    ):
        raise ValueError(f"Check the recording and pictures for {view.name}")
    return {
        "name": view.label,
        "key": view.key,
        "caption": view.caption,
        "locked": view.fixed,
        "cue": view.cue,
        "movie": str(movie.relative_to(root)),
        "stills": [
            picture(root, view.name, n, label, proof) for n, label in view.marks
        ],
        "samples": view.exposures,
        "shutter": shot.get("shutter", 0),
    }


def gallery(root, pack, *, returns=False):
    (root / "thumbs").mkdir(exist_ok=True)
    data = {}
    for scene in RETURNS if returns else SCENES:
        data[scene.key] = {
            "moment": scene.moment,
            "start": scene.start,
            "frames": scene.frames,
            "rate": scene.rate,
            "title": scene.title,
            "cameras": [camera(root, scene, view, pack) for view in scene.cameras],
        }
    player = root / "fjord"
    commands = (
        player.is_file()
        and os.access(player, os.X_OK)
        and (root / "Fjord.pack").is_file()
    )
    if commands and sha(root / "Fjord.pack") != pack:
        raise ValueError("The local player has a different pack")
    title = "The Return" if returns else "The Witness"
    theatre.page(
        root, "witness.html", title + ".html", data, commands=commands, title=title
    )


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("output", type=Path)
    cli.add_argument("--pack", type=Path, required=True)
    cli.add_argument("--binary", type=Path)
    cli.add_argument("--codec", choices=["libx264", "h264_nvenc"], default="libx264")
    cli.add_argument(
        "--returns",
        action="store_true",
        help="Record two visits on the ordinary world clock",
    )
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--only", metavar="CAMERA")
    mode.add_argument("--assemble", action="store_true")
    args = cli.parse_args()
    scenes = RETURNS if args.returns else SCENES
    cameras = [v.name for s in scenes for v in s.cameras]
    if args.only is not None and args.only not in cameras:
        cli.error("Choose a camera from " + ", ".join(cameras))
    args.engine = "native"
    args.output = args.output.resolve()
    args.pack = args.pack.resolve(strict=True)
    pack = sha(args.pack)
    if not args.assemble:
        if not args.binary:
            cli.error("Recording requires --binary")
        args.binary = args.binary.resolve(strict=True)
        for directory in ("logs", "films", "stills", "checks"):
            (args.output / directory).mkdir(parents=True, exist_ok=True)
        for scene in scenes:
            for view in scene.cameras:
                if args.only and args.only != view.name:
                    continue
                capture.record(
                    args, Take(scene, view), view.fixed, None, section=scene.section
                )
                confirm(args, scene, view)
    if not args.only:
        gallery(args.output, pack, returns=args.returns)


if __name__ == "__main__":
    main()
