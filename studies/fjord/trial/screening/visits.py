import argparse
import json
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

import unreal_player
from builds import sha, unreal_build
from measure import wayland

from . import capture
from .shots import RATE


@dataclass(frozen=True)
class Visit:
    name: str
    title: str
    moment: int
    seconds: int
    marks: tuple[tuple[str, int], ...]
    exposures: int
    shutter: int
    layout: str = ""

    def shot(self, fixed):
        return {
            "cue": "",
            "moment": self.moment,
            "at": 0,
            "width": 3840,
            "height": 1600,
            "frames": self.seconds * RATE,
            "fps": RATE,
            "locked": fixed,
            "seed": 9801,
            "exposures": self.exposures,
            "shutter": self.shutter,
        }

    def stem(self, engine, fixed):
        return f"{engine}-{self.name}" + ("-shore" if fixed else "")

    def pictures(self, fixed):
        for label, frame in self.marks:
            shot = self.shot(fixed)
            yield (
                f"{self.stem('unreal', fixed)}-{frame}",
                label,
                dict(shot, at=frame / RATE, frames=1),
            )


VISITS = (
    Visit(
        "current",
        "Against the Current",
        387108,
        72,
        (
            ("First light", 0),
            ("Lift", 1080),
            ("The Great Crow", 1466),
            ("The Witness", 2415),
            ("Clear water", 3360),
        ),
        7,
        54,
    ),
    Visit(
        "pines",
        "Into the Pines",
        358914,
        204,
        (
            ("Mist", 0),
            ("Profile", 1020),
            ("The Awakening", 1331),
            ("Scatter", 2820),
            ("The headland", 7740),
        ),
        7,
        84,
    ),
)


def pictures(args, env, requests):
    folder = args.output / "stills"
    folder.mkdir(exist_ok=True)
    record = {"pack": sha(args.pack), **unreal_build(args.unreal), "shots": requests}
    manifest = folder / "frames.json"
    if manifest.is_file():
        stored = json.loads(manifest.read_text())
        if {k: stored.get(k) for k in record} != record:
            raise ValueError("Recorded frames belong to a different visit or build")
        for name in requests:
            if sha(folder / f"{name}.png") != stored["sha256"][name]:
                raise ValueError(f"Recorded picture has changed at {name}")
        return
    log = args.output / "logs/stills.log"
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        root = Path(tmp)
        job = root / "stills.json"
        files = {k: root / f"{k}.png" for k in requests}
        job.write_text(
            json.dumps([dict(shot, png=str(files[k])) for k, shot in requests.items()])
        )
        with log.open("w") as output:
            subprocess.run(
                unreal_player.capture(args.unreal, args.pack, job),
                stdout=output,
                stderr=output,
                check=True,
                env=unreal_player.environment(env),
                timeout=300,
            )
        unreal_player.verify(log.read_text(), record["pack"], [1] * len(requests))
        for name, path in files.items():
            shot = requests[name]
            with Image.open(path) as frame:
                if frame.size != (shot["width"], shot["height"]):
                    raise ValueError(f"Wrong size at {name}")
                frame.verify()
        record["sha256"] = {name: sha(p) for name, p in files.items()}
        for path in files.values():
            path.replace(folder / path.name)
        manifest.write_text(json.dumps(record, indent=2) + "\n")


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("output", type=Path)
    cli.add_argument("--unreal", type=Path, required=True)
    cli.add_argument("--pack", type=Path, required=True)
    cli.add_argument("--codec", choices=["libx264", "h264_nvenc"], default="libx264")
    cli.add_argument("--stills-only", action="store_true")
    cli.add_argument("--scratch", type=Path, default=Path("/dev/shm"))
    args = cli.parse_args()
    args.engine = "unreal"
    args.output = args.output.resolve()
    args.unreal = args.unreal.resolve(strict=True)
    args.pack = args.pack.resolve(strict=True)
    for directory in ("films", "logs"):
        (args.output / directory).mkdir(parents=True, exist_ok=True)
    with (
        tempfile.TemporaryDirectory() as tmp,
        wayland.desktop(Path(tmp), args.output / "logs") as env,
    ):
        jobs = {
            name: shot
            for visit in VISITS
            for fixed in (False, True)
            for name, _, shot in visit.pictures(fixed)
        }
        pictures(args, env, jobs)
        print("Verified", len(jobs), "stills", flush=True)
        if not args.stills_only:
            for visit in VISITS:
                for fixed in (False, True):
                    capture.record(args, visit, fixed, env)


if __name__ == "__main__":
    main()
