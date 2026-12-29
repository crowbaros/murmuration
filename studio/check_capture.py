"""Compare Studio's stills against the same uninterrupted native flight."""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from scene import (
    PICTURE_SIZES,
    Framing,
    Scene,
    capture_text,
    capture_time,
    command,
    highlight_sample,
)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "studies/fjord/native/tests"))
from wayland import keyboard_desktop, stop, wait


def pixels(path):
    return subprocess.check_output(
        ["ffmpeg", "-v", "error", "-i", path, "-pix_fmt", "rgba", "-f", "rawvideo", "-"],
        timeout=20,
    )


def turn_frames(player, pack, scene):
    # At 2 fps frame 39 is exactly 19.5 seconds. The offline player still
    # steers at 60 Hz. Read one picture at a time, before any video encoding.
    args = ["record", *scene.arguments(), "--size", "1920x1080", "--fps", "2", "--frames", "40"]
    reference = {}
    with subprocess.Popen(command(player, pack, args), stdout=subprocess.PIPE) as flight:
        for index in range(40):
            frame = flight.stdout.read(1920 * 1080 * 4)
            assert len(frame) == 1920 * 1080 * 4, f"short frame {index}"
            if index in (0, 39):
                reference[index / 2] = frame
        assert not flight.stdout.read(1) and flight.wait(timeout=10) == 0

    return reference


def check(player, pack, root, fixed):
    scene = Scene(light="Last light", weather="Clearing", spectacles="None", fixed=fixed)
    camera = "fixed" if fixed else "moving"
    reference = turn_frames(player, pack, scene)
    for offset, expected in reference.items():
        target = root / f"{camera}-{offset}.png"
        result = subprocess.run(
            command(player, pack, scene.still(target, offset)),
            stderr=subprocess.PIPE,
            check=True,
            timeout=120,
        )
        reports = re.findall(rb"(?m)^lead=(\d+) total=(\d+)$", result.stderr)
        if offset:
            assert reports[0][0] == b"0" and reports[-1][0] == reports[-1][1]
        else:
            assert not reports
        assert pixels(target) == expected, f"{camera} camera differs at {offset} s"
        print(f"{camera} camera at {offset} s matches continuous flight")

    opening = root / f"{camera}.json"
    opening.write_bytes(subprocess.check_output(command(player, pack, scene.opening()), timeout=15))
    args = ["record", "--replay", str(opening), "--from-launch", "--at", "19.5", "--frames", "1"]
    replay = subprocess.check_output(command(player, pack, args), timeout=120)
    assert replay == reference[19.5], f"{camera} camera replay differs at 19.5 s"
    args = ["record", "--replay", str(opening), "--sample-at", "0,0.137,19.5"]
    samples = subprocess.check_output(command(player, pack, args), timeout=120)
    size = len(reference[0])
    assert len(samples) == 3 * size
    assert samples[:size] == reference[0] and samples[-size:] == reference[19.5]
    marked = root / f"{camera}-marked.json"
    scene = replace(scene, mark="0:19:15")
    marked.write_bytes(subprocess.check_output(command(player, pack, scene.opening()), timeout=15))
    assert Scene.from_opening(marked.read_bytes()) == scene
    for flags, time in [([], 0), (["--at-mark"], 19.5)]:
        args = ["record", "--replay", str(marked), *flags, "--frames", "1"]
        assert subprocess.check_output(command(player, pack, args), timeout=120) == reference[time]
    print(f"{camera} camera scene reopens at launch or on the marked turn")


def check_long_evening(
    player, pack, root, *, direct=True, from_picture=False, step_back=False, rewind=False
):
    """Compare two late exports to a flight steered from zero through 20:00."""
    from openings import SCENES

    evening = next(item.scene for item in SCENES if item.name == "long-evening")
    size = "640x360"
    stride = 640 * 360 * 4

    def run(args):
        return subprocess.run(
            command(player, pack, args), capture_output=True, check=True, timeout=600
        )

    # Use the world clock even at quarter speed. Each reference flight starts
    # at zero, takes every steering step and draws only selected instants.
    for scene, mark in (
        (replace(evening, spectacles="None"), "17:40.3"),
        (replace(evening, fixed=True, speed=25), "7:40:16"),
    ):
        start = capture_time(mark)
        frame = round(start * 30)
        earlier = [(frame - 1800) / 30, (frame - 1) / 30] if rewind else []
        times = [
            0,
            60,
            120,
            *earlier,
            *(start + i / 30 * scene.rate for i in range(30)),
            1199,
            1200,
        ]
        samples = ",".join(map(str, times))
        args = ["record", *scene.arguments(), "--size", size, "--sample-at", samples]
        reference = run(args).stdout
        assert len(reference) == len(times) * stride
        print(f"Steered through 20:00 with {scene.spectacles} at {scene.speed}%")

        expected_clip = reference[-32 * stride : -2 * stride]
        if from_picture:
            with TemporaryDirectory() as folder:
                check_picture_clip(
                    player,
                    pack,
                    scene,
                    start,
                    expected_clip,
                    Path(folder),
                    step_back=step_back,
                    earlier=[
                        (at, reference[i * stride : (i + 1) * stride])
                        for i, at in enumerate(earlier, 3)
                    ],
                )
        if not direct:
            continue

        # Stop before the encoder. A compressed film changes individual pixels.
        clip = scene.clip(root / "turn.mp4", start, 1, size=size)
        assert clip[-2] == "--mp4"
        assert run(clip[:-2]).stdout == expected_clip, mark
        saved = root / f"{scene.speed}.json"
        saved.write_bytes(run(replace(scene, mark=mark).opening()).stdout)
        assert Scene.from_opening(saved.read_bytes()).mark == mark
        args = [
            "record",
            "--replay",
            str(saved),
            "--at-mark",
            "--size",
            size,
            "--fps",
            "30",
            "--frames",
            "30",
        ]
        assert run(args).stdout == expected_clip, mark
        print(f"All 30 clip frames from {mark} and its saved scene match the reference")

        when, expected = (
            ("20:00", reference[-stride:]) if scene.fixed else (mark, expected_clip[:stride])
        )
        picture = root / f"{scene.speed}.png"
        still = run(scene.still(picture, capture_time(when), size=size))
        progress = re.findall(rb"(?m)^lead=(\d+) total=(\d+)$", still.stderr)
        assert progress[0][0] == b"0" and progress[-1][0] == progress[-1][1]
        assert pixels(picture) == expected, when
        print(f"Still at {when} matches the reference")


