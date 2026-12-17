from dataclasses import dataclass

from crossing import BEGIN, COUNT, CROP, HEIGHT, RATE, WIDTH
from shots import DUSK, PANELS


@dataclass(frozen=True)
class Film:
    cue: str
    title: str
    caption: str
    moment: float
    start: float
    frames: int
    poster: str
    marks: list
    key: str = ""
    shore_marks: tuple = ()
    layout: str = ""

    @property
    def name(self):
        return self.key or self.cue

    @property
    def native_only(self):
        return bool(self.layout) or self.name in ("watch", "crossing")

    @property
    def windows(self):
        if not self.layout:
            return {}
        layout = "mixed" if self.layout == "landscape-portrait" else self.layout
        size, panels = PANELS[layout]
        if layout == "stacked":
            keys = ("top", "bottom")
        else:
            keys = (
                ("left", "right") if len(panels) == 2 else ("left", "middle", "right")
            )
        return {
            "native": [0, 0, *size],
            **{k: list(p) for k, p in zip(keys, panels, strict=True)},
        }

    def shot(self, locked, window="native"):
        request = {
            "cue": self.cue,
            "moment": self.moment,
            "at": self.start,
            "width": 3840,
            "height": 2160,
            "seed": 9801,
            "locked": locked,
            "fps": RATE,
            "frames": self.frames,
        }
        if self.name == "crossing":
            request.update(
                width=CROP[2], height=CROP[3], crop=list(CROP), canvas=[WIDTH, HEIGHT]
            )
        if self.layout:
            windows = self.windows
            request.update(
                canvas=windows["native"][2:], panels=list(windows.values())[1:]
            )
            width, height = windows[window][2:]
            if window == "native":
                n = len(request["panels"])
                request.update(width=width // n, height=height // n)
            else:
                request.update(width=width, height=height, crop=windows[window])
        return request

    def stem(self, engine, locked):
        prefix = "" if engine == "native" else engine + "-"
        return prefix + self.name + ("-shore" if locked else "")


def renderers(root, film=None):
    if film and film.native_only:
        return ["native"]
    engines = ["native", "godot"]
    if any((root / "films").glob("unreal-*.mp4")) or any(
        (root / "stills").glob("*-unreal.png")
    ):
        engines.append("unreal")
    return engines


@dataclass(frozen=True)
class Plate:
    name: str
    title: str
    cue: str
    moment: float
    at: float
    x: float
    y: float


FILMS = [
    Film(
        "encounter",
        "Blue hour",
        "As the great wings unravel, follow the small bird that banks clear of the others.",
        691,
        0,
        2304,
        "great-crow",
        [("First arrivals", 8), ("Great wings", 18.8), ("The Witness", 34.3)],
    ),
    Film(
        "awakening",
        "The Awakening",
        "A turn of the head. Two glints under the brow. For an instant the whole flock looks back.",
        1083,
        0,
        2760,
        "awakening",
        [("Approach", 12), ("Eye contact", 22.8), ("Blink", 24.18), ("Release", 29)],
    ),
    Film(
        "landing",
        "The Witness",
        "Watch the shoulders settle after touchdown. A single cyan feather slips under the folded wing.",
        1275,
        0,
        2280,
        "landing",
        [
            ("Approach", 6),
            ("Touchdown", 9.6),
            ("In profile", 21.7),
            ("Departure", 27.4),
        ],
    ),
    Film(
        "great",
        "The Great Crow",
        "Look for a sliver of light beneath the brow. The head stays steady as the wing sweeps down.",
        691,
        -10,
        2160,
        "great",
        [("Far shore", -5), ("The bill", 7.4), ("The eye", 9.6), ("Downstroke", 12.4)],
    ),
    Film(
        "gathering",
        "The Gathering",
        "One hundred thousand paths fold into a dark ribbon. Follow the turn along the leading edge.",
        590,
        24,
        2040,
        "gathering",
        [("Over the trees", 30), ("The bank", 41.5), ("Along the ridge", 49)],
    ),
    Film(
        "passage",
        "The Passage",
        "A dark wall of birds splits. A corridor opens all the way to the far shore.",
        691,
        0,
        1560,
        "passage",
        [("Crossing", 5), ("The opening", 10.4), ("Through the gap", 14)],
    ),
    Film(
        "eclipse",
        "The Eclipse",
        "The flock swallows the Moon. Watch the rim of light emerge through the last spiral.",
        7632,
        0,
        1560,
        "eclipse",
        [
            ("The Moon", 2),
            ("Totality", 10.4),
            ("First light", 12.6),
            ("Release", 16.65),
        ],
    ),
    Film(
        "alongside",
        "On the wing",
        "Bank with the Witness above the water. A single feather catches the light as the primaries spread.",
        1200,
        0,
        1440,
        "alongside",
        [("Approach", 6), ("The feather", 12.17), ("Glide", 16)],
    ),
    Film(
        "encounter",
        "The long watch",
        "Twenty uninterrupted minutes. Stay past the turn as the inlet gives way to cloud, open water and the trees.",
        691,
        0,
        1200 * RATE,
        "watch",
        [
            ("Above the mist", 215),
            ("The opening", 498),
            ("The cove", 600),
            ("The falls", 840),
            ("Beyond the cape", 1012),
        ],
        "watch",
        (
            ("The ribbon", 311),
            ("The opening", 498),
            ("Low mist", 672),
            ("The Witness", 698.5),
            ("Two currents", 1131),
        ),
    ),
    Film(
        "encounter",
        "Across the join",
        "A 2560 × 1440 detail from two joined 4K views. The Witness crosses the centre of the picture. One source pixel per crop pixel.",
        691,
        BEGIN,
        COUNT,
        "crossing",
        [("Approach", 33.2), ("Centre", 33.71666667), ("Wingtip", 34.05)],
        "crossing",
    ),
]

MOONLIT = Film(
    "",
    "Moonlit passage",
    "A day later, the Witness banks under the Moon. Stay with the empty sky until the flock opens a path through the valley.",
    91280,
    788,
    224 * RATE,
    "moonlit",
    [("The Witness", 812), ("The ridge", 922), ("The Passage", 989)],
    "moonlit",
)

PANORAMAS = [
    Film(
        "awakening",
        "Eyes over the inlet",
        "The left screen holds the trees and the last light on the water. Watch the eyes take shape over the falls on the right.",
        1083,
        13,
        18 * RATE,
        "wall-dual",
        [("The turn", 18.8), ("Eye contact", 22.8), ("Blink", 24.18), ("Release", 29)],
        "wide-gaze",
        layout="dual",
    ),
    Film(
        "great",
        "Wings across the valley",
        "Follow the coast across three screens as the wing rises above the ridge in the centre.",
        691,
        -2,
        22 * RATE,
        "wall-triple",
        [
            ("The bill", 7.4),
            ("The eye", 9.6),
            ("Downstroke", 12.4),
            ("Unravelling", 16.8),
        ],
        "wide-great",
        layout="triple",
    ),
    Film(
        "encounter",
        "The crossing in full",
        "Follow the cyan feather across the centre of the inlet. Choose one screen to inspect the wing at 4K.",
        691,
        26.4,
        12 * RATE,
        "wide-pass",
        [("Approach", 31.5), ("Centre", 33.71666667), ("Clear sky", 34.3)],
        "wide-pass",
        layout="dual",
    ),
    Film(
        "passage",
        "A door in the sky",
        "The flock closes overhead. Look down to the lower screen for the first birds coming through the light.",
        691,
        3,
        16 * RATE,
        "wall-stacked",
        [("Overhead", 6), ("The opening", 10.36666667), ("Through the gap", 14)],
        "stacked-pass",
        layout="stacked",
    ),
    Film(
        "gathering",
        "The turning tide",
        "A bank of birds stretches from a wide screen into a tall one. Follow the edge past the narrow gap between them.",
        590,
        30,
        21 * RATE,
        "mixed-bank",
        [("Two horizons", 32), ("The turn", 40), ("Along the ridge", 49)],
        "mixed-bank",
        layout="landscape-portrait",
    ),
]
FOLLOW_MARKS = (
    (0, "Dusk"),
    (720, "First eye"),
    (840, "The gaze"),
    (922, "Blink"),
    (966, "Far eye"),
    (1194, "Release"),
    (1680, "Inlet"),
)

FOLLOW_LENSES = (
    (
        "glint",
        "Catchlight",
        "catchlight",
        "Follow the first glint. Watch the ends of the wings flash silver as the head turns.",
    ),
    (
        "brow",
        "Both eyes",
        "gaze",
        "The brow drops. Look for the brief moment when both eyes close and the wings keep beating.",
    ),
)

FOLLOW = [
    Film(
        cue,
        title,
        caption,
        DUSK,
        0,
        32 * RATE,
        cue,
        [(label, frame / RATE) for frame, label in FOLLOW_MARKS],
    )
    for _, title, cue, caption in FOLLOW_LENSES
]

LIBRARY = FILMS + [MOONLIT] + PANORAMAS + FOLLOW


def selected(root, include):
    for film in LIBRARY:
        if include:
            if film.name in include:
                yield film
        elif film in FILMS or any(
            (root / "films" / (film.stem(view, fixed) + ".mp4")).is_file()
            for view in film.windows or renderers(root, film)
            for fixed in (False, True)
        ):
            yield film


PLATES = [
    Plate("witness", "The Witness", "encounter", 691, 34.3, 0.754, 0.46),
    Plate("great-crow", "The turn", "encounter", 691, 18.8, 0.595, 0.43),
    Plate("blue-hour", "Blue hour", "encounter", 691, 1, 0.415, 0.70),
    Plate("awakening", "Eye contact", "awakening", 1083, 22.8, 0.487, 0.38),
    Plate("landing", "On the ledge", "landing", 1275, 21.7, 0.564, 0.271),
    Plate("great", "The brow", "great", 691, 9.6, 0.355, 0.46),
    Plate("gathering", "The bank", "gathering", 590, 41.5, 0.65, 0.45),
    Plate("passage", "The opening", "passage", 691, 10.4, 0.55, 0.27),
    Plate("eclipse", "Totality", "eclipse", 7632, 10.4, 0.663, 0.23),
    Plate("alongside", "The feather", "alongside", 1200, 12.17, 0.406, 0.52),
]

MOONLIT_STILL = Plate("moonlit", "Under the Moon", "", MOONLIT.moment, 812, 0.49, 0.44)

FOLLOW_STILLS = [
    Plate("first-glint", "The first glint", "catchlight", DUSK, 12, 0.5, 0.47),
    Plate("both-eyes", "The gaze", "gaze", DUSK, 14, 0.24, 0.474),
    Plate("blink", "Through the blink", "gaze", DUSK, 922 / RATE, 0.755, 0.481),
    Plate("second-glint", "The far eye", "catchlight", DUSK, 16.1, 0.699, 0.484),
]

DISPLAYS = [
    ("triple", "Triple 4K"),
    ("dual", "Dual 4K"),
    ("landscape-portrait", "Portrait partner"),
    ("bezel", "Bezel gap"),
    ("stacked", "Stacked 4K"),
    ("focus", "Super ultrawide"),
    ("outliers", "Widescreen"),
    ("eight", "Tiled 8K"),
    ("uhd", "Split 4K"),
]
