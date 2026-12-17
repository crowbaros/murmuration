import argparse
import base64
import io
import json
import os
import re
import subprocess
from pathlib import Path

from PIL import Image, ImageOps

from crossing import BEGIN, COUNT, CROP
from measure import sha
from walls import CASES

from . import clock, pacing
from .capture import verify
from .shots import (
    DISPLAYS,
    FOLLOW,
    FOLLOW_STILLS,
    LIBRARY,
    MOONLIT_STILL,
    PLATES,
    RATE,
    renderers,
    selected,
)

HERE = Path(__file__).resolve().parent
POSTER_TIMES = {
    "crossing": BEGIN + 0.96,
    "watch": 840,
    "wide-pass": 34.3,
    "moonlit": 812,
    "gaze": 14,
    "catchlight": 12,
    "mixed-bank": 40,
}


def element(name):
    return (HERE / ("guide." + name)).read_text()


def preview(image):
    buffer = io.BytesIO()
    image.save(buffer, "WEBP", quality=90, method=4)
    return "data:image/webp;base64," + base64.b64encode(buffer.getvalue()).decode(
        "ascii"
    )


def photo(image):
    image = image.convert("RGB")
    image.thumbnail((1960, 1320), Image.Resampling.LANCZOS)
    thumb = ImageOps.fit(image, (384, 216), method=Image.Resampling.LANCZOS)
    return [preview(thumb), preview(image)]


def frame_at(movie, index):
    second, offset = divmod(index, RATE)
    scale = "scale=iw:ih:in_color_matrix=bt709:out_range=full:flags=lanczos+accurate_rnd+full_chroma_int"
    raw = subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-ss",
            str(second),
            "-i",
            movie,
            "-frames:v",
            "1",
            "-vf",
            f"select='eq(n,{offset})',{scale},format=rgb24",
            "-c:v",
            "png",
            "-f",
            "image2pipe",
            "pipe:1",
        ],
        timeout=45,
    )
    with Image.open(io.BytesIO(raw)) as image:
        return image.convert("RGB")


def poster(movie, second):
    return photo(frame_at(movie, round(second * RATE)))