def encoder_copy(raw, *, append=False):
    """Keep the bytes entering the real encoder inside this test directory."""
    encoder = raw.parent / "ffmpeg"
    copy = "tee -a" if append else "tee"
    encoder.write_text(f'#!/bin/sh\n{copy} "$INPUT" | "$ENCODER" "$@"\n')
    encoder.chmod(0o700)
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg
    return {
        "PATH": str(raw.parent) + os.pathsep + os.environ["PATH"],
        "INPUT": str(raw),
        "ENCODER": ffmpeg,
    }


def check_picture_clip(player, pack, scene, start, expected, root, *, step_back=False, earlier=()):
    """Follow a picture from the two mirrors to a clip without restarting."""
    size = "640x360"
    stride = 640 * 360 * 4
    # A live pause picks a frame we can only identify after F12.
    playing = expected is None
    photo, preview = root / "picture.png", root / "preview.png"
    raw, clip = root / "clip.rgba", root / "clip.mp4"
    log = root / "reports"
    with keyboard_desktop(root, root) as env:
        env.update(
            HOME=str(root),
            XDG_CONFIG_HOME=str(root / "preferences"),
            XDG_STATE_HOME=str(root / "state"),
            XDG_CACHE_HOME=str(root / "cache"),
            DBUS_SESSION_BUS_ADDRESS=f"unix:path={root}/no-bus",
            **encoder_copy(raw),
        )

        def call(*args):
            return subprocess.check_output(args, env=env, timeout=15)

        panels = ("HEADLESS-1", "HEADLESS-2")
        for name, rate, x in zip(panels, (60, 120), (0, 640), strict=True):
            call("swaymsg", "-q", f"output {name} mode {size}@{rate}Hz scale 1 pos {x} 0")
        opening = (round(start * 30) + 30) / 30 if step_back and not playing else start
        args = replace(scene, display="Mirror").watch(root / "state", offset=opening)
        args += ["--ready", "--snapshot", "--snapshot-mark", "--hold-shot", "--size", size]

        def reported(line, count=1, timeout=60):
            def ready():
                assert flight.poll() is None, "player stopped before " + line
                return log.read_text().splitlines().count(line) == count

            wait(ready, "missing " + line, timeout)

        with log.open("x") as reports, photo.open("xb") as output:
            began = monotonic()
            flight = subprocess.Popen(
                command(player, pack, args),
                env=env,
                stdin=subprocess.PIPE,
                stdout=output,
                stderr=reports,
            )
            try:
                reported("ready", timeout=600)
                launch = monotonic() - began
                call("swaymsg", "-q", f"focus output {panels[0]}")
                if playing:
                    if opening is not None:
                        call("wtype", "-s", "150", "-k", "space")
                    # Let more than one world second pass before pausing.
                    call("wtype", "-s", str(round(1450 / scene.rate)), "-k", "space", "-s", "300")
                if step_back:
                    call("wtype", "-s", "150", *(["-k", "comma"] * 30), "-s", "450")
                header = b"P6\n640 360\n255\n"
                if playing:
                    rgb = call("grim", "-t", "ppm", "-o", panels[0], "-")
                else:
                    first = expected[:stride]
                    rgb = header + bytes(value for i, value in enumerate(first) if i % 4 != 3)
                for name in panels:
                    wait(
                        lambda name=name: call("grim", "-t", "ppm", "-o", name, "-") == rgb,
                        f"{name} differs from the first frame",
                    )
                call("swaymsg", "-q", f"focus output {panels[0]}")
                call("wtype", "-s", "150", "-k", "F12")
                reported("shot-ready")
                wait(
                    lambda: b'"murmuration"' not in call("swaymsg", "-rt", "get_tree"),
                    "window still open after F12",
                )
                if playing:
                    moment = scene.picture_scene(log.read_bytes())
                    assert moment and moment == replace(scene, mark=moment.mark)
                    start = capture_time(moment.mark)
                    assert start > (opening or 0)
                    first = pixels(photo)
                    assert rgb == header + bytes(v for i, v in enumerate(first) if i % 4 != 3)
                else:
                    assert pixels(photo) == first
                mark = capture_text(start, frames=True)
                marks = [
                    json.loads(s[9:])
                    for s in log.read_text().splitlines()
                    if s.startswith("snapshot=")
                ]
                assert marks == [
                    {
                        "mark": mark,
                        "fixed": scene.fixed,
                        "framing": None,
                        "speed": scene.speed,
                        "dim": False,
                    }
                ]
                began = monotonic()
                flight.stdin.write(scene.retake(preview, size))
                flight.stdin.flush()
                reported("shot-ready", 2)
                render = monotonic() - began
                assert preview.read_bytes() == photo.read_bytes()
                for number, (at, original) in enumerate(reversed(earlier), start=3):
                    reported("shot-rewind", number - 1)
                    prior = root / f"earlier-{number}.png"
                    began = monotonic()
                    flight.stdin.write(scene.retake(prior, size, rewind_to=at))
                    flight.stdin.flush()
                    reported("shot-ready", number)
                    earlier_time = monotonic() - began
                    assert pixels(prior) == original
                    print(
                        f"Earlier preview at {capture_text(at, frames=True)} in {earlier_time:.2f} s"
                    )
                began = monotonic()
                back = start if earlier else None
                flight.stdin.write(scene.retake(clip, size, 1, advance_to=back))
                flight.stdin.close()
                assert flight.wait(timeout=120) == 0
                record = monotonic() - began
            finally:
                stop(flight)
    work = [int(v) for v in re.findall(r"(?m)^lead=0 total=(\d+)$", log.read_text())]
    if playing:
        # Rebuild the chosen second from launch without going through
        # either the window player or the held flock.
        times = [0, *(start + i / 30 * scene.rate for i in range(30))]
        args = [
            "record",
            *scene.arguments(),
            "--size",
            size,
            "--sample-at",
            ",".join(map(str, times)),
        ]
        film = subprocess.check_output(command(player, pack, args), timeout=120)
        assert len(film) == 31 * stride
        expected = film[stride:]
        assert first == expected[:stride]
        assert len(work) == int(opening is not None), work
    elif earlier:
        # The first rewind uses the local sample. Even after going back
        # a minute the original approach can supply a later pose again.
        assert len(work) == 4 and work[1] < 180 and max(work[2:]) <= 3610, work
        print("Steering ticks for launch, both earlier pictures and return", work)
    else:
        assert len(work) == 1, work
    assert raw.read_bytes() == expected
    print(f"{mark} launch {launch:.2f} s, preview {render:.2f} s, clip {record:.2f} s")
    print(
        f"Both mirrors, F12, preview and all 30 RGBA frames match {hashlib.sha256(expected).hexdigest()}"
    )


