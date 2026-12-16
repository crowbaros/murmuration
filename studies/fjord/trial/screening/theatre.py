import json
import os
from pathlib import Path
from urllib.parse import quote

from PIL import Image

from builds import sha

from . import capture
from .visits import RATE, VISITS

CAPTIONS = {
    "current": (
        "An immense crow reaches for the ridge on the right. Watch the gap below its bill. One bird flies the other way.",
        "The camera stays on shore. Wait for the single flash of cyan above the pale gap between the mountains.",
    ),
    "pines": (
        "The flock looks back across the water. When it scatters, stay with the light as the dark treetops rise.",
        "From shore, the face hangs against a break in the clouds. As it fades, look for the loose line of stragglers over the far ridge.",
    ),
}


def page(output, template, name, data, *, related=(), **flags):
    source = Path(__file__).with_name(template).read_text()
    options = dict(live=(output / "The Fjord.html").is_file(), **flags)
    links = [
        f'<a href="{quote(filename)}">{label}</a>'
        for filename, label in (
            *related,
            ("README.md", "Guide"),
            ("CREDITS.txt", "Credits"),
        )
        if (output / filename).is_file()
    ]
    source = source.replace("__LINKS__", " · ".join(links))
    for key, value in (("__VIEWS__", data), ("__OPTIONS__", options)):
        if source.count(key) != 1:
            raise ValueError(f"Expected one {key} in {template}")
        source = source.replace(
            key, json.dumps(value, ensure_ascii=False).replace("<", r"\u003c")
        )
    (output / name).write_text(source)


def stills(folder, record, visit, locked):
    images = []
    for key, label, shot in visit.pictures(locked):
        png = folder / (key + ".png")
        if record["shots"][key] != shot or record["sha256"][key] != sha(png):
            raise ValueError(f"Still or exposure changed at {key}")
        thumb = png.with_suffix(".webp")
        with Image.open(png) as image:
            if image.size != (shot["width"], shot["height"]):
                raise ValueError(f"Wrong dimensions at {key}")
            image.convert("RGB").resize((960, 400), Image.Resampling.LANCZOS).save(
                thumb, quality=90, method=6
            )
        images.append(
            {
                "name": label,
                "frame": round(shot["at"] * RATE),
                "thumb": thumb.name,
                "path": png.name,
            }
        )
    return images


def programme(output, pack, marks, subfolder=""):
    pictures = output / "stills" / subfolder
    record = json.loads((pictures / "frames.json").read_text())
    if record["pack"] != pack:
        raise ValueError("The films and native views need the same scene pack")
    identity = {k: record[k] for k in ("pack", "executable", "project", "bridge")}
    films = {}
    for visit in VISITS:
        views = []
        for locked in (False, True):
            shot = visit.shot(locked)
            video = (
                output / "films" / subfolder / (visit.stem("unreal", locked) + ".mp4")
            )
            expected = dict(**identity, engine="unreal", shot=shot)
            if not capture.finished(video, expected):
                raise ValueError(f"Missing film at {video.stem}")
            capture.verify(video, (shot["width"], shot["height"]), shot["frames"])
            frames = stills(pictures, record, visit, locked)
            for frame in frames:
                for key in ("thumb", "path"):
                    frame[key] = (pictures / frame[key]).relative_to(output).as_posix()
            views.append(
                {
                    "movie": video.relative_to(output).as_posix(),
                    "stills": frames,
                    "caption": CAPTIONS[visit.name][locked],
                }
            )
        films[visit.name] = {
            "title": visit.title,
            "seconds": visit.seconds,
            "moment": visit.moment,
            "views": views,
            "layouts": [
                [v["frame"], key]
                for key, v in marks.items()
                if v["movie"] == visit.name
            ],
        }
    return films


def theatre(output, builds, marks, subfolder=""):
    data = programme(output, builds["pack"], marks, subfolder)
    players = [output / v.title for v in VISITS]
    commands = all(f.is_file() and os.access(f, os.X_OK) for f in players)
    if commands and sha(output / "Fjord.pack") != builds["pack"]:
        raise ValueError("The local players use another pack")
    page(output, "theatre.html", "Two flights.html", data, commands=commands)
