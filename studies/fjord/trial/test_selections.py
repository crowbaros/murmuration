import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import render_selections
import review_selections
from long_visit import FPS, probe_file, verify_timeline
from selections import (
    RETURNS,
    SAMPLES,
    Film,
    after_rain,
    lighting,
    programme,
    ten_flights,
)


class SelectionsTest(unittest.TestCase):
    def test_studio_openings_and_all_nine_figures_have_a_film_at_launch(self):
        from dataclasses import replace

        from openings import ARTWORK, FIGURES, SCENES, SEASONAL, camera_view
        from scene import capture_text, capture_time

        from review_scene import locate
        from selection_kit import GUIDES
        from selections import EVENING, films_for

        self.assertEqual(len(ARTWORK), 83)
        for item in ARTWORK:
            with self.subTest(opening=item.name):
                name, track, frame = locate(item.scene, GUIDES)
                if name == "evening":
                    continue
                film = list(films_for(name)[1])[track - 1]
                i, offset = divmod(frame, film.seconds * FPS)
                cut = film.cuts[i]
                self.assertEqual(
                    replace(cut.opening.scene, mark=None),
                    replace(item.scene, mark=None),
                )
                mark = item.scene.mark
                self.assertEqual(
                    (cut.first + offset) / FPS, capture_time(mark) if mark else 0
                )
        for key, items, seconds in (
            ("openings", SCENES[:-1], 60),
            ("seasons", SEASONAL, 36),
            ("figures", FIGURES, 40),
        ):
            shore, moving = films_for(key)[1]
            for film in (shore, moving):
                self.assertEqual(film.seconds, seconds)
                for cut, original in zip(film.cuts, items, strict=True):
                    view = camera_view(original, film is shore)
                    scene = view.scene
                    if scene.fixed != (film is shore):
                        scene = scene.other_camera()
                    self.assertEqual(cut.opening.scene, scene)
                    self.assertEqual(cut.first, 0)
                    self.assertEqual(cut.picture, round(original.second * FPS))
                    self.assertTrue(0 <= cut.picture < seconds * FPS)
            with self.assertRaises(ValueError):
                programme(gallery=key, excerpts=True)

        for i, (clock, frame) in enumerate(((170264, 407), (11430, 625), (39020, 583))):
            for fixed, track in ((True, 1), (False, 2)):
                scene = replace(
                    EVENING,
                    custom_time=clock,
                    fixed=fixed,
                    mark=capture_text(frame / FPS, frames=True),
                )
                self.assertEqual(
                    locate(scene, GUIDES), ("encounters", track, i * 36 * FPS + frame)
                )
        still = next(item.scene for item in FIGURES if item.name == "still")
        self.assertEqual(
            locate(replace(still, mark="0:08:03"), GUIDES),
            ("figures", 2, 4 * 40 * FPS + 243),
        )
        # Shots which overlap Ten flights keep their existing destination.
        self.assertEqual(
            locate(replace(SCENES[0].scene, mark="0:19:15"), GUIDES), ("ten", 2, 1260)
        )
        with self.assertRaises(ValueError):
            locate(replace(SCENES[4].scene, mark="1:00"), GUIDES)
        with self.assertRaises(ValueError):
            locate(SCENES[4].scene, ["ten", "weather", "ridge", "quiet"])

    def test_find_the_exact_recorded_view_or_leave_the_scene_to_studio(self):
        from dataclasses import replace

        from review_scene import locate
        from selections import EVENING, ORDINARY, capture_text

        for fixed, ordinary, scheduled in ((True, 1, 3), (False, 2, 4)):
            for scene, track in ((ORDINARY, ordinary), (EVENING, scheduled)):
                for mark, frame in [
                    (None, 0),
                    ("0:00:01", 1),
                    ("17:40.3", 31809),
                    ("19:59:29", 35999),
                ]:
                    shot = replace(scene, fixed=fixed, mark=mark)
                    self.assertEqual(
                        locate(shot, ["evening"]), ("evening", track, frame)
                    )
        for change in (
            {"seed": 1},
            {"weather": "Fair"},
            {"gentle": True},
            {"dim": True},
            {"flock": 0},
            {"custom_time": 165901},
            {"soft_light": True},
            {"mark": "20:00"},
            {"mark": "0:00.033"},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                locate(replace(ORDINARY, **change), ["evening"])
        # When the kit has both, let the viewer continue past the last wingbeat.
        last = replace(EVENING, mark="13:36:10")
        self.assertEqual(locate(last, ["last", "evening"]), ("evening", 4, 24490))
        self.assertEqual(locate(last, ["last"]), ("last", 1, 180))
        for i in (24309, 25210):
            with self.assertRaises(ValueError):
                locate(replace(last, mark=capture_text(i / FPS, frames=True)), ["last"])

    def test_every_chapter_maps_both_ends_and_the_illustration_back_to_the_film(self):
        from dataclasses import replace

        from review_scene import locate
        from selections import GALLERIES, capture_text

        checked = 0
        for key in (*GALLERIES, "ten", "last", "weather", "passage", "light"):
            options = (
                {"gallery": key}
                if key in GALLERIES
                else {}
                if key == "ten"
                else {key: True}
            )
            for track, film in enumerate(programme(**options)[1], 1):
                length = film.seconds * FPS
                for index, cut in enumerate(film.cuts):
                    for offset in (0, cut.picture, length - 1):
                        mark = capture_text((cut.first + offset) / FPS, frames=True)
                        shot = replace(cut.opening.scene, mark=mark)
                        with self.subTest(
                            key=key, film=film.name, cut=index, offset=offset
                        ):
                            self.assertEqual(
                                locate(shot, [key]),
                                (key, track, index * length + offset),
                            )
                        checked += 1
        self.assertEqual(checked, 126 * 3)

    def test_saved_frame_uses_the_matching_film_as_the_first_decoder(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for name in ("Shore", "Moving"):
                (folder / f"{name}.mp4").touch()
            with patch.object(Film, "check"), patch("os.execvpe") as start:
                review_selections.launch(folder, gallery="ridge", from_cut="2:00901")
                command = start.call_args.args[1]
                self.assertIn("--start=30.033333", command)
                self.assertEqual(command[-1], str(folder / "Moving.mp4"))
                self.assertIn(f"--external-file={folder / 'Shore.mp4'}", command)
                for pos in (
                    "0:00000",
                    "3:00001",
                    "1:02160",
                    "2:1",
                    "2:-0001",
                    "1:00101\n",
                ):
                    with self.subTest(position=pos), self.assertRaises(ValueError):
                        review_selections.launch(folder, gallery="ridge", from_cut=pos)
                self.assertEqual(start.call_count, 1)

    def test_only_matching_scenes_can_continue_in_the_uncut_recording(self):
        from dataclasses import replace

        expected = [
            ({"gallery": "quiet"}, [[1] * 6, [2] * 6]),
            ({"last": True}, [[4], [3]]),
            (
                {},
                [
                    [None] * 6 + [1, None, None, 3],
                    [None] * 5 + [2, 2, None, None, 4],
                ],
            ),
        ]
        for options, tracks in expected:
            _, films = programme(**options)
            for film, ids in zip(films, tracks, strict=True):
                with self.subTest(options=options, view=film.name):
                    self.assertEqual([c.uncut for c in film.cuts], ids)
                    for cut, index in zip(film.cuts, ids, strict=True):
                        if index:
                            self.assertGreaterEqual(cut.first, 0)
                            self.assertLessEqual(cut.first + film.seconds * FPS, 36000)
        for options in (
            {"gallery": "water"},
            {"gallery": "ridge"},
            {"light": True},
            {"weather": True},
            {"passage": True},
        ):
            for film in programme(**options)[1]:
                self.assertFalse(any(cut.uncut for cut in film.cuts))
        cut = next(ten_flights()).cuts[-1]
        for changes in ({"seed": 1}, {"gentle": True}, {"speed": 50}, {"dim": True}):
            scene = replace(cut.opening.scene, **changes)
            self.assertIsNone(
                replace(cut, opening=replace(cut.opening, scene=scene)).uncut
            )

    def test_gallery_movies_keep_the_studio_marks_and_both_cameras(self):
        from openings import QUIET, RIDGE, WATER, camera_view
        from scene import capture_time

        for key, items, anchors in (
            ("water", WATER, [2010, 45, 1050, 690, 1755, 3504]),
            ("ridge", RIDGE, [2910, 3270, 360, 9360, 360, 360]),
            ("quiet", QUIET, [5850, 11250, 16650, 23850, 29250, 35400]),
        ):
            with self.subTest(key=key):
                _, films = programme(gallery=key)
                shore, moving = films
                self.assertEqual((shore.name, moving.name), ("Shore", "Moving"))
                self.assertEqual(shore.chapters, moving.chapters)
                self.assertEqual(len(shore.chapters), 6)
                for film in (shore, moving):
                    self.assertEqual((film.seconds, film.size), (12, (1920, 1080)))
                    for item, cut, frame in zip(items, film.cuts, anchors, strict=True):
                        opening = camera_view(item, film is shore)
                        self.assertEqual(cut.opening.name, opening.name)
                        self.assertEqual(cut.opening.scene, opening.scene)
                        self.assertEqual(capture_time(opening.scene.mark) * FPS, frame)
                        self.assertEqual(cut.first + cut.picture, frame)
                        self.assertEqual(cut.picture, min(frame, 180))
                        self.assertEqual(
                            opening.scene.clip_timing(opening.second),
                            (cut.first / FPS, film.seconds),
                        )
                        self.assertIsNone(opening.scene.location)
                # The two pictures above the pass share one continuous approach.
                if key == "ridge":
                    first, second, *_ = shore.cuts
                    self.assertEqual(first.first + 12 * FPS, second.first)
                if key != "quiet":
                    with self.assertRaisesRegex(ValueError, "folder"):
                        review_selections.launch(gallery=key)
                with self.assertRaisesRegex(ValueError, "one comparison"):
                    programme(gallery=key, light=True)
        with self.assertRaisesRegex(ValueError, "collection"):
            programme(gallery="other")

    def check_excerpts(self, key, name, duration, marks):
        _, clips = programme(gallery=key, excerpts=True)
        _, full = programme(gallery=key)
        folder = Path(__file__).parent / name
        middle = duration * FPS // 2
        for film, clip in zip(full, clips, strict=True):
            self.assertEqual(clip.name, film.name)
            self.assertEqual((clip.seconds, clip.size), (duration, (960, 540)))
            self.assertEqual(len(clip.chapters), len(marks))
            for source, cut, mark in zip(film.cuts, clip.cuts, marks, strict=True):
                self.assertEqual(cut.opening, source.opening)
                self.assertEqual(source.first + source.picture, mark)
                self.assertEqual((cut.first, cut.picture), (mark - middle, middle))
                self.assertGreaterEqual(cut.first, source.first)
                self.assertLessEqual(
                    cut.first + duration * FPS, source.first + film.seconds * FPS
                )
                cut.check_scene(folder / f"{cut.opening.name}.json")
            if shutil.which("ffprobe"):
                clip.check(folder / f"{clip.name}.mp4")
        with patch.object(Film, "check"), patch("os.execvpe") as start:
            review_selections.launch(gallery=key, studio=Path(sys.executable))
        _, command, env = start.call_args.args
        self.assertEqual(Path(command[-1]), folder / "Shore.mp4")
        self.assertIn(f"--external-file={folder / 'Moving.mp4'}", command)
        plan = json.loads(env["MURMURATION_EDIT"])
        self.assertEqual((plan["length"], plan["count"]), (duration * FPS, len(marks)))
        for view in plan["views"].values():
            for cut, mark in zip(view["cuts"], marks, strict=True):
                self.assertEqual(cut["first"] + cut["picture"], mark)
                self.assertEqual(Path(cut["scene"]).parent, folder)

    def test_included_quiet_chapters_keep_the_original_flight_frame(self):
        self.assertEqual(programme(gallery="quiet")[0], "Before dawn")
        self.check_excerpts(
            "quiet", "2026-12-29-dawn", 6, (5850, 11250, 16650, 23850, 29250, 35400)
        )

    def test_encounter_excerpts_open_at_the_same_frame_as_the_guide(self):
        title, clips = programme(gallery="encounters", excerpts=True)
        self.assertEqual(title, "Encounters")
        self.assertTrue(all(cut.uncut is None for film in clips for cut in film.cuts))
        self.check_excerpts("encounters", "2026-12-29-encounters", 8, (407, 625, 583))

    def test_both_cameras_share_six_returns_and_the_three_short_visits(self):
        shore, moving = after_rain()
        self.assertEqual(shore.chapters, moving.chapters)
        self.assertEqual(shore.chapters[-1], (120, 144, "Sunlit point"))
        minutes = [0, 150, 240, 180, 225, 240]
        marks = [9, 9, 1, 6, 12, 12]
        for film, short in zip((shore, moving), after_rain(excerpts=True), strict=True):
            self.assertEqual(film.name, short.name)
            self.assertEqual(film.size, (1920, 1080))
            self.assertEqual(short.size, (768, 432))
            self.assertEqual(short.cuts, film.cuts[:3])
            self.assertEqual(short.chapters[-1], (24, 36, "After rain"))
            for cut, minute, mark in zip(film.cuts, minutes, marks, strict=True):
                self.assertEqual(cut.first, 0)
                self.assertEqual(cut.picture, FPS * mark)
                scene = cut.opening.scene
                self.assertEqual(scene.weather, "Cycle")
                self.assertEqual(scene.weather_minute, minute)
                self.assertEqual(scene.fixed, film is shore)
                self.assertEqual(scene.spectacles, "None")
                self.assertNotIn("--state", scene.opening())
                if film is moving:
                    self.assertIsNone(scene.framing)
            for cut in short.cuts:
                cut.check_scene(RETURNS / f"{cut.opening.name}.json")
            if shutil.which("ffprobe"):
                short.check(RETURNS / f"{short.name}.mp4")
        self.assertEqual(shore.cuts[4].opening.scene.framing.zoom, 200)
        self.assertEqual(shore.cuts[5].opening.scene.framing.zoom, 190)
        for wrong in ("before-rain-moving", "cloudburst-shore"):
            with self.assertRaisesRegex(ValueError, "does not match"):
                shore.cuts[0].check_scene(RETURNS / f"{wrong}.json")

    def test_the_last_bird_picks_a_frame_in_the_flight_from_either_camera(self):
        with self.assertRaisesRegex(ValueError, "one comparison"):
            programme(weather=True, last=True)
        title, full = programme(last=True)
        self.assertEqual(title, "The Last Bird")
        _, clips = programme(last=True, excerpts=True)
        folder = RETURNS.parent / "2026-12-28-guide"
        for name, film, small in zip(("Moving", "Shore"), full, clips, strict=True):
            self.assertEqual(film.name, name)
            self.assertEqual(film.size, (1920, 1080))
            self.assertEqual(film.seconds, 30)
            self.assertEqual(small.size, (960, 540))
            self.assertEqual(film.cuts, small.cuts)
            (cut,) = film.cuts
            self.assertEqual(cut.first, 24310)
            self.assertEqual(cut.picture, 180)
            self.assertEqual(cut.opening.scene.fixed, name == "Shore")
            self.assertEqual(cut.opening.scene.mark, "13:30:10")
            cut.check_scene(folder / f"{name}.json")
            if shutil.which("ffprobe"):
                small.check(folder / f"{name}.mp4")
        with patch("os.execvpe") as start, patch.object(Film, "check"):
            editor = Path(sys.executable)
            review_selections.launch(last=True, studio=editor)
            _, args, env = start.call_args.args
            self.assertEqual(args[-1], str(folder / "Moving.mp4"))
            plan = json.loads(env["MURMURATION_EDIT"])
            self.assertEqual((plan["length"], plan["count"]), (900, 1))
            self.assertFalse(plan["light"])
            for name, other in [("Moving", "Shore"), ("Shore", "Moving")]:
                view = plan["views"][name]
                self.assertEqual(view["switches"], {"c": other})
                (cut,) = view["cuts"]
                self.assertEqual(cut["first"] + cut["picture"], 24490)
                self.assertEqual(Path(cut["scene"]), folder / f"{name}.json")

    def test_weather_key_visits_only_matching_chapters(self):
        with self.assertRaisesRegex(ValueError, "one comparison"):
            programme(light=True, weather=True)
        with self.assertRaisesRegex(ValueError, "Ten flights"):
            programme(excerpts=True)
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(Film, "check"),
            patch("os.execvpe") as start,
        ):
            root = Path(tmp) / "After rain #1"
            root.mkdir()
            for film in after_rain():
                (root / f"{film.name}.mp4").touch()
            for folder, count, length in ((None, 3, 360), (root, 6, 720)):
                review_selections.launch(folder, weather=True)
                _, args, env = start.call_args.args
                plan = json.loads(env["MURMURATION_EDIT"])
                self.assertEqual(args[-1], str((folder or RETURNS) / "Shore.mp4"))
                self.assertEqual(plan["weather"], 3)
                self.assertEqual(plan["count"], count)
                self.assertEqual(plan["length"], length)
                self.assertNotIn("studio", plan)
                for name, view in plan["views"].items():
                    other = plan["views"][view["switches"]["c"]]
                    self.assertEqual(other["switches"], {"c": name})
                    self.assertEqual(view["cuts"], other["cuts"])
                    self.assertEqual(view["cuts"][2]["picture"], FPS)

    def test_moving_camera_alone_visits_the_rock_at_the_final_cut(self):
        shore, moving = [
            review_selections.view(film, None, False)["cuts"][-1]
            for film in ten_flights()
        ]
        self.assertEqual(shore["title"], "Across the inlet")
        self.assertEqual(moving["title"], "The Last Bird")
        for key in ("first", "picture"):
            self.assertEqual(shore[key], moving[key])

    def test_every_cut_reaches_its_picture_six_seconds_in(self):
        shore, moving = ten_flights()
        self.assertEqual(shore.chapters, moving.chapters)
        self.assertEqual(len(shore.chapters), 10)
        self.assertEqual(shore.chapters[-1], (108, 120, "The Last Bird"))
        starts = [0, 300, 600, 405, 108, 31629, 10620, 1530, 270, 24300]
        names = set()
        for film in (shore, moving):
            self.assertEqual([cut.first for cut in film.cuts], starts)
            for cut in film.cuts:
                names.add(cut.opening.name)
                self.assertEqual(cut.picture, 6 * FPS)
                self.assertEqual(cut.opening.scene.fixed, film is shore)
                self.assertEqual(cut.opening.scene.rate, 1)
                self.assertIsNone(cut.opening.scene.location)
                self.assertNotIn("--state", cut.opening.scene.opening())
        self.assertEqual(len(names), 20)
        self.assertIsNone(moving.cuts[5].opening.scene.framing)
        close = shore.cuts[5]
        self.assertIn("17:40:09", close.times())
        self.assertEqual(close.opening.scene.framing.zoom, 160)
        self.assertEqual(close.opening.scene.spectacles, "None")

    def test_short_films_have_the_same_scenes_and_artwork_as_full_flights(self):
        full = list(lighting())
        self.assertEqual(len(full), 8)
        for film, excerpt in zip(full, lighting(excerpts=True), strict=True):
            self.assertEqual(film.name, excerpt.name)
            self.assertEqual(film.cuts[0].opening, excerpt.cuts[0].opening)
            cut = excerpt.cuts[0]
            self.assertEqual(cut.first, 150)
            self.assertEqual(
                cut.picture, 162 if film.name.startswith("passage") else 228
            )
            cut.check_scene(SAMPLES / f"{film.name}.json")
            if shutil.which("ffprobe"):
                excerpt.check(SAMPLES / f"{film.name}.mp4")
            wrong = full[0] if film != full[0] else full[1]
            with self.assertRaisesRegex(ValueError, "does not match"):
                cut.check_scene(SAMPLES / f"{wrong.name}.json")

    def test_only_the_checked_kit_offers_a_private_uncut_position(self):
        from selections import DEPARTURE

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.dict(os.environ, MURMURATION_EDIT='{"uncut":"unexpected"}'),
            patch.object(Film, "check"),
            patch("os.execvpe") as start,
        ):
            root = Path(tmp)
            shots = root / "The Last Bird"
            (shots / "scenes").mkdir(parents=True)
            for name in ("Moving", "Shore"):
                shutil.copyfile(
                    DEPARTURE / f"{name}.json", shots / f"scenes/{name}.json"
                )
                (shots / f"{name}.mp4").touch()
            editor = Path(sys.executable)
            private = root / "Position #1"
            private.mkdir(mode=0o700)
            slot = private / "position"

            def plan():
                return json.loads(start.call_args.args[2]["MURMURATION_EDIT"])

            review_selections.launch(shots, last=True, studio=editor)
            self.assertNotIn("uncut", plan())
            self.assertNotIn("uncut", plan()["views"]["Moving"]["cuts"][0])
            with self.assertRaisesRegex(ValueError, "kit"):
                review_selections.launch(shots, last=True, uncut=private)
            with self.assertRaisesRegex(ValueError, "kit"):
                review_selections.launch(last=True, studio=editor, uncut=private)
            self.assertFalse(slot.exists())
            review_selections.launch(shots, last=True, studio=editor, uncut=private)
            self.assertEqual(plan()["uncut"], str(slot))
            self.assertEqual(plan()["views"]["Moving"]["cuts"][0]["uncut"], 4)
            self.assertEqual(plan()["views"]["Shore"]["cuts"][0]["uncut"], 3)
            self.assertEqual(slot.read_bytes(), b"")
            slot.write_text("earlier")
            with self.assertRaises(FileExistsError):
                review_selections.launch(shots, last=True, studio=editor, uncut=private)
            self.assertEqual(slot.read_text(), "earlier")
            slot.unlink()
            slot.symlink_to(root / "elsewhere")
            with self.assertRaises(FileExistsError):
                review_selections.launch(shots, last=True, studio=editor, uncut=private)
            self.assertFalse(slot.exists())
            self.assertTrue(slot.is_symlink())
            self.assertEqual(start.call_count, 2)

    @unittest.skipUnless(shutil.which("lua"), "needs Lua")
    def test_uncut_key_uses_the_current_frame_and_camera_even_during_repeat(self):
        viewer = Path(__file__).with_name("review_selections.lua")
        script = """
local keys, events, props, note, code = {}, {}, {vid=7, ['time-pos']=0}
local plan = {
    fps=30, count=2, length=360, studio='Studio',
    views={
        Shore={cuts={{first=31629, title='The crossing'}, {first=10620, uncut=1}}, switches={c='Moving'}},
        Moving={cuts={{first=31629, uncut=2}, {first=10620, uncut=2}}, switches={c='Shore'}},
    }
}
package.loaded['mp.utils'] = {
    parse_json=function() return plan end, split_path=function(s) return '', s end,
}
package.loaded['mp'] = {
    get_property_native=function() return {
        {type='video', id=7, ['external-filename']='Shore.mp4'},
        {type='video', id=4, ['external-filename']='Moving.mp4'},
    } end,
    get_property_number=function(k) return props[k] end,
    get_property_bool=function() return false end,
    set_property_number=function(k,v) props[k]=v end,
    set_property=function(k,v) props[k]=v end,
    set_property_bool=function(k,v) props[k]=v end,
    commandv=function(cmd,v)
        if cmd=='seek' then props['time-pos']=v
        else assert(cmd=='quit') code=v end
    end,
    register_event=function(k,v) events[k]=v end,
    add_forced_key_binding=function(k,_,v) keys[k]=v end,
    osd_message=function(text) note=text end,
}
dofile(arg[1])
events['file-loaded']()
keys['?']()
assert(not keys.u and not note:find('U '))
plan.uncut=arg[2]
events['file-loaded']()
keys['?']()
assert(keys.u and note:find('U '))
keys.l()
keys.u()
assert(not code and note:find('C') and props.pause and props.vid==7 and props['ab-loop-b']==12)
keys.c()
props['time-pos']=359/30
keys.u()
assert(code==90 and props.pause)
local function result()
    local file=assert(io.open(arg[2]))
    local line=file:read('*a')
    file:close()
    return line
end
assert(result()=='2:31988\\n')
code=nil
keys.c()
props['time-pos']=12
keys.u()
assert(code==90 and result()=='1:10620\\n')
props['time-pos']=24
keys.u()
assert(result()=='1:10979\\n')
code=nil
plan.uncut=arg[2] .. '/missing'
keys.u()
assert(not code and note:find('Long evening'))
"""
        with tempfile.TemporaryDirectory() as tmp:
            slot = Path(tmp) / "position"
            slot.touch()
            subprocess.run(
                ["lua", "-", viewer, slot],
                input=script,
                check=True,
                text=True,
                timeout=5,
            )

    @unittest.skipUnless(shutil.which("lua"), "needs Lua")
    def test_picture_list_keeps_the_camera_and_follows_the_loop(self):
        viewer = Path(__file__).with_name("review_selections.lua")
        script = """
local keys, props, loaded, menu, help = {}, {vid=3, ['time-pos']=12, pause=false}
local plan = {
    fps=30, count=2, length=360,
    views={Shore={cuts={
        {first=180, picture=181, title='Dark water'},
        {first=9180, picture=180, title='White ribbon'},
    }}}
}
package.loaded['mp.utils'] = {
    parse_json=function() return plan end, split_path=function(s) return '', s end,
}
local function set(k,v) props[k]=v end
local function get(k) return props[k] end
package.loaded['mp'] = {
    get_property_native=function() return {
        {type='video', id=3, ['external-filename']='Shore.mp4'},
    } end,
    get_property_number=get, get_property_bool=get,
    set_property_number=set, set_property=set, set_property_bool=set,
    commandv=function(cmd,v,how)
        assert(cmd=='seek' and how=='absolute+exact')
        set('time-pos',v)
    end,
    register_event=function(_,f) loaded=f end,
    add_forced_key_binding=function(k,_,v) keys[k]=v end,
    osd_message=function(text) help=text end,
}
package.loaded['mp.input'] = {}
dofile(arg[1])
loaded()
keys['?']()
assert(not keys.g and not help:find('G '))
package.loaded['mp.input'].select=function(opts) menu=opts end
dofile(arg[1])
loaded()
keys['?']()
assert(keys.g and help:find('G '))
keys.g()
assert(props.pause and menu.default_item==2 and #menu.items==2 and help=='')
assert(menu.items[1]:find('Dark water') and menu.items[1]:find('00:12:01'))
assert(menu.items[2]:find('White ribbon') and menu.items[2]:find('05:12:00'))
menu.closed()
assert(not props.pause and get('time-pos')==12)
props.pause=true
keys.l()
keys.g()
menu.closed()
assert(props.pause and get('time-pos')==12 and get('ab-loop-a')==12)
props.pause=false
keys.g()
menu.submit(1)
menu.closed()
assert(props.pause and props.vid==3 and get('time-pos')==181/30)
assert(get('ab-loop-a')==0 and get('ab-loop-b')==12)
keys.g()
assert(menu.default_item==1)
menu.submit(1)
menu.closed()
assert(get('time-pos')==181/30 and props.pause)
"""
        subprocess.run(
            ["lua", "-", viewer], input=script, check=True, text=True, timeout=5
        )

    def test_only_an_explicit_local_launcher_can_enable_the_editor(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.dict(os.environ, MURMURATION_EDIT='{"studio":"unexpected"}'),
            patch.object(Film, "check"),
            patch("os.execvpe") as start,
        ):
            directory = Path(tmp) / "The owner's films"
            directory.mkdir()
            editor = directory / "Studio launcher"
            editor.write_text("#!/bin/sh\nexit 1\n")
            with self.assertRaisesRegex(ValueError, "executable"):
                review_selections.launch(light=True, studio=editor)
            editor.chmod(0o700)
            with self.assertRaisesRegex(ValueError, "Missing"):
                review_selections.launch(directory)
            for film in ten_flights():
                (directory / f"{film.name}.mp4").touch()
            with self.assertRaisesRegex(ValueError, "scene"):
                review_selections.launch(directory, studio=editor)
            start.assert_not_called()
            review_selections.launch(directory)
            _, args, env = start.call_args.args
            self.assertIn("--no-load-scripts", args)
            self.assertEqual(args[-2:], ["--", str(directory / "Shore.mp4")])
            plan = json.loads(env["MURMURATION_EDIT"])
            self.assertNotIn("studio", plan)
            self.assertNotIn("scene", plan["views"]["Shore"]["cuts"][0])
            review_selections.launch(light=True, studio=editor)
            _, args, env = start.call_args.args
            self.assertIn("--start=5.4", args)
            plan = json.loads(env["MURMURATION_EDIT"])
            self.assertEqual(plan["studio"], str(editor))
            for name, view in plan["views"].items():
                choices = view["switches"]
                for key in ("c", "l"):
                    other = plan["views"][choices[key]]
                    self.assertEqual(other["switches"][key], name)
                self.assertEqual(
                    Path(view["cuts"][0]["scene"]), SAMPLES / f"{name}.json"
                )

    def test_never_replace_an_earlier_review_or_publish_a_failed_recording(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "review"
            player = Path(tmp) / "missing"
            with self.assertRaises(FileNotFoundError):
                render_selections.render(player, player, folder)
            self.assertFalse(folder.exists())
            folder.mkdir()
            original = folder / "Shore.mp4"
            original.write_bytes(b"earlier")
            with self.assertRaises(FileExistsError):
                render_selections.render(player, player, folder)
            self.assertEqual(original.read_bytes(), b"earlier")

    @unittest.skipUnless(
        shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs FFmpeg"
    )
    def test_picture_is_an_uncompressed_square_pixel_frame_from_the_encoder_input(self):
        cut = next(ten_flights()).cuts[0]
        size = (96, 54)
        source = [
            sys.executable,
            "-BS",
            "-c",
            (
                "import sys\nfor i in range(360):\n"
                "    sys.stdout.buffer.write(bytes((i%256,i//256,56,255))*(96*54))"
            ),
        ]
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("selections.write_scene", return_value="direction.json"),
            patch.object(render_selections, "SIZE", size),
        ):
            folder = Path(tmp)
            (folder / "pictures").mkdir()
            movie = folder / "cut.mp4"
            render_selections.record(source, cut, 12, movie, folder)
            verify_timeline(probe_file(movie), 12, [], size)
            image = folder / "pictures" / f"{cut.opening.name}.png"
            rgb = subprocess.check_output(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-i",
                    image,
                    "-f",
                    "rawvideo",
                    "-pix_fmt",
                    "rgb24",
                    "-",
                ]
            )
            self.assertEqual(rgb, bytes((180, 0, 56)) * (96 * 54))
            png = image.read_bytes()
            if b"pHYs" in png:
                x, y = struct.unpack_from(">II", png, png.index(b"pHYs") + 4)
                self.assertEqual(x, y)
                self.assertGreater(x, 0)