def check_playback(player, pack):
    """Verify an ordinary Watch and a resumed visit through both camera choices."""
    from openings import WEATHER

    after = next(item.scene for item in WEATHER if item.name == "after-rain")
    for scene, start in (
        (replace(after, speed=37), None),
        (Scene(spectacles="The Stillness", weather="Fair", fixed=True, speed=50), 7.5),
    ):
        with TemporaryDirectory() as directory:
            check_picture_clip(player, pack, scene, start, None, Path(directory), step_back=True)


def check_held_shot(player, pack, root):
    """Look through three lenses, then check every frame into the real encoder."""
    source = Scene(light="Last light", weather="Changing", speed=25, season="Winter")
    fixed = replace(source, fixed=True, framing=Framing(160, 60, 70))
    offset = 19.5
    output = root / "another view"
    output.mkdir()
    views = (
        (source.viewfinder(), output / "finder.png", "480x270"),
        (source, output / "flight.png", "360x640"),
        (fixed, output / "shore.png", "640x360"),
    )
    movie = output / "shore.mp4"
    raw = output / "encoder.rgba"
    env = {**os.environ, **encoder_copy(raw)}

    def run(args, **kwargs):
        return subprocess.run(
            command(player, pack, args), timeout=240, capture_output=True, check=True, **kwargs
        )

    first, path, shape = views[0]
    start = [*first.still(path, offset, size=shape), "--hold-shot"]
    requests = [scene.retake(path, size) for scene, path, size in views[1:]]
    requests.append(fixed.retake(movie, "640x360", 1))
    result = run(start, input=b"".join(requests), env=env)
    assert result.stdout == b""
    assert result.stderr.splitlines().count(b"shot-ready") == len(views)
    assert result.stderr.count(b"lead=0 total=") == 1
    assert b"recorded=30 total=30\n" in result.stderr
    for scene, path, shape in views:
        still = output / "fresh.png"
        run(scene.still(still, offset, size=shape))
        assert pixels(still) == pixels(path)
    direct = fixed.clip(movie, offset, 1, size="640x360")
    reference = run(direct[:-2]).stdout
    assert len(reference) == 30 * 640 * 360 * 4
    assert reference == raw.read_bytes()
    assert reference[: 640 * 360 * 4] == pixels(views[-1][1])
    print("Three views and 30 quarter-speed clip frames match after one approach")

    # The Stillness bends the air clock here. Half a world second can
    # require more than 30 ticks, but never a second flight from launch.
    early = output / "before.png"
    later = output / "later.png"
    next_frame = capture_time("0:19:16")
    start = [*fixed.still(early, offset, size="640x360"), "--hold-shot"]
    movie = output / "later.mp4"
    requests = source.retake(later, "640x360", advance_to=next_frame)
    requests += fixed.retake(movie, "640x360", 1, advance_to=20)
    result = run(start, input=requests, env=env)
    assert result.stderr.splitlines().count(b"shot-forward") == 2
    counts = re.findall(rb"(?m)^lead=0 total=(\d+)$", result.stderr)
    assert len(counts) == 3 and int(counts[0]) > 1000, counts
    assert 0 < int(counts[1]) < int(counts[2]) < 60, counts
    assert pixels(early) == pixels(views[-1][1])
    run(source.still(still, next_frame, size="640x360"))
    assert pixels(later) == pixels(still)
    assert run(fixed.clip(movie, 20, 1, size="640x360")[:-2]).stdout == raw.read_bytes()
    print("The next world frame and a later clip match independent approaches")

    # A path left behind by another task must survive even a valid request.
    _, existing, dimensions = views[0]
    previous = existing.read_bytes()
    test = command(player, pack, [*first.still(output / "new.png", 0), "--hold-shot"])
    failed = subprocess.run(
        test,
        input=source.retake(existing, dimensions),
        timeout=60,
        capture_output=True,
        check=False,
    )
    assert failed.returncode and failed.stderr.splitlines().count(b"shot-ready") == 1
    assert previous == existing.read_bytes()


def check_many_previews(player, pack, root):
    """Switch cameras past the point where reloading Vulkan lost the adapter."""
    size = "640x360"
    scene = Scene(light="Last light", weather="Clearing", spectacles="None")
    cameras = (scene, replace(scene, fixed=True))
    at = 19.5
    paths = [root / f"preview-{i}.png" for i in range(40)]
    args = [*scene.still(paths[0], at, size=size), "--hold-shot"]
    changes = [cameras[i % 2].retake(path, size) for i, path in enumerate(paths[1:], 1)]
    result = subprocess.run(
        command(player, pack, args),
        input=b"".join(changes),
        capture_output=True,
        timeout=300,
        check=False,
    )
    completed = result.stderr.splitlines().count(b"shot-ready")
    assert completed == len(paths), f"lost the flight after {completed} of {len(paths)} previews"
    assert result.returncode == 0 and not result.stdout
    assert result.stderr.count(b"lead=0 total=") == 1
    for index, camera in enumerate(cameras):
        reference = root / f"independent-{index}.png"
        subprocess.run(
            command(player, pack, camera.still(reference, at, size=size)),
            capture_output=True,
            check=True,
            timeout=120,
        )
        expected = pixels(reference)
        for path in paths[index::2]:
            assert pixels(path) == expected, f"{path.name} differs from a fresh approach"
    print(f"All {completed} alternating views match both independent approaches")


def check_held_clip(player, pack, root, fps=30):
    """Start with Play clip, inspect the film and finish on the other camera."""
    size = "640x360"
    stride = 640 * 360 * 4
    scene = Scene(spectacles="The Stillness", weather="Cycle", weather_minute=240, speed=25)
    other = replace(scene, fixed=True)
    path = root / f"from-film-{fps}"
    path.mkdir()
    film, raw = path / "flight.mp4", path / "flight.rgba"
    first, later = path / "first.png", path / "later.png"
    start = 8.0
    at = scene.clip_frame_time(start, 13, fps=fps)
    shared = scene.preview_scene(at)
    assert shared == replace(scene, mark="0:08:03.25" if fps == 30 else "0:08:01.625")
    args = scene.clip(film, start, 1, size=size, fps=fps)
    requests = scene.retake(first, size)
    requests += scene.retake(later, size, advance_to=at, precise=True)
    shore = path / "shore.png"
    requests += other.retake(shore, size, rewind_to=start)
    result = subprocess.run(
        command(player, pack, [*args, "--hold-shot"]),
        env={**os.environ, **encoder_copy(raw)},
        input=requests,
        capture_output=True,
        check=True,
        timeout=120,
    )
    assert not result.stdout and result.stderr.splitlines().count(b"shot-ready") == 4
    assert result.stderr.count(f"recorded={fps} total={fps}".encode()) == 1 and film.stat().st_size
    reference = subprocess.check_output(command(player, pack, args[:-2]), timeout=120)
    assert len(reference) == fps * stride and raw.read_bytes() == reference
    assert pixels(first) == reference[:stride]
    assert pixels(later) == reference[13 * stride : 14 * stride]
    saved = path / "slow.json"
    saved.write_bytes(subprocess.check_output(command(player, pack, shared.opening()), timeout=15))
    replay = ["record", "--replay", str(saved), "--at-mark", "--size", size, "--frames", "1"]
    assert subprocess.check_output(command(player, pack, replay), timeout=120) == pixels(later)
    fresh = path / "fresh.png"
    subprocess.run(
        command(player, pack, other.still(fresh, start, size=size)),
        capture_output=True,
        check=True,
        timeout=120,
    )
    assert pixels(shore) == pixels(fresh)
    print(
        f"A {fps} fps MP4 returns to its start, a slow exposure and a new camera during The Stillness"
    )


