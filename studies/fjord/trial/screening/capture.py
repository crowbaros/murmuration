import argparse
import json
import os
import shutil
import subprocess
import tempfile
import time
from contextlib import contextmanager, nullcontext
from itertools import pairwise
from pathlib import Path

import unreal_player
from builds import GODOT, scene_hash, sha, unreal_build
from godot_batch import run_batch
from measure import godot_command, wayland

from .shots import FILMS, LIBRARY, RATE

SECTION = {"native": 120 * RATE, "godot": 4 * RATE}
FILM_RATE = "400M"
FILM_BUFFER = "600M"
PANORAMA_RATE = "300M"
MP4 = [
    "-movflags",
    "+faststart+write_colr",
    "-movie_timescale",
    str(1000 * RATE),
    "-map_metadata",
    "-1",
]


def verify(file, size, frames):
    result = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "stream=codec_name,start_time,duration,r_frame_rate,width,height,nb_frames,pix_fmt,color_range,color_primaries,color_transfer,color_space",
            "-of",
            "json",
            file,
        ],
        timeout=60,
    )
    (data,) = json.loads(result)["streams"]
    fields = {
        "width": size[0],
        "height": size[1],
        "nb_frames": str(frames),
        "r_frame_rate": "60/1",
        "color_primaries": "bt709",
        "color_space": "bt709",
        "color_transfer": "iec61966-2-1",
        "color_range": "tv",
        "pix_fmt": "yuv420p",
        "codec_name": "h264",
    }
    for key, val in fields.items():
        if data.get(key) != val:
            raise ValueError((key, data.get(key), val))
    if (
        float(data["start_time"]) != 0
        or abs(float(data["duration"]) - frames / 60) > 0.00001
    ):
        raise ValueError((file.name, data["duration"]))
    return data


def input_video(size, source):
    return [
        "ffmpeg",
        "-nostdin",
        "-n",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "rawvideo",
        "-pixel_format",
        "rgba",
        "-video_size",
        f"{size[0]}x{size[1]}",
        "-framerate",
        str(RATE),
        "-i",
        source,
    ]


def output_video(destination, codec):
    compression = (
        [
            "-preset",
            "p6",
            "-tune",
            "hq",
            "-rc",
            "vbr",
            "-cq",
            "16",
            "-b:v",
            "0",
            "-spatial-aq",
            "1",
            "-aq-strength",
            "6",
        ]
        if codec == "h264_nvenc"
        else ["-crf", "15", "-preset", "medium"]
    )
    return [
        "-c:v",
        codec,
        *compression,
        "-g",
        str(RATE),
        "-bf",
        "3",
        "-colorspace",
        "bt709",
        "-color_primaries",
        "bt709",
        "-color_trc",
        "iec61966-2-1",
        *MP4,
        "-an",
        "-bsf:v",
        "h264_metadata=colour_primaries=1:transfer_characteristics=13:matrix_coefficients=1:video_full_range_flag=0",
        destination,
    ]


def conversion(size=""):
    return f"scale={size}in_range=full:out_range=tv:out_color_matrix=bt709:flags=lanczos+accurate_rnd,format=yuv420p"


def encode(destination, size, codec, source):
    limits = (
        ["-maxrate", FILM_RATE, "-bufsize", FILM_BUFFER]
        if codec == "h264_nvenc"
        else []
    )
    return [
        *input_video(size, source),
        "-filter_threads",
        "6",
        "-vf",
        conversion(),
        *limits,
        *output_video(destination, codec),
    ]


def span_encoder(shot, clips, codec):
    panels = shot["panels"]
    if len(clips) != len(panels) + 1:
        raise ValueError("Expected an overview and one file per panel")
    labels = "".join(f"[src{i}]" for i in range(len(clips)))
    size = f"{shot['width']}:{shot['height']}:"
    graph = [f"[0:v]split={len(clips)}{labels}", f"[src0]{conversion(size)}[view0]"]
    for i, (x, y, w, h) in enumerate(panels, 1):
        graph.append(f"[src{i}]crop={w}:{h}:{x}:{y},{conversion()}[view{i}]")
    cmd = [
        *input_video(shot["canvas"], "pipe:0"),
        "-filter_complex_threads",
        "6",
        "-filter_complex",
        ";".join(graph),
    ]
    for i, clip in enumerate(clips):
        cmd.extend(["-map", f"[view{i}]"])
        if codec == "h264_nvenc":
            cmd.extend(["-maxrate", PANORAMA_RATE, "-bufsize", PANORAMA_RATE])
        cmd.extend(output_video(clip, codec))
    return cmd


