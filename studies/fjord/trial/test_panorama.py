import io
import json
import shutil
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from builds import sha
from screening.audit import compare_windows, decode
from screening.build import media, reels
from screening.capture import native_command, span, span_encoder
from screening.shots import FILMS, PANORAMAS, selected
from walls import CASES


def video(*frames):
    return io.BytesIO(bytes(c for frame in frames for p in frame for c in (p, p, p)))


class Panoramas(unittest.TestCase):
    @unittest.skipUnless(shutil.which("ffmpeg"), "Needs FFmpeg")
    def test_grey_is_the_same_in_an_odd_width_overview_and_both_panel_sizes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "grey.y4m"
            for width, reduction in ((667, 4), (480, 8), (180, 8)):
                with self.subTest(width=width):
                    w, h = width * reduction, 16 * reduction
                    path.write_bytes(
                        f"YUV4MPEG2 W{w} H{h} F60:1 Ip A1:1 C420jpeg XCOLORRANGE=LIMITED\n".encode()
                        + b"FRAME\n"
                        + bytes([120]) * (w * h)
                        + bytes([128]) * (w * h // 2)
                    )
                    with decode(path, width, 16) as stream:
                        pixels = stream.read()
                    self.assertEqual(len(pixels), width * 16 * 3)
                    self.assertEqual(set(pixels), {round((120 - 16) * 255 / 219)})

    def test_one_stream_carries_every_panel_at_the_same_world_time(self):
        args = SimpleNamespace(binary="fjord", pack="Fjord.pack")
        self.assertEqual(
            {film.layout for film in PANORAMAS},
            {"dual", "triple", "landscape-portrait", "stacked"},
        )
        for film in PANORAMAS:
            canvas, panels, _, _ = CASES[film.layout]
            n = len(panels)
            for fixed in (False, True):
                shot = film.shot(fixed)
                expected = [list(p) for p in panels]
                self.assertEqual(
                    (shot["width"], shot["height"]), tuple(x // n for x in canvas)
                )
                self.assertEqual(shot["canvas"], list(canvas))
                self.assertEqual(shot["locked"], fixed)
                self.assertEqual(shot["panels"], expected)
                cmd = native_command(args, shot)
                self.assertEqual(
                    cmd[cmd.index("--size") + 1], f"{canvas[0]}x{canvas[1]}"
                )
                self.assertEqual("--locked" in cmd, fixed)
                self.assertEqual(
                    cmd[cmd.index("--panels") + 1].split(","),
                    [f"{w}x{h}+{x}+{y}" for x, y, w, h in panels],
                )
                files = [film.stem(view, fixed) + ".mp4" for view in film.windows]
                for key, bounds in zip(list(film.windows)[1:], expected, strict=True):
                    part = film.shot(fixed, key)
                    self.assertEqual(
                        part,
                        {
                            **shot,
                            "width": bounds[2],
                            "height": bounds[3],
                            "crop": bounds,
                        },
                    )
                for codec in ("libx264", "h264_nvenc"):
                    cmd = span_encoder(shot, files, codec)
                    self.assertEqual(
                        cmd[cmd.index("-video_size") + 1], f"{canvas[0]}x{canvas[1]}"
                    )
                    graph = cmd[cmd.index("-filter_complex") + 1]
                    self.assertIn(f"scale={canvas[0] // n}:{canvas[1] // n}:", graph)
                    for x, y, w, h in panels:
                        self.assertIn(f"crop={w}:{h}:{x}:{y}", graph)
                    self.assertEqual(cmd.count("-map"), n + 1)
                    self.assertEqual(cmd.count(codec), n + 1)
                    for option in ("-maxrate", "-bufsize"):
                        values = [
                            cmd[k + 1] for k, field in enumerate(cmd) if field == option
                        ]
                        self.assertEqual(
                            values, ["300M"] * (n + 1) if codec == "h264_nvenc" else []
                        )
                    for i, file in enumerate(files):
                        self.assertIn(file, cmd)
                        self.assertIn(f"[view{i}]", cmd)
                    with self.assertRaises(ValueError):
                        span_encoder(shot, files[1:], codec)

    def test_missing_panorama_is_optional_until_a_view_is_present(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "films"
            folder.mkdir()
            self.assertEqual(list(selected(root, None)), FILMS)
            film = PANORAMAS[0]
            self.assertEqual(list(selected(root, [film.name])), [film])
            path = folder / (film.stem("right", True) + ".mp4")
            path.write_bytes(b"frame")
            self.assertEqual(list(selected(root, None)), FILMS + [film])
            record = {
                "engine": "native",
                "shot": film.shot(True, "right"),
                "bytes": 5,
                "sha256": sha(path),
                "pack": "pack",
            }
            path.with_suffix(".json").write_text(json.dumps(record))
            with patch("screening.build.verify") as check:
                self.assertEqual(
                    media(root, film, "right", True, set())["height"], 2160
                )
                check.assert_called_once_with(path, (3840, 2160), film.frames)
            for other in (
                film.shot(True, "left"),
                film.shot(False, "right"),
                film.shot(True),
            ):
                path.with_suffix(".json").write_text(
                    json.dumps({**record, "shot": other})
                )
                with self.assertRaises(ValueError):
                    media(root, film, "right", True, set())

    def test_interrupted_panorama_keeps_verified_views(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("films", "logs"):
                (root / name).mkdir()
            for name in ("pack", "player"):
                (root / name).write_bytes(name.encode())
            args = SimpleNamespace(
                output=root, pack=root / "pack", binary=root / "player", codec="libx264"
            )
            film = replace(PANORAMAS[1], frames=10)
            attempts = []

            def draw(opts, shot, log, command):
                attempts.append(shot)
                for file in command:
                    if isinstance(file, Path):
                        file.write_bytes(f"{len(attempts)} {file.name}".encode())

            with (
                patch("screening.capture.pipe_frames", draw),
                patch("screening.capture.verify", side_effect=[{}, InterruptedError()]),
                self.assertRaises(InterruptedError),
            ):
                span(args, film, True)
            clips = [
                root / "films" / (film.stem(v, True) + ".mp4") for v in film.windows
            ]
            self.assertEqual(list((root / "films").glob("*.mp4")), clips[:1])
            with (
                patch("screening.capture.pipe_frames", draw),
                patch("screening.capture.verify", return_value={}),
            ):
                span(args, film, True)
                span(args, film, True)
                self.assertEqual(attempts, [film.shot(True)] * 2)
                self.assertEqual([f.read_bytes()[0] for f in clips], list(b"1222"))
                clips[-1].write_bytes(b"changed")
                with self.assertRaises(ValueError):
                    span(args, film, True)

    def test_crossing_times_agree_in_detail_and_panorama(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "eyes.json").write_text("{}")
            (root / "crossing").mkdir()
            report = root / "crossing/crossing.json"
            data = {
                "pack": "matching",
                "begin": 32.75,
                "fps": 60,
                "crop": [2560, 128, 2560, 1440],
                "moving": {"crossing": 58, "time": 32.75 + 58 / 60},
                "shore": {"crossing": 56, "time": 32.75 + 56 / 60},
            }
            with (
                patch("screening.build.media", return_value={"src": "any.mp4"}),
                patch("screening.build.poster"),
            ):
                for key, frames in [("crossing", [58, 56]), ("wide-pass", [439, 437])]:
                    report.write_text(json.dumps(data))
                    (item,) = reels(root, [key], {}, {"matching"})
                    self.assertEqual(item["centre"], frames)
                    for change in (
                        {"pack": "different"},
                        {"begin": 32.5},
                        {"fps": 30},
                        {"crop": [0, 0, 100, 100]},
                        {"shore": {"crossing": 55, "time": data["shore"]["time"]}},
                        {"moving": {"crossing": 150, "time": 35.25}},
                    ):
                        report.write_text(json.dumps({**data, **change}))
                        with self.assertRaises(ValueError):
                            list(reels(root, [key], {}, {"matching"}))

    def test_overview_compares_each_row_of_each_frame_with_the_right_panel(self):
        a, b = [2, 12, 42, 104], [3, 14, 43, 110]
        left = ([2, 42], [4, 44])
        right = ([12, 104], [14, 110])
        views = [(0, 0, 2, 2), (0, 0, 1, 2), (1, 0, 1, 2)]
        change, pairs = compare_windows(
            [video(a, b), video(*left), video(*right)], 2, views
        )
        np.testing.assert_array_equal(pairs, [[0, 0], [1, 0]])
        np.testing.assert_array_equal(change, [[2.5, 2, 4]])
        for streams in (
            [video(a, b), video(*right), video(*left)],
            [video(a), video(*left), video(*right)],
            [video(a, b), video(*left), video(*right, *right)],
            [video(a, b), video(*left)],
        ):
            with self.assertRaises(ValueError):
                compare_windows(streams, 2, views)

    def test_panels_follow_their_own_bounds_in_a_gapped_or_vertical_canvas(self):
        views = [(0, 0, 4, 3), (0, 1, 2, 1), (3, 0, 1, 3)]
        held = [0, 0, 0, 11, 40, 50, 0, 12, 0, 0, 0, 13]
        paths = [
            video(held, held),
            video([40, 50], [40, 50]),
            video([11, 12, 13], [11, 12, 13]),
        ]
        changes, pairs = compare_windows(paths, 2, views)
        np.testing.assert_array_equal(changes, [[0, 0, 0]])
        np.testing.assert_array_equal(pairs, [[0, 0], [0, 0]])
        for bad in [(1, 1, 2, 1), (0, 0, 2, 1), (-1, 1, 2, 1), (3, 1, 2, 1)]:
            for stream in paths:
                stream.seek(0)
            with self.assertRaises(ValueError):
                compare_windows(paths, 2, [views[0], bad, views[2]])
        views = [(0, 0, 2, 4), (0, 0, 2, 2), (0, 2, 2, 2)]
        whole = [4, 5, 6, 7, 21, 22, 23, 24]
        top, bottom = whole[:4], whole[4:]
        _, pairs = compare_windows([video(whole), video(top), video(bottom)], 1, views)
        np.testing.assert_array_equal(pairs, [[0, 0]])
        with self.assertRaises(ValueError):
            compare_windows([video(whole), video(bottom), video(top)], 1, views)
