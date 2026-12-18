import argparse
import json
import subprocess
import tempfile
from contextlib import nullcontext
from dataclasses import dataclass
from pathlib import Path

from builds import player_builds, sha
from measure import wayland

from . import audit, capture, theatre, witness

PLAYERS = {"native": "Native", "godot": "Godot", "unreal": "Unreal"}
EVENING = witness.answer()
RATE = EVENING.rate
CENTRE = witness.EVENING_LEAD


@dataclass(frozen=True)
class Visit:
    name: str
    title: str
    caption: str
    marks: tuple[tuple[int, str], ...]
    layout = ""

    @property
    def frame(self):
        return witness.EVENING_CENTRES[self.name]

    def stem(self, engine, fixed):
        return f"evening-{self.name}-{engine}" + ("-shore" if fixed else "")

    def shot(self, fixed):
        view = EVENING.cameras[int(fixed)]
        return {
            "cue": view.cue,
            "moment": EVENING.moment,
            "at": EVENING.start + (self.frame - CENTRE) / RATE,
            "width": EVENING.size[0],
            "height": EVENING.size[1],
            "seed": 9801,
            "locked": fixed,
            "fps": RATE,
            "frames": 2 * CENTRE,
        }


VISITS = (
    Visit(
        "arrival",
        "The Witness",
        "The toes reach for the rock. Watch the light under the brow as the head turns.",
        (
            (0, "Approach"),
            (226, "Touchdown"),
            (CENTRE, "The look"),
            (1263, "Lift off"),
            (1410, "Flight"),
        ),
    ),
    Visit(
        "answer",
        "The Answer",
        "Find the same line above the eyes in the flock. Both glints go out together.",
        (
            (0, "A cloud"),
            (531, "First eye"),
            (CENTRE, "The answer"),
            (801, "Blink"),
            (1344, "Release"),
        ),
    ),
    Visit(
        "still",
        "The Stillness",
        "Look for one cyan feather moving through the suspended flock.",
        (
            (0, "The bank"),
            (570, "The hush"),
            (CENTRE, "Alone"),
            (840, "First stir"),
            (1320, "Open air"),
        ),
    ),
    Visit(
        "breach",
        "The Leviathan",
        "Follow the first birds to fall away from the belly. Look back at the flukes.",
        witness.leviathan().cameras[0].marks,
    ),
)


def record(args):
    for folder in ("logs", "films"):
        (args.output / folder).mkdir(parents=True, exist_ok=True)
    with (
        tempfile.TemporaryDirectory() as tmp,
        wayland.desktop(Path(tmp), args.output / "logs")
        if args.engine != "native"
        else nullcontext() as env,
    ):
        for visit in VISITS:
            if args.visit and args.visit != visit.name:
                continue
            for view in EVENING.cameras:
                if not args.camera or view.key == args.camera:
                    capture.record(args, visit, view.fixed, env)


def identity(builds, engine):
    if engine == "unreal":
        return builds["unreal"]
    if engine == "godot":
        return {
            "executable": builds["godot"],
            "bridge": builds["bridge"],
            "project": builds["project"],
        }
    if engine == "native":
        return {"executable": builds["native"]}
    raise ValueError(f"Unknown player {engine}")


def check(reports):
    if len(reports) != len(PLAYERS) or any(
        row["identical"]
        or not 0 < row["max_gop_frames"] <= RATE
        or (i and not 0 <= row["peak_pair"] < 3)
        for i, row in enumerate(reports)
    ):
        raise ValueError("Check frame changes, keyframes and alignment between players")


def stills(root, movie, marks):
    select = "+".join(f"eq(n\\,{n})" for n, _ in marks)
    with tempfile.TemporaryDirectory(dir=root / "stills") as tmp:
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-xerror",
                "-threads",
                "4",
                "-i",
                movie,
                "-an",
                "-filter_threads",
                "2",
                "-vf",
                f"select={select},scale=in_color_matrix=bt709:out_range=full,format=rgb24",
                "-fps_mode",
                "passthrough",
                "-threads",
                "2",
                "-compression_level",
                "4",
                Path(tmp) / "%02d.png",
            ],
            check=True,
            timeout=480,
        )
        images = []
        for image, (n, label) in zip(
            sorted(Path(tmp).glob("*.png")), marks, strict=True
        ):
            dest = root / "stills" / f"{movie.stem}-{n}.png"
            digest = sha(image)
            if dest.exists() and sha(dest) != digest:
                raise ValueError(f"Different picture at {dest.name}")
            image.replace(dest)
            picture = witness.picture(root, movie.stem, n, label, digest, EVENING.size)
            images.append({**picture, "sha256": digest})
        return images


