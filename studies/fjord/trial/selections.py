"""An edit list shared by the recorder, the player and the Studio handoff."""

import sys
from dataclasses import dataclass, replace
from pathlib import Path

from long_visit import FPS, SIZE, probe_file, verify_timeline

HERE = Path(__file__).resolve().parent
SAMPLES = HERE.parent / "native/evidence/flight/2026-12-28-softer"
RETURNS = HERE.parent / "native/evidence/flight/2026-12-28-rain"
DEPARTURE = HERE.parent / "native/evidence/flight/2026-12-28-guide"
PASSAGE = HERE.parent / "native/evidence/sound/2026-12-28-passage"
sys.path.insert(0, str(HERE.parents[2] / "studio"))
from openings import (
    FIGURES,
    GALLERY,
    QUIET,
    RIDGE,
    SCENES,
    SEASONAL,
    WATER,
    WEATHER,
    Opening,
    camera_view,
)
from render_openings import write_scene
from scene import FLIGHT_MIX, SHORE_MIX, Framing, Scene, capture_text, capture_time

MIXES = {
    "Flight": FLIGHT_MIX,
    "Shore": SHORE_MIX,
    "Water": (100, 0, 0),
    "Wind": (0, 100, 0),
    "Wings": (0, 0, 100),
}


@dataclass(frozen=True)
class Cut:
    opening: Opening
    first: int  # Frame since launch at the first picture of this cut.
    label: str | None = None  # The two cameras share a chapter title in the films.

    @property
    def picture(self):
        return round(self.opening.second * FPS) - self.first

    @property
    def uncut(self):
        """Index in review_visit.lua, only for an identical camera and flight."""
        return evening_view(replace(self.opening.scene, mark=None))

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
    mixes: tuple[str, ...] = ()

    @property
    def chapters(self):
        if len(self.cuts) == 1:
            return []
        return [
            (i * self.seconds, (i + 1) * self.seconds, cut.opening.title)
            for i, cut in enumerate(self.cuts)
        ]

    def check(self, path):
        probe = probe_file(path)
        seconds = len(self.cuts) * self.seconds
        if self.mixes:
            verify_mixes(probe, seconds, self.mixes)
            probe = {**probe, "streams": probe["streams"][:1]}
        verify_timeline(probe, seconds, self.chapters, self.size)


def verify_mixes(probe, seconds, names):
    """One aligned stereo track per key, following the picture track."""
    streams = probe["streams"]
    if len(streams) != len(names) + 1 or streams[0]["codec_type"] != "video":
        raise ValueError("Expected the picture followed by every mix")
    samples = seconds * 48000
    # All eight seconds fit whole AAC frames. The first packet primes the decoder.
    expected = [(n, 1024) for n in range(-1024, samples, 1024)]
    for index, (stream, name) in enumerate(zip(streams[1:], names, strict=True), 1):
        if (
            stream["index"] != index
            or stream["codec_type"] != "audio"
            or stream["codec_name"] != "aac"
            or stream.get("sample_rate") != "48000"
            or stream.get("channel_layout") != "stereo"
            or stream.get("channels") != 2
            or stream.get("time_base") != "1/48000"
            or stream.get("start_pts") != 0
            or stream.get("duration_ts") != samples
            or stream.get("tags", {}).get("handler_name") != name
            or stream.get("disposition", {}).get("default") != (index == 1)
        ):
            raise ValueError(f"Expected stereo {name} on track {index}")
        actual = [
            (p.get("pts"), p.get("duration"))
            for p in probe["packets"]
            if p["stream_index"] == index
        ]
        if actual != expected:
            raise ValueError(f"Unexpected audio timing for {name}")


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


def evening_view(scene):
    """One-based view number shared with review_visit."""
    for index, flight in ((1, ORDINARY), (3, EVENING)):
        if scene == replace(flight, fixed=scene.fixed):
            return index if scene.fixed else index + 1
    return None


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


# These are the three ordinary visits in Studio's guide which do not
# fall in Long evening. The native schedule supplies the guide's marks.
ENCOUNTERS = tuple(
    replace(
        VIEWS[name],
        second=capture_time(mark),
        scene=replace(EVENING, custom_time=clock, mark=mark),
    )
    for name, clock, mark in (
        ("eclipse", 170264, "0:13:17"),
        ("leviathan", 11430, "0:20:25"),
        ("awakening", 39020, "0:19:13"),
    )
)


@dataclass(frozen=True)
class Gallery:
    title: str
    items: tuple[Opening, ...]
    # None uses Studio's clip around the illustration. Otherwise keep
    # the first frame, so a scene without a mark can open there.
    from_launch: int | None = None
    # Folder and duration per shot for the included films, centred on the mark.
    excerpt: tuple[Path, int] | None = None


