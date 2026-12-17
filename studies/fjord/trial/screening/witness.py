import argparse
import json
import os
import subprocess
import tempfile
from dataclasses import dataclass, replace
from pathlib import Path

import cv2 as cv
import numpy as np
from PIL import Image

from builds import sha
from shots import DESK_PANELS, DESK_SIZE, DUSK, SUNSET
from visit_trace import STEP

from . import audit, capture, theatre
from .shots import FOLLOW_LENSES, FOLLOW_MARKS, RATE

SIZE = 3840, 1600
PAIR_SIZE = 3840, 1080


def scaled(size, divisor):
    return tuple(x // divisor for x in size)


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
    size: tuple[int, int] = SIZE
    natural: bool = False
    sampling: tuple[tuple[int, int, int], ...] = ()
    later: tuple[tuple[int, str], ...] = ()
    later_exposures: int | None = None
    screens: tuple[tuple[int, int, int, int], ...] = ()

    def later_shots(self, view):
        plan = self.shot(view)
        plan.pop("sampling", None)
        if self.later_exposures is not None:
            plan["exposures"] = self.later_exposures
        return {
            n: dict(plan, at=self.start + n / self.rate, frames=1)
            for n, _ in self.later
        }

    @property
    def panels(self):
        return [list(area) for area in self.screens]

    @property
    def samples(self):
        positions = set(self.checks)
        cuts = set(range(self.section, self.frames, self.section))
        for first, stop, _ in self.sampling:
            cuts.update((first, stop))
        for n in cuts:
            if 0 < n < self.frames:
                positions.update((n - 1, n))
        return positions

    def shot(self, view):
        result = {
            "cue": view.cue,
            "moment": self.moment,
            "at": self.start,
            "width": self.size[0],
            "height": self.size[1],
            "seed": 9801,
            "locked": view.fixed,
            "fps": self.rate,
            "frames": self.frames,
        }
        if self.natural:
            result["natural"] = True
        if self.sampling:
            result["sampling"] = [list(window) for window in self.sampling]
        if panels := self.panels:
            result.update(panels=panels, portrait_area=panels[0])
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


PAIRS = tuple(
    replace(
        scene,
        size=PAIR_SIZE,
        screens=((0, 0, 1920, 1080), (1920, 0, 1920, 1080)),
        cameras=tuple(
            replace(view, name="pair-" + view.name) for view in scene.cameras
        ),
    )
    for scene in RETURNS
)


def long_return(natural):
    visit = PAIRS[0]
    if natural:
        key, title, stem = "open", "Open Sky", "open-sky"
        reveal = "Free flight"
        approach = "Without the transformation the camera takes a different course. Follow the long ribbon of birds above the ridge."
        shore = "The stone stays in the foreground. Watch the flock bank over the ridge and stretch out above the trees."
    else:
        key, title, stem = "return", "The Long Return", "long-return"
        reveal = "The Great Crow"
        approach = "The Witness leaves the stone. Stay with the quiet water until the flock rises out of the trees. Watch the line of the bill."
        shore = "Keep the stone in view. As the flock crosses the inlet, look for the same low brow against the bright sky."
    marks = (
        (0, "Water"),
        (1026, "Landing"),
        (1515, "Glance"),
        (2018, "Departure"),
        (8174, reveal),
    )
    frames = 180 * visit.rate
    checks = (
        3253,
        4319,
        5165,
        6631,
        7410,
        7807,
        7969,
        8043,
        8174,
        8301,
        8427,
        8594,
        8901,
        9334,
        9773,
        10157,
        10441,
        frames - 1,
    )
    moving, fixed = visit.cameras
    return replace(
        visit,
        key=key,
        title=title,
        frames=frames,
        checks=visit.checks + checks,
        cameras=(
            replace(moving, name=stem, marks=marks, caption=approach),
            replace(fixed, name=stem + "-shore", marks=marks, caption=shore),
        ),
        natural=natural,
        sampling=((840, 1200, 64), (1920, 2160, 128)),
        later=(
            (20505, "Above the mist"),
            (30629, "The eddy" if natural else "The Feather"),
            (43795, "High country"),
            (55295, "Sunset" if natural else "The Passage"),
            (67351, "The crossing" if natural else "The Stillness"),
        ),
    )


LONG_RETURN = (long_return(False), long_return(True))
TIMELINE = "Twenty minutes.html"
VISIT_MARKS = (
    LONG_RETURN[0].cameras[0].marks[2][0],
    LONG_RETURN[0].cameras[0].marks[-1][0],
    *(n for n, _ in LONG_RETURN[0].later),
)


def visit_offset(scene):
    return round((scene.start - LONG_RETURN[0].start) * scene.rate)


UHD_RETURN = tuple(
    replace(
        scene,
        size=(3840, 2160),
        screens=(),
        cameras=tuple(replace(view, name=view.name + "-4k") for view in scene.cameras),
        sampling=((720, 1200, 128), (1200, 1920, 32), (1920, 2160, 128)),
        later_exposures=128,
    )
    for scene in LONG_RETURN
)


def stillness(visit, portrait=False):
    last, _ = visit.later[-1]
    centre = 12 * visit.rate
    if visit.natural:
        key, title, stem = "open", "Open Sky", "stillness-open"
        marks = ("In the gap", "Crossing", "Beyond the ridge")
        approach = "Find the Witness in the moving flock. The camera stays back as the crow crosses the ridge."
        shore = (
            "Watch the same pass from shore. The air keeps moving throughout the turn."
        )
    else:
        key, title, stem = "still", "The Stillness", "stillness"
        marks = ("The hush", "Alone", "First stir")
        approach = "As the air settles, follow the cyan feather through the flock. Watch the wings on the far side of the inlet."
        shore = "Keep the shore in view. The mountains and mist hold still while one crow crosses the sky."
    points = (
        (0, "Inlet"),
        (570, marks[0]),
        (centre, marks[1]),
        (840, marks[2]),
        (1152, "Open air"),
    )
    views = tuple(
        replace(
            view,
            name=stem
            + ("-shore" if view.fixed else "")
            + ("-portrait" if portrait else ""),
            caption=shore if view.fixed else approach,
            marks=points,
        )
        for view in visit.cameras
    )
    return replace(
        visit,
        key=key,
        title=title,
        size=(2160, 3840) if portrait else (3840, 2160),
        start=visit.start + last / visit.rate - 12,
        frames=2 * centre,
        checks=(
            *dict(points),
            252,
            394,
            456,
            527,
            615,
            646,
            669,
            696,
            centre + 1,
            742,
            776,
            821,
            907,
            945,
            1037,
            1265,
            2 * centre - 1,
        ),
        cameras=views,
        later=(),
        later_exposures=None,
        sampling=((480, 600, 64), (600, 840, 128), (840, 960, 64)),
    )


def awakening(natural, desk=False):
    if natural:
        key, title, stem = "open", "Open Sky", "awakening-open"
        labels = ("The bank", "In the light", "Crosswind", "Dispersal")
        moving = "Follow the loose edge of the flock as it crosses the last light of the evening."
        fixed = "Stay on the rock and watch the birds scatter above the water."
    else:
        key, title, stem = "gaze", "The Awakening", "awakening"
        labels = ("First eye", "The gaze", "Blink", "Release")
        moving = "One eye catches the light. Watch the bill lower as the other eye turns towards you. The birds keep flying through the blink."
        fixed = "Wait by the stone. As the flock turns away, follow the streams of birds leaving the far cheek."
    marks = ((0, "Dusk"), *zip((705, 840, 922, 1194), labels, strict=True))
    if desk:
        stem += "-desk"
    views = (
        Camera(stem, "flight", "Moving", "", False, marks, moving, 8),
        Camera(
            stem + "-shore", "shore", "From shore", "lookout", True, marks, fixed, 8
        ),
    )
    checks = {
        0,
        1919,
        *dict(marks),
        384,
        577,
        660,
        763,
        815,
        879,
        899,
        938,
        965,
        1005,
        1054,
        1370,
        1581,
    }
    return Scene(
        key=key,
        title=title,
        moment=0,
        start=DUSK,
        frames=1920,
        rate=60,
        section=120,
        checks=tuple(sorted(checks)),
        cameras=views,
        size=DESK_SIZE if desk else SIZE,
        screens=DESK_PANELS if desk else (),
        natural=natural,
        sampling=((600, 1200, 16),),
    )


BREACH = 43362
EVENING_CENTRES = {"arrival": 1104, "answer": 7989, "still": 32408, "breach": BREACH}
EVENING_LEAD = 12 * RATE


def answer(desk=False):
    stem = "answer-desk" if desk else "answer"
    marks = (
        (0, "Sunset"),
        (610, "Touchdown"),
        (EVENING_CENTRES["arrival"], "The look"),
        (1647, "Lift off"),
        (7800, "First eye"),
        (EVENING_CENTRES["answer"], "The answer"),
        (8070, "Blink"),
    )
    moving = Camera(
        stem,
        "flight",
        "Moving",
        "answer",
        False,
        marks,
        "Watch the rock on the lower screen. The flock turns high above it on the tall screen."
        if desk
        else "Look under the crow’s brow. When the rock is empty again, watch the light above the ridge.",
        8,
    )
    shore = Camera(
        stem + "-shore",
        "shore",
        "From shore",
        "lookout",
        True,
        marks,
        "Stay beside the rock. The flock turns in the distance, just above the water the crow crossed.",
        8,
    )
    checks = {
        *dict(marks),
        540,
        585,
        609,
        619,
        1093,
        1120,
        1670,
        1720,
        1830,
        3400,
        4670,
        7243,
        7934,
        7963,
        8028,
        8069,
        8071,
        8114,
        8310,
        8684,
        9599,
    }
    return Scene(
        key="answer",
        title="The Answer",
        moment=0,
        start=SUNSET,
        frames=9600,
        rate=60,
        section=120,
        checks=tuple(sorted(checks)),
        cameras=(moving, shore),
        size=DESK_SIZE if desk else SIZE,
        screens=DESK_PANELS if desk else (),
        sampling=(
            (300, 480, 32),
            (480, 720, 128),
            (720, 1560, 32),
            (1560, 1770, 128),
            (1770, 1950, 32),
            (7200, 7560, 16),
            (7560, 8400, 64),
            (8400, 8760, 16),
        ),
        later=(
            (19776, "The Inversion"),
            (EVENING_CENTRES["still"], "The Stillness"),
            (BREACH, "The Leviathan"),
            (58340, "The Feather"),
            (68494, "Moonlight"),
        ),
        later_exposures=64,
    )


def leviathan():
    evening = answer()
    moving, shore = evening.cameras
    centre = EVENING_LEAD
    marks = (
        (0, "The bank"),
        (360, "Ascent"),
        (centre, "Breach"),
        (1038, "The turn"),
        (1362, "Rain"),
    )
    checks = {*dict(marks), 181, 435, 586, 664, 792, 894, 1155, 1281, 1439}
    return replace(
        evening,
        key="leviathan",
        title=dict(evening.later)[BREACH],
        start=evening.start + (BREACH - centre) / evening.rate,
        frames=2 * centre,
        checks=tuple(sorted(checks)),
        cameras=(
            replace(
                moving,
                name="leviathan",
                marks=marks,
                caption="Follow the dark bank up past the trees. Watch a fluke turn above the ridge as the first birds fall away from the belly.",
                exposures=evening.later_exposures,
            ),
            replace(
                shore,
                name="leviathan-shore",
                marks=marks,
                caption="Stay with the empty rock. Look just above the far peak for the long fin and the light showing through it.",
                exposures=evening.later_exposures,
            ),
        ),
        sampling=(),
        later=(),
        later_exposures=None,
    )


def follow_light(visit):
    marks = FOLLOW_MARKS
    views = (
        *FOLLOW_LENSES,
        (
            "wide",
            "Wide",
            "",
            "Stay with the bill as the face comes apart. One stream of birds twists away above the ridge.",
        ),
        (
            "shore",
            "From shore",
            "",
            "Hold still at the water’s edge. Watch the outline of the flock change against the snow.",
        ),
    )
    stem = "follow-desk" if visit.screens else "follow"
    cameras = tuple(
        Camera(f"{stem}-{key}", key, label, cue, key == "shore", marks, caption)
        for key, label, cue, caption in views
    )
    checks = {*visit.checks, *dict(marks), 95, 96, 300, 1320, 1535, 1536}
    return replace(
        visit,
        key="turn",
        title="Follow the light",
        cameras=cameras,
        checks=tuple(sorted(checks)),
        section=visit.frames,
        sampling=(),
    )


STILLNESS = tuple(stillness(scene) for scene in UHD_RETURN)
PORTRAIT = tuple(stillness(scene, True) for scene in UHD_RETURN)
AWAKENING = tuple(awakening(natural) for natural in (False, True))
AWAKENING_DESK = tuple(awakening(natural, desk=True) for natural in (False, True))
PROGRAMMES = {
    "witness": ("The Witness", SCENES),
    "returns": ("The Return", RETURNS),
    "pair": ("Into the light", PAIRS),
    "long-return": ("The Long Return", LONG_RETURN),
    "long-return-4k": ("The Long Return 4K", UHD_RETURN),
    "stillness": ("The Stillness", STILLNESS),
    "stillness-portrait": ("The Stillness Portrait", PORTRAIT),
    "awakening": ("The Awakening", AWAKENING),
    "awakening-desk": ("The Awakening Across Displays", AWAKENING_DESK),
    "answer": ("The Answer", (answer(),)),
    "leviathan": ("The Leviathan", (leviathan(),)),
    "answer-desk": ("The Answer Across Displays", (answer(desk=True),)),
    "follow": ("Follow the light", (follow_light(AWAKENING[0]),)),
    "follow-desk": (
        "Follow the light across displays",
        (follow_light(AWAKENING_DESK[0]),),
    ),
}
COMPANIONS = {
    "long-return": ("long-return-4k", "One screen · 4K"),
    "long-return-4k": ("long-return", "Two screens · Panorama"),
    "stillness": ("stillness-portrait", "Portrait"),
    "stillness-portrait": ("stillness", "Landscape"),
    "awakening": ("awakening-desk", "Across displays"),
    "awakening-desk": ("awakening", "One screen"),
    "answer": ("answer-desk", "Across displays"),
    "answer-desk": ("answer", "One screen"),
    "follow": ("follow-desk", "Across displays"),
    "follow-desk": ("follow", "One screen"),
}


def instant(plan, n):
    return capture.interval(plan, n, n + 1)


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


def compare(path, decoded, size=SIZE, panels=()):
    reduced = scaled(size, 5)
    with Image.open(path) as picture:
        if picture.size != size or decoded.shape != (*reversed(reduced), 3):
            raise ValueError(f"Wrong picture size at {path.name}")
        original = cv.resize(
            np.asarray(picture.convert("RGB")), reduced, interpolation=cv.INTER_AREA
        )
        delta = np.abs(original.astype(np.int16) - decoded)
    regions = []
    for x, y, w, h in panels:
        left, right = (round(u * reduced[0] / size[0]) for u in (x, x + w))
        top, bottom = (round(v * reduced[1] / size[1]) for v in (y, y + h))
        regions.append(delta[top:bottom, left:right])
    means = [round(float(region.mean()), 5) for region in (delta, *regions)]
    if max(means) >= 3:
        raise ValueError(f"Frame differs at {path.name}")
    return [means[0], int(delta.max()), sha(path), *means[1:]]


def sample(movie, scene, stills):
    width, height = scaled(scene.size, 5)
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
    if proof["pixels"] != f"{scene.size[0]}x{scene.size[1]}":
        raise ValueError(f"Wrong recording size for {movie.name}")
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

        def render(n, shot):
            dest = root / "stills" / f"{view.name}-{n}.png"
            new = Path(tmp) / dest.name
            command = capture.native_command(args, shot, picture=new)
            with (root / "logs" / f"{dest.stem}.log").open("w") as log:
                subprocess.run(command, stderr=log, stdout=log, check=True, timeout=120)
            return new

        for n, decoded in stills.items():
            new = render(n, instant(plan, n))
            proof["parts"][str(n)] = compare(new, decoded, scene.size, scene.panels)
        if scene.later:
            proof["later"] = {
                str(n): sha(render(n, shot))
                for n, shot in scene.later_shots(view).items()
            }
        for new in Path(tmp).glob("*.png"):
            dest = root / "stills" / new.name
            if dest.exists() and sha(dest) != sha(new):
                raise ValueError(f"Existing picture differs at {dest.name}")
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


def picture(root, name, frame, label, digest, size):
    source = root / "stills" / f"{name}-{frame}.png"
    small = root / "thumbs" / f"{source.stem}.webp"
    if sha(source) != digest:
        raise ValueError(f"Still differs at {source.name}")
    with Image.open(source) as image:
        if image.size != size:
            raise ValueError(f"Unexpected size for {source.name}")
        image.convert("RGB").resize(scaled(size, 4), Image.Resampling.LANCZOS).save(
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
        or (
            "later" in proof and set(proof["later"]) != {str(n) for n, _ in scene.later}
        )
        or any(
            len(entry) != 3 + len(scene.panels)
            or any(not 0 <= error < 3 for error in (entry[0], *entry[3:]))
            for entry in proof["parts"].values()
        )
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
            picture(root, view.name, n, label, proof["parts"][str(n)][2], scene.size)
            for n, label in view.marks
        ],
        "later": [
            picture(root, view.name, n, label, proof["later"][str(n)], scene.size)
            for n, label in scene.later
        ]
        if "later" in proof
        else [],
        "samples": view.exposures,
        "sampling": scene.sampling,
        "shutter": shot.get("shutter", 0),
    }


