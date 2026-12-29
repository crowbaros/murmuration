"""Reconstruct one second of held Wayland pictures, slowed down sixteen times."""

import csv
import json
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from separation import overlap

SECOND = 1_000_000_000
SLOW = 16


@dataclass(frozen=True)
class Hold:
    start: int  # Nanoseconds relative to the beginning of the excerpt.
    end: int
    left: float
    right: float

    @property
    def pts(self):
        # Round boundaries once. Summing rounded durations would accumulate drift.
        return (self.start * SLOW + 500) // 1000

    @property
    def duration(self):
        return (self.end * SLOW + 500) // 1000 - self.pts


def timeline(tracks, target):
    """Centre the edit on the measured pair, retaining even sub-frame holds."""
    intervals = []
    anchor = None
    for length, (a, left), (b, right) in overlap(*tracks):
        start = max(a, b)
        intervals.append(Hold(start, start + length, left, right))
        if (left, right) == tuple(target):
            anchor = start + length // 2
    if anchor is None:
        raise ValueError("The selected poses were never presented together")
    begin = anchor - SECOND // 2
    end = begin + SECOND
    if intervals[0].start > begin or intervals[-1].end < end:
        raise ValueError("Expected half a second on each side of the crossing")
    film = [
        Hold(max(0, h.start - begin), min(SECOND, h.end - begin), h.left, h.right)
        for h in intervals
        if h.start < end and h.end > begin
    ]
    if any(h.duration <= 0 for h in film):
        raise ValueError("A presentation is shorter than the movie clock can resolve")
    return film


def comparison(left, right):
    """Left time, actual pair of times, right time. Sixfold detail below."""
    import numpy as np

    held = np.hstack((left[:, :192], right[:, 192:]))
    views = (left, held, right)
    detail = np.hstack([view[90:126, 160:224] for view in views])
    return np.vstack((np.hstack(views), detail.repeat(6, 0).repeat(6, 1)))


def check_clock(probe, film):
    (video,) = probe["streams"]
    if (
        video["codec_type"] != "video"
        or video["codec_name"] != "h264"
        or (video["width"], video["height"]) != (1152, 432)
        or video["pix_fmt"] != "yuv420p"
        or video["time_base"] != "1/1000000"
        or video["color_range"] != "tv"
        or any(
            video[k] != "bt709"
            for k in ("color_primaries", "color_transfer", "color_space")
        )
    ):
        raise ValueError("Expected a silent 1152 × 432 BT.709 film")
    if [(p["pts"], p["duration"]) for p in probe["packets"]] != [
        (h.pts, h.duration) for h in film
    ]:
        raise ValueError("A hold was dropped or retimed")


def encode(path, film, strips):
    """Use one picture per change on either display, without interpolation."""
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        folder = Path(tmp)
        listing = folder / "frames.ffconcat"
        with listing.open("x") as out:
            out.write("ffconcat version 1.0\n")
            for i, hold in enumerate(film):
                image = comparison(strips[hold.left], strips[hold.right])
                (folder / f"{i}.ppm").write_bytes(
                    b"P6\n1152 432\n255\n" + image.tobytes()
                )
                out.write(f"file {i}.ppm\noption framerate 1000000\n")
                out.write(f"duration {hold.duration / 1e6:.6f}\n")
        # The concat demuxer needs -safe 0 for a per-image time base. Its
        # inputs are generated numeric basenames in this private directory.
        # MP4 infers durations from successive timestamps except for the last.
        last = (
            rf"setts=duration=if(eq(N\,{len(film) - 1})\,{film[-1].duration}\,DURATION)"
        )
        convert = (
            "scale=in_range=full:out_color_matrix=bt709:out_range=tv,format=yuv420p,"
            "setsar=1,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709"
        )
        # fmt: off
        command = [
            "ffmpeg", "-nostdin", "-v", "error", "-xerror", "-n",
            "-f", "concat", "-safe", "0", "-i", listing.name, "-map", "0:v:0",
            "-filter_threads", "2", "-vf", convert, "-enc_time_base", "1:1000000",
            "-fps_mode", "passthrough", "-c:v", "libx264", "-threads", "3",
            "-x264-params", "fps=30/1:force-cfr=0", "-crf", "12", "-bf", "0",
            "-video_track_timescale", "1000000", "-bsf:v", last,
            "-map_metadata", "-1", "-an", "-movflags", "+faststart", path.absolute(),
        ]
        # fmt: on
        subprocess.run(command, cwd=folder, check=True)
    probe = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "stream:packet=pts,duration",
            "-of",
            "json",
            path,
        ]
    )
    check_clock(json.loads(probe), film)


def write_table(path, film, points, middle):
    with path.open("x", newline="") as out:
        table = csv.writer(out, lineterminator="\n")
        table.writerow(
            [
                "frame",
                "start_ns",
                "duration_ns",
                "pts_us",
                "duration_us",
                "left_s",
                "left_x",
                "left_y",
                "right_s",
                "right_x",
                "right_y",
                "centre",
            ]
        )
        for i, h in enumerate(film):
            x, y = points[h.left]
            u, v = points[h.right]
            visible = (x < middle) + (u >= middle)
            table.writerow(
                [
                    i,
                    h.start,
                    h.end - h.start,
                    h.pts,
                    h.duration,
                    h.left,
                    x,
                    y,
                    h.right,
                    u,
                    v,
                    ("neither", "once", "both")[visible],
                ]
            )


def record(folder, windows, points, crossings, size, redraw):
    films = {
        name: timeline(tracks, crossings[name]["world_s"])
        for name, tracks in windows.items()
    }
    middle = size[0] // 2
    tops = {}
    requested = {}
    for name, film in films.items():
        y = round(sum(p[1] for p in crossings[name]["centres_px"]) / 2)
        tops[name] = min(max(y - 108, 0), size[1] - 216)
        for hold in film:
            for t in (hold.left, hold.right):
                requested[t] = tops[name]

    strips = {}
    worst = 0
    for t, (delta, pixels) in redraw(requested):
        if t in requested:
            top = requested[t]
            worst = max(worst, delta["peak"])
            strips[t] = pixels[top : top + 216, middle - 192 : middle + 192, :3].copy()
    if strips.keys() != requested.keys():
        raise ValueError("Missing pictures from the replay")

    summary = {}
    for name, film in films.items():
        encode(folder / f"{name}.mp4", film, strips)
        write_table(folder / f"{name}.csv", film, points, middle)
        summary[name] = {
            "frames": len(film),
            "crop_top": tops[name],
            "crossing_frame": next(
                i for i, h in enumerate(film) if h.start <= SECOND // 2 < h.end
            ),
        }
    return {
        "slowdown": SLOW,
        "poses": len(strips),
        "synchronous_strip_peak": worst,
        "directions": summary,
    }
