"""Record one uncut, chaptered twenty-minute flight from a Studio scene."""

import argparse
import json
import subprocess
import tempfile
from fractions import Fraction
from pathlib import Path

from shots import FLOCK_TAKES

FPS = 30
SIZE = (1920, 1080)
# Only the chapter titles change between visits. Each film is one continuous take.
CHAPTERS = (
    (0, "The inlet", "The inlet"),
    (45, "The Passage", "Above the ridge"),
    (135, "Across the valley", "Across the valley"),
    (231, "The Feather", "Under the clouds"),
    (261, "The visitor", "The far shore"),
    (330, "The coast", "The coast"),
    (444, "The Stillness", "Over the water"),
    (548, "The distant bank", "The distant bank"),
    (668, "The Great Crow", "At the headland"),
    (801, "The Last Bird", "A second crossing"),
    (932, "A long glide", "A long glide"),
    (1020, "Open water", "Open water"),
    (1142, "The Inversion", "A low turn"),
)


def chapters(name):
    take = FLOCK_TAKES[name]
    starts = [t for t, _, _ in CHAPTERS]
    ends = starts[1:] + [take.seconds]
    return [
        (t, end, ordinary if take.natural else scheduled)
        for (t, scheduled, ordinary), end in zip(CHAPTERS, ends, strict=True)
    ]


def metadata(name):
    out = [";FFMETADATA1"]
    for start, end, title in chapters(name):
        out.extend(
            [
                "[CHAPTER]",
                "TIMEBASE=1/1",
                f"START={start}",
                f"END={end}",
                f"title={title}",
            ]
        )
    return "\n".join(out) + "\n"


def direction(name, locked):
    take = FLOCK_TAKES[name]
    return [
        "scene",
        *take.launch(),
        "--weather",
        "changing",
        *(["--locked"] if locked else []),
    ]


def verify(probe, name):
    """Require the whole film, with one video and no audio or subtitles."""
    streams = [s for s in probe["streams"] if s["codec_type"] != "data"]
    if len(streams) != 1 or streams[0]["codec_type"] != "video":
        raise ValueError("Expected a single silent picture track")
    video = streams[0]
    seconds = FLOCK_TAKES[name].seconds
    if (
        (video["width"], video["height"]) != SIZE
        or video["codec_name"] != "h264"
        or video.get("pix_fmt") != "yuv420p"
        or video.get("color_range") != "tv"
        or any(
            video.get(k) != "bt709"
            for k in ("color_space", "color_primaries", "color_transfer")
        )
        or video["avg_frame_rate"] != f"{FPS}/1"
        or int(video["nb_read_packets"]) != seconds * FPS
        or float(video["duration"]) != seconds
    ):
        raise ValueError("Incomplete flight or unexpected recording format")
    # A track can have the right duration and count with a repeated or
    # missing presentation time. H.264 packets arrive in decode order.
    step = Fraction(1, FPS) / Fraction(video["time_base"])
    pictures = [p for p in probe["packets"] if p["stream_index"] == video["index"]]
    if (
        step.denominator != 1
        or step <= 0
        or len(pictures) != seconds * FPS
        or any(p.get("duration") != step.numerator for p in pictures)
        or sorted(p.get("pts", -1) for p in pictures)
        != list(range(0, len(pictures) * step.numerator, step.numerator))
    ):
        raise ValueError("Expected one picture at every frame boundary")
    actual = [
        (float(c["start_time"]), float(c["end_time"]), c["tags"]["title"])
        for c in probe["chapters"]
    ]
    if actual != chapters(name):
        raise ValueError("Chapter times or titles changed")


def add_chapters(raw, film, name):
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-loglevel",
            "error",
            "-n",
            "-i",
            raw,
            "-f",
            "ffmetadata",
            "-i",
            "pipe:0",
            "-map",
            "0:v:0",
            "-an",
            "-c",
            "copy",
            "-map_metadata:g",
            "-1",
            "-map_chapters",
            "1",
            "-movflags",
            "+faststart",
            film,
        ],
        input=metadata(name).encode(),
        check=True,
    )
    verify_file(film, name)


def verify_file(film, name):
    probe = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-count_packets",
            "-show_entries",
            "packet=stream_index,pts,duration:stream:chapter:chapter_tags",
            "-of",
            "json",
            film,
        ]
    )
    verify(json.loads(probe), name)


def record(player, pack, folder, name, locked):
    stem = f"{name}-{'shore' if locked else 'moving'}"
    folder.mkdir(parents=True, exist_ok=True)
    movie = folder / f"{stem}.mp4"
    scene = folder / f"{stem}.json"
    if movie.exists() or scene.exists():
        raise FileExistsError("Choose a fresh destination for the flight")
    native = [player.resolve(), "--pack", pack.resolve()]
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        work = Path(tmp)
        opening = work / scene.name
        opening.write_bytes(
            subprocess.check_output([*native, *direction(name, locked)])
        )
        check = subprocess.check_output([*native, "scene", "--replay", opening])
        if check != opening.read_bytes():
            raise ValueError("The Studio scene did not survive replay")
        frames = FLOCK_TAKES[name].seconds * FPS
        raw = work / "flight.mp4"
        subprocess.run(
            [
                *native,
                "record",
                "--replay",
                opening,
                "--size",
                f"{SIZE[0]}x{SIZE[1]}",
                "--frames",
                str(frames),
                "--fps",
                str(FPS),
                "--stats",
                "--mp4",
                raw,
            ],
            check=True,
        )
        film = work / movie.name
        add_chapters(raw, film, name)
        # Both links stay on the same filesystem. Never replace another take.
        scene.hardlink_to(opening)
        try:
            movie.hardlink_to(film)
        except OSError:
            scene.unlink()
            raise
    print(f"{stem} · {frames} frames · {len(CHAPTERS)} chapters")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("player", type=Path)
    parser.add_argument("pack", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--take", choices=("evening", "open"), default="evening")
    parser.add_argument("--locked", action="store_true")
    args = parser.parse_args()
    record(args.player, args.pack, args.output, args.take, args.locked)
