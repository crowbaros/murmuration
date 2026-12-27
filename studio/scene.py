"""Translate Studio choices into the native Fjord player's argument vector."""

import time
from dataclasses import dataclass
from pathlib import Path

# The player uses seconds since 2026-01-01 UTC for undirected live flight.
EPOCH = 1767225600
LIGHT = {"Automatic": None, "Blue hour": 691, "Sunset": 386529.55, "Moonlight": 7632}
FRONTS = ("Fair", "Mist", "Rain", "Clearing")
FLOCKS = (1024, 2048, 4096, 8192)
SPECTACLES = {
    "Occasional": None,
    "None": None,
    "The Great Crow": "great",
    "The Eclipse": "eclipse",
    "The Passage": "passage",
}
DISPLAYS = {"Window": None, "Fullscreen": "--fullscreen", "Panorama": "--span"}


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

    def arguments(self, *, still=False):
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
        moment = LIGHT[self.light]
        # Offline stills would otherwise start at the study's fixed blue hour.
        if still and moment is None and not cue:
            moment = (time.time() - EPOCH) * (0.48 if self.gentle else 1)
        if moment is not None:
            args.extend(["--moment", str(moment)])
        if self.weather in FRONTS:
            args.extend(["--weather", self.weather.lower()])
        elif still or self.weather != "Persistent":
            raise ValueError("Choose a steady front for a still")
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

    def still(self, output, offset):
        if not 0 <= offset <= 120:
            raise ValueError("Choose an offset from 0 to 120 seconds")
        return [
            "still",
            *self.arguments(still=True),
            "--at",
            str(offset),
            "--from-launch",
            "--size",
            "1920x1080",
            "--output",
            str(output),
        ]


def command(player, pack, args):
    argv = [player, *args]
    if pack is not None:
        argv.extend(["--pack", str(Path(pack).absolute())])
    return argv
