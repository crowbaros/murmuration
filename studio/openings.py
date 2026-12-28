"""Illustrated starting points for The Fjord. All choices are local."""

from dataclasses import dataclass, replace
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


def seasonal(title, subject, name, second, moment, season, weather, *, fixed=False):
    return Opening(
        title,
        subject,
        name,
        second,
        Scene(
            light="Calendar",
            custom_time=moment,
            season=season,
            weather=weather,
            spectacles="None",
            fixed=fixed,
        ),
    )


SEASONAL = (
    seasonal(
        "Winter narrows",
        "A crow between snowy cliffs",
        "winter-narrows",
        16,
        2908850,
        "Follow date",
        "Clearing",
    ),
    seasonal(
        "Above the snow",
        "A turn over the peaks",
        "above-the-snow",
        20,
        3425990,
        "Winter",
        "Fair",
    ),
    seasonal(
        "Spring thaw",
        "Up the falls to the river",
        "spring-thaw",
        26,
        9835190,
        "Spring",
        "Clearing",
    ),
    seasonal(
        "June dawn",
        "The Witness about to fly",
        "june-dawn",
        6,
        14439710,
        "Follow date",
        "Fair",
    ),
    seasonal(
        "August crossing",
        "A low bank over green slopes",
        "august-crossing",
        10,
        18650150,
        "Summer",
        "Clearing",
    ),
    seasonal(
        "October turn",
        "A fixed view of the flock",
        "october-turn",
        11,
        26061710,
        "Autumn",
        "Fair",
        fixed=True,
    ),
)


def visit(title, subject, name, second, minute, *, light="Last light", **settings):
    return Opening(
        title,
        subject,
        name,
        second,
        Scene(
            light=light,
            weather="Cycle",
            weather_minute=minute,
            spectacles="None",
            **settings,
        ),
    )


WEATHER = (
    visit("Before rain", "A dry crossing at last light", "before-rain", 9, 0),
    visit("Cloudburst", "Rain closes over the falls", "cloudburst", 9, 150),
    visit("After rain", "The flock changes shore", "after-rain", 1, 240),
    visit(
        "Wet ledge",
        "The Witness above the mist",
        "wet-ledge",
        6,
        180,
        light="Calendar",
        custom_time=14439710,
        season="Spring",
    ),
    visit(
        "Runoff",
        "Spray below the snowline",
        "runoff",
        12,
        225,
        season="Spring",
        fixed=True,
        framing=Framing(200, 95, 87),
    ),
    visit(
        "Sunlit point",
        "A bank over the spruce",
        "sunlit-point",
        12,
        240,
        light="Sunset",
        fixed=True,
        framing=Framing(190, 8, 58),
    ),
)
GALLERY = SCENES + SEASONAL + WEATHER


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

# Keep the two lighting comparisons at the exact time of the original cover.
LIGHT_SAMPLES = tuple(
    item for item in SCENES + FIGURES if item.name in ("low-sun", "eclipse", "passage")
)
SOFTER = {
    item.name: replace(
        item,
        title=f"{item.title} in softer light",
        name=f"{item.name}-soft",
        scene=replace(item.scene, soft_light=True),
    )
    for item in LIGHT_SAMPLES
    if item.name != "low-sun"
}

ARTWORK = GALLERY + FIGURES + tuple(SOFTER.values())