def angle(root, visit, view, builds, codec):
    shot = visit.shot(view.fixed)
    movies = []
    for engine in PLAYERS:
        movie = root / "films" / (visit.stem(engine, view.fixed) + ".mp4")
        expected = {
            "engine": engine,
            "pack": builds["pack"],
            "shot": shot,
            "codec": codec,
            **identity(builds, engine),
        }
        if codec == "h264_nvenc":
            expected.update(maxrate=capture.FILM_RATE, bufsize=capture.FILM_BUFFER)
        if not capture.finished(movie, expected):
            raise ValueError(f"Missing {movie.name}")
        capture.verify(movie, EVENING.size, shot["frames"])
        movies.append(movie)
    reports = audit.audit(movies, shot["frames"], size=witness.scaled(EVENING.size, 8))
    check(reports)
    takes = {}
    for engine, movie, report in zip(PLAYERS, movies, reports, strict=True):
        takes[engine] = {
            "movie": str(movie.relative_to(root)),
            "stills": stills(root, movie, visit.marks),
            "check": report,
        }
    return {
        "key": view.key,
        "name": view.label,
        "caption": visit.caption,
        "cue": view.cue,
        "locked": view.fixed,
        "samples": 1,
        "sampling": [],
        "later": [],
        "takes": takes,
    }


def gallery(args):
    root = args.output
    for name in ("stills", "thumbs"):
        (root / name).mkdir(exist_ok=True)
    builds = player_builds(args)
    data = {}
    for visit in VISITS:
        shot = visit.shot(False)
        data[visit.name] = {
            "title": visit.title,
            "moment": shot["moment"],
            "start": shot["at"],
            "size": EVENING.size,
            "frames": shot["frames"],
            "rate": RATE,
            "panels": [],
            "cameras": [
                angle(root, visit, view, builds, args.codec) for view in EVENING.cameras
            ],
        }
    report = {"builds": builds, "codec": args.codec, "visits": data}
    (root / "evening.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    )
    page(root, data)


def page(root, data):
    theatre.page(
        root,
        "witness.html",
        "One Evening.html",
        data,
        title="One Evening",
        players=PLAYERS,
        pairs=witness.paired_takes(root, "evening"),
        related=[
            ("The Answer.html", "The Answer"),
            ("The Leviathan.html", "The Leviathan"),
            ("evening.json", "Frame checks"),
        ],
    )


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("output", type=Path)
    cli.add_argument("--pack", type=Path, required=True)
    cli.add_argument("--binary", type=Path)
    cli.add_argument("--godot", type=Path)
    cli.add_argument("--unreal", type=Path)
    action = cli.add_mutually_exclusive_group(required=True)
    action.add_argument("--engine", choices=PLAYERS)
    action.add_argument("--assemble", action="store_true")
    cli.add_argument("--camera", choices=[v.key for v in EVENING.cameras])
    cli.add_argument("--visit", choices=[v.name for v in VISITS])
    cli.add_argument("--scratch", type=Path)
    cli.add_argument("--codec", choices=["libx264", "h264_nvenc"], default="libx264")
    args = cli.parse_args()
    args.output = args.output.resolve()
    args.pack = args.pack.resolve(strict=True)
    if args.assemble and (args.visit or args.camera):
        cli.error("Assembly requires every visit and camera")
    for engine in PLAYERS if args.assemble else [args.engine]:
        player = "binary" if engine == "native" else engine
        if not getattr(args, player):
            cli.error(f"Supply --{player} for {engine}")
        setattr(args, player, getattr(args, player).resolve(strict=True))
    if args.assemble:
        gallery(args)
    else:
        record(args)


if __name__ == "__main__":
    main()
