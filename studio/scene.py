"""Translate Studio choices into the native Fjord player's argument vector."""

import json
import re
import time
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from math import gcd
from pathlib import Path

from display_layout import Measurement, dimensions, selectable, validate

# The player uses seconds since 2026-01-01 UTC for undirected live flight.
EPOCH = 1767225600
MAX_OFFSET = 20 * 60
CLIP_RATES = (30, 60)
SUBFRAMES = 200
TICKS_PER_SECOND = 30 * SUBFRAMES
LIGHT = {
    "Automatic": None,
    "Blue hour": 691,
    "Sunset": 386529.55,
    "Moonlight": 7632,
    "Last light": 383600,
    "Calendar": None,
    "Custom": None,
}
SEASONS = {
    "Original": None,
    "Winter": "winter",
    "Spring": "spring",
    "Summer": "summer",
    "Autumn": "autumn",
    "Follow date": "calendar",
}
FRONTS = ("Fair", "Mist", "Rain", "Clearing", "Changing", "Cycle")
MAX_AWAY = 12 * 60
FLOCKS = (1024, 2048, 4096, 8192, 0)
# The player accepts one directed cue. Ordinary routes keep the user's
# spectacle schedule and can also be flown with all spectacles off.
ROUTES = {
    "Free flight": None,
    "Cove": "cove",
    "Crosswind": "crosswind",
    "Hanging River": "falls",
    "The Narrows": "narrows",
    "Treeline": "treeline",
    "The Divide": "divide",
    "The Gathering": "gathering",
    "Meet the Witness": "witness",
    "Fly alongside": "alongside",
    "Landing": "landing",
    "Perch": "roost",
    "Lookout": "lookout",
    "Profile": "profile",
}
SPECTACLES = {
    "Occasional": None,
    "None": None,
    "The Great Crow": "great",
    "The Eclipse": "eclipse",
    "The Passage": "passage",
    "The Feather": "plume",
    "The Stillness": "still",
    "The Inversion": "inversion",
    "The Leviathan": "leviathan",
    "The Awakening": "awakening",
    "The Last Bird": "last",
}
ILLUSTRATIONS = {
    "great": 9.6,
    "eclipse": 12.6,
    "passage": 10.4,
    "plume": 7.8,
    "still": 9.6,
    "inversion": 7.8,
    "leviathan": 23.8,
    "awakening": 22.4,
    "last": 30.8,
}
DISPLAYS = {
    "Window": None,
    "Fullscreen": "--fullscreen",
    "Panorama": "--span",
    "Mirror": "--mirror",
}
MULTI_OUTPUT = ("Panorama", "Mirror")
ORIGINAL_MIX = (100, 100, 100)
SHORE_MIX = (100, 40, 30)
FLIGHT_MIX = (30, 30, 100)


def flight_speed(speed, gentle):
    return min(speed, 48) if gentle else speed


def available_spectacles(calendar, exclude):
    return [
        title
        for title, cue in SPECTACLES.items()
        if cue is None or (not calendar and cue not in exclude)
    ]


def highlight_sample(rgb, percent):
    """Preview the player's SDR curve on a small, tightly packed RGB illustration."""
    if percent == 100:
        return rgb
    ceiling = 255 * percent // 100
    knee = 0.6 * ceiling
    bend = 1 / (ceiling - knee) - 1 / (255 - knee)
    gains = [65536] * 256
    for peak in range(int(knee) + 1, 256):
        x = peak - knee
        gains[peak] = int(65536 * (knee + x / (1 + bend * x)) / peak + 0.5)
    out = bytearray(rgb)
    for start in range(0, len(rgb), 3):
        r, g, b = rgb[start : start + 3]
        gain = gains[max(r, g, b)]
        if gain < 65536:
            out[start] = (r * gain + 32768) >> 16
            out[start + 1] = (g * gain + 32768) >> 16
            out[start + 2] = (b * gain + 32768) >> 16
    return bytes(out)


