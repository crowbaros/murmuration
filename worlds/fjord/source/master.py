import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCENE = ROOT / "The Fjord.blend"
FPS = 60
LENGTH = 2304
SPAN = 144
SAMPLES = 64
COLOR = [
    "-colorspace",
    "bt709",
    "-color_primaries",
    "bt709",
    "-color_trc",
    "iec61966-2-1",
]
COMMON = [
    "-an",
    "-map_metadata",
    "-1",
    "-g",
    "72",
    "-movie_timescale",
    "60000",
    "-video_track_timescale",
    "60000",
    *COLOR,
]
SCALE = "out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int+spline"
WIDE = [
    "-c:v",
    "hevc_nvenc",
    "-profile:v",
    "main10",
    "-preset",
    "p7",
    "-tune",
    "hq",
    "-rc",
    "constqp",
    "-qp",
    "10",
    "-rc-lookahead",
    "20",
    "-bf",
    "3",
    "-b_ref_mode",
    "middle",
    "-tag:v",
    "hvc1",
]
STANDARD = [
    "-c:v",
    "libx264",
    "-threads",
    "12",
    "-preset",
    "slow",
    "-crf",
    "10",
    "-pix_fmt",
    "yuv420p",
]
BLENDER = [
    "blender",
    "-b",
    "--factory-startup",
    "--disable-autoexec",
    "--python-exit-code",
    "1",
]
VIDEO = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-y"]
TAKES = {
    "wide": ("fjord-dual-4k", 7680, "hevc", "yuv420p10le"),
    "centre": ("fjord-4k", 3840, "h264", "yuv420p"),
}


def run(*args):
    subprocess.run(args, cwd=ROOT, check=True)


def validate(path, kind, length):
    _, width, codec, pix = TAKES[kind]
    result = subprocess.check_output(
        ["ffprobe", "-v", "error", "-of", "json", "-show_streams", path]
    )
    streams = json.loads(result)["streams"]
    if len(streams) != 1:
        raise ValueError(path)
    s = streams[0]
    want = {
        "width": width,
        "height": 2160,
        "codec_name": codec,
        "pix_fmt": pix,
        "avg_frame_rate": "60/1",
        "nb_frames": str(length),
        "color_range": "tv",
        "color_space": "bt709",
        "color_transfer": "iec61966-2-1",
        "color_primaries": "bt709",
    }
    for field, value in want.items():
        if s.get(field) != value:
            raise ValueError(f"{path} {field} {s.get(field)} expected {value}")
    if abs(float(s["duration"]) - length / FPS) > 0.00001:
        raise ValueError(path)


def parts(stage, start):
    return {k: stage / f"{k}-{start:04d}.mp4" for k in TAKES}


def encode(stage, start, count):
    filtering = f"[0:v]split[pan][main];[pan]scale={SCALE},format=p010le[wide];[main]crop=3840:2160:1920:0,scale={SCALE},format=yuv420p[centre]"
    clips = parts(stage, start)
    temp = {k: path.with_suffix(".part.mp4") for k, path in clips.items()}
    run(
        *VIDEO,
        "-filter_complex_threads",
        "4",
        "-threads",
        "3",
        "-framerate",
        "60",
        "-start_number",
        str(start),
        "-i",
        stage / "%05d.png",
        "-filter_complex",
        filtering,
        "-map",
        "[wide]",
        "-frames:v",
        str(count),
        *COMMON,
        *WIDE,
        temp["wide"],
        "-map",
        "[centre]",
        "-frames:v",
        str(count),
        *COMMON,
        *STANDARD,
        temp["centre"],
    )
    for k, path in temp.items():
        validate(path, k, count)
        run(*VIDEO, "-threads", "6", "-i", path, "-f", "null", "-")
    for k, path in temp.items():
        path.replace(clips[k])


def section(stage, start):
    clips = parts(stage, start)
    if all(p.is_file() for p in clips.values()):
        for k, path in clips.items():
            validate(path, k, SPAN)
        return
    end = start + SPAN
    print(
        f"Cycle {start // SPAN + 1} of {LENGTH // SPAN}     {start / FPS:.1f}–{end / FPS:.1f}s",
        flush=True,
    )
    if shutil.disk_usage(stage).free < 19 * 1024**3:
        raise OSError("Allow 19 GiB free on the render volume to continue")
    run(
        *BLENDER,
        stage / SCENE.name,
        "--python",
        "source/render.py",
        "--",
        stage,
        "--first",
        str(start),
        "--stop",
        str(end),
        "--samples",
        str(SAMPLES),
        "--depth",
        "16",
        "--width",
        "7680",
        "--height",
        "2160",
        "--resume",
    )
    encode(stage, start, SPAN)
    for i in range(start, end):
        (stage / f"{i:05d}.png").unlink()
    print(f"Checked section {start // SPAN + 1}", flush=True)


def assemble(stage, starts):
    for k, (name, *_) in TAKES.items():
        listing = stage / f"{k}.ffconcat"
        listing.write_text(
            "ffconcat version 1.0\n"
            + "".join(f"file {parts(stage, i)[k].name}\n" for i in starts)
        )
        temp = stage / f"{name}.mp4"
        tag = ["-tag:v", "hvc1"] if k == "wide" else []
        run(
            *VIDEO,
            "-f",
            "concat",
            "-i",
            listing,
            "-c",
            "copy",
            *tag,
            "-movie_timescale",
            "60000",
            "-video_track_timescale",
            "60000",
            "-movflags",
            "+faststart",
            "-map_metadata",
            "-1",
            "-metadata",
            "title=Murmuration · The Fjord · One Beat",
            temp,
        )
        validate(temp, k, len(starts) * SPAN)
        temp.replace(ROOT / temp.name)


def cache():
    h = hashlib.sha256()
    for f in [Path(__file__), ROOT / "source/render.py", SCENE]:
        with f.open("rb") as src:
            for block in iter(lambda: src.read(1 << 20), b""):
                h.update(block)
    stage = ROOT / "drafts" / ("shore-" + h.hexdigest()[:16])
    stage.mkdir(parents=True, exist_ok=True)
    snapshot = stage / SCENE.name
    if not snapshot.exists():
        temp = snapshot.with_suffix(".part.blend")
        shutil.copyfile(SCENE, temp)
        temp.replace(snapshot)
    return stage


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--section", type=int, choices=range(LENGTH // SPAN))
    p.add_argument("--encode-test", action="store_true")
    a = p.parse_args()
    if a.encode_test:
        test = ROOT / "drafts" / "encode-test"
        test.mkdir(exist_ok=True)
        for i, name in enumerate(
            ["blue-hour-32x9", "first-turn", "great-crow-32x9", "witness-32x9"] * 2
        ):
            link = test / f"{i:05d}.png"
            if not link.exists():
                link.symlink_to(ROOT / "frames" / (name + ".png"))
        encode(test, 0, 8)
        return
    stage = cache()
    if a.section is not None:
        section(stage, a.section * SPAN)
        return
    starts = list(range(0, LENGTH, SPAN))
    for i in [7, 8, 14, 11, 12, 0, 1, 2, 3, 4, 5, 6, 9, 10, 13, 15]:
        section(stage, i * SPAN)
    assemble(stage, starts)


if __name__ == "__main__":
    main()
