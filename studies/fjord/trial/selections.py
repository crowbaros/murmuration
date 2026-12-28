"""An edit list shared by the recorder, the player and the Studio handoff."""

import sys
from dataclasses import dataclass, replace
from pathlib import Path

from long_visit import FPS, SIZE, probe_file, verify_timeline

HERE = Path(__file__).resolve().parent
SAMPLES = HERE.parent / "native/evidence/flight/2026-12-28-softer"
RETURNS = HERE.parent / "native/evidence/flight/2026-12-28-rain"
DEPARTURE = HERE.parent / "native/evidence/flight/2026-12-28-guide"
sys.path.insert(0, str(HERE.parents[2] / "studio"))
from openings import FIGURES, GALLERY, WEATHER, Opening
from render_openings import write_scene
from scene import Framing, Scene, capture_text


@dataclass(frozen=True)
class Cut:
    opening: Opening
    first: int  # Frame since launch at the first picture of this cut.
    label: str | None = None  # The two cameras share a chapter title in the films.

    @property
    def picture(self):
        return round(self.opening.second * FPS) - self.first

    def write_scene(self, native, folder):
        return write_scene(native, self.opening, folder)

    def check_scene(self, path):
        # Studio performs the authoritative content and version checks. Catch
        # swapped views here, before the first switch or trip to the editor.
        if not path.is_file() or path.stat().st_size > 8192:
            raise ValueError(f"Expected a Studio scene for {self.opening.name}")
        if Scene.from_opening(path.read_bytes()) != self.opening.scene:
            raise ValueError(f"Scene does not match {self.opening.name}")

    def times(self):
        start = capture_text(self.first / FPS, frames=True)
        mark = capture_text(self.opening.second, frames=True)
        return f"{self.opening.name:<30} {start:>8}   {mark:>8}"


@dataclass(frozen=True)
class Film:
    name: str
    cuts: tuple[Cut, ...]
    seconds: int  # Duration of each cut.
    size: tuple[int, int] = SIZE

    @property
    def chapters(self):
        if len(self.cuts) == 1:
            return []
        return [
            (i * self.seconds, (i + 1) * self.seconds, cut.opening.title)
            for i, cut in enumerate(self.cuts)
        ]

    def check(self, path):
        verify_timeline(
            probe_file(path), len(self.cuts) * self.seconds, self.chapters, self.size
        )


VIEWS = {item.name: item for item in GALLERY + FIGURES}
EVENING = VIEWS["long-evening"].scene
ORDINARY = replace(EVENING, spectacles="None")
SHOTS = (
    replace(VIEWS["june-dawn"], name="dawn"),
    replace(VIEWS["winter-narrows"], name="narrows"),
    replace(VIEWS["spring-thaw"], name="thaw"),
    replace(VIEWS["last-light"], name="turn"),
    VIEWS["great"],
    Opening("The crossing", "Above the waterfall", "crossing", 1060.3, ORDINARY),
    Opening("Beyond the trees", "Watch the snow", "pines", 360, ORDINARY),
    Opening(
        "The Passage",
        "The light on the water",
        "passage",
        57,
        replace(EVENING, soft_light=True),
    ),
    Opening(
        "The Eclipse",
        "A spiral above the water",
        "eclipse",
        15,
        replace(EVENING, custom_time=170264, soft_light=True),
    ),
    Opening("The Last Bird", "The Witness leaves", "rock", 816, EVENING),
)


def ten_flights():
    """Give every illustration six seconds of lead-in and six to fly away."""
    for camera in ("shore", "moving"):
        cuts = []
        for number, item in enumerate(SHOTS, 1):
            locked = camera == "shore"
            close = locked and item.name == "crossing"
            scene = replace(
                item.scene,
                fixed=locked,
                framing=Framing(160, 60, 70) if close else None,
            )
            name = f"{number:02}-{item.name}-{camera}"
            opening = replace(item, name=name, scene=scene)
            # Only the moving camera visits the Witness on the rock.
            label = "Across the inlet" if locked and item.name == "rock" else None
            cuts.append(Cut(opening, round(item.second * FPS) - 6 * FPS, label))
        yield Film(camera.title(), tuple(cuts), 12)


def after_rain(*, excerpts=False):
    """Three matched skies at last light, then three closer views of the coast."""
    for camera in ("shore", "moving"):
        cuts = []
        locked = camera == "shore"
        for item in WEATHER[:3] if excerpts else WEATHER:
            scene = replace(
                item.scene, fixed=locked, framing=item.scene.framing if locked else None
            )
            opening = replace(item, name=f"{item.name}-{camera}", scene=scene)
            cuts.append(Cut(opening, 0))
        if excerpts:
            yield Film(camera.title(), tuple(cuts), 12, (768, 432))
        else:
            yield Film(camera.title(), tuple(cuts), 24)


def last_bird(*, excerpts=False):
    """Thirty seconds from a mark in Long evening, including the quiet after takeoff."""
    first = 24310
    for camera in ("Moving", "Shore"):
        locked = camera == "Shore"
        title = "Across the inlet" if locked else "The Last Bird"
        scene = replace(
            EVENING, fixed=locked, mark=capture_text(first / FPS, frames=True)
        )
        opening = Opening(title, "Long evening", camera, 24490 / FPS, scene)
        yield Film(camera, (Cut(opening, first),), 30, (960, 540) if excerpts else SIZE)


def included_films(*, last, weather):
    if last:
        return DEPARTURE
    return RETURNS if weather else SAMPLES


def programme(*, light=False, weather=False, last=False, excerpts=False):
    if sum((light, weather, last)) > 1:
        raise ValueError("Choose one comparison")
    if last:
        return "The Last Bird", last_bird(excerpts=excerpts)
    if weather:
        return "After rain", after_rain(excerpts=excerpts)
    if light:
        return "Light through the flock", lighting(excerpts=excerpts)
    if excerpts:
        raise ValueError(
            "Choose a Ten flights folder or use --light, --weather or --last"
        )
    return "Ten flights", ten_flights()


def lighting(*, excerpts=False):
    """The short clips start five seconds into the directed flights."""
    for cue in ("passage", "eclipse"):
        item = VIEWS[cue]
        for light in ("soft", "original"):
            for camera in ("moving", "shore"):
                name = f"{cue}-{light}-{camera}"
                scene = replace(
                    item.scene, fixed=camera == "shore", soft_light=light == "soft"
                )
                opening = replace(item, name=name, scene=scene)
                if excerpts:
                    yield Film(name, (Cut(opening, 5 * FPS),), 10, (768, 432))
                else:
                    yield Film(name, (Cut(opening, 0),), 20)
