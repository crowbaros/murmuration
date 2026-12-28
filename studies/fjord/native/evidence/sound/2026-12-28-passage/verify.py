"""Check the pictures and five audio mixes in both Passage viewing copies."""

import csv
import hashlib
import json
import math
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
FRAMES = 240
SAMPLES = 384000
TRACKS = ("Flight", "Shore", "Water", "Wind", "Wings")
DIFFERENCES = {"Water": [227, 228, 229, 230], "Wings": [239]}


def read(name):
    with (HERE / name).open() as source:
        return list(csv.DictReader(source))


def sha(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def media(path, *options):
    return subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-xerror",
            "-nostdin",
            "-threads",
            "3",
            "-filter_threads",
            "2",
            "-i",
            path,
            *options,
            "-",
        ],
        timeout=90,
    )


def film(view, measurements, tracks):
    path = HERE / f"{view}.mp4"
    info = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_streams",
                "-show_format",
                "-show_chapters",
                "-of",
                "json",
                path,
            ],
            timeout=20,
        )
    )
    video, *sounds = info["streams"]
    assert not info["chapters"]
    assert float(info["format"]["duration"]) == 8 and video["codec_name"] == "h264"
    assert (video["width"], video["height"]) == (768, 432)
    assert int(video["nb_frames"]) == FRAMES and video["avg_frame_rate"] == "30/1"
    assert video["start_pts"] == 0
    assert float(video["duration"]) == 8 and video["color_range"] == "tv"
    assert all(
        video[k] == "bt709"
        for k in ("color_space", "color_transfer", "color_primaries")
    )
    same = 0
    for i, (name, stream) in enumerate(zip(TRACKS, sounds, strict=True)):
        assert stream["tags"]["handler_name"] == name
        assert stream["codec_name"] == "aac" and stream["channel_layout"] == "stereo"
        assert stream["start_pts"] == 0 and stream["duration_ts"] == SAMPLES
        assert stream["time_base"] == "1/48000" and stream["sample_rate"] == "48000"
        select = ["-map", f"0:a:{i}"]
        packets = media(path, *select, "-c", "copy", "-f", "adts")
        assert hashlib.sha256(packets).hexdigest() == tracks[name]["aac_sha256"]
        # Decoder rounding may vary. Require complete, nonempty stereo and report
        # how many decodes also gave exactly the same signed 16-bit samples.
        samples = media(path, *select, "-f", "s16le")
        assert len(samples) == SAMPLES * 4 and any(samples)
        same += hashlib.sha256(samples).hexdigest() == tracks[name]["decoded_sha256"]
    y = media(
        path,
        "-map",
        "0:v:0",
        "-vf",
        "extractplanes=y",
        "-fps_mode",
        "passthrough",
        "-f",
        "rawvideo",
    )
    size = 768 * 432
    assert len(y) == FRAMES * size and len(measurements) == FRAMES
    for i, item in enumerate(measurements):
        assert int(item["frame"]) == i
        assert (
            hashlib.sha256(y[i * size : (i + 1) * size]).hexdigest()
            == item["view_y_sha256"]
        )
        assert math.isclose(
            10 * math.log10(255**2 / float(item["mse"])), float(item["psnr_db"])
        )
    lowest = min(float(row["psnr_db"]) for row in measurements)
    print(
        f"{view} · {FRAMES} frames · lowest {lowest:.2f} dB · 5 AAC matches · {same} exact PCM decodes"
    )


def levels_by_frame(levels, host):
    assert len(levels) == FRAMES
    for i, row in enumerate(levels):
        assert int(row["frame"]) == i
        assert abs(float(row["clip_s"]) - i / 30) < 0.000001
        assert abs(float(row["world_offset_s"]) - 5 - i / 30) < 0.000001
    for mix in TRACKS:
        for metric in ("rms", "peak"):
            key = f"{mix.lower()}_{metric}_dbfs"
            values = [float(r[key]) if r[key] else -math.inf for r in levels]
            total = (
                max(values)
                if metric == "peak"
                else 10 * math.log10(sum(10 ** (x / 10) for x in values) / FRAMES)
            )
            assert abs(float(host[mix][f"input_{metric}_dbfs"]) - total) <= 0.001
    return max(
        (r for r in levels if r["wings_rms_dbfs"]),
        key=lambda r: float(r["wings_rms_dbfs"]),
    )["frame"]


