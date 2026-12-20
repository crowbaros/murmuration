from dataclasses import asdict, dataclass, replace

UHD = (3840, 2160)
DUSK = 386529.55
SUNSET = 1810528
PAIR = ((0, 0, 3840, 2160), (3840, 0, 3840, 2160))
DESK_SIZE = 3424, 2560
DESK_PANELS = ((0, 1480, 1920, 1080), (1984, 0, 1440, 2560))


@dataclass(frozen=True)
class Shot:
    name: str
    cue: str
    moment: int
    at: float
    size: tuple = UHD
    panels: tuple = ()
    gentle: bool = False
    locked: bool = False
    samples: int = 4
    seed: int = 9801
    fps: int = 60
    frames: int = 360
    warmup: int = 60
    paced: bool = False

    def native(self):
        args = [
            "--size",
            f"{self.size[0]}x{self.size[1]}",
            "--seed",
            str(self.seed),
            "--moment",
            str(self.moment),
            "--at",
            str(self.at),
            "--fps",
            str(self.fps),
            "--frames",
            str(self.frames),
            "--warmup",
            str(self.warmup),
        ]
        if self.cue:
            args += ["--cue", self.cue]
        if self.panels:
            args += [
                "--panels",
                ",".join(f"{w}x{h}+{x}+{y}" for x, y, w, h in self.panels),
            ]
        if self.gentle:
            args.append("--gentle")
        if self.locked:
            args.append("--locked")
        if self.samples == 1:
            args.append("--single-sample")
        if not self.paced:
            args.append("--uncapped")
        return args

    def request(self):
        request = asdict(self)
        request.pop("name")
        request["width"], request["height"] = request.pop("size")
        return request


@dataclass(frozen=True)
class FlockTake:
    """A recorded flight. The birds start steering before the cut."""

    moment: int
    seconds: int
    lead: int = 0
    seed: int = 9801
    flock: int = 2048
    natural: bool = False
    weather: str = ""
    cue: str = ""
    at: float = 0
    poses: tuple = ()  # Name and seconds from the start of the film.

    def launch(self):
        args = ["--moment", str(self.moment)]
        if self.cue:
            args.extend(["--cue", self.cue, "--at", str(self.at)])
        args.extend(["--seed", str(self.seed), "--flock", str(self.flock)])
        if self.weather:
            args.extend(["--weather", self.weather])
        if self.natural:
            args.append("--natural")
        return args


FLOCK_TAKES = {
    "headland": FlockTake(
        383741,
        28,
        lead=13,
        seed=1,
        flock=8192,
        natural=True,
        weather="clearing",
        poses=(("crest", 19.5),),
    ),
    "split": FlockTake(
        383600,
        28,
        lead=4,
        natural=True,
        weather="clearing",
        poses=(("split", 11), ("rejoin", 23)),
    ),
    "crow": FlockTake(
        691, 72, cue="great", at=-14.4, poses=(("gather", 16), ("bill", 24))
    ),
    "waterfall": FlockTake(
        383600,
        152,
        natural=True,
        weather="clearing",
        poses=(
            ("gap", 65),
            ("spray", 82),
            ("lift", 108),
            ("perch", 135),
            ("departure", 144),
        ),
    ),
    "overlook": FlockTake(
        165900,
        172,
        natural=True,
        poses=(("moon", 54), ("bank", 75), ("glide", 113), ("mist", 143)),
    ),
    "climb": FlockTake(
        165540,
        228,
        natural=True,
        poses=(("cloud", 64), ("summit", 93), ("high", 165)),
    ),
    "squall": FlockTake(
        91280,
        150,
        seed=11322,
        natural=True,
        poses=(("rain", 20), ("wing", 48), ("disc", 132)),
    ),
    "clearing": FlockTake(
        383600,
        1200,
        natural=True,
        weather="clearing",
        poses=(("approach", 631), ("arch", 638), ("tail", 645)),
    ),
    "evening": FlockTake(165900, 1200),
    "open": FlockTake(165900, 1200, natural=True),
}


BANK = Shot("uhd", "gathering", 590, 38)
OPENING = Shot("opening", "encounter", 691, 0)
SIZES = {
    "hd": (1920, 1080),
    "qhd": (2560, 1440),
    "ultrawide": (3440, 1440),
    "uhd": UHD,
    "5k": (5120, 2880),
    "super": (5120, 1440),
    "wide": (6144, 2560),
    "double": (7680, 2160),
    "8k": (7680, 4320),
}
PANELS = {
    "dual": ((7680, 2160), PAIR),
    "bezel": ((7744, 2160), (PAIR[0], (3904, 0, 3840, 2160))),
    "triple": ((11520, 2160), (*PAIR, (7680, 0, 3840, 2160))),
    "mixed": ((5336, 2560), ((0, 200, 3840, 2160), (3896, 0, 1440, 2560))),
    "stacked": ((3840, 4320), (PAIR[0], (0, 2160, 3840, 2160))),
}
SHOTS = [
    OPENING,
    Shot("near", "encounter", 691, 31),
    Shot("great", "great", 691, 7),
    Shot("gaze", "awakening", 1083, 19),
    Shot("eclipse", "eclipse", 7632, 7),
    Shot("passage", "passage", 691, 5),
    Shot("landing", "landing", 1275, 19),
    Shot("canopy", "treeline", 1186, 21),
    Shot("narrows", "narrows", 1040, 113),
    Shot("falls", "falls", 1080, 114),
    replace(BANK, name="shore", locked=True),
    replace(BANK, name="gentle", gentle=True, at=39),
    replace(BANK, name="single", samples=1),
    *(replace(BANK, name=k, size=v) for k, v in SIZES.items()),
    *(replace(BANK, name=k, size=v, panels=p) for k, (v, p) in PANELS.items()),
]


def series(suite):
    if suite == "smoke":
        return [
            replace(s, frames=30, warmup=10)
            for s in (BANK, next(s for s in SHOTS if s.name == "dual"))
        ]
    if suite == "matrix":
        return SHOTS
    if suite == "power":
        return [
            replace(
                BANK,
                name=name,
                at=10,
                fps=fps,
                gentle=gentle,
                warmup=60 * fps,
                frames=60 * fps,
                paced=True,
            )
            for name, fps, gentle in [
                ("bank-60", 60, False),
                ("bank-30", 30, False),
                ("gentle-30", 30, True),
            ]
        ]
    if suite == "sustained":
        return [
            replace(
                OPENING, name=f"take-{i + 1}", paced=True, warmup=3600, frames=18000
            )
            for i in range(3)
        ]
    if suite == "reflections":
        return [
            replace(
                OPENING,
                name="reflections",
                at=640,
                paced=True,
                warmup=120,
                frames=1800,
            )
        ]
    if suite == "thermal":
        return [replace(OPENING, name="thermal", paced=True, warmup=3600, frames=72000)]
    raise ValueError(suite)
