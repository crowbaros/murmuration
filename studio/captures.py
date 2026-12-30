"""What to save, where it goes and the player kept ready for another view of it."""

import re
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path
from tempfile import TemporaryDirectory

from forecast import duration
from gi.repository import Gio, GLib
from scene import PICTURE_SIZES, PictureSize, Scene, capture_text, capture_time
from snapshot import CaptureDialog
from viewfinder import FrameDialog


@dataclass(frozen=True)
class Export:
    scene: Scene
    kind: str
    offset: float = 0
    seconds: int = 0
    size: PictureSize = PICTURE_SIZES[0]
    session: object | None = field(default=None, compare=False, repr=False)
    timecode: bool = field(default=False, compare=False)
    preview_frame: int | None = field(default=None, compare=False)
    clip_mix: tuple[int, int, int] | None = field(default=None, repr=False)
    fps: int = 30

    @property
    def frames(self):
        return self.seconds * self.fps

    @property
    def time_label(self):
        # Do not attach a rounded label to an arbitrary off-clock exposure.
        stamp = capture_text(self.offset, frames=self.timecode)
        return stamp if capture_time(stamp) == self.offset else None

    def still_at(self, index):
        if self.kind != "clip" or not 0 <= index < self.frames:
            return None
        at = self.scene.clip_frame_time(self.offset, index, fps=self.fps)
        if at is None:
            return None
        return replace(
            self,
            kind="still",
            offset=at,
            timecode=round(at * 30) / 30 == at,
            preview_frame=index,
            clip_mix=None,
        )

    @property
    def weather_label(self):
        if self.scene.weather_minute is not None:
            return f"{duration(self.scene.weather_minute)} away"
        return self.scene.weather

    @property
    def shot(self):
        if self.session is not None and (key := self.scene.shot_key(self.offset)):
            return self.session, key
        return None

    @property
    def suffix(self):
        return {"still": ".png", "preview": ".png", "scene": ".json", "clip": ".mp4"}[self.kind]


@dataclass
class HeldShot:
    key: tuple
    process: Gio.Subprocess
    offset: float
    forward: bool
    rewind: bool
    clip: bool
    mix: bool
    sixty: bool

    @classmethod
    def reported(cls, key, process, offset, data):
        # Older players can still reframe the current picture, and some
        # can advance. Only use the capabilities acknowledged before ready.
        forward = bool(re.search(rb"(?m)^shot-forward\nshot-ready\n", data))
        rewind = bool(re.search(rb"(?m)^shot-rewind\nshot-forward\nshot-ready\n", data))
        clip = bool(re.search(rb"(?m)^shot-clip\nshot-rewind\nshot-forward\nshot-ready\n", data))
        mix = clip and bool(re.search(rb"(?m)^shot-mix\nshot-clip\n", data))
        sixty = mix and bool(re.search(rb"(?m)^shot-60\nshot-mix\n", data))
        return cls(key, process, offset, forward, rewind, clip, mix, sixty)

    def request(self, capture):
        view = capture.request
        move = {}
        if view.offset < self.offset:
            if not self.rewind:
                return None
            move["rewind_to"] = view.offset
        if view.offset > self.offset:
            if not self.forward:
                return None
            move["advance_to"] = view.offset
        seconds = view.seconds if not capture.frame and view.kind == "clip" else None
        if not self.sixty and (
            (seconds and view.fps == 60)
            or (move and round(view.offset * 3000) / 3000 != view.offset)
        ):
            return None
        levels = view.clip_mix if seconds else None
        if levels is not None and not self.mix:
            return None
        keep_clip = self.clip and capture.playback is not None
        line = view.scene.retake(
            capture.output,
            capture.dimensions,
            seconds,
            keep_clip=keep_clip,
            clip_mix=levels,
            precise=self.clip,
            fps=view.fps if seconds else 30,
            **move,
        )
        return (line, capture.frame or keep_clip) if line else None


@dataclass
class Destination:
    request: Export
    target: Path | None
    editor: FrameDialog | CaptureDialog | None = None
    review: Callable[[Path], None] | None = None
    playback: Callable[[Path], None] | None = None

    @property
    def frame(self):
        return self.target is None and self.playback is None

    def __post_init__(self):
        folder = self.target.parent if self.target else GLib.get_user_runtime_dir()
        self.folder = TemporaryDirectory(prefix=f".fjord-{self.request.kind}-", dir=folder)
        suffix = ".png" if self.frame else self.request.suffix
        self.output = Path(self.folder.name) / ("Fjord" + suffix)

    @property
    def dimensions(self):
        size = self.request.size
        return size.preview if self.frame and self.review is None else size.dimensions