def check_soundtrack(path, seconds=1, fps=30):
    """Check the time advertised by the container and both decoded channels."""
    info = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path],
        timeout=15,
    )
    video, audio = json.loads(info)["streams"]
    assert video["codec_name"] == "h264" and video["start_pts"] == 0
    assert video["avg_frame_rate"] == f"{fps}/1" and int(video["nb_frames"]) == seconds * fps
    assert float(video["duration"]) == seconds
    assert audio["codec_name"] == "aac" and audio["channel_layout"] == "stereo"
    assert audio["channels"] == 2 and audio["sample_rate"] == "48000"
    assert audio["time_base"] == "1/48000" and audio["start_pts"] == 0
    assert audio["duration_ts"] == seconds * 48000
    # An AAC decoder can emit padding to complete the last packet. Check
    # the samples inside the advertised edit, without synthesizing silence.
    data = subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-xerror",
            "-i",
            path,
            "-map",
            "0:a:0",
            "-af",
            f"atrim=end_sample={seconds * 48000}",
            "-f",
            "s16le",
            "-",
        ],
        timeout=15,
    )
    assert len(data) == seconds * 48000 * 4
    samples = memoryview(data).cast("h")
    left, right = samples[::2], samples[1::2]
    assert any(left) and any(right) and left != right
    return hashlib.sha256(data).digest()


def check_clip_sound(player, pack, root, fps=30):
    """Change only the listener in a held flight, then make a silent take."""
    folder = root / f"clip sound {fps}"
    folder.mkdir()
    scene = Scene(
        spectacles="The Passage",
        speed=37,
        weather="Cycle",
        weather_minute=240,
        season="Spring",
        audio=True,
        mix=(30, 30, 100),
    )
    size, at = "320x180", 8.36
    first = folder / "first.png"
    shore = folder / "other.png"
    capture = folder / "all.rgba"
    films = [folder / f"{name}.mp4" for name in ("wings", "water", "wind", "again", "silent")]
    wings = (0, 0, 100)
    start = scene.clip(films[0], at, 1, size=size, clip_mix=wings, fps=fps)
    sequence = scene.retake(first, size)
    sequence += replace(scene, fixed=True).retake(shore, size)
    for movie, mix in zip(films[1:], [(100, 0, 0), (0, 100, 0), wings, None], strict=True):
        sequence += scene.retake(movie, size, 1, keep_clip=mix is not None, clip_mix=mix, fps=fps)
    result = subprocess.run(
        command(player, pack, [*start, "--hold-shot"]),
        env={**os.environ, **encoder_copy(capture, append=True)},
        input=sequence,
        capture_output=True,
        check=True,
        timeout=180,
    )
    assert not result.stdout
    assert result.stderr.splitlines().count(b"shot-mix") == len(films) + 1
    assert result.stderr.count(f"recorded={fps} total={fps}".encode()) == len(films)
    assert result.stderr.count(b"lead=0 total=") == 1
    silent = scene.clip(films[-1], at, 1, size=size, fps=fps)
    reference = subprocess.check_output(command(player, pack, silent[:-2]), timeout=120)
    assert len(reference) == fps * 320 * 180 * 4
    with capture.open("rb") as recorded:
        for film in films:
            assert recorded.read(len(reference)) == reference, film.name
        assert not recorded.read(1)
    assert pixels(first) == reference[: 320 * 180 * 4]
    other = replace(scene, fixed=True).clip(films[-1], at, 1, size=size)
    assert pixels(shore) == subprocess.check_output(
        command(player, pack, [*other[:-4], "--frames", "1"]), timeout=120
    )
    tracks = [check_soundtrack(film, fps=fps) for film in films[:-1]]
    assert tracks[0] == tracks[3] and len(set(tracks)) == 3
    streams = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_streams", "-of", "json", films[-1]], timeout=15
    )
    assert [s["codec_type"] for s in json.loads(streams)["streams"]] == ["video"]
    video = {
        subprocess.check_output(
            ["ffmpeg", "-v", "error", "-i", film, "-map", "0:v", "-c:v", "copy", "-f", "h264", "-"],
            timeout=15,
        )
        for film in films
    }
    assert len(video) == 1 and next(iter(video))
    print(
        f"Three stereo layers, a repeat and silence keep the same {fps} pictures and H.264 stream"
    )


