import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageChops

from builds import sha
from controls import keys
from measure import wayland
from opening import snapshot
from windows import configure


@unittest.skipUnless(
    os.getenv("FJORD_NATIVE") and os.getenv("FJORD_PACK"),
    "Needs the native player and a matching scene pack",
)
class LiveBookmarks(unittest.TestCase):
    def test_keep_rewind_and_render_the_same_picture(self):
        binary, pack = (
            Path(os.environ[k]).resolve() for k in ("FJORD_NATIVE", "FJORD_PACK")
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            log = root / "player.log"
            kept = root / "kept"
            start = 387108
            at = 40.25
            command = [
                binary,
                "--pack",
                pack,
                "--moment",
                str(start),
                "--at",
                str(at),
                "--span",
                "--paused",
                "--stats",
                "--bookmarks",
                kept,
            ]
            with (
                wayland.desktop(root, root) as env,
                log.open("w") as stream,
            ):
                configure(env, [(1920, 1080, 60, 1)])
                with subprocess.Popen(command, env=env, stderr=stream) as player:

                    def ready():
                        if player.poll() is not None:
                            self.fail("The player closed before the first picture")
                        return "panel=0 frame=1 " in log.read_text()

                    try:
                        wayland.wait(ready, "No live picture", timeout=60)
                        self.assertFalse(kept.exists())
                        keys(env, "h")
                        with snapshot(env, root) as picture:
                            original = picture.convert("RGB")
                        keys(env, "Left", "h", "Right", "h")
                        keys(env, "Escape")
                        self.assertEqual(player.wait(timeout=10), 0)
                    finally:
                        wayland.stop(player)

            files = sorted(kept.glob("*.json"))
            self.assertEqual(len(files), 3)
            earlier, first, again = files
            self.assertEqual(first.read_bytes(), again.read_bytes())
            for path, offset in ((earlier, at - 30), (first, at)):
                entry = json.loads(path.read_bytes())
                self.assertEqual(float(entry["world_s"]), start + offset)
                self.assertIsNone(entry["cue"])
                self.assertIsNone(entry["origin_s"])
                self.assertEqual(entry["pack"], sha(pack))
                self.assertEqual(entry["canvas"], [1920, 1080])
                self.assertEqual(path.stat().st_mode & 0o077, 0)
            for source, shift in ((first, 0), (earlier, 30)):
                still = source.with_suffix(".png")
                subprocess.run(
                    [
                        binary,
                        "still",
                        "--pack",
                        pack,
                        "--replay",
                        source,
                        "--at",
                        str(shift),
                        "--output",
                        still,
                    ],
                    check=True,
                    timeout=60,
                )
                with Image.open(still) as image:
                    self.assertEqual(image.size, original.size)
                    delta = ImageChops.difference(original, image.convert("RGB"))
                    self.assertLessEqual(max(b for a, b in delta.getextrema()), 1)

    def test_mixed_desktop_reopens_the_portrait_on_its_panel(self):
        for shot in (
            ["--cue", "profile", "--at", "5.65"],
            ["--moment", "292.25"],
            ["--cue", "great", "--moment", "0", "--at", "292.25"],
        ):
            with self.subTest(shot=shot):
                self.mixed_visit(shot, True)

    def test_mixed_desktop_omits_panel_geometry_in_open_water(self):
        self.mixed_visit(["--moment", "140"], False)

    def test_mixed_desktop_keeps_the_awakening_on_its_flight_path(self):
        self.mixed_visit(["--moment", "386543.55"], True)

    def mixed_visit(self, shot, portrait):
        binary, pack = (
            Path(os.environ[k]).resolve() for k in ("FJORD_NATIVE", "FJORD_PACK")
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            log = root / "span.log"
            kept = root / "kept"
            crops = ("2400x1350+0+0", "1440x900+2400+0")
            command = [
                binary,
                "--pack",
                pack,
                *shot,
                "--span",
                "--paused",
                "--stats",
                "--bookmarks",
                kept,
            ]
            with (
                wayland.desktop(root, root) as env,
                log.open("w") as stream,
                subprocess.Popen(command, env=env, stderr=stream) as player,
            ):

                def ready():
                    if player.poll() is not None:
                        self.fail("The player closed before the portrait")
                    report = log.read_text()
                    return all(f"panel={i} frame=1 " in report for i in range(2))

                try:
                    wayland.wait(ready, "Missing panel", timeout=60)
                    keys(env, "h")
                    originals = []
                    for output in (1, 2):
                        with snapshot(env, root, output) as image:
                            originals.append(image.convert("RGB"))
                    keys(env, "Escape")
                    self.assertEqual(player.wait(timeout=10), 0)
                finally:
                    wayland.stop(player)

            (bookmark,) = kept.glob("*.json")
            entry = json.loads(bookmark.read_bytes())
            self.assertEqual(entry["canvas"], [3840, 1350])
            if portrait:
                self.assertEqual(entry["portrait_area"], [0, 0, 2400, 1350])
            else:
                self.assertNotIn("portrait_area", entry)
            self.assertEqual([p.size for p in originals], [(1920, 1080), (1440, 900)])
            for crop, original in zip(crops, originals, strict=True):
                still = root / f"{crop}.png"
                subprocess.run(
                    [
                        binary,
                        "still",
                        "--pack",
                        pack,
                        "--replay",
                        bookmark,
                        "--panels",
                        crop,
                        "--panel-size",
                        f"{original.width}x{original.height}",
                        "--output",
                        still,
                    ],
                    check=True,
                    timeout=90,
                )
                with Image.open(still) as image:
                    self.assertEqual(image.size, original.size)
                    delta = ImageChops.difference(original, image.convert("RGB"))
                    self.assertLessEqual(max(b for a, b in delta.getextrema()), 1)
