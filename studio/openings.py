"""Illustrated starting points for The Fjord. All choices are local."""

from dataclasses import dataclass
from pathlib import Path

from scene import ILLUSTRATIONS, SPECTACLES, Framing, Scene


@dataclass(frozen=True)
class Opening:
    title: str
    subject: str
    name: str
    second: float
    scene: Scene

    @property
    def picture(self):
        return Path(__file__).resolve().with_name("scenes") / f"{self.name}.jpg"


SCENES = (
    Opening(
        "Last light",
        "A turn above the water",
        "last-light",
        19.5,
        Scene(light="Last light", weather="Clearing", spectacles="None"),
    ),
    Opening(
        "March Moon",
        "Birds crossing the Moon",
        "march-moon",
        6.2,
        Scene(light="Calendar", custom_time=5376900, weather="Fair", spectacles="None"),
    ),
    Opening(
        "Low sun",
        "A flight through the spruce",
        "low-sun",
        2,
        Scene(light="Calendar", custom_time=5244600, weather="Fair", spectacles="None"),
    ),
    Opening(
        "June morning",
        "A fixed view over the trees",
        "june-morning",
        0,
        Scene(
            light="Calendar",
            custom_time=13687500,
            weather="Fair",
            spectacles="None",
            fixed=True,
            framing=Framing(160, 16, 4),
        ),
    ),
    Opening(
        "Squall",
        "A crow rides out the rain",
        "squall",
        50,
        Scene(light="Custom", custom_time=91280, seed=11322, weather="Changing", spectacles="None"),
    ),
    Opening(
        "Long evening",
        "Twenty minutes of changing light",
        "long-evening",
        60,
        Scene(light="Custom", custom_time=165900, weather="Changing"),
    ),
)


def spectacle(title, subject, light, weather):
    cue = SPECTACLES[title]
    return Opening(
        title,
        subject,
        cue,
        ILLUSTRATIONS[cue],
        Scene(light=light, weather=weather, spectacles=title),
    )


FIGURES = (
    spectacle("The Great Crow", "A crow as wide as the valley", "Last light", "Clearing"),
    spectacle("The Eclipse", "The flock crosses the Moon", "Moonlight", "Fair"),
    spectacle("The Passage", "A corridor opens in the flock", "Blue hour", "Clearing"),
    spectacle("The Feather", "Birds trace the barbs of a feather", "Sunset", "Clearing"),
    spectacle("The Stillness", "One crow flies through a suspended flock", "Blue hour", "Fair"),
    spectacle("The Inversion", "A reflection lifts from the water", "Last light", "Clearing"),
    spectacle("The Leviathan", "A whale rises through the mist", "Blue hour", "Fair"),
    spectacle("The Awakening", "The flock turns towards you", "Sunset", "Clearing"),
    spectacle("The Last Bird", "The Witness leaves the ledge", "Blue hour", "Clearing"),
)

ARTWORK = SCENES + FIGURES