def check_clip_positions(player, pack, root, fps=30):
    """Keep a selected picture through a rewind, before the H.264 encode."""
    size = "640x360"
    stride = 640 * 360 * 4
    source = Scene(light="Last light", weather="Changing")
    for n, (scene, text, position) in enumerate(
        [
            (source, "0:19:15", "middle"),
            (replace(source, fixed=True), "0:19:15", "end"),
            (replace(source, speed=37), "0:19.507", "end"),
            (replace(source, speed=37), "0:56:29", "approach"),
            (replace(source, gentle=True), "0:09:02", "middle"),
            (replace(source, speed=25), "0:00:05", "end"),
            (source, "0:12:00.50", "middle"),
            (replace(source, fixed=True, speed=37), "0:12:00.50", "middle"),
        ]
    ):
        path = root / f"place-{fps}-{n}"
        path.mkdir()
        png, movie, raw = path / "picture.png", path / "clip.mp4", path / "clip.rgba"
        mark = scene.clip_mark(text, fps=fps)
        start = capture_time(
            mark.approach(0.5) if position == "approach" else mark.starts(1)[position]
        )
        index = mark.frame(start)
        assert 0 < index < fps
        picture = scene.still(png, capture_time(text), size=size)
        requests = scene.retake(
            movie, size, 1, rewind_to=start, keep_clip=True, precise=True, fps=fps
        )
        held = []
        previous = start
        for i in (0, fps - 1, index, index - 1):
            at = scene.clip_frame_time(start, i, fps=fps)
            still = path / f"after-{len(held)}.png"
            change = {}
            if at != previous:
                change["advance_to" if at > previous else "rewind_to"] = at
            requests += scene.retake(still, size, precise=True, **change)
            held.append((i, still))
            previous = at
        result = subprocess.run(
            command(player, pack, [*picture, "--hold-shot"]),
            input=requests,
            env={**os.environ, **encoder_copy(raw)},
            capture_output=True,
            timeout=120,
            check=True,
        )
        for message in (b"shot-60", b"shot-clip", b"shot-rewind", b"shot-ready"):
            assert result.stderr.splitlines().count(message) == 2 + len(held)
        assert (
            result.stderr.count(f"recorded={fps} total={fps}".encode()) == 1
            and movie.stat().st_size
        )
        actual = raw.read_bytes()
        assert len(actual) == fps * stride
        assert actual[index * stride : (index + 1) * stride] == pixels(png)
        for frame, target in held:
            assert pixels(target) == actual[frame * stride : (frame + 1) * stride], (text, frame)
        # Steer independently from the opening, drawing every requested exposure.
        times = [
            (round(start * 6000) + i * round(scene.rate * 6000 / fps)) / 6000 for i in range(fps)
        ]
        assert times[index] == capture_time(text)
        # Step back in the finished clip. The time in a saved scene must
        # reopen exactly this picture, even at 60 fps and 37% speed.
        at = scene.clip_frame_time(start, index - 1, fps=fps)
        assert at == times[index - 1]
        before = path / "previous.png"
        args = scene.still(before, at, size=size)
        subprocess.run(command(player, pack, args), capture_output=True, check=True, timeout=120)
        assert pixels(before) == actual[(index - 1) * stride : index * stride]
        shared = scene.preview_scene(at)
        assert capture_time(shared.mark) == at
        saved = path / "previous.json"
        saved.write_bytes(
            subprocess.check_output(command(player, pack, shared.opening()), timeout=15)
        )
        # Gentle writes its effective fixed camera and quiet flight to disk.
        # Compare the settings sent to the player after Studio reopens it.
        assert Scene.from_opening(saved.read_bytes()).opening() == shared.opening()
        replay = ["record", "--replay", str(saved), "--at-mark", "--size", size, "--frames", "1"]
        assert subprocess.check_output(command(player, pack, replay), timeout=120) == pixels(before)
        if start:
            times.insert(0, 0)
        args = [
            "record",
            *scene.arguments(),
            "--size",
            size,
            "--sample-at",
            ",".join(map(str, times)),
        ]
        other = subprocess.check_output(command(player, pack, args), timeout=120)
        assert len(other) == len(times) * stride and actual == other[-len(actual) :]
        print(
            f"{text} at {scene.rate:.0%} matches frame {index + 1}, all {fps} exposures and 4 retakes"
        )


def check_picture_sizes(player, pack, root):
    """Check every export canvas before compression and after encoding."""

    def render(args):
        return subprocess.run(
            command(player, pack, args), capture_output=True, timeout=150, check=True
        ).stdout

    for i, size in enumerate(PICTURE_SIZES):
        scene = Scene(
            light="Last light",
            weather="Clearing",
            spectacles="None",
            fixed=bool(i % 2),
            framing=Framing(135, 25, 75) if i % 2 else None,
        )
        args = ["record", *scene.arguments(), "--size", size.dimensions, "--sample-at", "0,19.5"]
        reference = render(args)
        stride = size.width * size.height * 4
        assert len(reference) == 2 * stride
        image = root / f"{size.dimensions}.png"
        render(scene.still(image, 19.5, size=size.dimensions))
        assert pixels(image) == reference[stride:]
        del reference
        preview = root / f"{size.dimensions}-preview.png"
        render(scene.viewfinder().still(preview, 19.5, size=size.preview))
        header = preview.read_bytes()
        assert (
            "x".join(str(int.from_bytes(header[i : i + 4], "big")) for i in (16, 20))
            == size.preview
        )
        for fps in (30, 60):
            movie = root / f"{size.dimensions}-{fps}.mp4"
            render(scene.clip(movie, 19.5, 1, size=size.dimensions, fps=fps))
            headers = subprocess.check_output(
                ["ffprobe", "-v", "error", "-count_frames", "-show_streams", "-of", "json", movie],
                timeout=30,
            )
            (stream,) = json.loads(headers)["streams"]
            assert (stream["width"], stream["height"]) == (size.width, size.height)
            assert stream["codec_name"] == "h264" and stream["avg_frame_rate"] == f"{fps}/1"
            assert stream["nb_read_frames"] == str(fps) and stream["color_range"] == "tv"
            assert float(stream["duration"]) == 1
            assert all(
                stream[k] == "bt709" for k in ("color_space", "color_transfer", "color_primaries")
            )
            print(
                size.dimensions,
                f"matches the 19.5 s turn, its preview shape and a silent {fps} fps clip",
            )


def check_speed(player, pack, root, fixed):
    scene = Scene(light="Last light", weather="Clearing", spectacles="None", fixed=fixed)
    slow = replace(scene, speed=25)
    path = root / "slow.json"
    path.write_bytes(subprocess.check_output(command(player, pack, slow.opening()), timeout=15))
    assert Scene.from_opening(path.read_bytes()) == slow

    def render(args, *options):
        return subprocess.check_output(
            command(player, pack, ["record", *args, "--size", "320x180", *options]), timeout=60
        )

    # Each frame represents the same eighth of a world second. Even the
    # sub-frame taps must travel through the same air at both speeds.
    size = 320 * 180 * 4
    replay = ["--replay", str(path)]
    for exposures in ("1", "3"):
        options = ["--frames", "9", "--exposures", exposures]
        full = render(scene.arguments(), "--fps", "8", *options)
        assert len(full) == 9 * size and full[:size] != full[-size:]
        assert render(slow.arguments(), "--fps", "2", *options) == full
        assert render(replay, "--fps", "2", *options) == full
        turn = render(
            replay,
            "--fps",
            "2",
            "--frames",
            "1",
            "--from-launch",
            "--at",
            "1",
            "--exposures",
            exposures,
        )
        assert turn == full[-size:]
        if exposures == "1":
            samples = render(replay, "--sample-at", "0,0.125,1")
            assert samples == full[: 2 * size] + full[-size:]
    print(f"Quarter speed preserves the same turn and shutter with fixed={fixed}")


