"""Exercise a movable film selection without a display or the large recordings."""

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import call, patch

import selection_kit as kit
from selections import PASSAGE, SAMPLES, Film, lighting, passage_sound


def stage(record, player, pack, folder):
    native = folder / "player"
    native.mkdir(parents=True)
    player = native / "fjord"
    player.write_text(
        '#!/bin/sh\n[ "$1" = scene ] && [ "$2" = --replay ] || exit 1\ncat -- "$3"\n'
    )
    player.chmod(0o700)
    (native / "Fjord.json").write_bytes(b"manifest")
    (native / "LICENSE").write_bytes(b"licence")
    (folder / "Studio").write_text("#!/bin/sh\nexit 1\n")
    (folder / "Studio").chmod(0o700)


class SelectionKit(unittest.TestCase):
    def setUp(self):
        space = tempfile.TemporaryDirectory()
        self.addCleanup(space.cleanup)
        self.root = Path(space.name)
        self.output = self.root / "New kit"
        self.source = self.root / "Light"
        self.evening = self.root / "Evening"
        self.evening.mkdir()
        for name in ("evening", "open"):
            for camera in ("shore", "moving"):
                for ext in ("mp4", "json"):
                    (self.evening / f"{name}-{camera}.{ext}").write_text(name + camera)
        (self.source / "pictures").mkdir(parents=True)
        (self.source / "scenes").mkdir()
        for film in lighting():
            stem = film.name
            (self.source / f"{stem}.mp4").write_text(stem)
            (self.source / f"pictures/{stem}.png").write_text(stem)
            name = f"{stem}.json"
            shutil.copyfile(SAMPLES / name, self.source / "scenes" / name)
        (self.source / "Credits.txt").write_text("Art")
        (self.source / "Fjord.json").write_bytes(b"manifest")
        (self.source / "LICENSE").write_bytes(b"licence")
        sums = kit.pins(self.source, self.source.rglob("*"))
        (self.source / "SHA256SUMS").write_text(sums)
        (self.source / "Review").write_text("Never include this")

    def build(self, **names):
        with patch("bundle.build", stage):
            kit.build(None, None, None, self.output, **names)

    def test_all_thirteen_films_have_a_selection_code_separate_from_uncut(self):
        import shlex

        from check_programmes import NAMES

        self.output.mkdir()
        launch = kit.add_viewers(self.output, list(kit.GUIDES)).read_text()
        assignment = next(
            s
            for s in launch.splitlines()
            if s.startswith("export MURMURATION_PROGRAMMES=")
        )
        menu = json.loads(shlex.split(assignment)[1].split("=", 1)[1])
        self.assertEqual([row["name"] for row in menu], list(kit.GUIDES))
        self.assertEqual(set(kit.GUIDES), NAMES.keys())
        self.assertEqual(
            [row["code"] for row in menu], [*range(81, 90), *range(91, 95)]
        )
        for row in menu:
            self.assertIn(f"{row['code']}) choice={row['name']} ;;", launch)
            self.assertIn(NAMES[row["name"]], row["title"].lower())
        # The two long descriptions used to lose their endings in portrait.
        titles = {row["name"]: row["title"] for row in menu}
        self.assertEqual(titles["evening"], "Long evening · 4 × 20:00")
        self.assertEqual(titles["light"], "Light through the flock · 8 × 0:20")
        self.assertEqual(launch.count("90)"), 1)
        self.assertNotIn("90) choice=", launch)

    def test_saved_picture_check_uses_the_first_recording_that_contains_the_frame(self):
        from check_saved import expected

        opening = {"locked": False, "cue": "great", "seed": 8}
        index = [
            (opening, "ten", "Moving", 108, 360, 1440),
            (opening, "figures", "Moving", 0, 1200, 0),
        ]
        self.assertEqual(expected(index, opening), ("figures", "Moving", 0))
        at = dict(opening, mark="0:09:18")
        self.assertEqual(expected(index, at), ("ten", "Moving", 1620))
        self.assertEqual(
            expected(index, dict(opening, mark="0:15:18")), ("figures", "Moving", 468)
        )
        with self.assertRaises(AssertionError):
            expected(index, dict(at, locked=True))
        with self.assertRaises(AssertionError):
            expected(index, dict(opening, mark="0:40:00"))
        with self.assertRaises(AssertionError):
            expected(index, dict(opening, mark="0:09.033"))

    def test_choose_only_known_programmes_and_a_new_folder(self):
        with self.assertRaisesRegex(ValueError, "at least"):
            self.build()
        with self.assertRaisesRegex(ValueError, "Unknown"):
            self.build(other=self.source)
        self.output.mkdir()
        prior = self.output / "mine"
        prior.write_text("earlier visit")
        with self.assertRaises(FileExistsError):
            self.build(light=self.source)
        self.assertEqual(prior.read_text(), "earlier visit")

    def test_compare_each_opening_and_replay_with_the_staged_player(self):
        path = self.evening / "open-moving.json"
        data = path.read_bytes()
        for responses in ([b"different"], [data, b"other"]):
            with (
                patch("subprocess.check_output", side_effect=responses),
                self.assertRaisesRegex(ValueError, "open-moving.json"),
            ):
                kit.check_scene("fjord", path, ["scene", "--natural"])
        with patch("subprocess.check_output", return_value=data) as run:
            kit.check_scene("fjord", path, ["scene", "--natural"])
            self.assertEqual(
                run.call_args_list,
                [
                    call(["fjord", "scene", "--natural"], timeout=30),
                    call(["fjord", "scene", "--replay", path], timeout=30),
                ],
            )

    def test_reject_bad_timelines_exchanged_scenes_and_unlisted_changes(self):
        with (
            patch.object(kit, "check_scene"),
            patch.object(kit, "verify_file", side_effect=ValueError("bad timeline")),
            self.assertRaisesRegex(ValueError, "timeline"),
        ):
            self.build(evening=self.evening)
        self.assertFalse(self.output.exists())
        with patch.object(kit, "check_scene"), patch.object(Film, "check"):
            (self.source / "Credits.txt").write_text("changed")
            with self.assertRaisesRegex(ValueError, "credits changed"):
                self.build(light=self.source)
            self.assertFalse(self.output.exists())
            first, second, *_ = lighting()
            path = self.source / "scenes" / (first.name + ".json")
            wrong = SAMPLES / (second.name + ".json")
            shutil.copyfile(wrong, path)
            with self.assertRaisesRegex(ValueError, "does not match"):
                self.build(light=self.source)
            self.assertFalse(self.output.exists())
            path.unlink()
            path.symlink_to(wrong)
            with self.assertRaisesRegex(ValueError, "regular"):
                self.build(light=self.source)
            self.assertFalse(self.output.exists())
            self.assertTrue(path.is_symlink())

    def test_launch_from_another_folder_and_stop_if_selected_files_change(self):
        with (
            patch.object(kit, "check_scene") as scenes,
            patch.object(kit, "verify_file") as visits,
            patch.object(Film, "check") as takes,
        ):
            self.build(evening=self.evening, light=self.source)
        self.assertEqual(
            (scenes.call_count, visits.call_count, takes.call_count), (12, 4, 8)
        )
        home = self.output.rename(self.root / "A new place #2 & films")
        self.assertFalse((home / "light/Review").exists())
        self.assertNotIn(str(self.root), (home / "SHA256SUMS").read_text())
        for name in ("mpv", "python3"):
            stub = self.root / name
            stub.write_text(
                '#!/bin/sh\nprintf "%s\\n" "$MURMURATION_REVIEW_STUDIO" "$@"\n'
            )
            stub.chmod(0o700)

        def run(*args):
            return subprocess.run(
                [home / "Review", *args],
                check=False,
                cwd=self.root,
                env={"PATH": str(self.root) + os.pathsep + os.defpath},
                timeout=5,
                text=True,
                capture_output=True,
            )

        help_text = run("--help").stdout
        self.assertIn("./Review evening", help_text)
        self.assertIn("13:36:10", help_text)
        self.assertIn("816.333", help_text)
        self.assertIn("Ctrl+T", help_text)
        self.assertIn("Open paused", help_text)
        self.assertNotIn("./Review weather", help_text)
        self.assertNotIn("Press U", help_text)
        for args in [("weather",), ("--studio",), ("light", "--weather")]:
            self.assertEqual(run(*args).returncode, 2)
        self.assertEqual(run().stdout, run("light").stdout)
        self.assertEqual(
            run().stdout.splitlines()[-4:],
            ["--light", str(home / "light"), "--studio", str(home / "Studio/Studio")],
        )
        self.assertTrue((home / "Tools/studio/render_openings.py").is_file())
        (home / "light/Credits.txt").write_text("new credit")
        self.assertNotEqual(run("light").returncode, 0)
        # Other films are checked separately.
        result = run("evening")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines()[0], str(home / "Studio/Studio"))
        self.assertEqual(
            result.stdout.splitlines()[-1], str(home / "evening/open-shore.mp4")
        )
        (home / "evening/SHA256SUMS").write_text("")
        self.assertNotEqual(run("evening").returncode, 0)

    def test_uncut_request_checks_the_destination_and_expires_before_tab(self):
        with (
            patch.object(kit, "check_scene"),
            patch.object(kit, "verify_file"),
            patch.object(Film, "check"),
        ):
            self.build(last=self.last_inputs(), evening=self.evening, light=self.source)
        home = self.output.rename(self.root / "Film night #1 & friends")
        self.assertIn("Press U", (home / "Read me.txt").read_text())
        tmp = self.root / "Private #1"
        tmp.mkdir()
        # The first viewer returns the position. Switch via the menu twice
        # afterwards to make sure a fresh visit starts on the shore.
        stub = self.root / "python3"
        stub.write_text(
            """#!/bin/sh
case "$MURMURATION_PROGRAMME" in
  last)
    until [ "$#" -eq 0 ] || [ "$1" = --uncut ]; do shift; done
    [ "$#" -ge 2 ] && [ -d "$2" ] || exit 3
    printf '%s\\n' "$JUMP" > "$2/position"
    exit "$STATUS" ;;
  light)
    for arg do [ "$arg" != --uncut ] || exit 4; done
    exit 82 ;;
esac
exit 5
"""
        )
        stub.chmod(0o700)
        mpv = self.root / "mpv"
        mpv.write_text(
            '#!/bin/sh\nprintf "%s|%s\\n" "$MURMURATION_PROGRAMME" "$MURMURATION_CUT"\n'
            'if [ -n "$MURMURATION_CUT" ]; then exit 81; fi\n'
        )
        mpv.chmod(0o700)

        def run(position, code=90):
            result = subprocess.run(
                [home / "Review", "last"],
                check=False,
                env={
                    "PATH": str(self.root) + os.pathsep + os.defpath,
                    "TMPDIR": str(tmp),
                    "MURMURATION_CUT": "4:24490",
                    "JUMP": position,
                    "STATUS": str(code),
                },
                text=True,
                capture_output=True,
                timeout=5,
            )
            self.assertEqual(list(tmp.iterdir()), [])
            return result

        for position in ("1:00000", "4:35999", "3:24491"):
            result = run(position)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                result.stdout.splitlines(), ["evening|" + position, "evening|"]
            )
        self.assertEqual(run("3:24491", 82).stdout, "evening|\n")
        self.assertEqual(run("4:35999", 0).stdout, "")
        for bad in (
            "",
            "2:36000",
            "4:40000",
            "1:12",
            "0:00000",
            "1:-0001",
            "5:12000",
            "4:12345 ",
        ):
            result = run(bad)
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn("evening|", result.stdout)
        (home / "evening/evening-moving.mp4").write_text("changed")
        failed = run("4:24491")
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("evening-moving.mp4", failed.stdout)
        self.assertNotIn("evening|", failed.stdout)

    def test_switch_programmes_through_the_same_checked_launcher(self):
        with (
            patch.object(kit, "check_scene"),
            patch.object(kit, "verify_file"),
            patch.object(Film, "check"),
        ):
            self.build(light=self.source, evening=self.evening, last=self.last_inputs())
        home = self.output.rename(self.root / "Film night #1 & friends")
        launcher = home / "Review"
        menu = home / "Tools/studies/fjord/trial/review_programmes.lua"
        self.assertTrue(menu.is_file())
        self.assertIn("Tab", (home / "Read me.txt").read_text())
        # Stand in for mpv and the Python viewer. Pass only the selected
        # index back to Review. Exercise both directions and a normal quit.
        for name in ("python3", "mpv"):
            stub = self.root / name
            stub.write_text(
                "#!/bin/sh\n"
                'printf "%s\\n" "$MURMURATION_PROGRAMME" "$MURMURATION_PROGRAMMES"\n'
                'case "$MURMURATION_PROGRAMME" in\n'
                '  light) exit "$PICK" ;;\n'
                "  evening) exit 83 ;;\n"
                "  last) exit 0 ;;\n"
                "  *) exit 2 ;;\n"
                "esac\n"
            )
            stub.chmod(0o700)

        def run(status):
            return subprocess.run(
                [launcher, "light"],
                check=False,
                env={
                    "PATH": str(self.root) + os.pathsep + os.defpath,
                    "MURMURATION_PROGRAMME": "other",
                    "MURMURATION_PROGRAMMES": "other",
                    "PICK": str(status),
                },
                cwd=self.root,
                timeout=5,
                text=True,
                capture_output=True,
            )

        result = run(82)
        rows = result.stdout.splitlines()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(rows[::2], ["light", "evening", "last"])
        self.assertEqual(len(set(rows[1::2])), 1)
        choices = json.loads(rows[1])
        self.assertEqual([c["name"] for c in choices], rows[::2])
        self.assertEqual([c["code"] for c in choices], [81, 82, 83])
        self.assertEqual(
            [c["title"] for c in choices],
            [kit.GUIDES[key].splitlines()[0] for key in rows[::2]],
        )
        for status in (0, 1, 2, 81, 84, 127, 143):
            failure = run(status)
            self.assertEqual(failure.returncode, status)
            self.assertEqual(failure.stdout.splitlines()[::2], ["light"])
        # Re-check the new selection even if the first movie was intact.
        (home / "evening/open-shore.mp4").write_text("changed")
        failed = run(82)
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("open-shore.mp4", failed.stdout)
        self.assertNotIn("\nevening\n", failed.stdout)
        menu.write_text("changed")
        self.assertIn(menu.name, run(0).stdout)

    @unittest.skipUnless(shutil.which("lua"), "needs Lua")
    def test_menu_follows_playback_and_requires_mpv_selection_support(self):
        script = """
local paused, enabled, choose, box, code = false, false
local help = 'Current keys'
package.loaded['mp'] = {
    get_property_bool = function(k) assert(k == 'pause') return paused end,
    set_property_bool = function(k, v)
        if k == 'pause' then paused = v
        else assert(k == 'user-data/murmuration-programmes') enabled = v end
    end,
    add_forced_key_binding = function(k, _, f) assert(k == 'TAB') choose = f end,
    commandv = function(cmd, v) assert(cmd == 'quit') code = v end,
    osd_message = function(text) help = text end,
}
local entries = {
    {name='ridge', title='Ridge', code=81},
    {name='water', title='Water', code=82},
}
package.loaded['mp.utils'] = {parse_json = function() return entries end}
package.loaded['mp.input'] = {}
dofile(arg[1])
assert(not choose and not enabled)
package.loaded['mp.input'].select = function(opts) box = opts end
local list = entries
for _, invalid in ipairs({false, 8, {}, {list[2]}, {list[1], 'water'},
                          {list[1], {name='water', title='Water', code=127}}}) do
    entries = invalid
    dofile(arg[1])
    assert(not choose and not enabled)
end
entries = list
dofile(arg[1])
assert(enabled and choose)
choose()
assert(paused and box.default_item == 2 and help == '')
assert(box.items[1] == 'Ridge' and box.items[2] == 'Water')
box.closed()
assert(not paused and not code)
choose()
box.submit(2)
box.closed()
assert(not paused and not code)
paused = true
choose()
box.closed()
assert(paused and not code)
paused = false
choose()
box.submit(1)
box.closed()
assert(paused and code == 81)

-- Status 90 carries an uncut position. A film choice cannot use it.
for i = 3, 14 do
    entries[i] = {name='film' .. i, title='Film ' .. i, code=i < 10 and 80+i or 81+i}
end
enabled, choose, code = false, nil, nil
dofile(arg[1])
assert(not enabled and not choose)
entries[14] = nil
entries[10].code = 90
dofile(arg[1])
assert(not enabled and not choose)
entries[10].code = 91
dofile(arg[1])
assert(enabled and choose)
for _, i in ipairs({9,10,13}) do
    choose()
    assert(#box.items == 13)
    box.submit(i)
    box.closed()
    assert(paused and code == entries[i].code and code ~= 90)
end
"""
        subprocess.run(
            ["lua", "-", kit.HERE / "review_programmes.lua"],
            env={"PATH": os.defpath, "MURMURATION_PROGRAMME": "water"},
            text=True,
            input=script,
            check=True,
            timeout=5,
        )

    def last_inputs(self):
        inputs = []
        for name in ("Moving", "Shore"):
            take = self.root / name
            take.mkdir()
            inputs.append(take)
            source = SAMPLES.parent / "2026-12-28-guide" / f"{name}.json"
            shutil.copyfile(source, take / source.name)
            (take / "original.mp4").write_text(name)
            (take / "SHA256SUMS").write_text(kit.pins(take, take.iterdir()))
            (take / "frames.csv").write_text("local comparison")
        return inputs

    def test_ridge_kit_hands_the_illustrated_view_to_studio_after_a_move(self):
        from selections import HERE, programme

        source = self.root / "Six turns"
        (source / "pictures").mkdir(parents=True)
        (source / "scenes").mkdir()
        for name in ("LICENSE", "Fjord.json", "Credits.txt"):
            shutil.copyfile(self.source / name, source / name)
        examples = HERE / "2026-12-28-ridge" / "scenes"
        names = ("Ridge", "Glacier", "Dusk", "Waterfall", "Cape", "Turn")
        for film in programme(gallery="ridge")[1]:
            (source / f"{film.name}.mp4").write_text(film.name)
            for name, cut in zip(names, film.cuts, strict=True):
                (source / f"pictures/{cut.opening.name}.png").write_text(name)
                shutil.copyfile(
                    examples / f"{name}-{film.name}.json",
                    source / f"scenes/{cut.opening.name}.json",
                )
        (source / "SHA256SUMS").write_text(kit.pins(source, source.rglob("*")))
        with patch.object(kit, "check_scene") as scenes, patch.object(Film, "check"):
            self.build(ridge=source)
        self.assertEqual(scenes.call_count, 12)
        home = self.output.rename(self.root / "Above the water #1")
        stub = self.root / "python3"
        stub.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n')
        stub.chmod(0o700)
        result = subprocess.check_output(
            [home / "Review"],
            cwd=self.root,
            text=True,
            timeout=5,
            env={"PATH": str(self.root) + os.pathsep + os.defpath},
        )
        self.assertEqual(
            result.splitlines()[-4:],
            ["--ridge", str(home / "ridge"), "--studio", str(home / "Studio/Studio")],
        )
        self.assertIn("White ribbon", (home / "Read me.txt").read_text())
        self.assertFalse((home / "water").exists())
        self.assertFalse(
            (home / "Tools/studies/fjord/trial/review_programmes.lua").exists()
        )
        self.assertNotIn("Tab", (home / "Read me.txt").read_text())
        (source / "scenes/divide.json").write_bytes(
            (source / "scenes/over-the-valley.json").read_bytes()
        )
        with patch.object(kit, "check_scene"), patch.object(Film, "check"):
            self.output = self.root / "Wrong mark"
            with self.assertRaisesRegex(ValueError, "does not match"):
                self.build(ridge=source)
            self.assertFalse(self.output.exists())

    def test_passage_kit_names_the_tracks_and_checks_the_camera_pair(self):
        for film in passage_sound():
            stem = film.name
            (self.source / f"{stem}.mp4").write_text(stem)
            (self.source / f"pictures/{stem}.png").write_text(stem)
            name = f"{stem}.json"
            shutil.copyfile(PASSAGE / name, self.source / "scenes" / name)
        files = [
            p
            for p in self.source.rglob("*")
            if p.name in ("Fjord.json", "LICENSE", "Credits.txt")
            or p.stem in ("Moving", "Shore")
        ]
        (self.source / "SHA256SUMS").write_text(kit.pins(self.source, files))
        with (
            patch.object(kit, "check_scene") as scenes,
            patch.object(Film, "check") as check,
        ):
            self.build(passage=self.source)
        self.assertEqual(scenes.call_count, 2)
        self.assertEqual(check.call_count, 2)
        guide = (self.output / "Read me.txt").read_text()
        self.assertIn("./Review passage", guide)
        self.assertIn("5 for wings", guide)
        self.assertNotIn("./Review light", guide)
        self.assertFalse(any(self.output.rglob("passage-soft-moving.mp4")))
        stub = self.root / "python3"
        stub.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n')
        stub.chmod(0o700)
        result = subprocess.check_output(
            [self.output / "Review"],
            text=True,
            timeout=5,
            env={"PATH": str(self.root) + os.pathsep + os.defpath},
        )
        self.assertEqual(
            result.splitlines()[-4:-2], ["--passage", str(self.output / "passage")]
        )
        (self.source / "Shore.mp4").write_text("other")
        self.output = self.root / "changed"
        with (
            patch.object(kit, "check_scene"),
            patch.object(Film, "check"),
            self.assertRaisesRegex(ValueError, "changed for The Passage"),
        ):
            self.build(passage=self.source)
        self.assertFalse(self.output.exists())

    def test_two_marks_travel_with_the_last_bird_without_the_working_files(self):
        inputs = self.last_inputs()
        with patch.object(kit, "check_scene") as scenes, patch.object(Film, "check"):
            with self.assertRaisesRegex(ValueError, "regular"):
                self.build(last=inputs[::-1])
            self.assertFalse(self.output.exists())
            self.build(last=inputs)
        self.assertEqual(scenes.call_count, 2)
        folder = self.output / "last"
        for name in ("Moving", "Shore"):
            self.assertEqual((folder / f"{name}.mp4").read_text(), name)
            self.assertTrue((folder / "scenes" / f"{name}.json").is_file())
        self.assertFalse(list(self.output.rglob("frames.csv")))
        self.assertNotIn("Press U", (self.output / "Read me.txt").read_text())
        self.assertIn("13:36:10", (self.output / "Read me.txt").read_text())
        (folder / "Shore.mp4").write_text("changed")
        result = subprocess.run(
            [self.output / "Review"],
            check=False,
            env={"PATH": os.defpath},
            capture_output=True,
            timeout=5,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"Shore.mp4", result.stdout)

    def test_swapping_only_the_films_is_detected_before_staging(self):
        inputs = self.last_inputs()
        for take, wrong in zip(inputs, reversed(inputs), strict=True):
            (take / "original.mp4").write_text(wrong.name)
        with (
            patch.object(kit, "check_scene"),
            patch.object(Film, "check"),
            self.assertRaisesRegex(ValueError, "changed for Moving"),
        ):
            self.build(last=inputs)
        self.assertFalse(self.output.exists())

    def test_a_saved_scene_reopens_a_checked_kit_without_a_steering_run(self):
        with patch.object(kit, "check_scene"), patch.object(kit, "verify_file"):
            self.build(evening=self.evening)
        home = self.output.rename(self.root / "Review #2")
        mpv = self.root / "mpv"
        mpv.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n')
        mpv.chmod(0o700)
        scene = self.root / "-a turn #4.json"
        raw = json.loads((SAMPLES.parent / "2026-12-28-guide/Moving.json").read_bytes())
        scene.write_text(json.dumps(dict(raw, mark="13:36:10")))

        def run():
            return subprocess.run(
                [home / "Review", "--scene", scene.name],
                check=False,
                cwd=self.root,
                env={"PATH": str(self.root) + os.pathsep + os.defpath},
                capture_output=True,
                text=True,
                timeout=8,
            )

        result = run()
        self.assertEqual(result.returncode, 0, result.stderr)
        args = result.stdout.splitlines()
        self.assertIn("--start=816.333333", args)
        self.assertEqual(args[-1], str(home / "evening/evening-moving.mp4"))
        self.assertNotIn(scene.name, result.stdout)
        scene.write_text(json.dumps(dict(raw, flock=0)))
        no_match = run()
        self.assertNotEqual(no_match.returncode, 0)
        self.assertIn("Studio", no_match.stderr)
        self.assertFalse(no_match.stdout)
        scene.write_text(" " * 8193)
        self.assertIn("small Fjord scene", run().stderr)
        scene.write_text(json.dumps(raw))
        (home / "evening/evening-moving.mp4").write_text("changed")
        self.assertNotEqual(run().returncode, 0)

    def test_evening_only_checks_the_viewer_and_the_film(self):
        with patch.object(kit, "check_scene"), patch.object(kit, "verify_file"):
            self.build(evening=self.evening)
        tools = self.output / "Tools/studies/fjord/trial"
        self.assertFalse((tools / "review_selections.py").exists())
        (tools / "review_visit.lua").write_text("changed")
        result = subprocess.run(
            [self.output / "Review"],
            check=False,
            env={"PATH": os.defpath},
            timeout=5,
            capture_output=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"review_visit.lua", result.stdout)
