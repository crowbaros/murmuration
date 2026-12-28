"""Illustrated starting points for The Fjord. All choices are local."""

from dataclasses import dataclass, replace
from pathlib import Path

from scene import ILLUSTRATIONS, SPECTACLES, Framing, Scene, capture_text, capture_time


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


LONG_EVENING = Scene(light="Custom", custom_time=165900, weather="Changing")
NATURAL_EVENING = replace(LONG_EVENING, spectacles="None")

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
        LONG_EVENING,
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


# A saved mark distinguishes two pictures taken along one flight.
def paired(title, subject, name, second, scene):
    return Opening(
        title, subject, name, second, replace(scene, mark=capture_text(second, frames=True))
    )


WATER = (
    paired(
        "Glass inlet",
        "A long reflection breaks into ripples",
        "glass-inlet",
        67,
        Scene(light="Last light", weather="Changing", spectacles="None"),
    ),
    paired(
        "Sunset",
        "The last sun between the headlands",
        "sunset",
        1.5,
        Scene(light="Custom", custom_time=1150, weather="Changing", spectacles="None"),
    ),
    paired(
        "Moon path",
        "A silver path across the water",
        "moon-path",
        35,
        Scene(light="Moonlight", weather="Changing", spectacles="None"),
    ),
    paired(
        "Cove",
        "Amber water between the rocks",
        "cove",
        23,
        Scene(light="Custom", custom_time=28940, weather="Changing", route="cove"),
    ),
    paired(
        "Crosswind",
        "A wing skims its own reflection",
        "crosswind",
        58.5,
        Scene(light="Last light", weather="Changing", route="crosswind"),
    ),
    paired(
        "Hanging River",
        "The Witness banks above the falls",
        "hanging-river",
        116.8,
        Scene(
            light="Custom",
            custom_time=1080,
            weather="Changing",
            spectacles="None",
            route="falls",
        ),
    ),
)

RIDGE = (
    paired(
        "The Divide",
        "Wind opens a hollow in the cloud",
        "divide",
        97,
        Scene(light="Custom", custom_time=990, weather="Changing", route="divide"),
    ),
    paired(
        "Over the valley",
        "Two flocks turn above the pass",
        "over-the-valley",
        109,
        Scene(light="Custom", custom_time=990, weather="Changing", route="divide"),
    ),
    paired(
        "Dark water",
        "A low arch below the Moon",
        "dark-water",
        12,
        Scene(light="Custom", custom_time=10776, weather="Changing", spectacles="None"),
    ),
    paired(
        "White ribbon",
        "A turn across the waterfall",
        "white-ribbon",
        312,
        Scene(light="Last light", weather="Changing", spectacles="None"),
    ),
    paired(
        "Around the cape",
        "The lowest birds turn back up",
        "around-the-cape",
        12,
        Scene(light="Custom", custom_time=84584, weather="Changing", spectacles="None"),
    ),
    paired(
        "Lifting away",
        "A curl of birds rises out of the mist",
        "lifting-away",
        12,
        Scene(light="Custom", custom_time=37992, weather="Changing", spectacles="None"),
    ),
)

# The midpoints of five quiet half-minutes, then a last crossing in the dawn light.
QUIET = (
    paired("Late wings", "A few birds under the Moon", "late-wings", 195, NATURAL_EVENING),
    paired("Treetops", "Stars above the spruce", "treetops", 375, NATURAL_EVENING),
    paired("Snowline", "Moonlight on the snow", "snowline", 555, NATURAL_EVENING),
    paired("Pale veil", "Mist drifts across the falls", "pale-veil", 795, NATURAL_EVENING),
    paired("Grey light", "A bank above the headland", "grey-light", 975, NATURAL_EVENING),
    paired("Daybreak", "The flock parts in the light", "daybreak", 1180, NATURAL_EVENING),
)

MOVING = WATER + RIDGE + QUIET
SHORE = tuple(
    replace(
        item,
        name=f"{item.name}-shore",
        title=f"{item.title} from shore",
        subject=subject,
        scene=item.scene.other_camera(),
    )
    for item, subject in zip(
        MOVING,
        (
            "Last light reaches the foot of the cliff",
            "A bank of birds crosses the open sky",
            "Moonlight below the dark headland",
            "A channel between two rocky shores",
            "Two crows at different heights",
            "The cyan feather beside the cascade",
            "A bank sweeps over the snowy ridge",
            "The flock crosses the sun above the mist",
            "Moonlit ripples beneath a low turn",
            "Two flocks between the cliff and the falls",
            "A ribbon turns behind the trees",
            "A loop of birds beside the waterfall",
            "Birds cross the gap above the inlet",
            "A distant flock beyond the spruce",
            "Birds rise past the near trees",
            "A break in the cloud above the water",
            "A flock lifts from the point",
            "A gold reflection behind the last birds",
        ),
        strict=True,
    )
)
PAIRS = MOVING + SHORE
# The first three collections include both moving shots and composed
# stills. Keep their original names, framing and opening files intact.
ORIGINALS = SCENES + SEASONAL + WEATHER
ALTERNATES = tuple(
    replace(
        item,
        name=f"{item.name}-{'moving' if item.scene.fixed else 'shore'}",
        title=f"{item.title} {'in flight' if item.scene.fixed else 'from shore'}",
        subject=subject,
        scene=item.scene.other_camera(),
    )
    for item, subject in zip(
        ORIGINALS,
        (
            "The inlet reflects the gap in the peaks",
            "Two flocks under the Moon",
            "The flock rises above the spruce",
            "The whole inlet below the pale Moon",
            "Rain hides the far shore",
            "An opening just above the water",
            "A column rises beside the falls",
            "The flock turns above the snowline",
            "Two banks split above the mist",
            "First light ripples across the inlet",
            "A column bends against the sun",
            "Thousands of birds over the headland",
            "A pale reflection below the flock",
            "Rain swallows the headland",
            "Sunlight breaks through the mist",
            "The flock clears the trees",
            "The falls disappear into spray",
            "The flock arches over the ridge",
        ),
        strict=True,
    )
)
GALLERY = ORIGINALS + MOVING
VIEWS = tuple(zip(GALLERY, ALTERNATES + SHORE, strict=True))


def camera_view(item, fixed):
    """None restores the authored camera, including any original crop."""
    for original, alternate in VIEWS:
        if item in (original, alternate):
            if fixed is None or fixed == original.scene.fixed:
                return original
            return alternate
    return item


def illustration(scene):
    """Find the pictured moment in a validated scene, even after a rename."""
    direction = replace(scene, speed=100, soft_light=False, mark=None)
    matches = [
        item for item in GALLERY + SHORE + ALTERNATES if replace(item.scene, mark=None) == direction
    ]
    if not matches:
        return None
    # Long evening without spectacles also underlies many unrelated stills.
    # Only a quiet chapter's own mark should put that picture on the cover.
    if camera_view(matches[0], None) in QUIET:
        if scene.mark is None:
            return None
        second = capture_time(scene.mark)
        return next((item for item in matches if item.second == second), None)
    if scene.mark is None or len(matches) == 1:
        return matches[0]
    second = capture_time(scene.mark)
    return min(matches, key=lambda item: abs(item.second - second))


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

ARTWORK = GALLERY + SHORE + FIGURES + tuple(SOFTER.values()) + ALTERNATES