def check_framing(player, pack, root):
    scene = Scene(
        light="Calendar", custom_time=5376900, weather="Fair", spectacles="None", fixed=True
    )

    def run(args):
        return subprocess.check_output(command(player, pack, args), timeout=120)

    def render(settings, size, *extra):
        return run(
            ["record", *settings.arguments(), "--size", size, "--sample-at", "0,6.2", *extra]
        )

    full = render(scene, "1920x1080")
    size = 960 * 540 * 4
    assert len(full) == 8 * size

    def track(settings, size):
        args = ["track", *settings.arguments(), "--size", size, "--sample-at", "0,6.2"]
        for row in run(args).splitlines():
            for band in json.loads(row)["bands"]:
                if band["kind"] == 9:
                    yield from band["samples"]

    original = list(track(scene, "1920x1080"))
    assert len(original) >= 24
    # Check both even and odd origins on the original film. At 200% the
    # selected area has the same pixel density as the 1920 × 1080 picture.
    for left, top, x, y in [(40, 30, 384, 162), (43, 39, 413, 211)]:
        framed = replace(scene, framing=Framing(200, left, top))
        crop = b"".join(
            full[start : start + 960 * 4]
            for n in (0, 1)
            for row in range(y, y + 540)
            for start in [4 * ((1080 * n + row) * 1920 + x)]
        )
        whole = render(framed, "960x540")
        panels = render(framed, "960x540", "--panels", "417x540+0+0,543x540+417+0")
        assert len(whole) == len(crop) == len(panels) == 2 * size
        # The existing panel path draws this exact region on the original film.
        # Equal viewports must give identical pixels. In the full-size viewport,
        # subpixel triangles can cover a different sample at the edge of a bird.
        explicit = render(
            scene, "1920x1080", "--panels", f"960x540+{x}+{y}", "--panel-size", "960x540"
        )
        assert whole == explicit, "framing differs from the same panel on the full film"
        errors = bytes(abs(a - b) for a, b in zip(whole, crop, strict=True))
        above_one = len(errors) - errors.count(0) - errors.count(1)
        assert above_one < len(errors) / 10000 and sum(errors) < len(errors) / 1000
        maximum = max(abs(a - b) for a, b in zip(whole, panels, strict=True))
        assert maximum <= 1, f"odd panel split differs by up to {maximum} levels"
        print(
            f"Frame at {x}, {y} matches the explicit panel exactly. "
            f"Full image has {above_one} channels differing by over one level "
            f"(maximum {max(errors)} of 255). Split maximum {maximum}."
        )
        path = root / "framed.json"
        path.write_bytes(run(framed.opening()))
        assert Scene.from_opening(path.read_bytes()) == framed
        replay = run(["record", "--replay", str(path), "--size", "960x540", "--sample-at", "0,6.2"])
        assert whole == replay
        for a, b in zip(original, track(framed, "960x540"), strict=True):
            assert a[:4] == b[:4] and a[6] == b[6]
            assert abs(2 * a[4] - x / 960 - b[4]) < 1e-5
            assert abs(2 * a[5] - y / 540 - b[5]) < 1e-5
    print("A saved frame preserves the birds and projects them into the selected view")


def check_highlights(player, pack, root):
    scene = Scene(light="Sunset", weather="Clearing", spectacles="None", fixed=True)
    path = root / "highlights.json"

    def run(args):
        return subprocess.check_output(command(player, pack, args), timeout=60)

    def rgb(image):
        assert len(image) == 320 * 180 * 4 and image[3::4] == b"\xff" * (320 * 180)
        data = bytearray(image)
        del data[3::4]
        return bytes(data)

    for dim, extra in (
        (False, []),
        (False, ["--exposures", "5", "--panels", "137x180+0+0,183x180+137+0"]),
        (True, ["--panels", "320x180+0+0", "--panel-size", "320x180"]),
    ):
        plain = replace(scene, dim=dim)
        args = ["record", "--frames", "1", "--size", "320x180", *extra]
        reference = rgb(run([*args, *plain.arguments()]))
        assert max(reference) > 110
        limited = replace(plain, highlights=61)
        path.write_bytes(run(limited.opening()))
        assert Scene.from_opening(path.read_bytes()) == limited
        for local in (43, 83):
            frame = rgb(run([*args, "--replay", str(path), "--highlights", str(local)]))
            limit = min(local, limited.highlights)
            assert frame == highlight_sample(reference, limit)
            assert max(frame) <= 255 * limit // 100
        if not extra:
            output = root / "highlights.png"
            run(limited.still(output, 0, size="320x180"))
            assert rgb(pixels(output)) == frame
    print("The highlight example matches replay, PNG, shutter, split and single-panel captures")


def check_soft_light(player, pack, root):
    """Softening a cue must work with a local switch or a shared opening."""
    from openings import FIGURES, SOFTER

    def run(args):
        return subprocess.check_output(command(player, pack, args), timeout=120)

    size = 480 * 270 * 4
    sample = ["record", "--size", "480x270", "--sample-at", "0,6,10.5,13,28,75"]
    for name, item in SOFTER.items():
        original = next(fig for fig in FIGURES if fig.name == name)
        for fixed in (False, True):
            scene = replace(original.scene, fixed=fixed)
            soft = replace(item.scene, fixed=fixed)
            assert soft == replace(scene, soft_light=True)
            path = root / f"{name}-{fixed}.json"
            path.write_bytes(run(soft.opening()))
            assert Scene.from_opening(path.read_bytes()) == soft
            before = run([*sample, *scene.arguments()])
            after = run([*sample, "--replay", str(path)])
            assert len(before) == len(after) == 6 * size
            assert before[3 * size : 4 * size] != after[3 * size : 4 * size]
            # At full cover the original shadow still reaches the water.
            if name == "eclipse":
                assert before[2 * size : 3 * size] == after[2 * size : 3 * size]
            # The flight continues identically once the cue has passed.
            assert before[-size:] == after[-size:]
            assert after == run([*sample, *scene.arguments(), "--soft-light"])
            output = root / f"{name}-{fixed}.png"
            run(soft.still(output, 13, size="480x270"))
            assert pixels(output) == after[3 * size : 4 * size]
    print("Softer light matches both saved scenes, both cameras and their 13-second stills")


