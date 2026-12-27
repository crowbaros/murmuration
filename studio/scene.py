"""Translate Studio choices into the native Fjord player's argument vector."""

import json
import time
from dataclasses import dataclass
from pathlib import Path

# The player uses seconds since 2026-01-01 UTC for undirected live flight.
EPOCH = 1767225600
LIGHT = {
    "Automatic": None,
    "Blue hour": 691,
    "Sunset": 386529.55,
    "Moonlight": 7632,
    "Last light": 383600,
    "Custom": None,
}
FRONTS = ("Fair", "Mist", "Rain", "Clearing")
FLOCKS = (1024, 2048, 4096, 8192, 0)
SPECTACLES = {
    "Occasional": None,
    "None": None,
    "The Great Crow": "great",
    "The Eclipse": "eclipse",
    "The Passage": "passage",
}
DISPLAYS = {"Window": None, "Fullscreen": "--fullscreen", "Panorama": "--span"}


def world_time(text):
    try:
        moment = float(text)
        if abs(moment) < 1e10:
            return moment
    except (TypeError, ValueError, OverflowError):
        pass
    raise ValueError("Enter world seconds between −9,999,999,999 and 9,999,999,999.")


def on_battery(supplies=Path("/sys/class/power_supply")):
    """Check at launch. Ignore peripherals and supplies that disappear mid-read."""
    for supply in supplies.glob("*"):
        try:
            if (supply / "type").read_text().strip() != "Battery":
                continue
            scope = supply / "scope"
            if scope.exists() and scope.read_text().strip() == "Device":
                continue
            if (supply / "status").read_text().strip() == "Discharging":
                return True
        except OSError:
            continue
    return False


@dataclass(frozen=True)
class Scene:
    seed: int = 9801
    light: str = "Automatic"
    custom_time: float | None = None
    weather: str = "Persistent"
    flock: int = 2048
    spectacles: str = "Occasional"
    gentle: bool = False
    fixed: bool = False
    dim: bool = False
    paused: bool = False
    audio: bool = False
    display: str = "Window"
    quality: str = "Automatic"

    def arguments(self, *, capture=False):
        if not 0 <= self.seed < 2**32 or self.flock not in FLOCKS:
            raise ValueError("Invalid seed or flock size")
        args = ["--seed", str(self.seed), "--flock", str(self.flock)]
        cue = SPECTACLES[self.spectacles]
        if self.gentle:
            args.append("--gentle")
            cue = None
        elif cue:
            args.extend(["--cue", cue])
        if self.gentle or self.spectacles == "None":
            args.append("--natural")
        if self.gentle or self.fixed:
            args.append("--locked")
        if self.dim:
            args.append("--dim")
        moment = world_time(self.custom_time) if self.light == "Custom" else LIGHT[self.light]
        # Offline captures would otherwise start at the study's fixed blue hour.
        if capture and moment is None and not cue:
            moment = (time.time() - EPOCH) * (0.48 if self.gentle else 1)
        if moment is not None:
            args.extend(["--moment", str(moment)])
        if self.weather in FRONTS:
            args.extend(["--weather", self.weather.lower()])
        elif capture or self.weather != "Persistent":
            raise ValueError("Choose a steady front for capture")
        return args

    def watch(self, state):
        args = ["watch", *self.arguments()]
        if self.weather == "Persistent":
            args.extend(["--state", str(state)])
        if display := DISPLAYS[self.display]:
            args.append(display)
        if self.paused:
            args.append("--paused")
        if self.audio:
            args.append("--audio")
        eco = self.quality == "Eco" or (self.quality == "Automatic" and on_battery())
        return [*args, "--adaptive", "--fps", "30" if eco else "60"]

    def capture(self, offset):
        if not 0 <= offset <= 120:
            raise ValueError("Choose an offset from 0 to 120 seconds")
        return [
            *self.arguments(capture=True),
            "--at",
            str(offset),
            "--from-launch",
            "--size",
            "1920x1080",
            "--stats",
        ]

    def still(self, output, offset):
        return ["still", *self.capture(offset), "--output", str(output)]

    def clip(self, output, offset, seconds):
        if type(seconds) is not int or not 1 <= seconds <= 30:
            raise ValueError("Choose a clip length from 1 to 30 seconds")
        return [
            "record",
            *self.capture(offset),
            "--fps",
            "30",
            "--frames",
            str(30 * seconds),
            "--mp4",
            str(output),
        ]

    def opening(self):
        """Export a chosen light. Never silently copy the computer's clock."""
        if self.weather not in FRONTS:
            raise ValueError("Choose steady weather for the scene.")
        args = self.arguments()
        if "--moment" not in args and "--cue" not in args:
            raise ValueError("Choose an opening light for the scene.")
        return ["scene", *args]

    @classmethod
    def from_opening(cls, data):
        """Read the checked JSON returned by the local player, never a command line."""
        try:
            item = json.loads(data)
            if item["version"] != 2 or item["world"] != "murmuration.fjord":
                raise ValueError
            moment = world_time(item["moment_s"])
            light = next((name for name, t in LIGHT.items() if t == moment), "Custom")
            front = item["weather"].capitalize()
            if front not in FRONTS or item["flock"] not in FLOCKS:
                raise ValueError
            if item["natural"] or item["gentle"]:
                spectacle = "None"
            else:
                spectacle = next(name for name, cue in SPECTACLES.items() if cue == item["cue"])
            result = cls(
                seed=item["seed"],
                light=light,
                custom_time=moment if light == "Custom" else None,
                weather=front,
                flock=item["flock"],
                spectacles=spectacle,
                fixed=item["locked"] or item["gentle"],
                gentle=item["gentle"],
                dim=item["dim"],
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
