import json
import subprocess
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from measure import godot_command, sha
from screening.build import check_turn, has_player, media, stills
from screening.capture import (
    encode,
    native_command,
    record,
    sections,
    segments,
    verify,
    write_godot,
)
from screening.clock import VISITS
from screening.images import TURNS, capture, track
from screening.shots import (
    FILMS,
    LIBRARY,
    MOONLIT_STILL,
    PLATES,
    RATE,
    renderers,
    selected,
)


class Screening(unittest.TestCase):
    def test_two_lenses_keep_the_flock_clock_and_both_shore_recordings(self):
        from playback import MOMENTS
        from screening.witness import PROGRAMMES

        (_, (show,)) = PROGRAMMES["follow"]
        cameras = {view.cue: view for view in show.cameras if view.cue}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            lenses = list(selected(root, ["gaze", "catchlight"]))
            self.assertEqual({f.name for f in lenses}, set(cameras))
            self.assertEqual(len(lenses), 2)
            self.assertEqual(list(selected(root, None)), FILMS)
            for film in lenses:
                with self.subTest(lens=film.name):
                    self.assertEqual(film.moment, MOMENTS[film.cue])
                    self.assertEqual(film.start, 0)
                    self.assertEqual(film.moment + film.start, show.moment + show.start)
                    self.assertEqual(film.frames, show.frames)
                    self.assertEqual(film.title, cameras[film.cue].label)
                    self.assertEqual(
                        tuple((round(t * RATE), name) for name, t in film.marks),
                        cameras[film.cue].marks,
                    )
                    self.assertFalse(film.native_only)
                    self.assertEqual(renderers(root, film), ["native", "godot"])
                    for fixed in (False, True):
                        request = film.shot(fixed)
                        self.assertEqual(request["locked"], fixed)
                        self.assertEqual(request["cue"], film.cue)
                        self.assertEqual(
                            (request["width"], request["height"]), (3840, 2160)
                        )
                        self.assertEqual(request["fps"], 60)

    def test_optional_eye_stills_return_to_the_right_lens_and_frame(self):
        expected = {"gaze": [840, 922], "catchlight": [720, 966]}
        with tempfile.TemporaryDirectory() as tmp, patch("screening.build.images"):
            root = Path(tmp)
            (root / "stills").mkdir()
            self.assertEqual(len(list(stills(root, {}))), len(PLATES))
            centres = {
                "first-glint": (1920, 1015),
                "second-glint": (2686, 1045),
                "both-eyes": (922, 1023),
                "blink": (2898, 1038),
            }
            for name in centres:
                (root / "stills" / f"{name}-native.png").touch()
            plates = list(stills(root, {}))[len(PLATES) :]
            self.assertEqual(len(plates), 4)
            for plate in plates:
                for fraction, extent, eye in zip(
                    plate["focus"], plate["size"], centres[plate["id"]], strict=True
                ):
                    self.assertAlmostEqual(fraction * extent, eye, delta=24)
            for cue, frames in expected.items():
                batch = [p for p in plates if p["cue"] == cue]
                self.assertEqual(sorted(round(p["at"] * RATE) for p in batch), frames)
                (film,) = selected(root, [cue])
                self.assertTrue(all(p["moment"] == film.moment for p in batch))

    def test_open_flight_still_is_optional_and_never_overwrites_a_picture(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "logs").mkdir()
            (root / "stills").mkdir()
            args = SimpleNamespace(
                output=root, binary="fjord", pack="scene", cycles=None, godot="engine"
            )
            with patch("screening.build.images"):
                self.assertEqual(len(list(stills(root, {}))), len(PLATES))
            commands = []

            def draw(cmd, **kwargs):
                commands.append(cmd)
                if "--output" in cmd:
                    Path(cmd[-1]).write_bytes(b"native")
                else:
                    (job,) = json.loads(Path(cmd[-1]).read_text())
                    self.assertEqual(job["cue"], "")
                    self.assertEqual(job["moment"] + job["at"], 92092)
                    Path(job["png"]).write_bytes(b"godot")
                    print("completed 1", file=kwargs["stdout"])

            with (
                patch("screening.images.wayland.desktop"),
                patch("screening.images.subprocess.run", side_effect=draw),
                patch("screening.images.run_batch", side_effect=draw),
            ):
                capture(args, [MOONLIT_STILL])
                self.assertEqual(len(commands), 2)
                self.assertNotIn("--cue", commands[0])
                with self.assertRaises(FileExistsError):
                    capture(args, [MOONLIT_STILL])
                self.assertEqual(len(commands), 2)
            with patch("screening.build.images"):
                plate = list(stills(root, {}))[-1]
                self.assertEqual(plate["id"], "moonlit")
                self.assertEqual(plate["cue"], "")
                self.assertEqual(plate["moment"] + plate["at"], 92092)
                self.assertEqual(set(plate["images"]), {"native", "godot"})

    def test_moonlit_passage_keeps_the_day_flight_in_all_three_players(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "films").mkdir()
            self.assertEqual(list(selected(root, None)), FILMS)
            (film,) = selected(root, ["moonlit"])
            self.assertIn(film, LIBRARY)
            self.assertEqual(film.cue, "")
            self.assertEqual(film.moment, VISITS["day"])
            self.assertEqual(film.frames, 224 * RATE)
            self.assertEqual(renderers(root, film), ["native", "godot"])
            for engine in ("native", "godot", "unreal"):
                for fixed in (True, False):
                    path = root / "films" / (film.stem(engine, fixed) + ".mp4")
                    path.touch()
                    self.assertIn(film, selected(root, None))
                    self.assertIn(engine, renderers(root, film))
                    path.unlink()
            for fixed in (True, False):
                args = SimpleNamespace(binary="player", pack="pack")
                shot = film.shot(fixed)
                self.assertEqual(shot["cue"], "")
                self.assertEqual(shot["moment"], 91280)
                self.assertEqual(shot["at"], 788)
                command = native_command(args, shot)
                self.assertNotIn("--cue", command)
                self.assertEqual("--locked" in command, fixed)
                self.assertEqual(command[command.index("--moment") + 1], "91280")
                self.assertEqual(command[command.index("--at") + 1], "788")
            for at in (812, 989):
                self.assertIn(at, [t for _, t in film.marks])

    def test_the_shutter_preserves_the_sampling_clock_through_each_section(self):
        args = SimpleNamespace(binary="fjord", pack="Fjord.pack")
        shot = {
            "cue": "lookout",
            "moment": 45694,
            "at": 33.75,
            "seed": 9801,
            "width": 3840,
            "height": 1600,
            "fps": 360,
            "frames": 900,
            "locked": True,
        }
        self.assertNotIn("--exposures", native_command(args, shot))
        shot.update(exposures=24, shutter=168)
        count = 0
        for part in sections(shot, 120):
            command = native_command(args, part)
            for key, value in [
                ("fps", 360),
                ("exposures", 24),
                ("shutter", 168),
                ("at", 33.75 + count / 360),
            ]:
                self.assertEqual(command[command.index(f"--{key}") + 1], str(value))
            count += part["frames"]
        self.assertEqual(count, shot["frames"])

    def test_more_samples_follow_the_wing_only_while_it_is_moving_fast(self):
        shot = {
            "at": 267,
            "fps": 60,
            "frames": 312,
            "exposures": 8,
            "shutter": 126,
            "sampling": [[53, 137, 64], [251, 312, 128]],
        }
        parts = list(sections(shot, 120))
        cursor = 0
        for part in parts:
            self.assertNotIn("sampling", part)
            self.assertEqual(part["at"], 267 + cursor / 60)
            self.assertEqual(part["shutter"], 126)
            self.assertLessEqual(part["frames"], 120)
            for n in range(cursor, cursor + part["frames"]):
                count = 64 if 53 <= n < 137 else 128 if n >= 251 else 8
                self.assertEqual(part["exposures"], count)
            cursor += part["frames"]
        self.assertEqual(cursor, 312)
        self.assertEqual(shot["exposures"], 8)
        for invalid in ([[20, 35, 4], [30, 80, 32]], [[-1, 5, 64]], [[300, 315, 32]]):
            with self.assertRaises(ValueError):
                list(sections(dict(shot, sampling=invalid), 120))

    def test_native_handoff_needs_a_player_and_the_recorded_pack(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pack = root / "Fjord.pack"
            pack.write_bytes(b"the fjord")
            digest = sha(pack)
            for name in ("fjord", "Watch"):
                self.assertFalse(has_player(root, digest))
                file = root / name
                file.touch()
                file.chmod(0o755)
            self.assertTrue(has_player(root, digest))
            pack.write_bytes(b"other scene")
            with self.assertRaises(ValueError):
                has_player(root, digest)
            pack.unlink()
            self.assertFalse(has_player(root, digest))

    def test_godot_export_only_draws_the_requested_frames(self):
        command = godot_command("engine", "pack", "jobs", manual_draw=True)
        split = command.index("--")
        self.assertEqual(command[split + 1 :], ["pack", "jobs"])
        for flag in ("--disable-render-loop", "--disable-vsync"):
            self.assertIn(flag, command[:split])
            self.assertNotIn(flag, godot_command("engine", "pack", "jobs"))

    def test_render_segments_keep_the_same_world_clock_and_frame_count(self):
        film = next(f for f in FILMS if f.name == "great")
        shot = film.shot(True)
        size = shot["width"] * shot["height"] * 4
        start = 0
        for segment in segments(shot, size * 3 * 41):
            self.assertAlmostEqual(segment["at"], -10 + start / 60)
            self.assertEqual(segment["moment"], 691)
            self.assertTrue(segment["locked"])
            self.assertTrue(0 < segment["frames"] <= 41)
            start += segment["frames"]
        self.assertEqual(start, film.frames)
        with self.assertRaises(ValueError):
            list(segments(shot, size))

    def test_raw_capture_never_buffers_more_than_a_second_or_two_gib(self):
        for width, height in ((1920, 1080), (3840, 2160), (7680, 4320)):
            shot = dict(FILMS[0].shot(True), width=width, height=height, frames=241)
            parts = list(segments(shot, 64 * 1024**3))
            self.assertEqual(sum(s["frames"] for s in parts), shot["frames"])
            for part in parts:
                self.assertLessEqual(part["frames"], shot["fps"])
                self.assertLessEqual(part["frames"] * width * height * 4, 2 * 1024**3)

    def test_matched_times_and_names(self):
        names = set()
        for film in FILMS:
            for _, when in film.marks:
                self.assertTrue(0 <= round((when - film.start) * RATE) < film.frames)
            if turn := TURNS.get(film.name):
                begin, end, peak = turn
                self.assertTrue(0 <= begin < peak < end <= film.frames / RATE)
            for engine in ("native", "godot", "unreal"):
                for fixed in (False, True):
                    key = film.stem(engine, fixed)
                    self.assertNotIn(key, names)
                    names.add(key)
                    shot = film.shot(fixed)
                    self.assertEqual(shot["at"], film.start)
                    self.assertEqual(shot["locked"], fixed)
        for plate in PLATES:
            film = next(f for f in FILMS if f.name == plate.cue)
            self.assertEqual(plate.moment, film.moment)
            self.assertTrue(film.start <= plate.at < film.start + film.frames / RATE)
        great = next(f for f in FILMS if f.name == "great")
        self.assertEqual(round((9.6 - great.start) * RATE), 1176)
        crossing = next(f for f in FILMS if f.name == "crossing")
        shot = crossing.shot(False)
        x, y, w, h = shot["crop"]
        self.assertEqual((w, h), (shot["width"], shot["height"]))
        self.assertEqual(x + w / 2, shot["canvas"][0] / 2)
        self.assertLessEqual(y + h, shot["canvas"][1])

    def test_unreal_set_is_optional_and_preserves_native_only_flights(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(renderers(root), ["native", "godot"])
            for name in ("films/unreal-encounter.mp4", "stills/landing-unreal.png"):
                path = root / name
                path.parent.mkdir()
                path.touch()
                for film in FILMS:
                    self.assertEqual("unreal" in renderers(root, film), not film.key)
                self.assertEqual(renderers(root), ["native", "godot", "unreal"])
                path.unlink()

    def test_fixed_watch_has_its_own_markers_across_the_whole_visit(self):
        watch = next(f for f in FILMS if f.name == "watch")
        self.assertNotEqual(watch.shore_marks, watch.marks)
        times = [at for _, at in watch.shore_marks]
        self.assertEqual(times, sorted(set(times)))
        self.assertTrue(0 < times[0] < 400)
        self.assertTrue(1000 < times[-1] < watch.frames / RATE)

    def test_long_native_film_resumes_only_verified_sections(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("films", "logs"):
                (root / name).mkdir()
            (root / "pack").write_bytes(b"scene")
            (root / "binary").write_bytes(b"renderer")
            args = SimpleNamespace(
                output=root,
                binary=root / "binary",
                pack=root / "pack",
                engine="native",
                codec="libx264",
            )
            film = replace(next(f for f in FILMS if f.name == "watch"), frames=14460)
            attempts = []

            def draw(_args, shot, log, clip, env):
                attempts.append((shot["at"], shot["frames"]))
                self.assertTrue(shot["locked"])
                self.assertEqual(shot["moment"], film.moment)
                clip.write_bytes(str(shot["at"]).encode())
                if len(attempts) == 2:
                    raise InterruptedError()

            def join(cmd, **kwargs):
                self.assertEqual(cmd[cmd.index("-c:v") + 1], "copy")
                self.assertEqual(int(cmd[cmd.index("-movie_timescale") + 1]) % RATE, 0)
                index = Path(cmd[cmd.index("-i") + 1])
                self.assertEqual(
                    index.read_text().splitlines(),
                    [f"file {i:04}.mp4" for i in range(3)],
                )
                Path(cmd[-1]).write_bytes(b"complete")

            final = root / "films/watch-shore.mp4"
            with (
                patch("screening.capture.render", side_effect=draw),
                patch("screening.capture.verify", return_value={}),
                patch("screening.capture.subprocess.run", side_effect=join) as combine,
            ):
                with self.assertRaises(InterruptedError):
                    record(args, film, True, None)
                self.assertFalse(final.exists())
                self.assertEqual(attempts, [(0, 7200), (120, 7200)])
                first = root / "segments/watch-shore/0000.mp4"
                original = first.read_bytes()
                first.write_bytes(b"damaged")
                with self.assertRaises(ValueError):
                    record(args, film, True, None)
                first.write_bytes(original)
                (root / "pack").write_bytes(b"another scene")
                with self.assertRaises(ValueError):
                    record(args, film, True, None)
                (root / "pack").write_bytes(b"scene")
                record(args, film, True, None)
                record(args, film, True, None)
                combine.assert_called_once()
                self.assertEqual(attempts[2:], [(120, 7200), (240, 60)])
                self.assertEqual(final.read_bytes(), b"complete")
                meta = json.loads(final.with_suffix(".json").read_text())
                self.assertEqual(meta["shot"], film.shot(True))
                self.assertEqual(meta["sha256"], sha(final))

    def test_dense_flight_limits_apply_to_each_nvenc_section_and_the_whole_take(self):
        limits = {"maxrate": "400M", "bufsize": "600M"}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("films", "logs"):
                (root / name).mkdir()
            binary, pack = root / "fjord", root / "pack"
            binary.write_bytes(b"flight")
            pack.write_bytes(b"scene")
            args = SimpleNamespace(
                output=root,
                binary=binary,
                pack=pack,
                engine="native",
                codec="h264_nvenc",
            )
            film = replace(next(f for f in LIBRARY if f.name == "gaze"), frames=2)

            def draw(_args, shot, log, clip, env):
                clip.write_bytes(b"frame")

            def join(cmd, **kw):
                Path(cmd[-1]).write_bytes(b"take")

            with (
                patch("screening.capture.render", side_effect=draw),
                patch("screening.capture.verify", return_value={}),
                patch("screening.capture.subprocess.run", side_effect=join),
            ):
                record(args, film, False, None, section=1)
                receipts = sorted(root.rglob("*.json"))
                self.assertEqual(len(receipts), 3)
                for path in receipts:
                    meta = json.loads(path.read_text())
                    self.assertEqual({k: meta.get(k) for k in limits}, limits)
                for path in receipts:
                    meta = json.loads(path.read_text())
                    path.write_text(
                        json.dumps({k: v for k, v in meta.items() if k not in limits})
                    )
                with self.assertRaisesRegex(ValueError, "differs from its recording"):
                    record(args, film, False, None, section=1)
                (root / "films" / (film.stem("native", False) + ".mp4")).unlink()
                with self.assertRaisesRegex(ValueError, "differs from its recording"):
                    record(args, film, False, None, section=1)

        for codec in ("h264_nvenc", "libx264"):
            cmd = encode("test.mp4", (3840, 2160), codec, "pipe:0")
            for key, value in limits.items():
                self.assertEqual(cmd.count("-" + key), int(codec == "h264_nvenc"))
                if codec == "h264_nvenc":
                    self.assertEqual(cmd[cmd.index("-" + key) + 1], value)

    def test_godot_resumes_after_an_interrupted_section_in_the_same_view(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("films", "logs", "runtime"):
                (root / name).mkdir()
            for name in ("pack", "godot", "runtime/libfjord_godot.so"):
                (root / name).write_bytes(name.encode())
            args = SimpleNamespace(
                output=root,
                godot=root / "godot",
                pack=root / "pack",
                engine="godot",
                codec="libx264",
            )
            film = replace(next(f for f in LIBRARY if f.name == "moonlit"), frames=481)
            attempts = []
            compositor = {"WAYLAND_DISPLAY": "test"}

            def draw(_args, shot, log, clip, env):
                self.assertIs(env, compositor)
                self.assertTrue(shot["locked"])
                self.assertEqual(shot["moment"], film.moment)
                attempts.append((shot["at"] - film.start, shot["frames"]))
                if len(attempts) == 2:
                    raise subprocess.TimeoutExpired("engine", 1)
                clip.write_bytes(str(shot["at"]).encode())

            def join(cmd, **kwargs):
                self.assertEqual(cmd[cmd.index("-c:v") + 1], "copy")
                Path(cmd[-1]).write_bytes(b"movie")

            with (
                patch("screening.capture.GODOT", root),
                patch("screening.capture.scene_hash", return_value="matching"),
                patch("screening.capture.render", side_effect=draw),
                patch("screening.capture.verify", return_value={}),
                patch("screening.capture.subprocess.run", side_effect=join) as combine,
            ):
                with self.assertRaises(subprocess.TimeoutExpired):
                    record(args, film, True, compositor)
                self.assertEqual(attempts, [(0, 240), (4, 240)])
                (root / "runtime/libfjord_godot.so").write_bytes(b"replacement")
                with self.assertRaises(ValueError):
                    record(args, film, True, compositor)
                (root / "runtime/libfjord_godot.so").write_bytes(
                    b"runtime/libfjord_godot.so"
                )
                record(args, film, True, compositor)
                combine.assert_called_once()
                self.assertEqual(attempts[2:], [(4, 240), (8, 1)])
                final = root / "films/godot-moonlit-shore.mp4"
                self.assertEqual(final.read_bytes(), b"movie")
                self.assertEqual(
                    json.loads(final.with_suffix(".json").read_text())["shot"],
                    film.shot(True),
                )

    def test_hung_godot_segment_is_retried_once_before_encoding(self):
        shot = dict(FILMS[0].shot(False), width=1, height=1, frames=1)
        attempts = []

        def draw(cmd, **kwargs):
            (job,) = json.loads(Path(cmd[-1]).read_text())
            frames = Path(job["raw"])
            self.assertFalse(frames.exists())
            attempts.append(job)
            if len(attempts) == 1:
                frames.write_bytes(b"lost")
                print("ERROR: timeout", file=kwargs["stdout"], flush=True)
                raise subprocess.TimeoutExpired(cmd, 1)
            frames.write_bytes(b"good")
            print("completed 1", file=kwargs["stdout"], flush=True)

        with tempfile.TemporaryDirectory() as tmp:
            args = SimpleNamespace(scratch=tmp, godot="engine", pack="pack")
            sink = Mock()
            sink.wait.return_value = 0
            with (Path(tmp) / "log").open("w") as log:
                with patch("screening.capture.run_batch", side_effect=draw):
                    write_godot(args, shot, log, {}, sink)
                self.assertEqual(len(attempts), 2)
                self.assertEqual(attempts[0], attempts[1])
                sink.stdin.write.assert_called_once_with(b"good")
                failure = subprocess.TimeoutExpired("engine", 1)
                with patch("screening.capture.run_batch", side_effect=failure) as run:
                    with self.assertRaises(subprocess.TimeoutExpired):
                        write_godot(args, shot, log, {}, sink)
                    self.assertEqual(run.call_count, 2)
                    sink.stdin.write.assert_called_once_with(b"good")

    def test_eyes_are_bounded_and_have_two_complete_tracks(self):
        steady = track([[1920, 1080]] * 90, 864)
        self.assertEqual(steady, [14880, 8370] * 90)
        clipped = track([[3840, 2160]] * 90, 864)
        self.assertEqual(clipped, [29760, 16740] * 90)
        shot = {
            "begin": 15,
            "end": 104,
            "peak": 30,
            "width": 864,
            "fixed": clipped,
            "moving": steady,
        }
        check_turn(shot)
        for bad in ([], steady[:-1], steady[:-1] + [16741], [-1] + steady[1:]):
            with self.assertRaises(ValueError):
                check_turn({**shot, "fixed": bad})
        with self.assertRaises(ValueError):
            track([[0, 0]] * 50 + [[3840, 2160]] * 50, 864)

    def test_picture_contract(self):
        data = {
            "width": 3840,
            "height": 2160,
            "nb_frames": "120",
            "start_time": "0",
            "duration": "2",
            "r_frame_rate": "60/1",
            "color_primaries": "bt709",
            "color_space": "bt709",
            "color_transfer": "iec61966-2-1",
            "color_range": "tv",
            "pix_fmt": "yuv420p",
            "codec_name": "h264",
        }

        def probe(**values):
            raw = json.dumps({"streams": [{**data, **values}]})
            with patch("screening.capture.subprocess.check_output", return_value=raw):
                return verify(Path("test.mp4"), (3840, 2160), 120)

        self.assertEqual(probe(), data)
        for key, value in (
            ("nb_frames", "119"),
            ("duration", "1.5"),
            ("color_transfer", "bt709"),
            ("width", 1920),
            ("start_time", "1.0"),
            ("r_frame_rate", "30/1"),
        ):
            with self.assertRaises(ValueError):
                probe(**{key: value})
        for codec in ("libx264", "h264_nvenc"):
            args = encode("test.mp4", (3840, 2160), codec, "pipe:0")
            self.assertEqual(args[args.index("-c:v") + 1], codec)
            self.assertIn("iec61966-2-1", args)
            self.assertEqual(int(args[args.index("-movie_timescale") + 1]) % RATE, 0)

    def test_rejects_replaced_film_or_camera(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "films").mkdir()
            path = folder / "films/encounter.mp4"
            path.write_bytes(b"recorded")
            film = FILMS[0]
            record = {
                "engine": "native",
                "shot": film.shot(False),
                "bytes": 8,
                "sha256": sha(path),
                "pack": "abc",
            }
            side = path.with_suffix(".json")
            side.write_text(json.dumps(record))
            with patch("screening.build.verify"):
                seen = set()
                item = media(folder, film, "native", False, seen)
                self.assertEqual(item["src"], "films/encounter.mp4")
                self.assertEqual(seen, {"abc"})
                path.write_bytes(b"altered!")
                with self.assertRaises(ValueError):
                    media(folder, film, "native", False, seen)
                path.write_bytes(b"recorded")
                side.write_text(json.dumps({**record, "shot": film.shot(True)}))
                with self.assertRaises(ValueError):
                    media(folder, film, "native", False, seen)


if __name__ == "__main__":
    unittest.main()