def paired_takes(root, programme):
    pairs = []
    for name in ("answer", "answer-desk", "leviathan"):
        if programme not in ("evening", name):
            continue
        title, (scene,) = PROGRAMMES[name]
        page = title + ".html" if programme == "evening" else "One Evening.html"
        if not (root / page).is_file():
            continue
        origin = round((scene.start - SUNSET) * scene.rate)
        for visit, centre in EVENING_CENTRES.items():
            first = centre - origin - EVENING_LEAD
            stop = first + 2 * EVENING_LEAD
            if 0 <= first and stop <= scene.frames:
                pairs.append(
                    {
                        "film": scene.key,
                        "visit": visit,
                        "desk": bool(scene.panels),
                        "first": first,
                        "stop": stop,
                        "page": page,
                    }
                )
    return pairs


def gallery(root, pack, programme="witness"):
    (root / "thumbs").mkdir(exist_ok=True)
    data = {}
    title, scenes = PROGRAMMES[programme]
    for scene in scenes:
        data[scene.key] = {
            "moment": scene.moment,
            "start": scene.start,
            "frames": scene.frames,
            "rate": scene.rate,
            "natural": scene.natural,
            "title": scene.title,
            "size": scene.size,
            "panels": scene.panels,
            "portrait": scene.panels[0] if scene.panels else None,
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
    companion = None
    other, label = COMPANIONS.get(programme, (None, None))
    if other:
        name = PROGRAMMES[other][0] + ".html"
        if (root / name).is_file():
            companion = name
    crossing = None
    related = []
    visit = None
    if programme in ("answer", "answer-desk", "leviathan"):
        related.append(("One Evening.html", "Compare players"))
    if programme in ("answer", "answer-desk"):
        crossing = "The Leviathan.html"
        related.append(("The Almanac.html", "The Almanac"))
        related.append(("Sunset Horizons.html", "Sunset Horizons"))
    if programme == "leviathan":
        related.append(("The Answer.html", "The Answer"))
        related.append(("The Answer Across Displays.html", "Across displays"))
    if programme.startswith("long-return"):
        crossing = "The Stillness.html"
        related.append(("One and Many.html", "One and Many"))
    if (
        programme.startswith(("long-return", "stillness"))
        and (root / TIMELINE).is_file()
    ):
        related.append((TIMELINE, "Twenty minutes"))
        visit = {
            "file": TIMELINE,
            "origin": visit_offset(scenes[0]),
            "marks": VISIT_MARKS,
            "step": STEP * scenes[0].rate,
        }
    theatre.page(
        root,
        "witness.html",
        title + ".html",
        data,
        related=related,
        pairs=paired_takes(root, programme),
        visit=visit,
        commands=commands,
        title=title,
        matched=programme in COMPANIONS and len(scenes) == 2,
        companion=companion,
        companionLabel=label,
        crossing=crossing if crossing and (root / crossing).is_file() else None,
    )


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("output", type=Path)
    cli.add_argument("--pack", type=Path, required=True)
    cli.add_argument("--binary", type=Path)
    cli.add_argument("--codec", choices=["libx264", "h264_nvenc"], default="libx264")
    cli.set_defaults(programme="witness")
    selection = cli.add_mutually_exclusive_group()
    for name, help_text in (
        ("pair", "Record two visits across a pair of 1920 × 1080 panels"),
        ("returns", "Record two visits on the ordinary world clock"),
        (
            "long-return",
            "Follow one visit for three minutes with and without spectacles",
        ),
        (
            "long-return-4k",
            "Frame the same three minutes for one 3840 × 2160 screen",
        ),
        ("stillness", "Follow the Witness through the suspended flock at 3840 × 2160"),
        ("stillness-portrait", "Frame the same pass on a 2160 × 3840 screen"),
        ("awakening", "Watch the flock turn towards the shore at dusk"),
        ("awakening-desk", "Follow the gaze across a landscape and a portrait screen"),
        ("answer", "Watch the Witness and the flock turn on the same evening"),
        ("answer-desk", "Follow the sunset from a landscape to a portrait screen"),
        ("leviathan", "Watch the breach on the same evening in ultrawide"),
        ("follow", "Follow the light at normal speed with four cameras"),
        ("follow-desk", "Follow the same four views across two uneven screens"),
    ):
        selection.add_argument(
            "--" + name,
            dest="programme",
            action="store_const",
            const=name,
            help=help_text,
        )
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--only", metavar="CAMERA")
    mode.add_argument("--assemble", action="store_true")
    args = cli.parse_args()
    _, scenes = PROGRAMMES[args.programme]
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
        gallery(args.output, pack, args.programme)


if __name__ == "__main__":
    main()