def first_takes(frames, host):
    """The exceptional RGBA frames were hashed before encoding, then discarded."""
    for name, changed in DIFFERENCES.items():
        other = read(f"{name}.csv")
        assert sha(HERE / f"{name}.csv") == host[name]["frames_sha256"]
        assert [
            i for i, (a, b) in enumerate(zip(frames, other, strict=True)) if a != b
        ] == changed
    luma = read("water-luma.csv")
    assert len(luma) == FRAMES
    for i, row in enumerate(luma):
        assert int(row["frame"]) == i
        assert int(row["rgba_same"]) == (i not in DIFFERENCES["Water"])
        assert (row["ref_y_sha256"] == row["test_y_sha256"]) == (i < 226)
        assert (int(row["changed_y"]) > 0) == (i >= 226)
        if i >= 226:
            assert math.isclose(
                10 * math.log10(255**2 / float(row["mse"])), float(row["psnr_db"])
            )
    repeats = read("repeats.csv")
    assert [(r["mix"], int(r["take"])) for r in repeats] == [
        ("Flight", 2),
        ("Quiet", 2),
        ("Water", 2),
        ("Water", 3),
        ("Wings", 2),
        ("Wings", 3),
    ]
    for row in repeats:
        mix = row["mix"]
        for key in ("frames_sha256", "h264_sha256"):
            assert row[key] == host["Flight"][key]
        for key in ("pcm_sha256", "aac_sha256"):
            assert row[key] == host[mix][key]
        assert (row["mp4_sha256"] != host[mix]["mp4_sha256"]) == (mix == "Water")
    print("Five exceptional input pictures · six full repeats matched the reference")


def check():
    tracks, levels, copies = map(read, ("tracks.csv", "levels.csv", "viewing.csv"))
    assert len(tracks) == 14 and len(copies) == len(levels) == 2 * FRAMES
    for mix in TRACKS:
        a, b = [r for r in tracks if r["build"] == "host" and r["mix"] == mix]
        for k in ("pcm_sha256", "aac_sha256"):
            assert (a[k] == b[k]) == (mix in ("Water", "Wind"))
    for view in ("Moving", "Shore"):
        scene = HERE / f"{view}.json"
        data = json.loads(scene.read_bytes())
        assert data["locked"] == (view == "Shore") and data["mark"] == "0:05:00"
        assert data["moment_s"] == "691" and data["seed"] == 9801
        assert (
            data["cue"] == "passage"
            and data["weather"] == "rain"
            and data["flock"] == 2048
        )
        assert not {"mix", "clip_mix", "location", "audio"}.intersection(data)
        frames = read(f"{view}.csv")
        assert [int(r["frame"]) for r in frames] == list(range(FRAMES))
        assert len({r["rgba_sha256"] for r in frames}) == FRAMES
        related = [r for r in tracks if r["camera"] == view]
        host = {r["mix"]: r for r in related if r["build"] == "host"}
        assert host.keys() == {"Quiet", *TRACKS}
        flight = host["Flight"]
        assert all(r["scene_sha256"] == sha(scene) for r in related)
        (void,) = [r for r in related if r["build"] == "void"]
        assert {**void, "build": "host"} == flight
        for name, row in host.items():
            if name == "Quiet":
                assert not row["aac_sha256"] and not row["pcm_sha256"]
            else:
                assert row["correlation_lag_samples"] == "0"
            if view != "Moving" or name not in DIFFERENCES:
                assert row["frames_sha256"] == sha(HERE / f"{view}.csv")
            assert (row["h264_sha256"] != flight["h264_sha256"]) == (
                view == "Moving" and name == "Water"
            )
        peak = levels_by_frame([r for r in levels if r["camera"] == view], host)
        print(f"{view} · peak wing RMS at frame {peak}")
        assert peak == "108"
        if view == "Moving":
            first_takes(frames, host)
        film(view, [r for r in copies if r["camera"] == view], host)


if __name__ == "__main__":
    check()
