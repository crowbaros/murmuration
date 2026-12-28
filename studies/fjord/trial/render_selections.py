"""Record Ten flights, After rain or the full lighting comparison in a fresh folder."""

import argparse
import hashlib
import shutil
import subprocess
import tempfile
from pathlib import Path

from long_visit import FPS, SIZE, copy_chapters
from replay_pixels import recording
from selections import HERE, programme


def record(native, cut, seconds, movie, folder):
    """Take the PNG from the very same RGBA stream that feeds the film."""
    if not (0 <= cut.picture < seconds * FPS) or cut.first < 0:
        raise ValueError("Picture outside the recorded interval")
    name = cut.opening.name
    opening = cut.write_scene(native, folder / "scenes")
    still = folder / "pictures" / f"{name}.png"
    size = f"{SIZE[0]}x{SIZE[1]}"
    print(cut.times(), flush=True)
    # Keep the same range conversion and encoder settings as native/src/movie.rs.
    convert = (
        "scale=in_range=full:out_color_matrix=bt709:out_range=tv,format=yuv420p,"
        "setsar=1,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709"
    )
    # fmt: off
    source = [
        *native, "record", "--replay", opening, "--size", size,
        "--from-launch", "--at", str(cut.first / FPS),
        "--fps", str(FPS), "--frames", str(seconds * FPS),
    ]
    encoder = [
        "ffmpeg", "-nostdin", "-loglevel", "error", "-xerror", "-n",
        "-f", "rawvideo", "-pixel_format", "rgba", "-video_size", size,
        "-framerate", str(FPS), "-i", "pipe:0",
        "-map", "0:v:0", "-an", "-map_metadata", "-1",
        "-filter_threads", "2", "-vf", convert, "-c:v", "libx264",
        "-threads", "4", "-crf", "16", "-movflags", "+faststart", movie,
        "-map", "0:v:0", "-map_metadata", "-1", "-frames:v", "1",
        "-vf", rf"select=eq(n\,{cut.picture}),format=rgb24,setsar=1",
        "-fps_mode", "passthrough", "-threads", "1", "-update", "1", still,
    ]
    # fmt: on
    with recording(source) as frames:
        subprocess.run(encoder, stdin=frames, check=True)
    if not still.is_file() or not still.stat().st_size:
        raise ValueError(f"Missing picture for {name}")


def render_film(native, film, folder):
    movie = folder / f"{film.name}.mp4"
    if not film.chapters:
        record(native, film.cuts[0], film.seconds, movie, folder)
    else:
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            root = Path(tmp)
            parts = []
            for index, cut in enumerate(film.cuts):
                part = root / f"{index}.mp4"
                record(native, cut, film.seconds, part, folder)
                parts.append(f"file {part.name}\n")
            # Only generated basenames ever reach the concat parser.
            listing = root / "cuts.txt"
            listing.write_text("".join(parts))
            copy_chapters(listing, movie, film.chapters, concat=True)
    film.check(movie)


def digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def pins(folder, files):
    return "".join(
        f"{digest(path)}  {path.relative_to(folder)}\n"
        for path in sorted(files)
        if path.is_file()
    )


def render(player, pack, folder, *, light=False, weather=False):
    folder = folder.absolute()
    folder.mkdir(mode=0o700)
    try:
        native = [player.absolute(), "--pack", pack.absolute()]
        (folder / "scenes").mkdir()
        (folder / "pictures").mkdir()
        manifest = subprocess.check_output([*native, "inspect"], timeout=30)
        (folder / "Fjord.json").write_bytes(manifest)
        shutil.copyfile(HERE.parents[2] / "LICENSE", folder / "LICENSE")
        title, films = programme(light=light, weather=weather)
        credits = f"""The Fjord — {title}, Murmuration contributors
Original art under CC BY 4.0 where rights exist.
https://creativecommons.org/licenses/by/4.0/
https://github.com/crowbaros/murmuration
https://github.com/crowbaros/murmuration/blob/main/studies/fjord/FLIGHT.md#credits
See Fjord.json for sources and notices. OpenAI GPT-6.3-astra in Codex
directed the selections using existing Fjord assets. Offline Vulkan renders,
FFmpeg with libx264, silent 1920 × 1080 video at 30 frames per second.

Player SHA-256  {digest(player)}
Pack SHA-256    {digest(pack)}

Scene                              Start    Picture (minutes:seconds:frames)
"""
        for film in films:
            render_film(native, film, folder)
            for cut in film.cuts:
                credits += cut.times() + "\n"
        (folder / "Credits.txt").write_text(credits)
        (folder / "SHA256SUMS").write_text(pins(folder, folder.rglob("*")))
    except BaseException:
        shutil.rmtree(folder)
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("player", type=Path)
    parser.add_argument("pack", type=Path)
    parser.add_argument("output", type=Path, help="New folder outside Git")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--light", action="store_true", help="Eight 20-second films")
    group.add_argument(
        "--weather", action="store_true", help="Six visits in two cameras"
    )
    args = parser.parse_args()
    render(args.player, args.pack, args.output, light=args.light, weather=args.weather)
