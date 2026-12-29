import json
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from scene import (
    EPOCH,
    ILLUSTRATIONS,
    PICTURE_SIZES,
    SPECTACLES,
    Framing,
    Scene,
    available_spectacles,
    calendar_text,
    calendar_time,
    capture_text,
    capture_time,
    command,
    coordinates,
    highlight_sample,
    world_time,
)


def value(args, flag):
    return args[args.index(flag) + 1]


class SceneTest(unittest.TestCase):
    def test_sixty_fps_exposures_reopen_at_all_speeds(self):
        for tick in range(7_194_000, 7_200_001):
            instant = tick / 6000
            self.assertEqual(capture_time(capture_text(instant, frames=True)), instant)
            self.assertEqual(capture_time(capture_text(instant)), instant)
        self.assertEqual(capture_text(117037 / 6000), "0:19:15.185")
        for bad in ("0:19:15.181", "0:19:15.1850", "20:00:00.005"):
            with self.assertRaises(ValueError):
                capture_time(bad)
        for percent in range(25, 101):
            scene = Scene(light="Last light", weather="Clearing", speed=percent)
            for first in (0, 117037 / 6000, 19.5, 1000.001):
                for frame in (0, 1, 2, 29, 30, 59, 60, 1799):
                    instant = scene.clip_frame_time(first, frame, fps=60)
                    self.assertEqual(instant, (round(first * 6000) + percent * frame) / 6000)
                    mark = scene.preview_scene(instant).mark
                    self.assertEqual(capture_time(mark), instant)
                    self.assertEqual(scene.clip_mark(mark, fps=60).frame(first), frame)
            self.assertEqual(
                scene.clip_frame_time(19.5, 59), scene.clip_frame_time(19.5, 118, fps=60)
            )
        gentle = replace(scene, gentle=True)
        self.assertEqual(gentle.clip_frame_time(0, 1, fps=60), 48 / 6000)
        self.assertEqual(scene.clip_frame_time(1199, 60, fps=60), 1200)
        self.assertIsNone(scene.clip_frame_time(1199, 61, fps=60))

    def test_sixty_fps_placement_has_a_real_last_frame_and_never_precedes_launch(self):
        for speed in range(25, 101):
            scene = Scene(speed=speed)
            for text in ("0:00:00.50", "0:00.001", "0:12:02.185", "19:59:29.995", "20:00:00"):
                point = scene.clip_mark(text, fps=60)
                target = capture_time(text)
                limit = round(target * 6000) // speed
                for length in (1, 3, 12, 30):
                    starts = point.starts(length)
                    for place, frame in (
                        ("start", 0),
                        ("middle", 30 * length),
                        ("end", 60 * length - 1),
                    ):
                        first = capture_time(starts[place])
                        index = min(frame, limit)
                        self.assertEqual(point.frame(first), index)
                        self.assertEqual(scene.clip_frame_time(first, index, fps=60), target)
                        self.assertTrue(point.in_clip(first, 60 * length))
                    lead = min(6, length / 2)
                    first = capture_time(point.approach(lead))
                    self.assertEqual(point.frame(first), min(limit, round(lead * 60)))

    def test_a_clip_can_double_the_frame_count_without_changing_duration_or_sound(self):
        scene = Scene(light="Last light", weather="Clearing", speed=37)
        mix = (75, 20, 95)
        fast = scene.clip("rain.mp4", 19.5, 30, fps=60, clip_mix=mix)
        self.assertEqual(value(fast, "--fps"), "60")
        self.assertEqual(value(fast, "--frames"), "1800")
        self.assertEqual(value(fast, "--clip-mix"), "75,20,95")
        self.assertEqual(value(fast, "--at"), "19.5")
        held = json.loads(scene.retake("rain.mp4", "640x360", 30, fps=60, clip_mix=mix))
        self.assertEqual((held["fps"], held["seconds"]), (60, 30))
        self.assertEqual(held["clip_mix"], list(mix))
        self.assertNotIn("fps", json.loads(scene.retake("rain.mp4", "640x360", 30)))
        self.assertIsNone(scene.retake("frame.png", "640x360", fps=60))
        still = scene.retake("frame.png", "640x360", precise=True, advance_to=117037 / 6000)
        self.assertEqual(json.loads(still)["advance_to"], "0:19:15.185")
        self.assertIsNone(scene.retake("frame.png", "640x360", advance_to=117037 / 6000))
        for rate in (0, 29, 31, 120, "60", 60.0, True):
            with self.assertRaises(ValueError):
                scene.clip("rain.mp4", 0, 1, fps=rate)
            with self.assertRaises(ValueError):
                scene.clip_mark("0:10", fps=rate)
            with self.assertRaises(ValueError):
                scene.clip_frame_time(0, 1, fps=rate)
            self.assertIsNone(scene.retake("rain.mp4", "640x360", 1, fps=rate))

    def test_half_frames_and_hundredths_round_trip_without_moving_the_clock(self):
        for tick in range(3_597_000, 3_600_001):
            time = tick / 3000
            self.assertEqual(capture_time(capture_text(time)), time)
            self.assertEqual(capture_time(capture_text(time, frames=True)), time)
        for text, value in (
            ("0:12:00.50", 721 / 60),
            ("0:19:15.37", 58537 / 3000),
            ("19:59:29.99", 3599999 / 3000),
        ):
            self.assertEqual(capture_time(text), value)
            self.assertEqual(capture_text(value, frames=True), text)
        for invalid in (
            "0:59:30.00",
            "0:59:01.1",
            "0:00:01.",
            "20:00:00.01",
            "0:00:01.001",
            "0:01:00.-1",
            "0:00:01.０５",
            "0:00:01.50.00",
        ):
            with self.assertRaises(ValueError):
                capture_time(invalid)

    def test_put_the_paused_picture_at_the_start_middle_or_end_of_a_clip(self):
        picture = Scene().clip_mark("0:19:15")
        self.assertEqual(
            picture.starts(12), {"start": "0:19:15", "middle": "0:13:15", "end": "0:07:16"}
        )
        self.assertEqual(picture.frame(capture_time("0:07:16")), 359)
        self.assertEqual(picture.frame(19.5), 0)
        self.assertEqual(picture.frame(19.6), -3)
        self.assertEqual(picture.frame(0), 585)
        self.assertIsNone(picture.frame(19.499))
        self.assertEqual(Scene().clip_mark("19.5").starts(1)["start"], "0:19.5")
        self.assertEqual(Scene().clip_mark("0:00:05").starts(12)["end"], "0:00:00")

    def test_placing_a_picture_preserves_the_exact_exposure_at_every_speed(self):
        for text in (
            "0:00:00",
            "0:00.001",
            "0:09:02",
            "0:19.507",
            "0:19:15.37",
            "13:36:10",
            "20:00:00",
        ):
            target = round(capture_time(text) * 3000)
            for percent in range(25, 101):
                mark = Scene(speed=percent).clip_mark(text)
                for seconds in (1, 3, 12, 30):
                    length = seconds * 30
                    available = range(min(length, target // percent + 1))
                    choices = mark.starts(seconds)
                    lead = min(6, seconds / 2)
                    start = capture_time(mark.approach(lead))
                    self.assertEqual(mark.frame(start), max(i for i in available if i <= lead * 30))
                    self.assertEqual(set(choices), {"start", "middle", "end"})
                    for place, n in (("start", 0), ("middle", length // 2), ("end", length - 1)):
                        start = capture_time(choices[place])
                        actual = mark.frame(start)
                        self.assertIn(actual, available)
                        self.assertEqual(abs(n - actual), min(abs(n - i) for i in available))
                        self.assertEqual(
                            (round(start * 3000) + actual * percent) / 3000, capture_time(text)
                        )

    def test_paused_clip_frame_keeps_the_exact_exposure_and_only_shares_exact_times(self):
        for speed in range(25, 101):
            scene = Scene(light="Last light", weather="Clearing", speed=speed)
            for first in ("0:00:00", "0:00.001", "0:56:29", "0:19.507", "13:30:10"):
                start = capture_time(first)
                for frame in (0, 1, 2, 15, 30, 179, 180, 359, 899):
                    ticks = round(start * 3000) + frame * speed
                    offset = scene.clip_frame_time(start, frame)
                    self.assertEqual(offset, ticks / 3000)
                    self.assertEqual(float(value(scene.still("turn.png", offset), "--at")), offset)
                    share = scene.preview_scene(offset)
                    self.assertEqual(capture_time(share.mark), offset)
                    self.assertEqual(scene.clip_mark(share.mark).frame(start), frame)

    def test_the_other_camera_keeps_the_flight_and_leaves_fixed_framing_alone(self):
        moving = Scene(
            light="Custom",
            custom_time=165900,
            weather="Cycle",
            weather_minute=150,
            speed=37,
            highlights=61,
            soft_light=True,
            exclude=frozenset({"passage"}),
        )
        fixed = replace(moving, fixed=True, framing=Framing(125, 60, 50))
        self.assertEqual(moving.other_camera(), replace(fixed, framing=None))
        self.assertEqual(fixed.other_camera(), moving)
        self.assertEqual(fixed.framing, Framing(125, 60, 50))
        for original in (moving, fixed):
            other = original.other_camera()
            self.assertIsNone(replace(original, gentle=True).other_camera())
            self.assertEqual(other.shot_key(19.5), original.shot_key(19.5))
            self.assertEqual(other.clip_frame_time(19.5, 17), original.clip_frame_time(19.5, 17))
            self.assertEqual(
                other.preview_scene(other.clip_frame_time(19.5, 17)).mark, "0:19:21.29"
            )
            saved = other.preview_scene(19.5, frames=True)
            self.assertEqual(saved.mark, "0:19:15")
            self.assertEqual("--locked" in saved.opening(), not original.fixed)
            self.assertNotIn("--framing", saved.opening())
            self.assertIsNone(replace(original, sampled_light=True).other_camera().preview_scene(2))
            private = replace(original, light="Calendar", location=(43, -2)).other_camera()
            self.assertIsNone(private.shot_key(19.5))
            self.assertIsNone(private.preview_scene(19.5))
            self.assertEqual(json.loads(private.sky_input()), [43, -2])

    def test_paused_clip_honours_gentle_private_light_and_the_end_of_the_approach(self):
        scene = Scene(light="Last light", weather="Clearing", gentle=True)
        self.assertEqual(scene.clip_frame_time(3, 15), 3.24)
        self.assertEqual(replace(scene, speed=25).clip_frame_time(3, 15), 3.125)
        self.assertEqual(scene.clip_frame_time(1199.52, 30), 1200)
        self.assertIsNone(scene.clip_frame_time(1199.52, 31))
        self.assertIsNone(scene.clip_frame_time(1200, 1))
        self.assertIsNone(scene.clip_frame_time(3, -1))
        frozen = replace(scene, sampled_light=True)
        self.assertIsNone(frozen.preview_scene(frozen.clip_frame_time(3, 15)))
        self.assertEqual(scene.clip_frame_time(3, 0), 3)

    def test_include_approach_places_the_spectacle_on_a_video_frame(self):
        mark = Scene(speed=37).clip_mark("0:56:29")
        self.assertIsNone(mark.frame(capture_time("0:54:22")))
        self.assertEqual(mark.approach(6), "0:54:22.40")
        self.assertEqual(mark.approach(1.5), "0:56:12.35")
        self.assertEqual(mark.frame(capture_time(mark.approach(6))), 180)
        self.assertEqual(Scene().clip_mark("0:56:29").approach(6), "0:50:29")
        self.assertEqual(Scene().clip_mark("0:00:05").approach(6), "0:00:00")

    def test_placing_the_picture_uses_gentle_and_respects_the_opening(self):
        point = Scene(gentle=True).clip_mark("0:19.5")
        self.assertEqual(point.starts(12)["middle"], "0:16.62")
        self.assertEqual(point.frame(16.62), 180)
        early = Scene(speed=25, gentle=True).clip_mark("0:00:05")
        self.assertEqual(early.starts(12)["end"], "0:00:00")
        self.assertEqual(early.frame(0), 20)
        self.assertEqual(Scene(speed=99).clip_mark("0:00:01").starts(1)["end"], "0:00:00.01")

    def test_the_guide_reads_one_chosen_opening_without_a_mark_or_private_state(self):
        scene = Scene(
            light="Custom",
            custom_time=165900,
            weather="Cycle",
            weather_minute=150,
            fixed=True,
            speed=37,
            audio=True,
            display="Mirror",
            show_on=("panel",),
            mark="4:00",
            exclude=frozenset({"still"}),
        )
        self.assertEqual(
            scene.spectacle_query(), [*replace(scene, mark=None).opening(), "--spectacle-times"]
        )
        self.assertIn("--locked", scene.spectacle_query())
        self.assertNotIn("panel", scene.spectacle_query())
        self.assertNotIn("--audio", scene.spectacle_query())
        self.assertEqual(value(scene.spectacle_query(), "--exclude"), "still")
        self.assertEqual(value(scene.spectacle_query(), "--weather-minute"), "150")
        self.assertEqual(scene.mark, "4:00")
        self.assertIn("--sky", replace(scene, light="Calendar").spectacle_query())
        live = Scene(weather="Mist")
        for item in [
            live,
            live.freeze_light(),
            replace(live, light="Calendar"),
            replace(live, light="Calendar").freeze_light(),
            replace(scene, light="Calendar", location=(62, -6)),
            replace(scene, weather="Persistent", weather_minute=None),
            replace(scene, gentle=True),
            replace(scene, spectacles="None"),
            replace(scene, spectacles="The Great Crow"),
            replace(scene, exclude=frozenset(ILLUSTRATIONS)),
        ]:
            self.assertIsNone(item.spectacle_query())
            with self.assertRaises(ValueError):
                item.spectacle_times('{"fps":30,"moments":[]}')

    def test_guide_times_are_ordered_world_frames_in_this_view(self):
        scene = Scene(light="Last light", weather="Changing", exclude=frozenset({"plume"}))
        passage = {"name": "passage", "mark": "0:00:00"}
        last = {"name": "last", "mark": "13:36:10"}
        end = {"name": "passage", "mark": "20:00:00"}

        def report(*moments, **extra):
            return json.dumps({"fps": 30, "moments": list(moments)} | extra).encode()

        self.assertEqual(scene.spectacle_times(report()), [])
        self.assertEqual(
            scene.spectacle_times(report(passage, last, end)),
            [("passage", "0:00:00"), ("last", "13:36:10"), ("passage", "20:00:00")],
        )
        for data in (
            b"?",
            b"null",
            b"{}",
            report(1),
            report({}),
            report(last, passage),
            report(passage, passage),
            report(last, fps=30.0),
            report(last, fps=60),
            report(last, seed=1),
            report(moments={}),
            report(moments=[last] * 100),
            report(last | {"moment_s": "0"}),
            report(last | {"name": None}),
            report(last | {"name": []}),
            report(last | {"name": "plume"}),
            report(last | {"name": "--cue"}),
            report(last | {"mark": 7}),
            report(last | {"mark": "20:00:01"}),
            report(last | {"mark": "0:03:30"}),
            report(last | {"mark": "00:00:01"}),
            report(last | {"mark": "0:05.1"}),
        ):
            with self.subTest(data=data), self.assertRaises(ValueError):
                scene.spectacle_times(data)
        with self.assertRaises(ValueError):
            replace(scene, fixed=True).spectacle_times(report(last))
        dated = replace(scene, light="Calendar", custom_time=2335219199)
        with self.assertRaises(ValueError):
            dated.spectacle_times(report(end))
        with self.assertRaises(ValueError):
            dated.spectacle_times(report(passage | {"name": "eclipse"}))

    def test_include_the_approach_keeps_frame_steps_at_any_speed(self):
        scene = Scene()
        self.assertEqual(scene.approach_time("0:56:29", 6), "0:50:29")
        self.assertEqual(scene.approach_time("0:04:03", 6), "0:00:00")
        self.assertEqual(replace(scene, speed=50).approach_time("0:56:29", 6), "0:53:29")
        for speed in range(25, 101):
            slowed = replace(scene, speed=speed)
            for length in range(1, 31):
                lead = min(length / 2, 6)
                start = capture_time(slowed.approach_time("0:56:29", lead))
                self.assertAlmostEqual(
                    (capture_time("0:56:29") - start) / slowed.rate,
                    lead,
                    delta=0.50001 / (slowed.rate * 30),
                )

    def test_a_returned_frame_only_changes_the_camera_time_light_and_pace(self):
        source = Scene(
            light="Last light",
            weather="Cycle",
            weather_minute=240,
            speed=37,
            soft_light=True,
            audio=True,
            display="Mirror",
            show_on=("panel",),
        )
        frame = {
            "mark": "0:09:02",
            "fixed": True,
            "dim": True,
            "speed": 25,
            "framing": [125, 60, 50],
        }
        report = b"ready\nsnapshot=" + json.dumps(frame).encode() + b"\n"
        visit = source.picture_scene(report)
        self.assertEqual(
            visit,
            replace(
                source, mark="0:09:02", fixed=True, dim=True, speed=25, framing=Framing(125, 60, 50)
            ),
        )
        self.assertNotIn("panel", " ".join(visit.opening()))
        self.assertNotIn("--audio", visit.opening())
        self.assertEqual(value(visit.opening(), "--weather-minute"), "240")
        self.assertEqual(source.weather_minute, 240)
        self.assertFalse(source.fixed)
        self.assertTrue(source.can_mark_picture)
        for item in [
            Scene(),
            Scene(light="Calendar", weather="Fair"),
            Scene(light="Calendar", custom_time=60, weather="Fair", location=(62, -6)),
            Scene(light="Automatic", weather="Changing"),
            Scene(light="Last light", weather="Persistent"),
            Scene(gentle=True, spectacles="The Stillness", weather="Rain"),
        ]:
            self.assertFalse(item.can_mark_picture)
            self.assertIsNone(item.picture_scene(report))
        self.assertTrue(Scene(spectacles="The Stillness", weather="Rain").can_mark_picture)
        for raw in [b"", b"snapshot=broken\n", report[:-1], report + report, b"snapshot=[]\n"]:
            self.assertIsNone(source.picture_scene(raw))
        for values in [
            {"mark": "20:00:01"},
            {"mark": "1"},
            {"mark": None},
            {"fixed": 1},
            {"speed": 38},
            {"speed": True},
            {"dim": "false"},
            {"fixed": False},
            {"framing": [210, 1, 2]},
            {"framing": [120]},
            {"framing": {}},
            {"weather": "Fair"},
            {"seed": 9},
            {"position": [0, 0]},
            {"moment_s": "3300"},
        ]:
            bad = b"snapshot=" + json.dumps(frame | values).encode() + b"\n"
            self.assertIsNone(source.picture_scene(bad), values)

    def test_a_preview_shares_its_selected_time_weather_and_camera(self):
        scene = Scene(
            light="Last light",
            weather="Cycle",
            weather_minute=240,
            mark="0:09:01",
            fixed=True,
            framing=Framing(125, 60, 50),
            speed=37,
            audio=True,
            display="Mirror",
        )
        for offset, frames, expected in [
            (0, True, "0:00:00"),
            (271 / 30, True, "0:09:01"),
            (1060.3, True, "17:40:09"),
            (1060.3, False, "17:40.3"),
            (0.001, False, "0:00.001"),
            (1200, True, "20:00:00"),
        ]:
            shared = scene.preview_scene(offset, frames=frames)
            self.assertEqual(shared, replace(scene, mark=expected))
            args = shared.opening()
            self.assertEqual(value(args, "--mark"), expected)
            self.assertEqual(value(args, "--framing"), "125,60,50")
            self.assertEqual(value(args, "--weather-minute"), "240")
            self.assertNotIn("--mirror", args)
            self.assertNotIn("--audio", args)
        self.assertEqual(scene.mark, "0:09:01")
        self.assertEqual(scene.preview_scene(0.001, frames=True).mark, "0:00:00.03")
        self.assertIsNone(scene.preview_scene(0.000125))
        self.assertIsNone(scene.preview_scene(1200.001))
        boundary = replace(scene, light="Custom", custom_time=9_999_999_999)
        self.assertIsNone(boundary.preview_scene(1))
        for explicit in (
            Scene(spectacles="The Stillness", weather="Changing"),
            Scene(light="Calendar", custom_time=1000, weather="Fair", flock=0),
        ):
            self.assertEqual(explicit.preview_scene(19.5).mark, "0:19.5")

    def test_a_frozen_clock_never_becomes_a_chosen_light_for_sharing(self):
        for source in (
            Scene(weather="Changing"),
            Scene(weather="Rain", gentle=True, spectacles="The Great Crow"),
            Scene(light="Calendar", weather="Fair"),
            Scene(light="Calendar", weather="Fair", location=(42, -6)),
        ):
            held = source.freeze_light().freeze_light()
            self.assertFalse(held.can_mark_picture)
            self.assertIsNone(held.preview_scene(19.5))
            with self.assertRaises(ValueError):
                held.opening()
            self.assertIn("--moment", held.still("preview.png", 19.5))
        private = Scene(light="Calendar", custom_time=1000, location=(42, -6), weather="Fair")
        self.assertIsNone(private.preview_scene(0))

    def test_only_sharing_carries_the_time_mark(self):
        scene = Scene(
            light="Last light",
            weather="Cycle",
            weather_minute=240,
            mark="0:09:01",
            display="Mirror",
            audio=True,
            speed=37,
        )
        self.assertEqual(value(scene.opening(), "--mark"), "0:09:01")
        self.assertNotIn("--mark", replace(scene, mark=None).opening())
        for args in (
            scene.watch("state"),
            scene.idle_preview("state", wake_on_motion=True),
            scene.still("Flight.png", 0),
            scene.clip("Flight.mp4", 1, 12),
        ):
            self.assertNotIn("--mark", args)
            self.assertNotIn("--at-mark", args)
            self.assertNotIn("0:09:01", args)
        for bad in [
            replace(scene, light="Automatic"),
            replace(scene, light="Calendar", custom_time=10, location=(0, 0)),
            replace(scene, light="Calendar", custom_time=2335219192),
            replace(scene, light="Custom", custom_time=9999999999),
            replace(scene, mark="20:00:01"),
        ]:
            with self.assertRaises(ValueError):
                bad.opening()

    def test_watch_from_a_mark_uses_the_flight_clock_and_keeps_local_controls(self):
        scene = Scene(
            light="Last light",
            weather="Cycle",
            weather_minute=240,
            speed=37,
            display="Mirror",
            show_on=("panel",),
            fixed=True,
            framing=Framing(160, 60, 70),
            dim=True,
            highlights=61,
            soft_light=True,
            audio=True,
            mix=(80, 35, 0),
        )
        base = scene.watch("private")
        self.assertNotIn("--from-launch", base)
        self.assertNotIn("--paused", base)
        for paused in (False, True):
            for mark in (0, 271 / 30, 1060.3, 1200):
                args = replace(scene, paused=paused).watch("private", offset=mark)
                self.assertEqual(args.count("--paused"), 1)
                self.assertEqual(args.count("--from-launch"), 1)
                self.assertEqual(float(value(args, "--at")), mark)
                self.assertEqual(value(args, "--weather-minute"), "240")
                self.assertNotIn("private", args)
                self.assertCountEqual(args, base + ["--paused", "--from-launch", "--at", str(mark)])
        for mark in (-0.1, float("nan"), float("inf"), 1200.01):
            with self.assertRaisesRegex(ValueError, "offset"):
                scene.watch("private", offset=mark)
        with self.assertRaisesRegex(ValueError, "weather"):
            Scene(weather="Persistent").watch("private", offset=10)
        self.assertNotIn("--at", scene.idle_preview("private", wake_on_motion=True))
        self.assertEqual(scene.watch("private"), base)

    def test_held_views_share_the_same_opening_across_shapes_cameras_and_times(self):
        source = Scene(light="Last light", weather="Changing", speed=25, audio=True, paused=True)
        fixed = replace(source, fixed=True, framing=Framing(160, 60, 70))
        key = source.shot_key(1060.3)
        self.assertIsNotNone(key)
        self.assertEqual(key, fixed.shot_key(1060.3))
        self.assertEqual(key, fixed.viewfinder().shot_key(1060.3))
        self.assertEqual(key, fixed.shot_key(1060.4))
        for update in (
            {"weather": "Rain"},
            {"seed": 42},
            {"flock": 4096},
            {"speed": 100},
            {"spectacles": "None"},
            {"season": "Winter"},
            {"dim": True},
            {"highlights": 65},
            {"soft_light": True},
        ):
            self.assertNotEqual(key, replace(source, **update).shot_key(1060.3))
        self.assertEqual(key, source.shot_key(0))
        self.assertIsNone(source.shot_key(-1))
        self.assertIsNone(source.shot_key(1200.01))
        self.assertIsNone(replace(source, flock=0).shot_key(1))
        self.assertIsNone(replace(source, light="Calendar", location=(0, 0)).shot_key(1))
        self.assertIsNone(replace(source, light="Automatic").shot_key(1))
        self.assertIsNone(replace(source, light="Calendar").shot_key(1))

    def test_later_requests_use_world_time_and_never_round_the_selected_frame(self):
        scene = Scene(light="Last light", weather="Cycle", weather_minute=240, speed=37, audio=True)
        for when in (0.001, 10.5, 272 / 30, 31810 / 30, 1200):
            data = scene.retake("Frame.png", "1920x1080", advance_to=when)
            view = json.loads(data)
            self.assertEqual(capture_time(view["advance_to"]), when)
            self.assertEqual(set(view), {"advance_to", "locked", "size", "output"})
        for when in (0.000125, -2, 1201, float("nan")):
            self.assertIsNone(scene.retake("Frame.png", "640x360", advance_to=when))

    def test_earlier_requests_keep_the_frame_or_millisecond_and_only_one_direction(self):
        scene = Scene(light="Last light", weather="Clearing", speed=37)
        for when in (0, 0.001, 242 / 30, 31808 / 30, 1199.999):
            data = scene.retake("Frame.png", "640x360", rewind_to=when)
            self.assertEqual(capture_time(json.loads(data)["rewind_to"]), when)
            self.assertNotIn("advance_to", json.loads(data))
        for when in (-1, 0.000125, float("nan"), 1200, 1201):
            self.assertIsNone(scene.retake("Frame.png", "640x360", rewind_to=when))
        self.assertIsNone(scene.retake("Frame.png", "640x360", advance_to=0))
        self.assertIsNone(scene.retake("Frame.png", "640x360", advance_to=3, rewind_to=1))

    def test_held_clip_and_shared_scene_recover_the_same_subframe(self):
        scene = Scene(light="Last light", weather="Fair", speed=37)
        before = scene.clip_frame_time(19.5, 1)
        self.assertEqual(scene.preview_scene(before).mark, "0:19:15.37")
        self.assertIsNone(scene.retake("frame.png", "640x360", advance_to=before))
        for key in ("advance_to", "rewind_to"):
            data = scene.retake("frame.png", "640x360", precise=True, **{key: before})
            self.assertEqual(json.loads(data)[key], {"ticks": 58537})
            for when in (-1, 0.000125, 1200.001, float("nan")):
                self.assertIsNone(scene.retake("frame.png", "640x360", precise=True, **{key: when}))
        movie = scene.retake("clip.mp4", "640x360", 3, keep_clip=True, rewind_to=19.5)
        self.assertEqual(json.loads(movie)["rewind_to"], "0:19.5")
        self.assertIs(json.loads(movie)["keep_clip"], True)
        self.assertIsNone(scene.retake("frame.png", "640x360", keep_clip=True))

    def test_retake_pipe_only_carries_the_projection_and_new_output(self):
        scene = Scene(weather="Fair", light="Sunset", gentle=True, framing=Framing(160, 60, 70))
        movie = Path("A & B\nfjord.mp4").absolute()
        data = scene.retake(movie, "1920x1080", 8)
        self.assertTrue(data.endswith(b"\n"))
        self.assertEqual(data.count(b"\n"), 1)
        self.assertEqual(
            json.loads(data),
            {
                "output": str(movie),
                "size": "1920x1080",
                "locked": True,
                "framing": [160, 60, 70],
                "seconds": 8,
            },
        )
        image = Path("frame.png").absolute()
        self.assertEqual(
            json.loads(Scene().retake(image, "320x180")),
            {"output": str(image), "size": "320x180", "locked": False},
        )
        self.assertIsNone(scene.retake("a" * 4096, "320x180"))

    def test_preview_holds_light_only_for_this_export(self):
        for scene, expected in (
            (Scene(weather="Fair"), 100),
            (Scene(weather="Rain", speed=25, gentle=True), 48),
            (Scene(weather="Fair", spectacles="The Great Crow", gentle=True), 48),
            (Scene(weather="Fair", light="Calendar", gentle=True), 100),
            (Scene(weather="Fair", light="Calendar", location=(40.23, -13.7)), 100),
        ):
            with patch("scene.time.time", return_value=EPOCH + 100):
                held = scene.freeze_light()
            self.assertIsNone(scene.custom_time)
            self.assertNotIn("--moment", scene.watch("state"))
            with patch("scene.time.time", return_value=EPOCH + 500):
                for args in (held.still("frame.png", 19.5), held.clip("movie.mp4", 19.5, 2)):
                    self.assertEqual(float(value(args, "--moment")), expected)
                    self.assertEqual(held.sky_input(), scene.sky_input())
                    self.assertNotIn("40.23", " ".join(args))
                    self.assertNotIn("--state", args)
        for scene in (
            Scene(weather="Clearing", light="Last light"),
            Scene(weather="Fair", spectacles="The Great Crow"),
            Scene(weather="Rain", light="Calendar", custom_time=12500),
        ):
            self.assertEqual(scene.freeze_light(), scene)
            self.assertEqual(
                scene.still("still.png", 0), scene.freeze_light().still("still.png", 0)
            )

    def test_saving_a_suppressed_spectacle_requires_an_explicit_light(self):
        directed = Scene(weather="Fair", spectacles="The Stillness", mark="0:08:03")
        self.assertFalse(directed.needs_opening_light)
        self.assertEqual(value(directed.opening(), "--cue"), "still")
        quiet = replace(directed, gentle=True)
        self.assertTrue(quiet.needs_opening_light)
        with self.assertRaisesRegex(ValueError, "opening light"):
            quiet.opening()
        opening = replace(quiet, light="Blue hour").opening()
        self.assertNotIn("--cue", opening)
        self.assertEqual(value(opening, "--mark"), directed.mark)

    def test_held_seasons_work_with_a_sky_or_a_cue_and_follow_date_requires_calendar(self):
        for selected in ("Winter", "Spring", "Summer", "Autumn", "Follow date"):
            scene = Scene(light="Calendar", custom_time=2678400, season=selected, weather="Fair")
            name = "calendar" if selected == "Follow date" else selected.lower()
            for args in (
                scene.watch("state"),
                scene.still("still.png", 0),
                scene.viewfinder().still("preview.png", 5),
                scene.clip("take.mp4", 1, 3),
                scene.opening(),
            ):
                self.assertEqual(value(args, "--season"), name)
                self.assertEqual(value(args, "--sky"), "fjord")
            if selected != "Follow date":
                held = Scene(spectacles="The Eclipse", season=selected, weather="Mist")
                self.assertEqual(value(held.opening(), "--season"), name)
                self.assertNotIn("--sky", held.opening())
        for invalid in ("Follow date", "Local", "Fall", "Snow"):
            with self.assertRaises(ValueError):
                Scene(season=invalid).watch("state")
        self.assertNotIn("--season", Scene(light="Calendar").watch("state"))
        local = Scene(light="Calendar", season="Follow date", location=(-40.23, -13.7))
        self.assertIn("--state", local.watch("state"))
        self.assertNotIn("40.23", " ".join(local.watch("state")))
        with self.assertRaisesRegex(ValueError, "Private"):
            local.check_sharing()
        with patch("scene.time.time", return_value=EPOCH + 2678400):
            preview = local.viewfinder().freeze_light()
        self.assertEqual(preview.custom_time, 2678400)
        self.assertEqual(preview.season, "Follow date")
        self.assertEqual(preview.sky_input(), local.sky_input())

    def test_every_picture_size_keeps_the_opening_clock_and_native_aspect(self):
        expected = {"1920x1080", "3840x2160", "1080x1920", "1080x1080", "2560x1080", "3840x1080"}
        self.assertEqual({p.dimensions for p in PICTURE_SIZES}, expected)
        self.assertEqual(PICTURE_SIZES[0].dimensions, "1920x1080")
        scene = Scene(
            light="Last light", weather="Clearing", fixed=True, framing=Framing(140, 25, 50)
        )
        self.assertNotIn("--size", scene.opening())
        self.assertNotIn("--size", scene.watch("state"))
        self.assertEqual(value(scene.clip("a.mp4", 0, 12), "--size"), PICTURE_SIZES[0].dimensions)
        for picture in PICTURE_SIZES:
            w, h = map(int, picture.dimensions.split("x"))
            x, y = map(int, picture.preview.split("x"))
            self.assertEqual(w * y, h * x)
            self.assertEqual(max(x, y), 960)
            self.assertEqual((w % 2, h % 2), (0, 0))
            self.assertIn(f"{w} × {h}", picture.label)
            movie = scene.clip("out.mp4", 19.5, 9, size=picture.dimensions)
            still = scene.still("out.png", 19.5, size=picture.dimensions)
            for args in (movie, still):
                self.assertEqual(value(args, "--size"), picture.dimensions)
                self.assertEqual(value(args, "--at"), "19.5")
                self.assertIn("--from-launch", args)
                self.assertIn("140,25,50", args)
            self.assertEqual(value(movie, "--frames"), "270")
            self.assertEqual(value(movie, "--fps"), "30")

    @patch("scene.time.time", return_value=EPOCH + 100)
    def test_speed_keeps_the_opening_and_camera_independent_of_gentle(self, _):
        for speed in (25, 37, 48, 63, 100):
            for gentle in (False, True):
                scene = Scene(speed=speed, gentle=gentle, weather="Fair")
                still = scene.still("out.png", 19.5)
                self.assertEqual(float(value(still, "--moment")), 48 if gentle else 100)
                self.assertEqual(value(still, "--at"), "19.5")
                self.assertEqual(scene.rate, min(speed, 48 if gentle else 100) / 100)
                self.assertEqual("--locked" in still, gentle)
                self.assertEqual("--natural" in still, gentle)
                clip = scene.clip("out.mp4", 19.5, 10)
                self.assertEqual(value(clip, "--frames"), "300")
                for args in (
                    scene.watch("state"),
                    still,
                    clip,
                    scene.viewfinder().still("preview.png", 19.5),
                    Scene(light="Last light", weather="Fair", speed=speed).opening(),
                ):
                    if speed < 100:
                        self.assertEqual(value(args, "--speed"), str(speed))
                    else:
                        self.assertNotIn("--speed", args)
        for bad in (0, 24, 101, True, 65.5, "78", None):
            with self.assertRaises(ValueError):
                Scene(speed=bad).watch("weather")

    def test_highlights_apply_to_all_pictures_independently_of_dim(self):
        for limit in (1, 61, 99, 100):
            for dim in (False, True):
                scene = Scene(light="Sunset", weather="Fair", dim=dim, highlights=limit)
                for args in (
                    scene.watch("weather"),
                    scene.viewfinder().still("preview.png", 0),
                    scene.still("out.png", 0),
                    scene.clip("out.mp4", 0, 1),
                    scene.opening(),
                ):
                    self.assertEqual("--dim" in args, dim)
                    if limit < 100:
                        self.assertEqual(value(args, "--highlights"), str(limit))
                    else:
                        self.assertNotIn("--highlights", args)
        for bad in (0, 101, True, 65.5, "78", None):
            with self.assertRaises(ValueError):
                Scene(highlights=bad).watch("weather")

    def test_soft_light_keeps_the_spectacle_in_every_mode(self):
        for enabled in (False, True):
            scene = Scene(
                light="Moonlight", weather="Changing", spectacles="The Eclipse", soft_light=enabled
            )
            for args in (
                scene.watch("weather"),
                scene.idle_preview("weather", wake_on_motion=True),
                scene.viewfinder().still("preview.png", 9.6),
                scene.still("out.png", 9.6),
                scene.clip("out.mp4", 8, 6),
                scene.opening(),
            ):
                self.assertEqual("--soft-light" in args, enabled)
                self.assertEqual(value(args, "--cue"), "eclipse")
                for flag in ("--dim", "--highlights", "--natural", "--gentle"):
                    self.assertNotIn(flag, args)

    def test_highlight_example_preserves_the_shadows(self):
        samples = bytes([17, 25, 93, 255, 255, 255, 0, 127, 255])
        self.assertEqual(highlight_sample(samples, 100), samples)
        self.assertEqual(
            highlight_sample(samples, 61), bytes([17, 25, 93, 155, 155, 155, 0, 77, 155])
        )

    def test_calendar_uses_utc_and_round_trips_seconds_and_leap_days(self):
        self.assertIsNone(calendar_time("  "))
        self.assertEqual(calendar_text(None), "")
        self.assertEqual(calendar_time("2026-01-01 00:00:00.1"), 0.1)
        with self.assertRaisesRegex(ValueError, "day"):
            calendar_time("2026-02-29 06:00")
        for text, offset in (
            ("2000-01-01 00:00", -820540800),
            ("2026-01-01 00:00", 0),
            ("2026-03-04 05:35", 5376900),
            ("2028-02-29 18:00:24.125000", 68234424.125),
            ("2099-12-31 23:59:59", 2335219199),
        ):
            self.assertEqual(calendar_time(text), offset)
            self.assertEqual(calendar_text(offset), text)
        for text in (
            "2026-02-29 06:00",
            "2000-02-01 24:00",
            "2026-01-01 04:15-06:00",
            "2026-01-01",
            "1999-10-02 10:00",
            "2100-01-01 00:00",
        ):
            with self.assertRaises(ValueError):
                calendar_time(text)

    def test_gentle_starts_on_the_requested_date_and_calendar_never_shares_now(self):
        for gentle in (False, True):
            scene = Scene(light="Calendar", gentle=gentle, weather="Fair")
            for args in (
                scene.watch("state"),
                scene.still("still.png", 0),
                scene.clip("out.mp4", 5, 1),
            ):
                self.assertEqual(value(args, "--sky"), "fjord")
                self.assertNotIn("--moment", args)
                self.assertIsNone(scene.sky_input())
            with self.assertRaises(ValueError):
                scene.opening()
            chosen = Scene(light="Calendar", gentle=gentle, custom_time=5376900, weather="Fair")
            for args in (chosen.watch("state"), chosen.still("test.png", 1), chosen.opening()):
                self.assertEqual(value(args, "--moment"), "5376900")
                self.assertEqual(value(args, "--sky"), "fjord")
        for scene in (
            Scene(light="Calendar", spectacles="The Eclipse"),
            Scene(light="Calendar", custom_time=2335219200),
        ):
            with self.assertRaises(ValueError):
                scene.watch("state")

    def test_coordinates_travel_only_in_the_private_pipe(self):
        for position in (("nan", "0"), ("", "0"), (-91, 1), (90, 181), (0, "-inf"), (None, 0)):
            with self.assertRaisesRegex(ValueError, "latitude"):
                coordinates(*position)
        for position in ((0, 0), (-90, 180), (90, -180)):
            self.assertEqual(coordinates(*position), position)
        location = coordinates("12.345678", "-123.45678")
        scene = Scene(light="Calendar", custom_time=0, location=location, weather="Mist")
        self.assertEqual(json.loads(scene.sky_input()), list(location))
        self.assertLessEqual(len(scene.sky_input()), 128)
        for args in (
            scene.watch("state"),
            scene.still("test.png", 0),
            scene.clip("test.mp4", 1, 1),
        ):
            self.assertEqual(value(args, "--sky"), "local")
            for number in location:
                self.assertNotIn(str(number), repr(args))
                self.assertNotIn(str(number), repr(scene))
        with self.assertRaisesRegex(ValueError, "Private"):
            scene.opening()
        self.assertIsNone(Scene(light="Moonlight", location=location).sky_input())

    def test_first_visit_is_silent_and_follows_the_clock(self):
        self.assertEqual(
            command("fjord", None, Scene().watch("/state")),
            [
                "fjord",
                "watch",
                "--seed",
                "9801",
                "--flock",
                "2048",
                "--state",
                "/state",
                "--follow-power",
                "--adaptive",
                "--fps",
                "60",
            ],
        )

    def test_paths_stay_single_arguments(self):
        player = "/opt/The Fjord/player"
        pack = "/packs/a;' $b.pack"
        args = Scene(quality="Eco").watch("/state dir")
        argv = command(player, pack, args)
        self.assertEqual(argv, [player, *args, "--pack", pack])
        self.assertEqual(value(argv, "--state"), "/state dir")
        self.assertTrue(Path(value(command(player, "-file", args), "--pack")).is_absolute())

    def test_weather_modes_are_exclusive(self):
        for front in ("Fair", "Mist", "Rain", "Clearing", "Changing"):
            scene = Scene(weather=front)
            for args in (
                scene.watch("state"),
                scene.still("out.png", 0),
                scene.clip("out.mp4", 0, 1),
            ):
                self.assertEqual(value(args, "--weather"), front.lower())
                self.assertNotIn("--state", args)
        with self.assertRaises(ValueError):
            Scene().still("out.png", 0)

    def test_a_cycle_keeps_the_minute_through_every_view_and_never_touches_state(self):
        for minute in (0, 150, 240, 719, 720):
            scene = Scene(light="Last light", weather="Cycle", weather_minute=minute)
            for args in (
                scene.watch("private"),
                scene.idle_preview("private", wake_on_motion=False),
                scene.opening(),
                scene.viewfinder().still("preview.png", 0),
                scene.still("photo.png", 1060.3),
                scene.clip("flight.mp4", 0, 12),
            ):
                self.assertEqual(value(args, "--weather"), "cycle")
                self.assertEqual(value(args, "--weather-minute"), str(minute))
                self.assertNotIn("--state", args)
                self.assertNotIn("private", args)
            later = replace(scene, weather_minute=(minute + 1) % 721)
            self.assertIsNotNone(scene.shot_key(24))
            self.assertNotEqual(scene.shot_key(24), later.shot_key(24))
            self.assertEqual(scene.shot_key(24), scene.viewfinder().shot_key(24))
        for minute in (None, True, False, -1, 721, 1.0, "1"):
            with self.assertRaises(ValueError):
                Scene(weather="Cycle", weather_minute=minute).watch("state")
        for name in ("Persistent", "Mist", "Changing"):
            with self.assertRaises(ValueError):
                Scene(weather=name, weather_minute=0).watch("state")
        private = replace(scene, light="Calendar", location=(62, -6), custom_time=1300)
        with self.assertRaises(ValueError):
            private.opening()

    def test_changing_weather_replays_without_private_state(self):
        scene = Scene(light="Last light", weather="Changing")
        for args in (scene.opening(), scene.viewfinder().still("preview.png", 0)):
            self.assertEqual(value(args, "--weather"), "changing")
            self.assertNotIn("--state", args)
        for scene in (
            Scene(weather="Changing"),
            Scene(light="Calendar", weather="Changing"),
            Scene(light="Calendar", weather="Changing", custom_time=500, location=(0, 0)),
        ):
            with self.assertRaises(ValueError):
                scene.opening()

    def test_light_and_directed_cues(self):
        for title, cue in (
            ("The Great Crow", "great"),
            ("The Eclipse", "eclipse"),
            ("The Passage", "passage"),
            ("The Feather", "plume"),
            ("The Stillness", "still"),
            ("The Inversion", "inversion"),
            ("The Leviathan", "leviathan"),
            ("The Awakening", "awakening"),
            ("The Last Bird", "last"),
        ):
            scene = Scene(spectacles=title, weather="Mist")
            start, duration = scene.clip_timing()
            self.assertLess(start, scene.still_time())
            self.assertLess(scene.still_time(), start + duration)
            self.assertEqual(duration, 30 if cue in ("last", "leviathan", "awakening") else 24)
            for args in (
                scene.watch("state"),
                scene.still("out.png", scene.still_time()),
                scene.clip("out.mp4", start, duration),
                scene.opening(),
            ):
                self.assertEqual(value(args, "--cue"), cue)
                self.assertNotIn("--moment", args)
                self.assertNotIn("--natural", args)
        for light, moment in (("Blue hour", "691"), ("Moonlight", "7632"), ("Sunset", "386529.55")):
            args = Scene(light=light, spectacles="The Passage").watch("state")
            self.assertEqual(value(args, "--moment"), moment)
            self.assertEqual(value(args, "--cue"), "passage")

    def test_filter_keeps_the_other_cues_in_order_and_reaches_every_view(self):
        omitted = frozenset(("last", "passage", "plume"))
        choices = available_spectacles(False, omitted)
        self.assertEqual(choices, [name for name, cue in SPECTACLES.items() if cue not in omitted])
        self.assertEqual(available_spectacles(True, omitted), ["Occasional", "None"])
        self.assertEqual(available_spectacles(False, ILLUSTRATIONS), ["Occasional", "None"])
        for title in choices:
            scene = Scene(light="Last light", weather="Changing", spectacles=title, exclude=omitted)
            for args in (
                scene.watch("state"),
                scene.still("out.png", 0),
                scene.clip("out.mp4", *scene.clip_timing()),
                scene.viewfinder().still("preview.png", 0),
                scene.opening(),
            ):
                self.assertEqual(value(args, "--exclude"), "passage,plume,last")
                self.assertEqual("--natural" in args, title == "None")
                self.assertEqual("--cue" in args, bool(SPECTACLES[title]))
        for invalid in (omitted, frozenset(["feather"])):
            with self.assertRaises(ValueError):
                Scene(spectacles="The Passage", exclude=invalid).watch("state")
        self.assertEqual(Scene(spectacles="None").clip_timing(), (0, 12))
        self.assertEqual(Scene().clip_timing(), (0, 12))
        self.assertEqual(Scene(spectacles="The Last Bird").clip_timing(), (15.8, 30))

    def test_natural_flight_and_gentle_override(self):
        natural = Scene(spectacles="None").watch("state")
        self.assertIn("--natural", natural)
        self.assertNotIn("--cue", natural)
        self.assertNotIn("--locked", natural)
        gentle = Scene(gentle=True, spectacles="The Eclipse").watch("state")
        for flag in ("--gentle", "--natural", "--locked"):
            self.assertIn(flag, gentle)
        self.assertNotIn("--cue", gentle)

    def test_seed_and_live_flock(self):
        for flock in (0, 1024, 2048, 4096, 8192):
            for seed in (0, 2**32 - 1):
                scene = Scene(seed=seed, flock=flock, weather="Clearing")
                for args in (scene.watch("state"), scene.still("out.png", 0)):
                    self.assertEqual(value(args, "--seed"), str(seed))
                    self.assertEqual(value(args, "--flock"), str(flock))
        for scene in (Scene(seed=-1), Scene(seed=2**32), Scene(flock=1030), Scene(flock=8193)):
            with self.assertRaises(ValueError):
                scene.watch("state")

    def test_scene_files_use_a_chosen_light_and_only_share_the_opening(self):
        for scene in (Scene(weather="Fair"), Scene(light="Sunset")):
            with self.assertRaises(ValueError):
                scene.opening()
        args = Scene(
            light="Last light",
            weather="Clearing",
            seed=7,
            flock=1024,
            fixed=True,
            dim=True,
            spectacles="None",
            audio=True,
            paused=True,
            display="Panorama",
            quality="Eco",
        ).opening()
        self.assertEqual(
            args,
            [
                "scene",
                "--seed",
                "7",
                "--flock",
                "1024",
                "--natural",
                "--locked",
                "--dim",
                "--moment",
                "383600",
                "--weather",
                "clearing",
            ],
        )
        directed = Scene(spectacles="The Eclipse", weather="Fair").opening()
        self.assertEqual(value(directed, "--cue"), "eclipse")
        self.assertNotIn("--moment", directed)

    def test_directed_routes_round_trip_separately_from_spectacles(self):
        for cue in (
            "cove",
            "crosswind",
            "narrows",
            "falls",
            "divide",
            "treeline",
            "gathering",
            "witness",
            "alongside",
            "landing",
            "roost",
            "lookout",
            "profile",
        ):
            for natural in (False, True):
                with self.subTest(cue=cue, natural=natural):
                    data = {
                        "world": "murmuration.fjord",
                        "version": 2,
                        "seed": 9801,
                        "weather": "changing",
                        "flock": 2048,
                        "moment_s": "383600",
                        "cue": cue,
                        "locked": False,
                        "gentle": False,
                        "natural": natural,
                        "dim": False,
                        "mark": "0:58:15",
                        "exclude": ["great", "passage"],
                    }
                    scene = Scene.from_opening(json.dumps(data))
                    self.assertEqual(scene.route, cue)
                    self.assertEqual(scene.spectacles, "None" if natural else "Occasional")
                    self.assertIsNone(scene.spectacle_query())
                    self.assertEqual(value(scene.opening(), "--mark"), "0:58:15")
                    shore = scene.other_camera()
                    self.assertTrue(shore.fixed)
                    self.assertEqual(shore.route, cue)
                    for args in (
                        scene.opening(),
                        scene.watch("state"),
                        shore.still("turn.png", 58.5),
                        scene.clip("turn.mp4", 58.5, 1),
                        scene.idle_preview("state", wake_on_motion=True),
                    ):
                        self.assertEqual(value(args, "--cue"), cue)
                        self.assertEqual("--natural" in args, natural)
                        self.assertEqual(value(args, "--exclude"), "great,passage")
                        self.assertNotIn("--audio", args)

    def test_gentle_keeps_the_location_of_a_directed_ordinary_flight(self):
        scene = Scene.from_opening(
            json.dumps(
                {
                    "version": 2,
                    "world": "murmuration.fjord",
                    "moment_s": "990",
                    "seed": 9801,
                    "weather": "changing",
                    "flock": 2048,
                    "cue": "divide",
                    "locked": True,
                    "natural": True,
                    "gentle": True,
                    "dim": False,
                    "mark": "1:37:00",
                }
            )
        )
        self.assertEqual(scene.route, "divide")
        self.assertIsNone(scene.other_camera())
        self.assertIsNone(scene.spectacle_query())
        for args in scene.opening(), scene.watch("private"), scene.still("frame.png", 97):
            self.assertEqual(value(args, "--cue"), "divide")
            self.assertTrue({"--natural", "--locked", "--gentle"} <= set(args))

    def test_routes_respect_calendar_gentle_and_held_flights(self):
        route = Scene(route="crosswind", weather="Changing")
        self.assertFalse(route.needs_opening_light)
        self.assertNotIn("--moment", route.opening())
        self.assertIsNotNone(route.shot_key(5))
        self.assertNotEqual(route.shot_key(5), replace(route, route="cove").shot_key(5))
        quiet = replace(route, gentle=True, light="Last light")
        self.assertEqual(value(quiet.opening(), "--cue"), "crosswind")
        self.assertIn("--locked", quiet.opening())
        self.assertIn("--natural", quiet.opening())
        for invalid in (
            replace(route, light="Calendar", custom_time=153),
            replace(route, spectacles="The Eclipse"),
            replace(route, route="gaze"),
            replace(route, route="--audio"),
        ):
            with self.assertRaises(ValueError):
                invalid.opening()

    def test_manual_time_is_finite_and_shared_by_all_commands(self):
        for invalid in ("nan", "-inf", "1e10", "-1e10", "", None):
            with self.assertRaises(ValueError):
                world_time(invalid)
        scene = Scene(light="Custom", custom_time=world_time("-2.75"), weather="Fair")
        for args in (scene.watch("state"), scene.still("out.png", 12), scene.opening()):
            self.assertEqual(value(args, "--moment"), "-2.75")

    def test_load_checked_scene_into_controls_without_enabling_playback(self):
        data = {
            "world": "murmuration.fjord",
            "version": 2,
            "seed": 22,
            "weather": "mist",
            "flock": 8192,
            "moment_s": "7632",
            "cue": "eclipse",
            "locked": True,
            "gentle": False,
            "natural": False,
            "dim": False,
        }
        cycle = {**data, "weather": "cycle", "weather_minute": 0}
        for text in ("0:00", "0:09:01", "17:40.3", "19:59.999", "20:00:00"):
            timed = Scene.from_opening(json.dumps({**cycle, "mark": text}))
            self.assertEqual(timed.mark, text)
            self.assertEqual(value(timed.opening(), "--mark"), text)
        checked = Scene.from_opening(json.dumps(cycle))
        self.assertEqual(value(checked.opening(), "--weather-minute"), "0")
        for invalid in (
            {**data, "weather": "cycle"},
            {**data, "weather_minute": 0},
            {**data, "weather_minute": None},
            *({**cycle, "weather_minute": v} for v in (None, False, "1", 1.2, -1, 721)),
        ):
            with self.assertRaises(ValueError):
                Scene.from_opening(json.dumps(invalid))
        scene = Scene.from_opening(json.dumps(data))
        self.assertEqual(
            scene,
            Scene(
                light="Moonlight",
                seed=22,
                weather="Mist",
                flock=8192,
                fixed=True,
                spectacles="The Eclipse",
            ),
        )
        custom = Scene.from_opening(json.dumps({**data, "cue": None, "moment_s": "12.875"}))
        self.assertEqual(custom.light, "Custom")
        self.assertEqual(custom.custom_time, 12.875)
        self.assertEqual(custom.spectacles, "Occasional")
        dated = Scene.from_opening(json.dumps({**data, "cue": None, "calendar": True}))
        self.assertEqual(dated.light, "Calendar")
        self.assertEqual(dated.season, "Original")
        for name in ("winter", "spring", "summer", "autumn", "calendar"):
            record = {**data, "cue": None, "calendar": True, "season": name}
            reopened = Scene.from_opening(json.dumps(record))
            self.assertEqual(value(reopened.opening(), "--season"), name)
            self.assertIsNone(reopened.location)
        self.assertEqual(dated.custom_time, 7632)
        self.assertIsNone(dated.location)
        self.assertEqual(value(dated.opening(), "--sky"), "fjord")
        framed = Scene.from_opening(json.dumps({**data, "framing": [150, 25, 75]}))
        self.assertEqual(framed.framing, Framing(150, 25, 75))
        self.assertEqual(value(framed.opening(), "--framing"), "150,25,75")
        self.assertEqual(framed.highlights, 100)
        limited = Scene.from_opening(json.dumps({**data, "highlights": 61}))
        self.assertEqual(limited.highlights, 61)
        self.assertFalse(limited.soft_light)
        softer = Scene.from_opening(json.dumps({**data, "soft_light": True}))
        self.assertTrue(softer.soft_light)
        self.assertIn("--soft-light", softer.opening())
        self.assertEqual(limited.speed, 100)
        slow = Scene.from_opening(json.dumps({**data, "speed": 37}))
        self.assertEqual(slow.speed, 37)
        self.assertEqual(value(slow.opening(), "--speed"), "37")
        filtered = Scene.from_opening(json.dumps({**data, "exclude": ["last", "still"]}))
        self.assertEqual(filtered.exclude, {"last", "still"})
        self.assertEqual(value(filtered.opening(), "--exclude"), "still,last")
        for key, invalid in (
            ("exclude", ["eclipse"]),
            ("exclude", ["passage", "passage"]),
            ("exclude", ["unknown"]),
            ("exclude", [None]),
            ("exclude", [[]]),
            ("exclude", "great"),
            ("exclude", None),
            ("exclude", False),
            ("highlights", None),
            ("highlights", 101),
            ("highlights", True),
            ("soft_light", None),
            ("soft_light", 1),
            ("soft_light", "false"),
            ("speed", None),
            ("speed", 101),
            ("speed", 24),
            ("speed", True),
            ("speed", 47.5),
            ("framing", [201, 50, 50]),
            ("framing", [120, -1, 100]),
            ("framing", [131, 100, 101]),
            ("framing", [100, 30]),
            ("framing", [True, 0, 0]),
            ("framing", [130, 33, 4.5]),
            ("framing", "150,10,10"),
            ("season", "calendar"),
            ("season", "unknown"),
            ("season", "Original"),
            ("season", "Winter"),
            ("season", None),
            ("season", {"winter": None}),
            ("season", True),
            ("calendar", "local"),
            ("calendar", True),
            ("version", 1),
            ("cue", "unknown"),
            ("weather", "persistent"),
            ("mark", None),
            ("mark", False),
            ("mark", 19.5),
            ("mark", "1:02:30"),
            ("mark", "0:09\n"),
            ("mark", "19.5"),
            ("mark", "--idle"),
            ("mark", [1, 2]),
            ("mark", "20:00.001"),
            ("moment_s", "NaN"),
            ("seed", 2**32),
            ("flock", 100000),
        ):
            with self.assertRaises(ValueError):
                Scene.from_opening(json.dumps({**data, key: invalid}))

    def test_framing_is_a_bounded_selection_on_the_film(self):
        view = Framing(200, 30, 60)
        self.assertEqual(view.rectangle(), (0.15, 0.3, 0.5, 0.5))
        self.assertEqual(view.at(-1, 2), Framing(200, 0, 100))
        self.assertEqual(view.at(0.25, 0.25), Framing(200, 50, 50))
        for zoom in range(100, 201):
            for p in (0, 11, 50, 71, 100):
                item = Framing(zoom, p, 100 - p)
                x, y, w, h = item.rectangle()
                self.assertTrue(0 <= x <= 1 - w and 0 <= y <= 1 - h)
                self.assertEqual(item.at(x, y), item)

    def test_only_fixed_flight_can_take_a_frame_and_preview_is_uncropped(self):
        lens = Framing(157, 38, 64)
        with self.assertRaises(ValueError):
            Scene(framing=lens).watch("state")
        for pace in ({"fixed": True}, {"gentle": True}):
            scene = Scene(light="Last light", weather="Rain", framing=lens, **pace)
            for args in (
                scene.watch("state"),
                scene.still("out.png", 0),
                scene.clip("out.mp4", 10, 5),
                scene.opening(),
            ):
                self.assertIn("--locked", args)
                self.assertEqual(value(args, "--framing"), "157,38,64")
            preview = scene.viewfinder()
            self.assertTrue(preview.fixed)
            self.assertIsNone(preview.framing)
            self.assertEqual(preview.weather, "Rain")
            self.assertEqual(scene.framing, lens)

    def test_preview_never_writes_weather_or_opens_sound(self):
        scene = Scene(spectacles="The Eclipse", audio=True, paused=True)
        preview = scene.viewfinder()
        self.assertEqual(preview.still_time(), 12.6)
        args = preview.still("preview.png", preview.still_time(), size="960x540")
        self.assertEqual(value(args, "--weather"), "clearing")
        self.assertEqual(value(args, "--size"), "960x540")
        self.assertEqual(value(args, "--at"), "12.6")
        self.assertEqual(value(args, "--cue"), "eclipse")
        self.assertIn("--locked", args)
        self.assertFalse({"--paused", "--audio", "--framing", "--state"}.intersection(args))
        self.assertTrue(scene.audio and scene.paused and not scene.fixed)

    def test_idle_preview_is_one_short_silent_visit(self):
        for mode in ("Window", "Fullscreen", "Panorama", "Mirror"):
            scene = Scene(
                paused=True,
                audio=True,
                mix=(15, 20, 55),
                quality="Eco",
                fixed=True,
                framing=Framing(150, 10, 55),
                speed=50,
                highlights=61,
                show_on=("left", "right"),
                display=mode,
                exclude=frozenset({"last"}),
            )
            before = scene.watch("weather")
            for wake in (False, True):
                preview = scene.idle_preview("weather", wake_on_motion=wake)
                self.assertIn("--idle", preview)
                self.assertEqual(value(preview, "--stop-after"), "15")
                self.assertEqual("--ignore-pointer-motion" in preview, not wake)
                for name in (
                    "--speed",
                    "--highlights",
                    "--framing",
                    "--fps",
                    "--exclude",
                    "--state",
                ):
                    self.assertEqual(value(preview, name), value(before, name))
                self.assertFalse(
                    set(preview) & {"--audio", "--mix", "--paused", "--snapshot", "--desktop-v1"}
                )
                if mode in ("Panorama", "Mirror"):
                    self.assertEqual(value(preview, "--show-on"), "left,right")
                self.assertEqual(scene.watch("weather"), before)
            self.assertTrue({"--mix", "--audio", "--paused"} <= set(before))
            self.assertFalse({"--idle", "--stop-after", "--ignore-pointer-motion"} & set(before))

    def test_idle_preview_passes_a_private_sky_only_on_the_pipe(self):
        scene = Scene(
            light="Calendar",
            custom_time=37321200,
            location=(40.23, -13.7),
            weather="Fair",
            season="Follow date",
            audio=True,
            paused=True,
        )
        args = scene.idle_preview("weather", wake_on_motion=False)
        self.assertEqual(value(args, "--sky"), "local")
        self.assertEqual(value(args, "--season"), "calendar")
        self.assertNotIn("--state", args)
        self.assertEqual(json.loads(scene.sky_input()), [40.23, -13.7])
        for coordinate in ("40.23", "-13.7"):
            self.assertNotIn(coordinate, " ".join(args))

    def test_viewing_choices(self):
        for mode, flag in (
            ("Window", None),
            ("Fullscreen", "--fullscreen"),
            ("Panorama", "--span"),
            ("Mirror", "--mirror"),
        ):
            args = Scene(display=mode, audio=True, paused=True, dim=True, fixed=True).watch("state")
            self.assertEqual(
                set(args) & {"--span", "--mirror", "--fullscreen"}, {flag} if flag else set()
            )
            self.assertTrue({"--locked", "--dim", "--audio", "--paused"} <= set(args))

    def test_screen_choices_are_local_to_multi_output_playback(self):
        chosen = ("DP-2", "VIRTUAL_1.0")
        for mode in ("Panorama", "Mirror", "Window", "Fullscreen"):
            scene = Scene(display=mode, show_on=chosen, light="Last light", weather="Fair")
            self.assertNotIn(chosen[1], repr(scene))
            args = scene.watch("state")
            if mode in ("Panorama", "Mirror"):
                self.assertEqual(value(args, "--show-on"), ",".join(chosen))
            else:
                self.assertNotIn("--show-on", args)
            for offline in (scene.opening(), scene.still("test", 0), scene.clip("out", 0, 1)):
                self.assertFalse(set(offline) & {"--mirror", "--span", "--show-on"})
                self.assertNotIn(chosen[1], " ".join(offline))
            self.assertNotIn("--show-on", Scene(display=mode).watch("state"))

    def test_rejects_ambiguous_or_unsupported_screen_selections(self):
        for names in (
            ("",),
            ("A", "A"),
            (None,),
            ("x" * 129,),
            ("One,Two",),
            ("A B",),
            ("文",),
            tuple(str(i) for i in range(9)),
            "DP-1",
        ):
            with self.assertRaises(ValueError):
                Scene(display="Mirror", show_on=names).watch("state")
        option_like = Scene(display="Mirror", show_on=("-left",)).watch("state")
        self.assertIn("--show-on=-left", option_like)
        names = tuple(str(i) for i in range(8))
        args = Scene(display="Panorama", show_on=names).watch("state")
        self.assertEqual(value(args, "--show-on"), ",".join(names))

    def test_live_sound_never_opts_a_recording_into_audio(self):
        for mix in [(0, 0, 0), (7, 100, 45), (0, 100, 0)]:
            silent = Scene(mix=mix).watch("state")
            self.assertFalse({"--audio", "--mix"}.intersection(silent))
            scene = Scene(light="Last light", weather="Fair", audio=True, mix=mix)
            self.assertEqual(value(scene.watch("state"), "--mix"), ",".join(map(str, mix)))
            for args in (scene.still("out.png", 0), scene.clip("out.mp4", 0, 1), scene.opening()):
                self.assertFalse({"--audio", "--mix", "--clip-mix"}.intersection(args))
        self.assertNotIn("--mix", Scene(audio=True).watch("state"))
        for invalid in [(0, 100), (101, 0, 1), (True, 90, 7), (0, -1, 0), (1, 2, 3.5)]:
            with self.assertRaises(ValueError):
                Scene(audio=True, mix=invalid).watch("state")

    def test_clip_sound_applies_only_to_that_recording_and_held_request(self):
        scene = Scene(light="Last light", weather="Changing", mix=(40, 60, 0))
        size = "640x360"
        for levels in [scene.mix, (30, 30, 100), (0, 0, 100)]:
            args = scene.clip("flight.mp4", 5, 12, size=size, clip_mix=levels)
            self.assertEqual(value(args, "--clip-mix"), ",".join(map(str, levels)))
            self.assertFalse({"--mix", "--audio"}.intersection(args))
            request = scene.retake("flight.mp4", size, 12, keep_clip=True, clip_mix=levels)
            data = json.loads(request)
            self.assertEqual(data["clip_mix"], list(levels))
            self.assertTrue(data["keep_clip"])
        for args in (
            scene.clip("out.mp4", 5, 1),
            scene.idle_preview("private", wake_on_motion=True),
            scene.opening(),
        ):
            self.assertNotIn("--clip-mix", args)
        self.assertNotIn("clip_mix", json.loads(scene.retake("out.mp4", size, 1)))
        self.assertIsNone(scene.retake("still.png", size, clip_mix=scene.mix))
        for levels in [(0, 0, 0), (1, 2), (-1, 1, 50), (3, True, 27), (2, 3, 101), (1, 2.5, 3)]:
            with self.assertRaises(ValueError):
                scene.clip("flight.mp4", 5, 1, clip_mix=levels)
            with self.assertRaises(ValueError):
                scene.retake("flight.mp4", size, 12, clip_mix=levels)

    @patch("scene.time.time", return_value=EPOCH + 100)
    def test_still_carries_scene_without_playback_options(self, _):
        for gentle, moment in ((False, 100), (True, 48)):
            scene = Scene(
                weather="Rain",
                gentle=gentle,
                seed=42,
                fixed=True,
                dim=True,
                flock=4096,
                paused=True,
                audio=True,
                display="Panorama",
            )
            args = scene.still("The Fjord.png", 9.6)
            self.assertEqual(args[0], "still")
            self.assertEqual(float(value(args, "--moment")), moment)
            self.assertEqual(value(args, "--at"), "9.6")
            self.assertIn("--from-launch", args)
            self.assertNotIn("--from-launch", scene.watch("state"))
            self.assertEqual(value(args, "--size"), "1920x1080")
            self.assertEqual(value(args, "--output"), "The Fjord.png")
            self.assertEqual(value(args, "--flock"), "4096")
            self.assertEqual(value(args, "--seed"), "42")
            self.assertTrue({"--locked", "--dim"} <= set(args))
            live = {"--span", "--fullscreen", "--audio", "--paused", "--adaptive", "--fps"}
            self.assertFalse(live.intersection(args))

    def test_automatic_follows_power_only_during_visits(self):
        scene = Scene(light="Last light", weather="Changing")
        for args in (scene.watch("state"), scene.idle_preview("state", wake_on_motion=False)):
            self.assertIn("--follow-power", args)
            self.assertIn("--adaptive", args)
            self.assertEqual(value(args, "--fps"), "60")
        for quality, fps in (("Balanced", "60"), ("Eco", "30")):
            chosen = Scene(quality=quality)
            for args in (chosen.watch("state"), chosen.idle_preview("state", wake_on_motion=True)):
                self.assertNotIn("--follow-power", args)
                self.assertIn("--adaptive", args)
                self.assertEqual(value(args, "--fps"), fps)
        for args in (scene.still("frame.png", 0), scene.clip("turn.mp4", 0, 1), scene.opening()):
            self.assertNotIn("--follow-power", args)

    def test_clip_is_a_fixed_step_render_from_the_still_opening(self):
        scene = Scene(
            light="Last light",
            weather="Clearing",
            spectacles="None",
            flock=8192,
            seed=1,
            fixed=True,
            dim=True,
            display="Panorama",
            audio=True,
            paused=True,
            quality="Balanced",
        )
        path = Path("/clips/The Fjord; $1.mp4")
        for seconds, offset in ((1, 0), (12, 19.5), (30, 120), (9, 1060.3), (1, 1200)):
            args = scene.clip(path, offset, seconds)
            self.assertEqual(args[0], "record")
            self.assertEqual(args[1:-6], scene.still("still.png", offset)[1:-2])
            self.assertEqual(
                args[-6:], ["--fps", "30", "--frames", str(seconds * 30), "--mp4", str(path)]
            )
            self.assertTrue({"--stats", "--from-launch", "--locked", "--dim"} <= set(args))
            live = {"--span", "--fullscreen", "--state", "--audio", "--paused", "--adaptive"}
            self.assertFalse(live.intersection(args))

    @patch("scene.time.time", return_value=EPOCH + 100)
    def test_gentle_clips_keep_world_offsets_and_real_time_durations(self, _):
        scene = Scene(weather="Mist", gentle=True, spectacles="The Passage")
        args = scene.clip("out.mp4", 4.8, 10)
        self.assertEqual(float(value(args, "--moment")), 48)
        self.assertEqual(value(args, "--at"), "4.8")
        self.assertEqual(value(args, "--frames"), "300")
        self.assertTrue({"--gentle", "--locked", "--natural"} <= set(args))
        self.assertNotIn("--cue", args)

    def test_export_clock_and_seconds_reach_the_same_instant(self):
        for text, seconds in (
            (" 0:00 ", 0),
            (".5", 0.5),
            ("0:09,2", 9.2),
            ("19.5", 19.5),
            ("1:01.029", 61.029),
            ("0:01:14", 44 / 30),
            ("13:37", 817),
            ("17:40.3", 1060.3),
            ("1060,3", 1060.3),
            ("07:40:16", 13816 / 30),
            ("19:59:29", 35999 / 30),
            ("19:59.999", 1199.999),
            ("20:00:00", 1200),
            ("1200", 1200),
        ):
            self.assertEqual(capture_time(text), seconds)
            self.assertEqual(capture_time(capture_text(seconds)), seconds)
        self.assertEqual(capture_text(60), "1:00")
        self.assertEqual(capture_text(1060.3), "17:40.3")
        self.assertEqual(capture_text(1060.3, frames=True), "17:40:09")
        for text in (
            "",
            ".",
            "-0.1",
            "NaN",
            "inf",
            "1e2",
            "20:00.001",
            "1200.001",
            "21:01",
            "1:60",
            "0:2",
            "0:21:30",
            "1:23.4:05",
            "7:01:1",
            "20:00:01",
            "20:00:00:00",
            "1:37:00.001",
            "0:10;20",
            "10.9999",
            "1" * 10000,
        ):
            with self.subTest(text=text[:40]), self.assertRaises(ValueError):
                capture_time(text)

    def test_only_bounded_captures_without_checkpoint_weather(self):
        with self.assertRaises(ValueError):
            Scene().clip("out.mp4", 0, 1)
        scene = Scene(weather="Fair")
        for seconds in (0, -1, 31, 1.5, True, None):
            with self.assertRaises(ValueError):
                scene.clip("out.mp4", 0, seconds)
        for offset in (-0.1, 1200.001, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                scene.clip("out.mp4", offset, 12)
            with self.assertRaises(ValueError):
                scene.still("out.png", offset)