def flight_start(offset):
    if not 0 <= offset <= MAX_OFFSET:
        raise ValueError("Choose an offset from 0 to 1,200 seconds")
    return ["--at", str(offset), "--from-launch"]


def capture_time(text):
    """Read world seconds, a clock or a timecode down to half a hundredth of a frame."""
    text = text.strip().replace(",", ".")
    if match := re.fullmatch(r"([0-9]{1,2}):([0-5][0-9]):([0-2][0-9])(?:\.([0-9]{2})(5)?)?", text):
        minutes, seconds, frame, part, half = map(int, match.groups("0"))
        count = (minutes * 60 + seconds) * 30 + frame
        value = (count * SUBFRAMES + 2 * part + bool(half)) / TICKS_PER_SECOND
    elif re.fullmatch(r"[0-9]{1,2}:[0-5][0-9](?:\.[0-9]{1,3})?", text):
        minutes, seconds = text.split(":")
        whole, _, fraction = seconds.partition(".")
        millis = int(fraction.ljust(3, "0"))
        value = ((int(minutes) * 60 + int(whole)) * 1000 + millis) / 1000
    elif re.fullmatch(r"(?:[0-9]{1,4}(?:\.[0-9]{1,3})?|\.[0-9]{1,3})", text):
        value = float(text)
    else:
        raise ValueError("Enter seconds or a time like 0:19.5.")
    if value > MAX_OFFSET:
        raise ValueError("Choose a time up to 20:00.")
    return value


def capture_text(value, *, frames=False):
    """Use the shortest exact clock unless the editor is stepping by frames."""
    if frames or abs(value - round(value, 3)) > 1e-8:
        total, part = divmod(round(value * TICKS_PER_SECOND), SUBFRAMES)
        minutes, remainder = divmod(total, 60 * 30)
        seconds, frame = divmod(remainder, 30)
        suffix = f".{part // 2:02}" if part else ""
        if part % 2:
            suffix += "5"
        return f"{minutes}:{seconds:02}:{frame:02}{suffix}"
    minutes, remainder = divmod(round(value * 1000), 60_000)
    return f"{minutes}:{remainder / 1000:06.3f}".rstrip("0").rstrip(".")


def check_clip_rate(fps):
    if type(fps) is not int or fps not in CLIP_RATES:
        raise ValueError("Choose 30 or 60 fps for a clip")