def check_passage_light(player, pack):
    # Long evening at 00:57 from shore. Look through the corridor, below
    # the actual Moon. Use a percentile to tolerate individual wing edges.
    def upper_blue(start, natural=False, light="Custom", weather="Changing"):
        scene = Scene(light=light, custom_time=start, weather=weather, fixed=True)
        if natural:
            scene = replace(scene, spectacles="None")
        args = [
            "record",
            *scene.arguments(),
            "--size",
            "1280x720",
            "--frames",
            "1",
            "--at",
            "57",
            "--from-launch",
        ]
        image = subprocess.check_output(command(player, pack, args), timeout=120)
        assert len(image) == 1280 * 720 * 4
        gap = sorted(
            image[(y * 1280 + x) * 4 + 2] for y in range(408, 504) for x in range(476, 618)
        )
        return gap[len(gap) * 99 // 100]

    base = upper_blue(165900, natural=True)
    night = upper_blue(165900)
    assert base + 5 < night < base + 65, f"Moonlit gap went from {base} to {night}"
    assert upper_blue(117563) < night, "Rain should soften the opening"
    assert upper_blue(1132) > 200, "Lost the sunlit opening by day"
    # 18 March at 17:03:51 UTC. The calendar Sun is above the right ridge.
    fair = upper_blue(6627774, light="Calendar", weather="Fair")
    rain = upper_blue(6627774, light="Calendar", weather="Rain")
    assert rain < 180 and rain < fair < 225, f"Second sun in the gap ({fair}, rain {rain})"
    print(f"The moonlit gap rises from {base} to {night} blue levels during the Passage")


def check_stillness(player, pack, root):
    """The last two samples into the hold are less than a microsecond apart."""
    size = "1024x576"
    stride = 1024 * 576 * 4
    for fixed in (False, True):
        scene = Scene(spectacles="The Stillness", weather="Cycle", weather_minute=240, fixed=fixed)
        timeline = (0, 241, 242, 243, 244)
        samples = ",".join(str(frame / 30) for frame in timeline)
        film = ["record", *scene.arguments(), "--size", size, "--sample-at", samples]
        raw = subprocess.check_output(command(player, pack, film), timeout=120)
        assert len(raw) == 5 * stride
        path = root / f"stillness-{fixed}.png"
        still = scene.still(path, 8.1, size=size)
        subprocess.run(command(player, pack, still), capture_output=True, check=True, timeout=120)
        assert pixels(path) == raw[3 * stride : 4 * stride], f"frame 243, fixed={fixed}"
        # Approach the pause from both directions on one held flight. A
        # reused plan must never stand in for the next exposure's steering.
        frames = (244, 241, 242, 243)
        held = [root / f"held-{fixed}-{index}.png" for index in frames]
        opening = [*scene.still(held[0], frames[0] / 30, size=size), "--hold-shot"]
        requests = scene.retake(held[1], size, rewind_to=frames[1] / 30)
        for target, frame in zip(held[2:], frames[2:], strict=True):
            requests += scene.retake(target, size, advance_to=frame / 30)
        result = subprocess.run(
            command(player, pack, opening),
            input=requests,
            capture_output=True,
            check=True,
            timeout=120,
        )
        assert result.stderr.splitlines().count(b"shot-ready") == len(frames)
        for target, frame in zip(held, frames, strict=True):
            start = timeline.index(frame) * stride
            assert pixels(target) == raw[start : start + stride], (frame, fixed)
    print("Both cameras match frames 241–244 while stepping through The Stillness")


def check_changing(player, pack, root):
    scene = Scene(light="Custom", custom_time=165840, weather="Changing", spectacles="None")
    path = root / "inlet.json"

    def run(args):
        return subprocess.check_output(command(player, pack, args), timeout=120)

    path.write_bytes(run(scene.opening()))
    assert Scene.from_opening(path.read_bytes()) == scene
    args = ["record", "--size", "640x360", "--sample-at", "0,7.2,31.5,96"]
    replay = run([*args, "--replay", str(path)])
    study = run([*args, "--moment", "165840", "--flock", "2048", "--natural"])
    assert replay == study and len(replay) == 4 * 640 * 360 * 4
    print("Changing weather matches four pictures with the original inlet wind and steering")


def check_exclusions(player, pack, root):
    def run(args):
        return subprocess.check_output(command(player, pack, args), timeout=120)

    # Long evening opens beneath the Moon. Remove just the corridor. A
    # second, local exclusion must leave the original file and clock alone.
    opening = Scene(light="Custom", custom_time=165939, weather="Changing")
    filtered = replace(opening, exclude=frozenset({"passage"}))
    path = root / "without the passage.json"
    data = run(filtered.opening())
    path.write_bytes(data)
    assert Scene.from_opening(data) == filtered
    merged = run(["scene", "--replay", str(path), "--exclude", "passage,last"])
    assert Scene.from_opening(merged) == replace(filtered, exclude=frozenset({"passage", "last"}))
    sample = ["record", "--size", "640x360", "--sample-at", "0,14,18,21,27"]
    normal = run([*sample, *opening.arguments(), "--natural"])
    assert len(normal) == 640 * 360 * 4 * 5
    assert run([*sample, "--replay", str(path), "--exclude", "last"]) == normal
    assert run([*sample, *opening.arguments(), "--exclude", "last"]) != normal
    assert path.read_bytes() == data

    # The camera used to drop the Moon during the approach to a skipped
    # Stillness. The flock, steering time and camera must all match.
    opening = replace(opening, custom_time=166356)
    sample = ["record", "--size", "360x640", "--sample-at", "0,7,12,20,28"]
    normal = run([*sample, *opening.arguments(), "--natural"])
    assert len(normal) == 360 * 640 * 4 * 5
    assert run([*sample, *opening.arguments(), "--exclude", "still"]) == normal
    print("Saved and local filters skip the right flight, including the approach to the Moon")


def check_encoder(player, pack, root):
    destination = root / "flight clip.mp4"
    args = ["record", "--size", "320x180", "--frames", "1", "--mp4", str(destination)]
    argv = command(player.absolute(), pack, args)

    def failure(reason, *, keep=False):
        extra = ["--hold-shot", "--flock", "16", "--fps", "30", "--from-launch"] if keep else []
        result = subprocess.run(
            [*argv, *extra],
            stdin=subprocess.DEVNULL,
            check=False,
            env={**os.environ, "PATH": str(root)},
            capture_output=True,
            timeout=30,
        )
        assert result.returncode != 0 and reason in result.stderr and not result.stdout
        assert b"shot-ready" not in result.stderr

    destination.write_bytes(b"keep")
    failure(b"choose a new MP4 destination")
    assert destination.read_bytes() == b"keep"
    destination.unlink()
    failure(b"install FFmpeg with libx264")
    assert not destination.exists()
    encoder = root / "ffmpeg"
    encoder.write_text("#!/bin/sh\n/bin/cat >/dev/null\n")
    encoder.chmod(0o700)
    failure(b"FFmpeg did not save a clip")
    failure(b"FFmpeg did not save a clip", keep=True)
    assert not destination.exists()
    print("The player rejects an existing clip and missing or incomplete encodes")


def check_seasons(player, pack, root):
    """Hold the same sky and birds while the land changes below them."""
    base = Scene(
        light="Calendar", custom_time=2678400, weather="Fair", fixed=True, spectacles="None"
    )
    width, height = 960, 540
    size = f"{width}x{height}"

    def run(scene, *options):
        return subprocess.run(
            command(player, pack, list(options)),
            input=scene.sky_input(),
            capture_output=True,
            check=True,
            timeout=120,
        ).stdout

    def frame(scene, *options):
        raw = run(scene, "record", *scene.arguments(), "--size", size, "--frames", "1", *options)
        assert len(raw) == width * height * 4
        assert raw[3::4] == b"\xff" * (width * height)
        return raw

    noon = replace(base, custom_time=base.custom_time + 48300)
    original = frame(noon)
    held = {}
    for name in ("Winter", "Spring", "Summer", "Autumn"):
        held[name] = frame(replace(noon, season=name))
        # The top strip looks out above the headland. Shadows and sky
        # illumination stay on the original weather and solar clock.
        sky = 4 * width * 70
        assert held[name][:sky] == original[:sky]
    assert len({original, *held.values()}) == 5
    for location, name in ((None, "Winter"), ((-62, -6), "Summer")):
        dated = replace(base, location=location, season="Follow date")
        assert frame(dated) == frame(replace(dated, season=name))
    limited = replace(noon, season="Winter", dim=True, highlights=57)
    dim = frame(limited)
    assert all(max(dim[c::4]) <= 255 * 57 // 100 for c in range(3))
    print("Four seasons share the same sky. February follows the chosen hemisphere.")

    winter = replace(noon, fixed=False, season="Follow date")
    path = root / "season.json"
    path.write_bytes(run(winter, *winter.opening()))
    assert Scene.from_opening(path.read_bytes()) == winter
    record = ["record", "--replay", str(path), "--size", size]
    sequence = run(winter, *record, "--sample-at", "0,2,7.25")
    shot = root / "season.png"
    run(winter, *winter.still(shot, 7.25, size=size))
    assert len(sequence) == 3 * len(original)
    assert pixels(shot) == sequence[-len(original) :]
    tiled = run(winter, *record, "--panels", "417x540+0+0,543x540+417+0", "--frames", "1")
    peak = max(abs(a - b) for a, b in zip(tiled, sequence[: len(original)], strict=True))
    assert peak <= 1, peak
    print(f"Seasonal still matches the moving replay at 7.25 s. Split maximum {peak}.")


def check_private_sky(player, pack, root):
    # Only synthetic values. A player that ignores stdin could pass a check
    # against the fictional inlet, so also render a different hemisphere.
    opening = Scene(light="Calendar", custom_time=5376900, weather="Fair", fixed=True)
    opening = replace(opening, season="Follow date")
    private = replace(opening, location=(-51.234567, 128.765432))
    markers = [str(v).encode() for v in private.location]

    def render(scene, args):
        argv = command(player, pack, args)
        assert not any(value in repr(argv).encode() for value in markers)
        result = subprocess.run(
            argv, input=scene.sky_input(), capture_output=True, check=True, timeout=120
        )
        assert not result.stdout
        assert not any(value in result.stderr for value in markers)

    inlet = root / "inlet.png"
    other = root / "other.png"
    render(opening, opening.still(inlet, 0))
    render(private, private.still(other, 0))
    assert pixels(inlet) != pixels(other)
    data = other.read_bytes()
    offset = 8
    while offset < len(data):
        assert data[offset + 4 : offset + 8] in {b"IHDR", b"sRGB", b"IDAT", b"IEND"}
        offset += 12 + int.from_bytes(data[offset : offset + 4], "big")
    assert offset == len(data)

    out = root / "other.mp4"
    render(private, private.clip(out, 0, 1, clip_mix=(80, 50, 20)))
    check_soundtrack(out)
    tags = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format_tags:stream_tags", "-of", "json", out],
        timeout=15,
    )
    assert not any(value in tags for value in markers)
    assert b"location" not in tags.lower() and b"gps" not in tags.lower()
    assert "format" in json.loads(tags)
    print("Private sky changes the picture without embedding the coordinates in PNG, MP4 or logs")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--player", type=Path, required=True)
    parser.add_argument("--pack", type=Path, required=True)
    parser.add_argument(
        "--many-previews",
        action="store_true",
        help="compare 40 stills from one approach with fresh views from both cameras",
    )
    parser.add_argument(
        "--long-evening",
        action="store_true",
        help="only compare late captures across twenty minutes",
    )
    parser.add_argument(
        "--from-picture",
        action="store_true",
        help="compare late F12 pictures and clips against uninterrupted flight on private Sway",
    )
    parser.add_argument(
        "--from-playback",
        action="store_true",
        help="pause during flight, rewind a second and compare both clips on private Sway",
    )
    parser.add_argument(
        "--step-back",
        action="store_true",
        help="with --from-picture, open one second later and step back all 30 frames",
    )
    parser.add_argument(
        "--rewind",
        action="store_true",
        help="with --from-picture, preview a frame and a minute earlier before recording",
    )
    options = parser.parse_args()
    if options.rewind and not options.from_picture:
        parser.error("--rewind needs --from-picture")
    if options.step_back and not options.from_picture:
        parser.error("--step-back needs --from-picture")
    if options.many_previews:
        with TemporaryDirectory() as folder:
            check_many_previews(options.player, options.pack, Path(folder))
        if not (options.long_evening or options.from_picture or options.from_playback):
            raise SystemExit(0)
    if options.from_playback:
        check_playback(options.player, options.pack)
        if not (options.long_evening or options.from_picture):
            raise SystemExit(0)
    with TemporaryDirectory() as folder:
        if options.long_evening or options.from_picture:
            check_long_evening(
                options.player,
                options.pack,
                Path(folder),
                direct=options.long_evening,
                from_picture=options.from_picture,
                step_back=options.step_back,
                rewind=options.rewind,
            )
            raise SystemExit(0)
        for fixed in (False, True):
            check(options.player, options.pack, Path(folder), fixed)
            check_speed(options.player, options.pack, Path(folder), fixed)
        check_picture_sizes(options.player, options.pack, Path(folder))
        check_held_shot(options.player, options.pack, Path(folder))
        for fps in (30, 60):
            check_clip_positions(options.player, options.pack, Path(folder), fps)
            check_held_clip(options.player, options.pack, Path(folder), fps)
            check_clip_sound(options.player, options.pack, Path(folder), fps)
        check_framing(options.player, options.pack, Path(folder))
        check_highlights(options.player, options.pack, Path(folder))
        check_soft_light(options.player, options.pack, Path(folder))
        check_passage_light(options.player, options.pack)
        check_stillness(options.player, options.pack, Path(folder))
        check_changing(options.player, options.pack, Path(folder))
        check_exclusions(options.player, options.pack, Path(folder))
        check_seasons(options.player, options.pack, Path(folder))
        check_private_sky(options.player, options.pack, Path(folder))
        check_encoder(options.player, options.pack, Path(folder))