@contextmanager
def child(command, **kw):
    with subprocess.Popen(command, **kw) as player:
        try:
            yield player
        finally:
            wayland.stop(player)


def native_command(args, shot, *, picture=None):
    if shot.get("sampling"):
        raise ValueError("Select a section or still with a single exposure count")
    width, height = shot.get("canvas", (shot["width"], shot["height"]))
    cmd = [
        args.binary,
        "still" if picture is not None else "record",
        "--pack",
        args.pack,
        "--size",
        f"{width}x{height}",
        "--stats",
        "--fps",
        str(shot["fps"]),
        "--seed",
        str(shot["seed"]),
        "--moment",
        str(shot["moment"]),
        "--at",
        str(shot["at"]),
    ]
    if picture is None:
        cmd.extend(["--frames", str(shot["frames"])])
    else:
        cmd.extend(["--output", picture])
    if shot["cue"]:
        cmd.extend(["--cue", shot["cue"]])
    if "panels" in shot:
        panels = ",".join(f"{w}x{h}+{x}+{y}" for x, y, w, h in shot["panels"])
        cmd.extend(["--panels", panels])
    if "portrait_area" in shot:
        x, y, w, h = shot["portrait_area"]
        cmd.extend(["--portrait-area", f"{w}x{h}+{x}+{y}"])
    if shot["locked"]:
        cmd.append("--locked")
    if shot.get("natural"):
        cmd.append("--natural")
    if shot.get("exposures", 1) > 1:
        cmd.extend(["--exposures", str(shot["exposures"])])
        if "shutter" in shot:
            cmd.extend(["--shutter", str(shot["shutter"])])
    return cmd