def check_turn(turn):
    first, last = turn["begin"], turn["end"]
    width = turn["width"]
    if not (0 <= first <= turn["peak"] <= last and 0 < width <= 3840):
        raise ValueError("Invalid eye study")
    for path in (turn["moving"], turn["fixed"]):
        if len(path) != (last - first + 1) * 2:
            raise ValueError("Incomplete camera path")
        for x, y in zip(path[::2], path[1::2], strict=True):
            if not (
                0 <= x <= 10 * (3840 - width)
                and 0 <= y <= 10 * (2160 - width * 9 // 16)
            ):
                raise ValueError("Crop outside original picture")


def media(root, film, variant, fixed, digests):
    filename = "films/" + film.stem(variant, fixed) + ".mp4"
    engine = "native" if film.layout else variant
    movie = root / filename
    metadata = json.loads(movie.with_suffix(".json").read_text())
    shot = film.shot(fixed, variant)
    size = (shot["width"], shot["height"])
    if metadata["shot"] != shot or metadata["engine"] != engine:
        raise ValueError("Unexpected flight in " + filename)
    if metadata["bytes"] != movie.stat().st_size or sha(movie) != metadata["sha256"]:
        raise ValueError("Film differs from its recording in " + filename)
    digests.add(metadata["pack"])
    verify(movie, size, film.frames)
    return {"src": filename, "height": shot["height"]}


def crossing_frames(root, film, digests):
    data = json.loads((root / "crossing/crossing.json").read_text())
    if (
        data["pack"] not in digests
        or data["begin"] != BEGIN
        or data["fps"] != RATE
        or data["crop"] != list(CROP)
    ):
        raise ValueError("The crossing belongs to a different shot")
    offset = round((BEGIN - film.start) * RATE)
    marks = []
    for view in ("moving", "shore"):
        index = data[view]["crossing"]
        if (
            not isinstance(index, int)
            or not 0 <= index < COUNT
            or not 0 <= offset + index < film.frames
            or data[view]["time"] != BEGIN + index / RATE
        ):
            raise ValueError("Unexpected crossing time for " + view)
        marks.append(offset + index)
    return marks


def reels(root, include, art, digests):
    eyes = json.loads((root / "eyes.json").read_text())
    for film in selected(root, include):
        versions = {}
        for name in film.windows or renderers(root, film):
            versions[name] = {
                "moving": media(root, film, name, False, digests),
                "fixed": media(root, film, name, True, digests),
            }
        if len(digests) != 1:
            raise ValueError("Different scene packs in the film set")
        if film.name == "encounter" and (root / "films/cycles.mp4").exists():
            verify(root / "films/cycles.mp4", (3840, 2160), film.frames)
            versions["cycles"] = {"moving": {"src": "films/cycles.mp4", "height": 2160}}
        for label, at in (*film.marks, *film.shore_marks):
            if not film.start <= at < film.start + film.frames / RATE:
                raise ValueError("Marker outside film at " + label)
        row = {
            "id": film.name,
            "cue": film.cue,
            "title": film.title,
            "caption": film.caption,
            "moment": film.moment,
            "at": film.start,
            "frames": film.frames,
            "thumb": film.poster,
            "marks": film.marks,
            "versions": versions,
        }
        if film.layout:
            row["windows"] = film.windows
            row["layout"] = film.layout
        if film in FOLLOW:
            row["lens"] = next(other.name for other in FOLLOW if other != film)
        if film.name in POSTER_TIMES:
            at = round(POSTER_TIMES[film.name] - film.start, 6)
            art[film.poster] = poster(root / versions["native"]["moving"]["src"], at)
        if film.shore_marks:
            row["shoreMarks"] = film.shore_marks
        if film.name in ("crossing", "wide-pass"):
            row["centre"] = crossing_frames(root, film, digests)
            if film.name == "crossing":
                shot = film.shot(False)
                row["wall"] = shot["crop"] + shot["canvas"]
        if film.name in eyes:
            check_turn(eyes[film.name])
            row["turn"] = eyes[film.name]
        yield row


def images(root, files, key, size, art):
    for filename in files.values():
        with Image.open(root / filename) as picture:
            if picture.size != tuple(size):
                raise ValueError("Unexpected image size for " + filename)
            if key not in art:
                art[key] = photo(picture)
            else:
                picture.verify()


def stills(root, art):
    plates = [*PLATES]
    for group in ([MOONLIT_STILL], FOLLOW_STILLS):
        if any(
            path for p in group for path in (root / "stills").glob(f"{p.name}-*.png")
        ):
            plates.extend(group)
    for plate in plates:
        files = {name: f"stills/{plate.name}-{name}.png" for name in renderers(root)}
        cycles = f"stills/{plate.name}-cycles.png"
        if (root / cycles).exists():
            files["cycles"] = cycles
        size = [3840, 2160]
        images(root, files, plate.name, size, art)
        yield {
            "id": plate.name,
            "title": plate.title,
            "cue": plate.cue,
            "moment": plate.moment,
            "at": plate.at,
            "thumb": plate.name,
            "images": files,
            "size": size,
            "focus": [plate.x, plate.y],
        }


def walls(root, art):
    metadata = json.loads((root / "walls/results.json").read_text())
    moments = {
        "great": 691,
        "awakening": 1083,
        "passage": 691,
        "gathering": 590,
        "encounter": 691,
        "crosswind": 1200,
        "alongside": 1150,
    }
    for name, title in DISPLAYS:
        row = metadata[name]
        (width, height), rects, cue, at = CASES[name]
        panels = ",".join(f"{w}x{h}+{x}+{y}" for x, y, w, h in rects)
        if (row["size"], row["panels"], row["cue"], row["at"]) != (
            f"{width}x{height}",
            panels,
            cue,
            at,
        ):
            raise ValueError("Wrong view settings for " + name)
        seams = []
        for x, y, w, h in rects:
            if x > 0:
                seams.append([x / width, (y + h / 2) / height])
            if y > 0:
                seams.append([(x + w / 2) / width, y / height])
        if name == "eight":
            seams = [[0.5, 0.5], [0.5, 0.25], [0.5, 0.75]]
        if name == "landscape-portrait":
            seams = [[3840 / width, 0.5], [3896 / width, 0.5]]
        files = {
            "whole": "walls/" + name + "-whole.png",
            "tiled": "walls/" + name + ".png",
        }
        thumb = "wall-" + name
        size = [width, height]
        images(root, files, thumb, size, art)
        yield {
            "id": name,
            "title": title,
            "cue": cue,
            "moment": moments[cue],
            "at": at,
            "thumb": thumb,
            "images": files,
            "size": size,
            "seams": seams,
            "edge": row["edge"],
            "views": len(rects),
            "rects": rects,
        }


def has_player(root, digest):
    pack = root / "Fjord.pack"
    if not pack.is_file() or not all(
        f.is_file() and os.access(f, os.X_OK) for f in (root / "Watch", root / "fjord")
    ):
        return False
    if sha(pack) != digest:
        raise ValueError("Native player and films use different scene packs")
    return True


def companions(root, folder, digest):
    home, other = root.resolve(), folder.resolve()
    if (
        home.parent != other.parent
        or home == other
        or not re.fullmatch(r"[a-zA-Z0-9_-]+", other.name)
    ):
        raise ValueError("Use an adjacent launcher folder with a simple name")
    if sha(other / ".players/Fjord.pack") != digest:
        raise ValueError("Launchers and screening require the same pack")
    result = {}
    for name in ("Godot", "Unreal"):
        file = other / name
        if file.is_file() and os.access(file, os.X_OK):
            result[name] = f"../{other.name}/{name}"
    if not result:
        raise ValueError("Expected a Godot or Unreal launcher")
    return result


def build(root, include, playback=None, players=None, *, repeats=()):
    if repeats and playback is None:
        raise ValueError("Supply the first playback trial before adding repeats")
    art = {}
    digests = set()
    catalog = {
        "film": list(reels(root, include, art, digests)),
        "plate": list(stills(root, art)),
        "wall": list(walls(root, art)),
    }
    (digest,) = digests
    if playback is not None:
        pacing.attach(catalog["film"], playback, digest, repeats=repeats)
    catalog["player"] = has_player(root, digest)
    if players is not None:
        if not catalog["player"]:
            raise ValueError("Include the native Watch launcher before adding players")
        catalog["launchers"] = companions(root, players, digest)
    if (root / "clock").is_dir():
        catalog["clock"] = clock.load(root, digest)
    if not (root / "The Fjord.html").is_file():
        raise FileNotFoundError("The Fjord.html")
    links = [
        ("RESTART.md", "Native player"),
        ("evidence/README.md", "Trial results"),
        ("CREDITS.txt", "Credits"),
        ("SHA256SUMS.txt", "Checksums"),
    ]
    template = (
        element("html")
        .replace("@@STYLE@@", element("css"))
        .replace("@@SCRIPT@@", element("js"))
        .replace(
            "@@LINKS@@",
            "".join(
                f'<a href="{name}" target="_blank" rel="noopener">{label}</a>'
                for name, label in links
                if (root / name).is_file()
            ),
        )
    )
    content = json.dumps(
        {**catalog, "art": art}, ensure_ascii=False, separators=(",", ":")
    ).replace("</", "<\\/")
    page = template.replace("@@CATALOG@@", content)
    dest = root / "Murmuration.html"
    dest.write_text(page)
    (root / "catalog.json").write_text(
        json.dumps(catalog, indent=2, ensure_ascii=False) + "\n"
    )
    print(
        "Films, stills, displays",
        *[len(catalog[group]) for group in ("film", "plate", "wall")],
        "bytes",
        dest.stat().st_size,
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("output", type=Path)
    cli.add_argument("--films", nargs="+", choices=[m.name for m in LIBRARY])
    cli.add_argument(
        "--playback", type=Path, help="4K60 Wayland playback trial directory"
    )
    cli.add_argument(
        "--repeat-playback",
        type=Path,
        action="append",
        default=[],
        help="Another visit with the same players, pack and camera cues",
    )
    cli.add_argument("--players", type=Path, help="Adjacent local launcher directory")
    args = cli.parse_args()
    build(
        args.output,
        args.films,
        args.playback,
        args.players,
        repeats=args.repeat_playback,
    )