GALLERIES = {
    "ridge": Gallery("Above the water", RIDGE),
    "water": Gallery("Light on the water", WATER),
    "quiet": Gallery("Before dawn", QUIET, excerpt=(HERE / "2026-12-29-dawn", 6)),
    "openings": Gallery(
        "Openings", tuple(item for item in SCENES if item.scene != EVENING), 60
    ),
    "seasons": Gallery("Seasons", SEASONAL, 36),
    "figures": Gallery("Figures", FIGURES, 40),
    "encounters": Gallery(
        "Encounters", ENCOUNTERS, 36, (HERE / "2026-12-29-encounters", 8)
    ),
}


def gallery_options(group, *, excerpts=False):
    for key, gallery in GALLERIES.items():
        help_text = (
            f"{gallery.title} · {len(gallery.items)} illustrated flights from Studio"
        )
        if excerpts and gallery.excerpt:
            help_text += ". Omit the folder for excerpts."
        group.add_argument(
            f"--{key}",
            dest="gallery",
            action="store_const",
            const=key,
            help=help_text,
        )


def gallery_flights(gallery, *, excerpt_seconds=None):
    """Keep both cameras on the same chapter clock and the original framing."""
    seconds = gallery.from_launch or 12
    for camera in ("Shore", "Moving"):
        cuts = []
        for item in gallery.items:
            locked = camera == "Shore"
            view = camera_view(item, locked)
            # The figures and the timed encounters have no second Studio
            # illustration. Give each one a full view from shore as well.
            if view.scene.fixed != locked:
                view = replace(
                    item, name=f"{item.name}-shore", scene=item.scene.other_camera()
                )
            start = 0
            if gallery.from_launch is None:
                start, length = view.scene.clip_timing(view.second)
                if length != seconds:
                    raise ValueError("Expected twelve seconds per illustration")
            first = round(start * FPS)
            if excerpt_seconds:
                first = round(view.second * FPS) - excerpt_seconds * FPS // 2
            label = "Across the inlet" if locked and item.name == "last" else None
            cuts.append(Cut(replace(view, title=item.title), first, label))
        if excerpt_seconds:
            yield Film(camera, tuple(cuts), excerpt_seconds, (960, 540))
        else:
            yield Film(camera, tuple(cuts), seconds)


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


def passage_sound(*, excerpts=False):
    """A near pass in the rain. Keep the wing cue on both cameras."""
    for camera in ("Moving", "Shore"):
        scene = Scene(
            light="Blue hour",
            weather="Rain",
            spectacles="The Passage",
            fixed=camera == "Shore",
            mark="0:05:00",
        )
        opening = Opening("The Passage", "Wings in the rain", camera, 258 / FPS, scene)
        yield Film(
            camera,
            (Cut(opening, 5 * FPS),),
            8,
            (768, 432) if excerpts else SIZE,
            tuple(MIXES),
        )


def included_films(*, last, weather, passage=False, gallery=None):
    collection = GALLERIES.get(gallery)
    if collection and collection.excerpt:
        return collection.excerpt[0]
    if passage:
        return PASSAGE
    if last:
        return DEPARTURE
    return RETURNS if weather else SAMPLES


def films_for(name):
    """Use the same edit list when staging a programme and locating a saved picture."""
    if name not in (*GALLERIES, "ten", "last", "weather", "light", "passage"):
        raise ValueError("Unknown selection")
    return programme(
        gallery=name if name in GALLERIES else None,
        weather=name == "weather",
        light=name == "light",
        passage=name == "passage",
        last=name == "last",
    )


def programme(
    *,
    light=False,
    weather=False,
    last=False,
    passage=False,
    gallery=None,
    excerpts=False,
):
    if sum((light, weather, last, passage, gallery is not None)) > 1:
        raise ValueError("Choose one comparison")
    if gallery is not None:
        if gallery not in GALLERIES:
            raise ValueError("Unknown Studio collection")
        collection = GALLERIES[gallery]
        seconds = None
        if excerpts:
            if not collection.excerpt:
                raise ValueError(f"Choose a recording folder for {collection.title}")
            _, seconds = collection.excerpt
        return collection.title, gallery_flights(collection, excerpt_seconds=seconds)
    if passage:
        return "The Passage", passage_sound(excerpts=excerpts)
    if last:
        return "The Last Bird", last_bird(excerpts=excerpts)
    if weather:
        return "After rain", after_rain(excerpts=excerpts)
    if light:
        return "Light through the flock", lighting(excerpts=excerpts)
    if excerpts:
        raise ValueError(
            "Choose a Ten flights folder or use --quiet, --encounters, "
            "--light, --weather, --last or --passage"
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