def segments(shot, free):
    size = shot["width"] * shot["height"] * 4
    limit = min(shot["fps"], min(free // 3, 2 * 1024**3) // size)
    if limit < 1:
        raise ValueError("Not enough scratch space to capture the film")
    yield from sections(shot, limit)


def interval(shot, first, stop):
    if not 0 <= first < stop <= shot["frames"]:
        raise ValueError("Frame is outside this recording")
    part = dict(shot, at=shot["at"] + first / shot["fps"], frames=stop - first)
    previous = 0
    for a, b, samples in part.pop("sampling", ()):
        if not previous <= a < b <= shot["frames"] or not 2 <= samples <= 256:
            raise ValueError("Invalid exposure window")
        previous = b
        if first < b and stop > a:
            if first < a or stop > b:
                raise ValueError("Split the recording at the change of exposure count")
            part["exposures"] = samples
    return part


def sections(shot, limit):
    cuts = set(range(0, shot["frames"], limit))
    cuts.add(shot["frames"])
    for first, stop, _ in shot.get("sampling", ()):
        cuts.update((first, stop))
    for first, stop in pairwise(sorted(cuts)):
        yield interval(shot, first, stop)


def write_godot(args, shot, log, env, sink):
    with tempfile.TemporaryDirectory(dir=args.scratch) as tmp:
        source = Path(tmp).resolve() / "frames.rgba"
        jobs = source.with_suffix(".json")
        cmd = godot_command(args.godot, args.pack, jobs, manual_draw=True)
        for part in segments(shot, shutil.disk_usage(tmp).free):
            jobs.write_text(json.dumps([{**part, "raw": str(source)}]))
            for attempt in range(2):
                try:
                    run_batch(
                        cmd,
                        env=env,
                        stdout=log,
                        count=1,
                        timeout=max(90, part["frames"] * 0.5),
                    )
                    break
                except subprocess.TimeoutExpired:
                    if attempt:
                        raise
                    source.unlink(missing_ok=True)
                    print("Timed out, repeating segment at", part["at"], file=log)
            actual = source.stat().st_size
            expected = part["width"] * part["height"] * 4 * part["frames"]
            if actual != expected:
                raise RuntimeError("Incomplete Godot capture")
            with source.open("rb") as incoming:
                shutil.copyfileobj(incoming, sink.stdin, 1024 * 1024)
            source.unlink()
        sink.stdin.close()
        if sink.wait(timeout=90):
            raise RuntimeError("Error encoding Godot frames")


def write_unreal(args, shot, log, clip, env, duration):
    start = log.tell()
    with tempfile.TemporaryDirectory(dir=args.scratch) as tmp:
        source = Path(tmp).resolve() / "frames.rgba"
        os.mkfifo(source, mode=0o600)
        jobs = source.with_suffix(".json")
        jobs.write_text(json.dumps([{**shot, "raw": str(source)}]))
        size = (shot["width"], shot["height"])
        command = unreal_player.capture(args.unreal, args.pack, jobs)
        with (
            child(encode(clip, size, args.codec, source), stderr=log) as sink,
            child(
                command, env=unreal_player.environment(env), stdout=log, stderr=log
            ) as player,
        ):
            deadline = time.monotonic() + duration
            while sink.poll() is None and player.poll() is None:
                if time.monotonic() > deadline:
                    raise TimeoutError("Unreal capture timed out")
                try:
                    player.wait(timeout=0.25)
                except subprocess.TimeoutExpired:
                    pass
            if sink.returncode or player.wait(timeout=30) or sink.wait(timeout=90):
                raise RuntimeError("Error exporting Unreal frames")
        log.seek(start)
        unreal_player.verify(log.read(), sha(args.pack), [shot["frames"]])


def pipe_frames(args, shot, log, encoder):
    with (
        child(native_command(args, shot), stdout=subprocess.PIPE, stderr=log) as player,
        child(encoder, stdin=player.stdout, stderr=log) as sink,
    ):
        player.stdout.close()
        work = shot["frames"] * shot.get("exposures", 1)
        if sink.wait(timeout=max(120, work * 1.5)) or player.wait(timeout=30):
            raise RuntimeError("Error exporting native frames")


def render(args, shot, log, clip, env):
    video = (shot["width"], shot["height"])
    duration = max(120, shot["frames"] * 1.5)
    if args.engine == "unreal":
        write_unreal(args, shot, log, clip, env, duration)
    elif args.engine == "godot":
        with child(
            encode(clip, video, args.codec, "pipe:0"), stdin=subprocess.PIPE, stderr=log
        ) as sink:
            write_godot(args, shot, log, env, sink)
    else:
        pipe_frames(args, shot, log, encode(clip, video, args.codec, "pipe:0"))


def finished(file, expected):
    if not file.exists():
        return False
    saved = json.loads(file.with_suffix(".json").read_text())
    if (
        any(saved.get(k) != v for k, v in expected.items())
        or saved["bytes"] != file.stat().st_size
        or saved["sha256"] != sha(file)
    ):
        raise ValueError(f"{file.stem} differs from its recording")
    return True


def finish(clip, final, rec):
    shot = rec["shot"]
    size = shot["width"], shot["height"]
    metadata = {
        **rec,
        "format": verify(clip, size, shot["frames"]),
        "sha256": sha(clip),
        "bytes": clip.stat().st_size,
    }
    final.with_suffix(".json").write_text(json.dumps(metadata, indent=2) + "\n")
    clip.replace(final)


def long_take(args, name, rec, log, clip, env, length):
    folder = args.output / "segments" / name
    folder.mkdir(parents=True, exist_ok=True)
    lines = []
    frames = 0
    for index, shot in enumerate(sections(rec["shot"], length)):
        dest = folder / f"{index:04}.mp4"
        info = {**rec, "shot": shot}
        if not finished(dest, info):
            temp = clip.parent / dest.name
            render(args, shot, log, temp, env)
            finish(temp, dest, info)
        frames += shot["frames"]
        print(name, "verified through frame", frames, flush=True)
        lines.append(f"file {dest.name}\n")
    playlist = folder / "sections.ffconcat"
    playlist.write_text("".join(lines))
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-n",
            "-v",
            "error",
            "-f",
            "concat",
            "-safe",
            "1",
            "-auto_convert",
            "0",
            "-i",
            playlist,
            "-map",
            "0:v:0",
            "-c:v",
            "copy",
            *MP4,
            clip,
        ],
        stderr=log,
        check=True,
        timeout=1800,
    )


def span(args, film, fixed):
    root = args.output / "films"
    base = {
        "engine": "native",
        "pack": sha(args.pack),
        "executable": sha(args.binary),
        "codec": args.codec,
    }
    if args.codec == "h264_nvenc":
        base.update(maxrate=PANORAMA_RATE, bufsize=PANORAMA_RATE)
    files = {
        root / (film.stem(view, fixed) + ".mp4"): {
            **base,
            "shot": film.shot(fixed, view),
        }
        for view in film.windows
    }
    pending = {f for f, record in files.items() if not finished(f, record)}
    name = film.stem("native", fixed)
    if pending:
        print(name, "starting", flush=True)
        with (
            tempfile.TemporaryDirectory(dir=root) as work,
            (args.output / "logs" / (name + ".log")).open("w") as log,
        ):
            clips = [Path(work) / f.name for f in files]
            shot = film.shot(fixed)
            pipe_frames(args, shot, log, span_encoder(shot, clips, args.codec))
            for (file, rec), clip in zip(files.items(), clips, strict=True):
                if file in pending:
                    finish(clip, file, rec)
    print(name, "verified", len(files), "films", flush=True)


