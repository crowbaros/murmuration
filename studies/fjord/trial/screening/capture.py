import argparse
import json
import os
import shutil
import subprocess
import tempfile
import time
from contextlib import contextmanager, nullcontext
from pathlib import Path

import unreal_player
from builds import GODOT, scene_hash, sha, unreal_build
from measure import godot_command, wayland

from .shots import FILMS, RATE

SECTION = 120 * RATE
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


def encode(destination, size, codec, source):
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
        "-filter_threads",
        "6",
        "-vf",
        "scale=in_range=full:out_range=tv:out_color_matrix=bt709:flags=lanczos+accurate_rnd,format=yuv420p",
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


@contextmanager
def child(command, **kw):
    with subprocess.Popen(command, **kw) as player:
        try:
            yield player
        finally:
            wayland.stop(player)


def native_command(args, shot):
    cmd = [
        args.binary,
        "record",
        "--pack",
        args.pack,
        "--size",
        f"{shot['width']}x{shot['height']}",
        "--stats",
        "--fps",
        str(shot["fps"]),
        "--frames",
        str(shot["frames"]),
        "--seed",
        str(shot["seed"]),
        "--moment",
        str(shot["moment"]),
        "--at",
        str(shot["at"]),
        "--cue",
        shot["cue"],
    ]
    if shot["locked"]:
        cmd.append("--locked")
    return cmd


def segments(shot, free):
    size = shot["width"] * shot["height"] * 4
    limit = min(free // 3, 12 * 1024**3) // size
    if limit < 1:
        raise ValueError("Not enough scratch space to capture the film")
    yield from sections(shot, limit)


def sections(shot, limit):
    for index in range(0, shot["frames"], limit):
        yield {
            **shot,
            "at": shot["at"] + index / shot["fps"],
            "frames": min(limit, shot["frames"] - index),
        }


def write_godot(args, shot, log, env, sink):
    with tempfile.TemporaryDirectory(dir=args.scratch) as tmp:
        source = Path(tmp).resolve() / "frames.rgba"
        jobs = source.with_suffix(".json")
        cmd = godot_command(args.godot, args.pack, jobs, manual_draw=True)
        for part in segments(shot, shutil.disk_usage(tmp).free):
            jobs.write_text(json.dumps([{**part, "raw": str(source)}]))
            for attempt in range(2):
                log.flush()
                offset = log.tell()
                try:
                    subprocess.run(
                        cmd,
                        env=env,
                        stdout=log,
                        stderr=log,
                        timeout=max(90, part["frames"] * 0.5),
                        check=True,
                    )
                    break
                except subprocess.TimeoutExpired:
                    if attempt:
                        raise
                    source.unlink(missing_ok=True)
                    print("Timed out, repeating segment at", part["at"], file=log)
            with Path(log.name).open("rb") as record:
                record.seek(offset)
                report = record.read()
            actual = source.stat().st_size
            expected = part["width"] * part["height"] * 4 * part["frames"]
            if b"completed 1" not in report or b"ERROR" in report or actual != expected:
                raise RuntimeError("Incomplete Godot capture")
            with source.open("rb") as incoming:
                shutil.copyfileobj(incoming, sink.stdin, 1024 * 1024)
            source.unlink()
        sink.stdin.close()
        if sink.wait(timeout=90):
            raise RuntimeError("Error encoding Godot frames")


def write_unreal(args, shot, log, clip, env, duration):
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
        log.flush()
        unreal_player.verify(
            Path(log.name).read_text(), sha(args.pack), [shot["frames"]]
        )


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
        with (
            child(
                native_command(args, shot), stdout=subprocess.PIPE, stderr=log
            ) as player,
            child(
                encode(clip, video, args.codec, "pipe:0"),
                stdin=player.stdout,
                stderr=log,
            ) as sink,
        ):
            player.stdout.close()
            if sink.wait(timeout=duration) or player.wait(timeout=30):
                raise RuntimeError("Error exporting native frames")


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


def long_take(args, name, rec, log, clip):
    folder = args.output / "segments" / name
    folder.mkdir(parents=True, exist_ok=True)
    lines = []
    for index, shot in enumerate(sections(rec["shot"], SECTION)):
        dest = folder / f"{index:04}.mp4"
        info = {**rec, "shot": shot}
        if not finished(dest, info):
            temp = clip.parent / dest.name
            render(args, shot, log, temp, None)
            finish(temp, dest, info)
        print(
            name, "verified through frame", index * SECTION + shot["frames"], flush=True
        )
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


def record(args, film, fixed, env):
    name = film.stem(args.engine, fixed)
    final = args.output / "films" / (name + ".mp4")
    shot = film.shot(fixed)
    rec = {"engine": args.engine, "shot": shot, "codec": args.codec}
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
        with (args.output / "logs" / (name + ".log")).open("w") as log:
            if film.name == "crossing":
                if raw.stat().st_size != size[0] * size[1] * 4 * shot["frames"]:
                    raise ValueError("Unexpected size of raw crop")
                subprocess.run(
                    encode(clip, size, args.codec, raw),
                    stderr=log,
                    check=True,
                    timeout=300,
                )
            elif args.engine == "native" and shot["frames"] > SECTION:
                long_take(args, name, rec, log, clip)
            else:
                render(args, shot, log, clip, env)
        finish(clip, final, rec)
    print(name, "verified", final.stat().st_size, flush=True)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("engine", choices=["native", "godot", "unreal"])
    cli.add_argument("output", type=Path)
    cli.add_argument("--films", nargs="+", choices=[m.name for m in FILMS])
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
        {"watch", "crossing"}
    ):
        cli.error("The joined crop and the twenty-minute take are native recordings")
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
        for film in FILMS:
            if args.films and film.name not in args.films:
                continue
            if args.engine != "native" and film.key:
                continue
            for fixed in (False, True):
                if args.camera != "both" and (args.camera == "fixed") != fixed:
                    continue
                record(args, film, fixed, env)


if __name__ == "__main__":
    main()