def clip_step(speed, fps):
    """Ticks per video frame on the same 6,000 Hz clock as the player."""
    return speed * (60 // fps)


@dataclass(frozen=True)
class ClipMark:
    """Keep a world instant fixed while changing the clip length, placement or frame rate."""

    ticks: int
    speed: int
    timecode: bool
    fps: int

    def __post_init__(self):
        check_clip_rate(self.fps)

    @property
    def step(self):
        return clip_step(self.speed, self.fps)

    def frame(self, start):
        """Zero-based clip frame, or None when the mark falls between frames."""
        index, remainder = divmod(self.ticks - round(start * TICKS_PER_SECOND), self.step)
        return None if remainder else index

    def in_clip(self, start, frames):
        return 0 <= self.ticks - round(start * TICKS_PER_SECOND) <= (frames - 1) * self.step

    def _start(self, i):
        # Only the launch can limit the requested lead.
        start = self.ticks - min(i, self.ticks // self.step) * self.step
        return capture_text(start / TICKS_PER_SECOND, frames=self.timecode)

    def approach(self, seconds):
        """Allow up to this much lead while keeping the exact picture."""
        return self._start(round(seconds * self.fps))

    def starts(self, seconds):
        count = seconds * self.fps
        return {
            "start": self._start(0),
            "middle": self._start(count // 2),
            "end": self._start(count - 1),
        }


def world_time(text):
    try:
        moment = float(text)
        if abs(moment) < 1e10:
            return moment
    except (TypeError, ValueError, OverflowError):
        pass
    raise ValueError("Enter world seconds between −9,999,999,999 and 9,999,999,999.")


def calendar_time(text):
    """A UTC wall time, independent of the local timezone and daylight saving."""
    text = text.strip()
    if not text:
        return None
    if re.fullmatch(
        r"20[0-9]{2}-[0-9]{2}-[0-9]{2} ([01][0-9]|2[0-3]):[0-5][0-9](:[0-5][0-9](\.[0-9]{1,6})?)?",
        text,
    ):
        # Python 3.10 accepts only three or six fractional digits.
        if "." in text:
            whole, fraction = text.split(".")
            text = whole + "." + fraction.ljust(6, "0")
        try:
            return (datetime.fromisoformat(text) - datetime(2026, 1, 1)).total_seconds()
        except ValueError as error:
            raise ValueError("Check the month and day for the chosen year.") from error
    raise ValueError("Use YYYY-MM-DD HH:MM in UTC, from 2000 to 2099.")


def calendar_text(moment):
    if moment is None:
        return ""
    if not -820540800 <= moment < 2335219200:
        raise ValueError("Choose a date from 2000 to 2099.")
    date = datetime(2026, 1, 1) + timedelta(seconds=moment)
    precision = "auto" if date.second or date.microsecond else "minutes"
    return date.isoformat(" ", timespec=precision)


def coordinates(latitude, longitude):
    try:
        lat, lon = float(latitude), float(longitude)
        if -90 <= lat <= 90 and -180 <= lon <= 180:
            return lat, lon
    except (TypeError, ValueError, OverflowError):
        pass
    raise ValueError("Use latitude from −90 to 90 and longitude from −180 to 180.")


@dataclass(frozen=True)
class PictureSize:
    """An export canvas. The preview keeps the same proportions."""

    name: str
    width: int
    height: int

    @property
    def dimensions(self):
        return f"{self.width}x{self.height}"

    @property
    def preview(self):
        edge = max(self.width, self.height)
        return f"{960 * self.width // edge}x{960 * self.height // edge}"

    @property
    def ratio(self):
        divisor = gcd(self.width, self.height)
        return f"{self.width // divisor}∶{self.height // divisor}"

    @property
    def label(self):
        return f"{self.name} · {dimensions(self.width, self.height)}"


PICTURE_SIZES = (
    PictureSize("Landscape", 1920, 1080),
    PictureSize("Portrait", 1080, 1920),
    PictureSize("Square", 1080, 1080),
    PictureSize("Wide", 2560, 1080),
    PictureSize("Double wide", 3840, 1080),
    PictureSize("4K", 3840, 2160),
)


@dataclass(frozen=True)
class Framing:
    """The position is a percentage of the free space around the frame."""

    zoom: int
    left: int
    top: int

    def __post_init__(self):
        if not (
            all(type(n) is int for n in (self.zoom, self.left, self.top))
            and 100 <= self.zoom <= 200
            and 0 <= self.left <= 100
            and 0 <= self.top <= 100
        ):
            raise ValueError("Choose a zoom from 100 to 200% and positions from 0 to 100%.")

    def rectangle(self):
        size = 100 / self.zoom
        return (1 - size) * (self.left / 100), (1 - size) * (self.top / 100), size, size

    def at(self, x, y):
        """Move the top left corner to a point on the full, unzoomed picture."""
        if self.zoom == 100:
            return self

        def position(fraction):
            return min(100, max(0, round(100 * fraction / (1 - 100 / self.zoom))))

        return Framing(self.zoom, position(x), position(y))


def sound_levels(levels, *, recording=False):
    if (
        not isinstance(levels, (list, tuple))
        or len(levels) != 3
        or any(type(n) is not int or not 0 <= n <= 100 for n in levels)
    ):
        raise ValueError("Choose water, wind and wing levels from 0 to 100.")
    if recording and not any(levels):
        raise ValueError("Raise a level or turn off sound for this clip.")
    return levels


@dataclass(frozen=True)
class Scene:
    seed: int = 9801
    light: str = "Automatic"
    custom_time: float | None = None
    location: tuple[float, float] | None = field(default=None, repr=False)
    season: str = "Original"
    weather: str = "Persistent"
    weather_minute: int | None = None
    flock: int = 2048
    spectacles: str = "Occasional"
    route: str | None = None
    exclude: frozenset[str] = frozenset()
    gentle: bool = False
    speed: int = 100
    fixed: bool = False
    framing: Framing | None = None
    dim: bool = False
    highlights: int = 100
    soft_light: bool = False
    paused: bool = False
    audio: bool = False
    mix: tuple[int, int, int] = ORIGINAL_MIX
    display: str = "Window"
    show_on: tuple[str, ...] = field(default=(), repr=False)
    measurements: tuple[Measurement, ...] = field(default=(), repr=False)
    quality: str = "Automatic"
    mark: str | None = None
    sampled_light: bool = field(default=False, repr=False)

    @property
    def rate(self):
        """World seconds per second of playback."""
        return flight_speed(self.speed, self.gentle) / 100

    def sky_input(self):
        if self.light == "Calendar" and self.location is not None:
            return json.dumps(coordinates(*self.location), allow_nan=False).encode("ascii")
        return None

    def automatic_time(self):
        return (time.time() - EPOCH) * (0.48 if self.gentle else 1)

    @property
    def cue(self):
        """One ordinary route or one directed spectacle can supply opening light."""
        if self.route not in ROUTES.values():
            raise ValueError("Choose a route through The Fjord.")
        spectacle = SPECTACLES[self.spectacles]
        if self.route and spectacle:
            raise ValueError("Choose a route or a directed spectacle.")
        return self.route or (None if self.gentle else spectacle)

    @property
    def needs_opening_light(self):
        return self.light == "Automatic" and not self.cue

    def freeze_light(self):
        """Hold a live sky while composing one view or reviewing an export."""
        if self.light == "Calendar" and self.custom_time is None:
            return replace(self, custom_time=time.time() - EPOCH, sampled_light=True)
        if self.needs_opening_light:
            return replace(
                self, light="Custom", custom_time=self.automatic_time(), sampled_light=True
            )
        return self

    @property
    def can_mark_picture(self):
        return (
            self.weather in FRONTS
            and not self.sampled_light
            and not self.needs_opening_light
            and self.location is None
            and (self.light != "Calendar" or self.custom_time is not None)
        )

    def spectacle_query(self):
        """Ask only about ordinary, repeatable flight. Never sample a clock for the guide."""
        if (
            self.spectacles != "Occasional"
            or self.route
            or self.gentle
            or self.exclude.issuperset(ILLUSTRATIONS)
            or not self.can_mark_picture
        ):
            return None
        return [*replace(self, mark=None).opening(), "--spectacle-times"]

    def spectacle_times(self, data):
        """Only the name and an exact, usable world time can reach the editor."""
        item = json.loads(data)
        if (
            not self.spectacle_query()
            or not isinstance(item, dict)
            or set(item) != {"fps", "moments"}
            or type(item["fps"]) is not int
            or item["fps"] != 30
            or not isinstance(item["moments"], list)
            or len(item["moments"]) > 32
        ):
            raise ValueError("Invalid spectacle guide")
        times = []
        previous = -1
        for event in item["moments"]:
            if not isinstance(event, dict) or set(event) != {"name", "mark"}:
                raise ValueError("Invalid spectacle")
            name, mark = event["name"], event["mark"]
            if (
                not isinstance(name, str)
                or name not in ILLUSTRATIONS
                or name in self.exclude
                or (name == "last" and self.fixed)
                or (name == "eclipse" and self.light == "Calendar")
                or not isinstance(mark, str)
            ):
                raise ValueError("Unavailable spectacle")
            offset = capture_time(mark)
            if (
                offset <= previous
                or round(offset * 30) / 30 != offset
                or capture_text(offset, frames=True) != mark
                or not self.preview_scene(offset, frames=True)
            ):
                raise ValueError("Invalid spectacle time")
            times.append((name, mark))
            previous = offset
        return times

    def approach_time(self, mark, seconds):
        """Round the playback lead to the nearest frame on the world's clock."""
        start = round(capture_time(mark) * 30) - round(seconds * self.rate * 30)
        return capture_text(max(0, start) / 30, frames=True)

    def preview_scene(self, offset, *, frames=False):
        """Share the current export only if its exact instant can be replayed."""
        if not self.can_mark_picture:
            return None
        try:
            mark = capture_text(offset, frames=frames)
            if capture_time(mark) != offset:
                return None
            scene = replace(self, mark=mark)
            scene.opening()
            return scene
        except ValueError:
            return None

    def picture_scene(self, diagnostics):
        """A missing or invalid time report must never cost someone the PNG."""
        if not self.can_mark_picture:
            return None
        reports = re.findall(rb"(?m)^snapshot=(.*)\n", diagnostics)
        if len(reports) != 1 or len(reports[0]) > 256:
            return None
        try:
            data = json.loads(reports[0])
            if (
                not isinstance(data, dict)
                or set(data) != {"mark", "fixed", "framing", "dim", "speed"}
                or not isinstance(data["mark"], str)
                or not isinstance(data["fixed"], bool)
                or not isinstance(data["dim"], bool)
                or type(data["speed"]) is not int
                or data["speed"] > self.speed
                or (self.gentle and not data["fixed"])
            ):
                return None
            crop = data.pop("framing")
            if crop is not None and not isinstance(crop, list):
                return None
            scene = replace(self, framing=Framing(*crop) if crop is not None else None, **data)
            scene.opening()
            return scene
        except (ValueError, TypeError):
            return None

    def arguments(self, *, capture=False):
        if not 0 <= self.seed < 2**32 or self.flock not in FLOCKS:
            raise ValueError("Invalid seed or flock size")
        args = ["--seed", str(self.seed), "--flock", str(self.flock)]
        if type(self.speed) is not int or not 25 <= self.speed <= 100:
            raise ValueError("Choose a flight speed from 25 to 100%.")
        if self.speed < 100:
            args.extend(["--speed", str(self.speed)])
        cue = self.cue
        if self.exclude:
            if not self.exclude.issubset(ILLUSTRATIONS) or cue in self.exclude:
                raise ValueError("Choose an included spectacle or Occasional.")
            names = [name for name in ILLUSTRATIONS if name in self.exclude]
            args.extend(["--exclude", ",".join(names)])
        if self.gentle:
            args.append("--gentle")
        if cue:
            args.extend(["--cue", cue])
        if self.gentle or self.spectacles == "None":
            args.append("--natural")
        if self.gentle or self.fixed:
            args.append("--locked")
        if self.framing is not None:
            if not (self.fixed or self.gentle):
                raise ValueError("Choose Fixed camera to keep this framing.")
            view = self.framing
            args.extend(["--framing", f"{view.zoom},{view.left},{view.top}"])
        if self.dim:
            args.append("--dim")
        if type(self.highlights) is not int or not 1 <= self.highlights <= 100:
            raise ValueError("Choose a highlight limit from 1 to 100%.")
        if self.highlights < 100:
            args.extend(["--highlights", str(self.highlights)])
        if type(self.soft_light) is not bool:
            raise ValueError("Choose whether to soften the light during spectacles.")
        if self.soft_light:
            args.append("--soft-light")
        moment = world_time(self.custom_time) if self.light == "Custom" else LIGHT[self.light]
        # Offline captures would otherwise start at the study's fixed blue hour.
        if self.light == "Calendar":
            if cue:
                raise ValueError("Choose free flight with Occasional or None under a calendar sky.")
            moment = self.custom_time
            calendar_text(moment)
            args.extend(["--sky", "local" if self.sky_input() else "fjord"])
        elif capture and moment is None and not cue:
            moment = self.automatic_time()
        if moment is not None:
            args.extend(["--moment", str(moment)])
        if self.season not in SEASONS:
            raise ValueError("Choose a season or the original landscape.")
        if self.season == "Follow date" and self.light != "Calendar":
            raise ValueError("Choose Calendar light to follow the date.")
        if season := SEASONS[self.season]:
            args.extend(["--season", season])
        if self.weather == "Cycle":
            if type(self.weather_minute) is not int or not 0 <= self.weather_minute <= MAX_AWAY:
                raise ValueError("Choose 0 to 720 minutes away for the weather cycle.")
        elif self.weather_minute is not None:
            raise ValueError("Choose Cycle to set the time away.")
        if self.weather in FRONTS:
            args.extend(["--weather", self.weather.lower()])
            if self.weather_minute is not None:
                args.extend(["--weather-minute", str(self.weather_minute)])
        elif capture or self.weather != "Persistent":
            raise ValueError("Choose Cycle, Changing or a steady front for capture.")
        return args

    def watch(self, state, *, offset=None):
        args = ["watch", *self.arguments()]
        if offset is not None:
            if self.weather == "Persistent":
                raise ValueError("Choose weather for this visit before setting a start time.")
            args.extend(flight_start(offset))
        elif self.weather == "Persistent":
            args.extend(["--state", str(state)])
        if display := DISPLAYS[self.display]:
            args.append(display)
        if self.display in MULTI_OUTPUT and self.show_on:
            if not selectable(self.show_on):
                raise ValueError("Choose up to eight screens or use All screens.")
            outputs = ",".join(self.show_on)
            if outputs.startswith("-"):
                args.append("--show-on=" + outputs)
            else:
                args.extend(["--show-on", outputs])
        if self.display == "Panorama" and self.measurements:
            validate(self.measurements)
            for mark in self.measurements:
                if mark.connector.startswith("-"):
                    args.append("--screen-mm=" + mark.value())
                else:
                    args.extend(["--screen-mm", mark.value()])
        if self.paused or offset is not None:
            args.append("--paused")
        if self.audio:
            sound_levels(self.mix)
            args.append("--audio")
            if self.mix != ORIGINAL_MIX:
                args.extend(["--mix", ",".join(map(str, self.mix))])
        if self.quality == "Automatic":
            args.append("--follow-power")
        return [*args, "--adaptive", "--fps", "30" if self.quality == "Eco" else "60"]

    def idle_preview(self, state, *, wake_on_motion):
        # A short live visit uses the current light, weather and display choices.
        # Leave the next interactive flight's pause and sound settings alone.
        args = replace(self, paused=False, audio=False).watch(state)
        args.extend(["--idle", "--stop-after", "15"])
        if not wake_on_motion:
            args.append("--ignore-pointer-motion")
        return args

    def still_time(self):
        return ILLUSTRATIONS.get(SPECTACLES[self.spectacles], 0)

    def clip_mark(self, text, *, fps=30):
        return ClipMark(
            round(capture_time(text) * TICKS_PER_SECOND),
            flight_speed(self.speed, self.gentle),
            text.count(":") == 2,
            fps,
        )

    def clip_frame_time(self, start, index, *, fps=30):
        """Recover the original exposure of a zero-based recording frame."""
        check_clip_rate(fps)
        ticks = round(start * TICKS_PER_SECOND)
        if index < 0 or start < 0 or ticks / TICKS_PER_SECOND != start:
            return None
        # Add on the recorder's clock before converting to world seconds.
        step = clip_step(flight_speed(self.speed, self.gentle), fps)
        offset = (ticks + index * step) / TICKS_PER_SECOND
        return offset if offset <= MAX_OFFSET else None

    def clip_timing(self, illustration=None):
        """Return a start in world seconds and a duration in playback seconds."""
        if illustration is not None:
            return max(0, round(illustration - 6 * self.rate, 1)), 12
        second = self.still_time()
        if self.gentle or not second:
            return 0, 12
        if second > 18 * self.rate:
            return round(second - 15 * self.rate, 1), 30
        return 0, 24

    def viewfinder(self):
        front = "Clearing" if self.weather == "Persistent" else self.weather
        return replace(self, fixed=True, framing=None, weather=front, paused=False, audio=False)

    def other_camera(self):
        """An uncropped still from the other view of this flight."""
        if self.gentle:
            return None
        return replace(self, fixed=not self.fixed, framing=None)

    def shot_key(self, offset):
        """Only a frozen, non-private opening can lend its flock to another view."""
        if (
            not self.flock
            or not 0 <= offset <= MAX_OFFSET
            or self.location is not None
            or self.weather == "Persistent"
        ):
            return None
        if self.light == "Calendar" and self.custom_time is None:
            return None
        if self.needs_opening_light:
            return None
        return self.viewfinder()

    def retake(
        self,
        output,
        size,
        seconds=None,
        *,
        advance_to=None,
        rewind_to=None,
        keep_clip=False,
        clip_mix=None,
        precise=False,
        fps=30,
    ):
        """One bounded line on a drained pipe. Longer paths use an ordinary launch."""
        data = {
            "output": str(Path(output).absolute()),
            "size": size,
            "locked": self.fixed or self.gentle,
        }
        if self.framing:
            view = self.framing
            data["framing"] = [view.zoom, view.left, view.top]
        if seconds is not None:
            data["seconds"] = seconds
        if type(fps) is not int or fps not in CLIP_RATES:
            return None
        if fps != 30:
            if seconds is None:
                return None
            data["fps"] = fps
        if clip_mix is not None:
            if seconds is None:
                return None
            data["clip_mix"] = sound_levels(clip_mix, recording=True)
        if keep_clip:
            if seconds is None:
                return None
            data["keep_clip"] = True
        if advance_to is not None and rewind_to is not None:
            return None
        if advance_to is not None and not 0 < advance_to <= MAX_OFFSET:
            return None
        if rewind_to is not None and not 0 <= rewind_to < MAX_OFFSET:
            return None
        for key, offset in (("advance_to", advance_to), ("rewind_to", rewind_to)):
            if offset is not None:
                ticks = round(offset * TICKS_PER_SECOND)
                if ticks / TICKS_PER_SECOND != offset:
                    return None
                # Keep the held-shot pipe compatible with earlier players.
                if ticks % (TICKS_PER_SECOND // 1000) == 0 or ticks % SUBFRAMES == 0:
                    data[key] = capture_text(offset)
                elif precise and ticks % 2 == 0:
                    data[key] = {"ticks": ticks // 2}
                elif precise:
                    data[key] = capture_text(offset, frames=True)
                else:
                    return None
        line = json.dumps(data).encode("ascii") + b"\n"
        return line if len(line) <= 4096 else None

    def capture(self, offset, size=PICTURE_SIZES[0].dimensions):
        return [
            *self.arguments(capture=True),
            *flight_start(offset),
            "--size",
            size,
            "--stats",
        ]

    def still(self, output, offset, *, size=PICTURE_SIZES[0].dimensions):
        return ["still", *self.capture(offset, size), "--output", str(output)]

    def clip(
        self, output, offset, seconds, *, size=PICTURE_SIZES[0].dimensions, clip_mix=None, fps=30
    ):
        if type(seconds) is not int or not 1 <= seconds <= 30:
            raise ValueError("Choose a clip length from 1 to 30 seconds")
        check_clip_rate(fps)
        sound = []
        if clip_mix is not None:
            levels = sound_levels(clip_mix, recording=True)
            sound = ["--clip-mix", ",".join(map(str, levels))]
        return [
            "record",
            *self.capture(offset, size),
            "--fps",
            str(fps),
            "--frames",
            str(fps * seconds),
            *sound,
            "--mp4",
            str(output),
        ]

    def opening(self):
        """Export a chosen light. Never silently copy the computer's clock."""
        if self.weather not in FRONTS:
            raise ValueError("Choose Cycle, Changing or a steady front for the scene.")
        self.check_sharing()
        args = self.arguments()
        if "--moment" not in args and "--cue" not in args:
            raise ValueError("Choose an opening light for the scene.")
        if self.mark is not None:
            # The file uses the player's clock or timecode syntax. Only
            # the editor accepts bare seconds and local decimal separators.
            if (
                not isinstance(self.mark, str)
                or ":" not in self.mark
                or self.mark.strip() != self.mark
                or "," in self.mark
            ):
                raise ValueError("Choose a time in the flight.")
            offset = capture_time(self.mark)
            if self.light == "Calendar":
                calendar_text(self.custom_time + offset)
            elif self.light == "Custom":
                world_time(float(self.custom_time) + offset)
            args.extend(["--mark", self.mark])
        return ["scene", *args]

    def check_sharing(self):
        # A preview may have turned Automatic or Now into a fixed instant.
        # That private reading was never a date the viewer chose to share.
        if self.sampled_light:
            raise ValueError("Choose an opening light or date before sharing this preview.")
        if self.light == "Calendar":
            if self.location is not None:
                raise ValueError(
                    "Choose The Fjord in Date and place before sharing. Private coordinates stay here."
                )
            if self.custom_time is None:
                raise ValueError("Choose a date in Date and place before sharing a calendar scene.")

    @classmethod
    def from_opening(cls, data):
        """Read the checked JSON returned by the local player, never a command line."""
        try:
            item = json.loads(data)
            if item["version"] != 2 or item["world"] != "murmuration.fjord":
                raise ValueError
            moment = world_time(item["moment_s"])
            light = next((name for name, t in LIGHT.items() if t == moment), "Custom")
            if item.get("calendar", False) is True:
                if item["cue"] is not None:
                    raise ValueError
                light = "Calendar"
            elif "calendar" in item and item["calendar"] is not False:
                raise ValueError
            season = "Original"
            if "season" in item:
                season = next(
                    name for name, code in SEASONS.items() if code and code == item["season"]
                )
            front = item["weather"].capitalize()
            if front not in FRONTS or item["flock"] not in FLOCKS:
                raise ValueError
            if ("weather_minute" in item) != (front == "Cycle"):
                raise ValueError
            if "mark" in item and item["mark"] is None:
                raise ValueError
            excluded = item.get("exclude", [])
            if not isinstance(excluded, list) or len(excluded) != len(set(excluded)):
                raise ValueError
            cue = item["cue"]
            route = cue if cue in ROUTES.values() else None
            if item["natural"] or item["gentle"]:
                spectacle = "None"
            elif route:
                spectacle = "Occasional"
            else:
                spectacle = next(name for name, code in SPECTACLES.items() if code == cue)
            result = cls(
                seed=item["seed"],
                light=light,
                custom_time=moment if light in ("Custom", "Calendar") else None,
                season=season,
                weather=front,
                weather_minute=item.get("weather_minute"),
                mark=item.get("mark"),
                flock=item["flock"],
                spectacles=spectacle,
                route=route,
                exclude=frozenset(excluded),
                fixed=item["locked"] or item["gentle"],
                framing=Framing(*item["framing"]) if "framing" in item else None,
                gentle=item["gentle"],
                speed=item.get("speed", 100),
                dim=item["dim"],
                highlights=item.get("highlights", 100),
                soft_light=item.get("soft_light", False),
            )
            result.opening()
            return result
        except (AttributeError, KeyError, StopIteration, TypeError, ValueError) as error:
            raise ValueError(
                "Choose a Fjord scene with a supported flock, light and cue."
            ) from error


def command(player, pack, args):
    argv = [player, *args]
    if pack is not None:
        argv.extend(["--pack", str(Path(pack).absolute())])
    return argv