def record(args, film, fixed, env, *, section=None):
    if film.layout:
        return span(args, film, fixed)
    name = film.stem(args.engine, fixed)
    final = args.output / "films" / (name + ".mp4")
    shot = film.shot(fixed)
    length = SECTION.get(args.engine, shot["frames"]) if section is None else section
    if length < 1:
        raise ValueError("At least one frame per section is required")
    if args.engine == "unreal" and shot.get("exposures", 1) > 1:
        length = 12 * RATE
    if args.engine == "native" and shot.get("exposures", 1) > 1:
        length = min(length, 2 * RATE)
    rec = {"engine": args.engine, "shot": shot, "codec": args.codec}
    if args.codec == "h264_nvenc":
        rec.update(maxrate=FILM_RATE, bufsize=FILM_BUFFER)
    if film.name == "crossing":
        folder = args.output / "crossing"
        evidence = json.loads((folder / "crossing.json").read_text())
        rec.update({k: evidence[k] for k in ("pack", "executable")})
        if (evidence["crop"], evidence["begin"], evidence["fps"]) != (
            shot["crop"],
            shot["at"],
            shot["fps"],
        ):
            raise ValueError("Crop and flight differ")
        raw = folder / ("shore.rgba" if fixed else "moving.rgba")
    else:
        rec["pack"] = sha(args.pack)
        if args.engine == "native":
            rec["executable"] = sha(args.binary)
        elif args.engine == "unreal":
            rec.update(unreal_build(args.unreal))
        else:
            rec.update(
                executable=sha(args.godot),
                project=scene_hash(),
                bridge=sha(GODOT / "runtime/libfjord_godot.so"),
            )
    if finished(final, rec):
        print(name, "verified", flush=True)
        return
    print(name, "starting", flush=True)
    size = (shot["width"], shot["height"])
    with tempfile.TemporaryDirectory(dir=final.parent) as scratch:
        clip = Path(scratch) / "take.mp4"
        with (args.output / "logs" / (name + ".log")).open("w+") as log:
            if film.name == "crossing":
                if raw.stat().st_size != size[0] * size[1] * 4 * shot["frames"]:
                    raise ValueError("Unexpected size of raw crop")
                subprocess.run(
                    encode(clip, size, args.codec, raw),
                    stderr=log,
                    check=True,
                    timeout=300,
                )
            elif shot["frames"] > length or shot.get("sampling"):
                long_take(args, name, rec, log, clip, env, length)
            else:
                render(args, shot, log, clip, env)
        finish(clip, final, rec)
    print(name, "verified", final.stat().st_size, flush=True)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("engine", choices=["native", "godot", "unreal"])
    cli.add_argument("output", type=Path)
    cli.add_argument("--films", nargs="+", choices=[m.name for m in LIBRARY])
    cli.add_argument("--binary", type=Path)
    cli.add_argument("--pack", type=Path)
    cli.add_argument("--godot", type=Path)
    cli.add_argument("--unreal", type=Path)
    cli.add_argument("--scratch", type=Path, default=Path("/dev/shm"))
    cli.add_argument("--camera", choices=["moving", "fixed", "both"], default="both")
    cli.add_argument("--codec", choices=["libx264", "h264_nvenc"], default="libx264")
    args = cli.parse_args()
    args.output = args.output.resolve()
    if args.engine != "native" and set(args.films or ()).intersection(
        {m.name for m in LIBRARY if m.native_only}
    ):
        cli.error("The twenty-minute take, join and panoramas are native recordings")
    if args.films != ["crossing"]:
        option = "binary" if args.engine == "native" else args.engine
        if not args.pack or not getattr(args, option):
            cli.error(f"Supply --pack with --{option}")
        args.pack = args.pack.resolve()
    for key in ("binary", "godot", "unreal"):
        if value := getattr(args, key):
            setattr(args, key, value.resolve())
    for path in ("logs", "films"):
        (args.output / path).mkdir(exist_ok=True, parents=True)
    with (
        tempfile.TemporaryDirectory() as tmp,
        (
            wayland.desktop(Path(tmp), args.output / "logs")
            if args.engine != "native"
            else nullcontext()
        ) as env,
    ):
        for film in LIBRARY:
            if film not in FILMS and not args.films:
                continue
            if args.films and film.name not in args.films:
                continue
            if args.engine != "native" and film.native_only:
                continue
            for fixed in (False, True):
                if args.camera != "both" and (args.camera == "fixed") != fixed:
                    continue
                record(args, film, fixed, env)


if __name__ == "__main__":
    main()
