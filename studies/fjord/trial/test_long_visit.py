import os
import shutil
import subprocess
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import long_visit
from long_visit import chapters, direction, metadata, record, verify


class LongVisitTest(unittest.TestCase):
    def run_viewer(self, example):
        if not shutil.which("lua"):
            self.skipTest("needs Lua")
        viewer = Path(__file__).resolve().with_name("review_visit.lua")
        # Exercise the actual bindings without needing the twenty-minute masters.
        script = """
local keys, events, pos, paused, label = {}, {}, 0, false, ''
local tracks, programmes = {}, false
local props, bindings = {}, {}
for i, name in ipairs({'open-shore', 'open-moving', 'evening-shore', 'evening-moving'}) do
    tracks[i] = {id=i, type='video', ['external-filename']=name .. '.mp4'}
end
local mp = {
    get_property_number = function(key)
        return ({duration=1200, ['time-pos']=pos})[key]
    end,
    get_property_native = function() return tracks end,
    get_property_bool = function(key, fallback)
        if key == 'pause' then return paused end
        assert(key == 'user-data/murmuration-programmes' and fallback == false)
        return programmes or fallback
    end,
    set_property = function(key, value) props[key] = value end,
    set_property_number = function(key, value) props[key] = value end,
    set_property_bool = function(key, flag) assert(key == 'pause') paused = flag end,
    commandv = function(action, time, mode)
        if action == 'add' and time == 'chapter' then return end
        assert(action == 'seek' and mode == 'absolute+exact')
        pos = time
    end,
    add_forced_key_binding = function(key, name, action)
        keys[key], bindings[name] = action, key
    end,
    remove_key_binding = function(name) keys[bindings[name]] = nil end,
    register_event = function(name, callback) events[name] = callback end,
    osd_message = function(text) label = text end,
}
package.loaded['mp'] = mp
package.loaded['mp.utils'] = {split_path=function(s) return '', s end}
"""
        subprocess.run(
            ["lua", "-", viewer],
            env={"PATH": os.defpath},
            text=True,
            input=script + example,
            check=True,
            timeout=5,
        )

    def test_the_six_comparison_points_keep_the_view_and_name_what_it_shows(self):
        self.run_viewer(
            """
package.preload['mp.input'] = function() error('no console') end
dofile(arg[1])
events['file-loaded']()
assert(not keys.j and not label:find('Tab'))
keys.g()
assert(paused and math.abs(pos * 30 - 1709) < 0.001)
assert(label:find('0:56:29') and label:find('spectacles off'))
keys.s()
keys.G()
assert(math.abs(pos * 30 - 34634) < 0.001)
keys.G()
assert(label:find('13:36:10') and not label:find('The Last Bird'))
keys.c()
keys.g()
keys.G()
assert(label:find('The Last Bird') and label:find('13:36:10'))
            """
        )

    def test_repeat_holds_one_picture_across_both_switches_and_a_jump(self):
        self.run_viewer(
            """
local box
package.loaded['mp.input'] = {
    get = function(opts) box = opts end,
    set_log = function(lines) end,
    terminate = function() box.closed() box = nil end,
}
dofile(arg[1])
events['file-loaded']()
assert(keys.l and not keys.p and not keys[','] and not keys['.'])
keys.g()
local first = 1709
keys.l()
local function bounds(a)
    assert(math.abs(props['ab-loop-a'] * 30 - a) < .001)
    assert(math.abs(props['ab-loop-b'] * 30 - a - 360) < .001)
end
bounds(first - 180)
assert(paused and pos == first/30 and label:find('0:56:29'))
pos = (first + 96)/30
keys.c()
keys.s()
bounds(first - 180)
assert(pos == (first + 96)/30)
keys.p()
assert(paused and pos == first/30)
keys.j()
box.closed()
bounds(first - 180)
keys.j()
box.submit('17:40.3')
bounds(31809-180)
keys['.']()
assert(pos == 31810/30)
keys.p()
assert(pos == 31809/30)
keys.G()
bounds(24490-180)
keys.R()
bounds(780*30-180)
keys.b()
bounds(817*30-180)
keys.l()
assert(paused and pos == 817 and not keys.p and not keys[','] and not keys['.'])
assert(props['ab-loop-a']=='no' and props['ab-loop-b']=='no')
"""
        )

    def test_repeat_at_the_edges_wraps_whole_frames_and_releases_on_seek(self):
        self.run_viewer(
            """
dofile(arg[1])
events['file-loaded']()
keys.l()
assert(not paused and pos == 0 and props['ab-loop-a']==0 and props['ab-loop-b']==12)
keys[',']()
assert(paused and pos == 359/30)
events['playback-restart']()
keys['.']()
assert(paused and pos == 0)
pos = 50
events['playback-restart']()
assert(not keys.p and props['ab-loop-a']=='no' and props['ab-loop-b']=='no')
pos = 35999/30
keys.l()
assert(props['ab-loop-a']==1188 and props['ab-loop-b']==1200)
keys['.']()
assert(pos == 1188)
keys[',']()
assert(pos == 35999/30)
keys.PGUP()
assert(not keys.p and props['ab-loop-a']=='no' and props['ab-loop-b']=='no')
"""
        )

    def test_short_excerpts_have_no_uncut_repeat_keys(self):
        self.run_viewer(
            """
mp.get_property_number = function(key) assert(key=='duration') return 12 end
dofile(arg[1])
events['file-loaded']()
assert(not keys.l and not keys.p and not keys[','] and not keys['.'])
assert(not label:find('repeat'))
"""
        )

    def test_jump_in_the_same_view_by_mark_or_reported_second(self):
        self.run_viewer(
            """
local box, hint
programmes = true
package.loaded['mp.input'] = {
    get = function(opts) box = opts end,
    set_log = function(lines) hint = lines[1] end,
    terminate = function() box.closed() box = nil end,
}
dofile(arg[1])
events['file-loaded']()
keys['?']()
assert(label:find('Tab') and label:find('J go to time'))
keys.s()
keys.c()
keys.j()
assert(box and paused)
box.closed()
assert(not paused and pos == 0)
keys.j()
for _, bad in ipairs({'', '0:0', '13:36:30', '10:60', '20:00', '20:00:00',
                      '-1', '1e2', '12.0001', '1200', '9.9.9', '1:04.', '3; quit'}) do
    hint = nil
    box.submit(bad)
    assert(box and paused and pos == 0 and hint, bad)
end
box.submit('13:36:10')
assert(not box and paused and label:find('13:36:10') and label:find('Moving'))
local function go(text, frame)
    keys.j()
    box.submit(text)
    assert(not box and paused and math.abs(pos * 30 - frame) < 0.001, text)
end
go('816.333', 24490)
go('17:40.3', 31809)
go(' 7:40,533 ', 13816)
go('0:56:29', 1709)
go('7:00', 12600)
go('0', 0)
go('.016', 0)
go('0.017', 1)
go('0.050', 2)
go('19:59:29', 35999)
go('1199.999', 35999)
keys.j()
box.closed()
assert(paused and math.abs(pos * 30 - 35999) < 0.001)
"""
        )

    def test_cut_starts_on_the_matching_film_before_the_first_picture(self):
        viewer = Path(__file__).resolve().with_name("review_visit")
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            player = root / "mpv"
            player.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n')
            player.chmod(0o700)
            names = ("open-shore", "open-moving", "evening-shore", "evening-moving")
            for name in names:
                (root / f"{name}.mp4").write_text("film")
                (root / f"{name}.json").write_text("{}")
            for track, frame in enumerate((0, 8, 9, 35999), 1):
                flags = subprocess.check_output(
                    [
                        viewer,
                        root,
                        "--studio",
                        player,
                        "--from-cut",
                        f"{track}:{frame:05d}",
                    ],
                    env={"PATH": tmp + os.pathsep + os.defpath},
                    text=True,
                    timeout=5,
                ).splitlines()
                self.assertIn(f"--start={frame / 30:.6f}", flags)
                self.assertIn("--pause", flags)
                self.assertEqual(
                    flags[-2:], ["--", str(root / f"{names[track - 1]}.mp4")]
                )
                self.assertCountEqual(
                    [flag for flag in flags if flag.startswith("--external-file=")],
                    [
                        f"--external-file={root}/{name}.mp4"
                        for name in names
                        if name != names[track - 1]
                    ],
                )

    def test_continue_in_the_uncut_view_by_filename_and_frame(self):
        self.run_viewer(
            """
tracks[1].id, tracks[4].id = 12, 9
os.getenv = function(k)
    if k == 'MURMURATION_CUT' then return '4:24491' end
    if k == 'MURMURATION_REVIEW_STUDIO' then return 'Studio' end
end
mp.get_property = function() return 'evening-moving.mp4' end
pos = 24491 / 30
local command = mp.commandv
mp.commandv = function() error('a second seek can flash frame zero') end
dofile(arg[1])
events['file-loaded']()
mp.commandv = command
assert(not props.vid and math.abs(pos*30-24491)<0.001)
assert(not props['ab-loop-a'] and not keys.p)
keys.i()
assert(label:find('13:36:11') and label:find('Moving camera') and label:find('With spectacles'))
keys.c()
assert(props.vid==3 and math.abs(pos*30-24491)<0.001)
keys.s()
assert(props.vid==12 and math.abs(pos*30-24491)<0.001)
"""
        )

    def test_editing_requires_an_explicit_launcher_and_four_scenes(self):
        viewer = Path(__file__).resolve().with_name("review_visit")
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "mpv").write_text(
                '#!/bin/sh\nprintf "%s" "$MURMURATION_REVIEW_STUDIO"\n'
            )
            (root / "mpv").chmod(0o700)
            editor = root / "Local Studio"
            editor.write_text("#!/bin/sh\nexit 1\n")
            names = ["open-shore", "open-moving", "evening-shore", "evening-moving"]
            for name in names:
                (root / f"{name}.mp4").write_text("film")

            def run(*args):
                return subprocess.run(
                    [viewer, ".", *args],
                    check=False,
                    cwd=root,
                    env={
                        "PATH": tmp + os.pathsep + os.defpath,
                        "MURMURATION_REVIEW_STUDIO": "unexpected",
                    },
                    timeout=5,
                    capture_output=True,
                    text=True,
                )

            self.assertEqual(run().stdout, "")
            self.assertEqual(run("--studio", editor.name).returncode, 2)
            editor.chmod(0o700)
            self.assertEqual(run("--studio", editor.name).returncode, 1)
            for name in names:
                (root / f"{name}.json").write_text("{}")
            result = run("--studio", editor.name)
            self.assertEqual(result.returncode, 0)
            self.assertEqual(result.stdout, str(editor.resolve()))
            self.assertEqual(run("--studio").returncode, 2)

    def test_all_four_films_have_the_same_start_and_chapter_boundaries(self):
        expected = [(a, b) for a, b, _ in chapters("evening")]
        self.assertEqual(expected[0][0], 0)
        self.assertEqual(expected[-1][1], 1200)
        for name in ("evening", "open"):
            self.assertEqual([(a, b) for a, b, _ in chapters(name)], expected)
            self.assertTrue(all(a < b for a, b, _ in chapters(name)))
            self.assertEqual(metadata(name).count("[CHAPTER]"), len(expected))
            self.assertEqual("The Great Crow" in metadata(name), name == "evening")
            for locked in (False, True):
                command = direction(name, locked)
                for key, value in (
                    ("moment", "165900"),
                    ("seed", "9801"),
                    ("flock", "2048"),
                    ("weather", "changing"),
                ):
                    self.assertEqual(command[command.index("--" + key) + 1], value)
                self.assertEqual("--locked" in command, locked)
                self.assertEqual("--natural" in command, name == "open")
                self.assertNotIn("--state", command)
                self.assertNotIn("--at", command)

    def test_an_incomplete_or_mislabelled_recording_stays_unpublished(self):
        video = {
            "index": 0,
            "codec_type": "video",
            "codec_name": "h264",
            "pix_fmt": "yuv420p",
            "color_range": "tv",
            "color_primaries": "bt709",
            "color_transfer": "bt709",
            "color_space": "bt709",
            "time_base": "1/15360",
            "width": 1920,
            "height": 1080,
            "duration": "1200.000000",
            "nb_read_packets": "36000",
            "avg_frame_rate": "30/1",
        }
        probe = {
            "streams": [video, {"codec_type": "data"}],
            "packets": [
                {"stream_index": 0, "pts": i * 512, "duration": 512}
                for i in range(36000)
            ],
            "chapters": [
                {"start_time": start, "end_time": end, "tags": {"title": name}}
                for start, end, name in chapters("open")
            ],
        }
        # H.264 decode order can differ from presentation order.
        packets = probe["packets"]
        packets[1], packets[2] = packets[2], packets[1]
        packets.append({"stream_index": 1})
        verify(probe, "open")
        for changes in (
            {"pts": 0},
            {"pts": 1023},
            {"duration": 511},
            {"stream_index": 1},
        ):
            with (
                self.subTest(packet=changes),
                patch.dict(packets[1], changes),
                self.assertRaisesRegex(ValueError, "picture"),
            ):
                verify(probe, "open")
        with self.assertRaises(ValueError):
            verify(probe, "evening")
        for changes in (
            {"nb_read_packets": "35999"},
            {"avg_frame_rate": "60/1"},
            {"duration": 1199},
            {"width": 640},
            {"codec_name": "rawvideo"},
            {"color_range": "pc"},
            {"color_primaries": "bt2020"},
            {"color_space": "smpte170m"},
            {"color_transfer": "unknown"},
            {"pix_fmt": "yuv444p"},
        ):
            with self.assertRaises(ValueError):
                verify(dict(probe, streams=[dict(video, **changes)]), "open")
        for kind in ("audio", "subtitle", "video"):
            with self.assertRaises(ValueError):
                verify(dict(probe, streams=[video, {"codec_type": kind}]), "open")
        probe["chapters"][3]["start_time"] += 1
        with self.assertRaises(ValueError):
            verify(probe, "open")

    @unittest.skipUnless(
        shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs FFmpeg"
    )
    def test_chapter_titles_survive_metadata_stripping(self):
        movie = (
            Path(__file__).resolve().parents[1]
            / "native/evidence/flight"
            / "2026-12-27-calendar/moon-shore.mp4"
        )
        take = replace(long_visit.FLOCK_TAKES["open"], seconds=16)
        marks = ((0, "A", "The inlet"), (9, "B", "The turn"))
        with (
            TemporaryDirectory() as folder,
            patch.dict(long_visit.FLOCK_TAKES, open=take),
            patch.object(long_visit, "CHAPTERS", marks),
            patch.object(long_visit, "SIZE", (960, 540)),
        ):
            long_visit.add_chapters(movie, Path(folder) / "labelled.mp4", "open")

    @unittest.skipUnless(
        shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs FFmpeg"
    )
    def test_join_has_a_continuous_clock_and_new_chapter_times(self):
        films = (
            Path(__file__).resolve().parents[1]
            / "native/evidence/flight/2026-12-28-softer"
        )
        with TemporaryDirectory(prefix="Two takes #1 ") as tmp:
            root = Path(tmp)
            for light in ("original", "soft"):
                (root / f"{light}.mp4").symlink_to(films / f"eclipse-{light}-shore.mp4")
            source = root / "takes.txt"
            source.write_text("file original.mp4\nfile soft.mp4\n")
            joined = root / "together.mp4"
            entries = [(0, 10, "Original"), (10, 20, "Softer")]
            long_visit.copy_chapters(source, joined, entries, concat=True)
            probe = long_visit.probe_file(joined)
            long_visit.verify_timeline(probe, 20, entries, (768, 432))
            with self.assertRaisesRegex(ValueError, "Chapter"):
                long_visit.verify_timeline(probe, 20, [], (768, 432))

    def test_keep_an_earlier_take_even_when_only_the_scene_remains(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for ext in ("mp4", "json"):
                path = folder / f"open-shore.{ext}"
                path.write_bytes(b"original")
                with self.assertRaises(FileExistsError):
                    record(None, None, folder, "open", True)
                self.assertEqual(path.read_bytes(), b"original")
                path.unlink()
