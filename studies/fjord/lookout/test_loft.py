import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

import check_loft
import loft
import loft_gallery
import loft_live
import loft_take
from choreography import FPS, MARKS, SECONDS, framing, membrane
from plumage import BONES, SIZE, pose


def sample(index, track):
    seconds = index / FPS
    camera = framing(seconds, track)
    origin = np.asarray(camera.eye) * 0.01
    direction = camera.target - origin * 100
    direction = direction / np.linalg.norm(direction)
    bones = {}
    animation = pose(seconds)
    for name, (pivot, parent) in BONES.items():
        angle, offset = animation.get(name, ((0, 0, 0), (0, 0, 0)))
        position = (pivot - (BONES[parent][0] if parent else 0)) * SIZE + offset
        rotation = Rotation.from_euler("xyz", angle, degrees=True).as_quat()
        bones[name] = [(position / 100).tolist(), (-rotation).tolist()]
    return [
        index,
        origin[[0, 2, 1]].tolist(),
        direction[[0, 2, 1]].tolist(),
        np.rad2deg(2 * np.arctan2(18, camera.focal)),
        camera.focus / 100 + 0.046,
        camera.focus / 100 - 0.055,
        membrane(seconds),
        seconds,
        seconds,
        bones,
    ]


class GodotPortrait(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def test_transfer_has_only_required_assets(self):
        source = self.root / "exports"
        source.mkdir()
        (source / "unrelated.blend").touch()
        for name in loft.ART:
            (source / name).touch()
        destination = self.root / "record"
        stage = loft.prepare(source, destination)
        self.assertFalse((stage / "art/unrelated.blend").exists())
        settings = (stage / "art/Witness.fbx.import").read_text()
        self.assertIn("fbx/importer=0", settings)
        self.assertIn("animation/fps=60", settings)
        self.assertIn('"optimizer/enabled":false', settings)
        self.assertIn(
            "mipmaps/generate=true", (stage / "art/North.png.import").read_text()
        )
        (stage / "Lookout.tscn").write_text("artist edit")
        with self.assertRaises(FileExistsError):
            loft.prepare(source, destination)
        self.assertEqual((stage / "Lookout.tscn").read_text(), "artist edit")

    def test_missing_geometry_leaves_no_partial_destination(self):
        destination = self.root / "record"
        with self.assertRaises(FileNotFoundError):
            loft.prepare(self.root / "missing", destination)
        self.assertFalse(destination.exists())

    def test_cameras_and_membrane(self):
        data = loft.gesture()
        self.assertEqual(set(data["cameras"]), {"Approach", "Close", "Shore"})
        for name, track in check_loft.CAMERAS.items():
            for instant, *values in data["cameras"][name]:
                self.assertEqual(values, list(framing(instant, track)))
        self.assertEqual(data["cameras"]["Approach"][-1][0], SECONDS)
        self.assertEqual(len(data["cameras"]["Shore"]), 1)
        self.assertEqual(len(data["cameras"]["Close"]), 1)
        t, y = zip(*data["blinks"], strict=True)
        times = np.arange(FPS * SECONDS + 1) / FPS
        np.testing.assert_allclose(
            np.interp(times, t, y), [membrane(at) for at in times], atol=1e-12
        )

    def test_seek_checks_reject_wrong_bone_lens_blink_sky_and_water(self):
        path = self.root / "poses.json"
        data = {
            shot: {
                "duration": SECONDS,
                "rate": 1 / FPS,
                "marks": {title: i / FPS for i, title in MARKS.items()},
                "samples": [sample(i, track) for i in check_loft.STEPS],
            }
            for shot, track in check_loft.CAMERAS.items()
        }
        path.write_text(json.dumps(data))
        self.assertEqual(check_loft.verify(path).keys(), data.keys())
        samples = data["Approach"]["samples"]
        for key in (3, 6, 7, 8):
            with self.subTest(key=key):
                saved = samples[-1][key]
                samples[-1][key] += 0.05
                path.write_text(json.dumps(data))
                with self.assertRaisesRegex(ValueError, "frame 339"):
                    check_loft.verify(path)
                samples[-1][key] = saved
        samples[190][-1]["Near"][0][2] += 0.001
        path.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "frame 190"):
            check_loft.verify(path)
        samples.pop()
        path.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "timeline"):
            check_loft.verify(path)

    def test_capture_requires_forward_plus_and_a_finished_camera(self):
        log = "Vulkan 1.4 - Forward+ - Using Device\nClose complete · 720\n"
        loft_take.verify_log(log, "Close", 720)
        for bad in (
            log.replace("Forward+", "Mobile"),
            log.replace("720", "719"),
            log + "SHADER ERROR: bad mapping",
            log + "WARNING: invalid parameter",
        ):
            with self.assertRaises(RuntimeError):
                loft_take.verify_log(bad, "Close", 720)

    def test_frame_delivery_checks_size_before_releasing_a_slot(self):
        path = self.root / "0004.rgba"
        path.write_bytes(b"short")
        with self.assertRaises(ValueError):
            loft_take.receive(self.root, 4, (2, 1), None)
        data = bytes(range(8))
        path.write_bytes(data)
        self.assertEqual(loft_take.receive(self.root, 4, (2, 1), None), data)
        self.assertFalse(path.exists())

    def test_retained_films_are_immutable(self):
        src = self.root / "source"
        dst = self.root / "copy"
        src.write_bytes(b"source frame")
        expected = loft_gallery.finish.sha(src)
        loft_gallery.finish.copy_checked(src, dst, expected)
        loft_gallery.finish.copy_checked(src, dst, expected)
        dst.write_bytes(b"revised frame")
        with self.assertRaises(FileExistsError):
            loft_gallery.finish.copy_checked(src, dst, expected)
        src.write_bytes(b"other frame")
        with self.assertRaises(ValueError):
            loft_gallery.finish.copy_checked(src, self.root / "backup", expected)
        self.assertEqual(dst.read_bytes(), b"revised frame")

    def test_visible_lid_samples_use_the_interpolated_pose_after_discards(self):
        timestamps = (3.15, 3.16, 8.59, 8.61, 8.6469, 8.72)
        keys = np.arange(FPS * SECONDS + 1) / FPS
        levels = np.interp(timestamps, keys, [membrane(t) for t in keys])
        readings = [
            [t, 0, 0, 0, 1, level] for t, level in zip(timestamps, levels, strict=True)
        ]
        events = [
            {"world_s": str(t), "panel": "0", "frame": str(i), "submission": str(i)}
            for i, t in enumerate(timestamps, 1)
        ]
        feedback = {
            (0, i, i): None if i == 1 else (i * 16_666_666, 0, 0) for i in range(1, 7)
        }
        self.assertGreater(membrane(timestamps[4]), 0.5)
        self.assertLess(levels[4], 0.5)
        self.assertEqual(
            loft_live.lid_samples(events, readings, (feedback, {})), [1, 2]
        )
        feedback[(0, 2, 2)] = None
        self.assertEqual(
            loft_live.lid_samples(events, readings, (feedback, {})), [0, 2]
        )

    def test_live_gesture_must_match_presentation_stamps(self):
        stamps = [-1, 0, 1.65, 190 / 60, 5.65, 559 / 60, 700 / 60, 12, 12.4]
        events = [{"world_s": str(at)} for at in stamps]
        readings = []
        for t in stamps:
            _, p, _, angle, far, _, blink, sea, _, bones = sample(
                max(0, min(12, t)) * FPS, "moving"
            )
            readings.append([t, *bones["Gaze"][1], blink, sea, angle, far, *p])
        report = loft_live.motion("moving", events, readings)
        self.assertGreater(report["yaw_span_deg"], 35)
        self.assertEqual(report["drawn_blinks"], 1)
        with self.assertRaisesRegex(ValueError, "Unmatched pose"):
            loft_live.motion("moving", events[::-1], readings)
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            loft_live.motion("moving", events, readings[:-1])
        with self.assertRaisesRegex(ValueError, "lens_deg|focus_mm"):
            loft_live.motion("fixed", events, readings)
        for key in (1, 5, 6, 7, 8, 9):
            with self.subTest(key=key):
                adjusted = [row[:] for row in readings]
                adjusted[4][key] += 0.08
                with self.assertRaisesRegex(ValueError, "Check Godot"):
                    loft_live.motion("moving", events, adjusted)

    def test_instrumentation_stays_in_a_separate_project(self):
        path = self.root / "artist"
        (path / ".godot/imported").mkdir(parents=True)
        (path / "tools").mkdir()
        (path / "Lookout.tscn").write_text("clean")
        observer = self.root / "observer"
        observer.write_bytes(b"observer")
        with self.assertRaises(ValueError):
            loft_live.prepare(path, observer, path / "nested")
        stage = self.root / "output"
        loft_live.prepare(path, observer, stage)
        self.assertFalse((path / "tools/live.gd").exists())
        self.assertFalse((path / "runtime").exists())
        self.assertEqual((stage / "Lookout/Lookout.tscn").read_text(), "clean")
        sources = json.loads((stage / "inputs.json").read_text())
        self.assertIn("tools/live.gd", sources)
        self.assertIn("runtime/libfjord_godot.so", sources)
        with self.assertRaises(FileExistsError):
            loft_live.prepare(path, observer, stage)

    def test_gallery_preserves_the_source_and_encoding_checks(self):
        source = self.root / "original"
        copy = self.root / "screening"
        for folder in (source, copy):
            loft_gallery.finish.prepare(folder)
        files = {"checks/conditions.json", "The Fjord.html"}
        for track in check_loft.CAMERAS.values():
            for renderer in ("native", "unreal", "cycles"):
                files.update(f"stills/{renderer}-{track}-{i}.png" for i in MARKS)
            for key in ("native", "unreal", "cycles", *loft_gallery.finish.PAIRS):
                files.update((f"films/{key}-{track}.mp4", f"checks/{key}-{track}.json"))
            for key in loft_gallery.finish.PAIRS:
                report = loft_gallery.finish.pair_report(source, track, key)
                files.add(str(report.relative_to(source)))
        records = []
        for name in sorted(files):
            path = source / name
            path.write_text(name)
            records.append(f"{loft_gallery.finish.sha(path)}  {name}\n")
        (source / "SHA256SUMS").write_text("".join(records))
        loft_gallery.prior(source, copy)
        for name in sorted(files):
            self.assertEqual((copy / name).read_text(), name)
        (source / "checks/conditions.json").write_text("different lighting")
        with self.assertRaisesRegex(ValueError, "Source does not match"):
            loft_gallery.prior(source, copy)

    def test_live_window_and_vulkan_texture_must_both_match_the_output(self):
        for width, height in ((1920, 800), (3840, 1600)):
            mode = {"width": width, "height": height}
            line = f"Window {width}x{height} · Vulkan {width}x{height}"
            loft_live.check_surface(line + "\n", mode)
            wrong = f"{width * 2}x{height * 2}"
            for bad in (
                "",
                f"Window {width}x{height} · Vulkan {wrong}",
                f"Window {wrong} · Vulkan {width}x{height}",
                line + "\n" + line,
            ):
                with self.assertRaisesRegex(ValueError, "surface"):
                    loft_live.check_surface(bad, mode)
