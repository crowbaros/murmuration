"""Playback starts silent. Each key follows the chosen camera's own audio timeline."""

import json
import shutil
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import render_selections as render
import review_selections as viewer
from long_visit import FPS, probe_file, verify_timeline
from selections import MIXES, PASSAGE, Film, passage_sound, programme


class PassageTest(unittest.TestCase):
    def test_both_sizes_return_to_the_same_wingbeat(self):
        with self.assertRaisesRegex(ValueError, "one comparison"):
            programme(passage=True, last=True)
        title, full = programme(passage=True)
        self.assertEqual(title, "The Passage")
        clips = passage_sound(excerpts=True)
        for name, film, small in zip(("Moving", "Shore"), full, clips, strict=True):
            self.assertEqual(film.name, name)
            self.assertEqual(film.size, (1920, 1080))
            self.assertEqual(small.size, (768, 432))
            self.assertEqual(film.cuts, small.cuts)
            self.assertEqual(film.mixes, small.mixes)
            self.assertEqual(film.seconds * FPS, 240)
            (cut,) = film.cuts
            self.assertEqual((cut.first, cut.picture), (150, 108))
            self.assertEqual(cut.opening.scene.mark, "0:05:00")
            self.assertEqual(cut.opening.scene.fixed, name == "Shore")
            cut.check_scene(PASSAGE / f"{name}.json")
            other = "Shore" if name == "Moving" else "Moving"
            with self.assertRaisesRegex(ValueError, "does not match"):
                cut.check_scene(PASSAGE / f"{other}.json")
        with patch("os.execvpe") as start, patch.object(Film, "check"):
            viewer.launch(passage=True, studio=Path(sys.executable))
            _, command, env = start.call_args.args
            self.assertIn("--no-audio", command)
            self.assertIn("--pause", command)
            self.assertIn("--demuxer-seekable-cache=yes", command)
            self.assertIn(f"--external-file={PASSAGE}/Shore.mp4", command)
            self.assertEqual(command[-1], str(PASSAGE / "Moving.mp4"))
            plan = json.loads(env["MURMURATION_EDIT"])
            self.assertEqual(
                plan["mixes"], ["Flight", "Shore", "Water", "Wind", "Wings"]
            )
            self.assertEqual(plan["length"], 240)
            self.assertEqual(plan["count"], 1)
            for name, view in plan["views"].items():
                (cut,) = view["cuts"]
                self.assertEqual(cut["first"] + cut["picture"], 258)
                self.assertEqual(Path(cut["scene"]), PASSAGE / f"{name}.json")

    def test_only_the_passage_requests_audio_and_keeps_one_picture(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(render, "record") as record,
            patch.object(render, "combine_mixes") as combine,
            patch("subprocess.run") as run,
        ):
            root = Path(tmp)
            film = next(passage_sound())
            movie = root / "Moving.mp4"
            native = ["fjord", "--pack", "Fjord.pack"]
            render.record_passage(native, film, movie, root)
            picture, takes, result = combine.call_args.args
            self.assertEqual(result, movie)
            record.assert_called_once_with(native, film.cuts[0], 8, picture, root)
            self.assertEqual(list(takes), list(MIXES))
            for (name, levels), call in zip(
                MIXES.items(), run.call_args_list, strict=True
            ):
                (args,) = call.args
                self.assertEqual(args[:4], [*native, "record"])
                self.assertIn("--from-launch", args)
                self.assertEqual(args[args.index("--at") + 1], "5.0")
                self.assertEqual(args[args.index("--frames") + 1], "240")
                self.assertEqual(
                    args[args.index("--clip-mix") + 1], ",".join(map(str, levels))
                )
                self.assertEqual(args[-1], str(takes[name]))
        with self.assertRaisesRegex(ValueError, "every Passage mix"):
            render.combine_mixes(picture, {"Flight": movie}, movie)
        self.assertFalse(picture.parent.exists())

    @unittest.skipUnless(shutil.which("ffprobe"), "needs ffprobe")
    def test_reject_exchanged_tracks_late_sound_and_missing_packets(self):
        for film in passage_sound(excerpts=True):
            path = PASSAGE / f"{film.name}.mp4"
            film.check(path)
            probe = probe_file(path)
            with self.assertRaisesRegex(ValueError, "silent"):
                verify_timeline(probe, 8, [], film.size)
            for edit in (
                lambda p: p["streams"].pop(),
                lambda p: p["streams"][2]["tags"].update(handler_name="Flight"),
                lambda p: p["streams"][5].update(channels=1),
                lambda p: p["streams"][2].update(duration_ts=383999),
                lambda p: p["streams"][1].update(start_pts=1024),
                lambda p: p["streams"][3]["disposition"].update(default=1),
                lambda p: p["streams"][1].update(sample_rate="44100"),
                lambda p: p["streams"][4].update(codec_name="mp3"),
                lambda p: p["streams"].append(p["streams"][-1]),
                lambda p: next(
                    a for a in p["packets"] if a["stream_index"] == 3
                ).update(pts=0),
                lambda p: p["packets"].pop(),
            ):
                changed = deepcopy(probe)
                edit(changed)
                with (
                    patch("selections.probe_file", return_value=changed),
                    self.assertRaises(ValueError),
                ):
                    film.check(path)
