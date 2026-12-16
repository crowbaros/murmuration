import unittest
from pathlib import Path

from compare import captures, reference


class Comparisons(unittest.TestCase):
    def test_landings_use_the_native_portrait_on_the_whole_view_and_both_panels(self):
        folder = Path("stills")
        jobs = list(captures(folder))
        by_name = {Path(job["png"]).name: job for job in jobs}
        self.assertEqual(len(by_name), 2 * len(reference.SHOTS))
        for moment, at in [(267, 25.25), (25409, 23.65)]:
            name = f"rest-{moment}.png"
            whole = by_name[name]
            self.assertEqual(whole["cue"], "")
            self.assertEqual(whole["moment"], moment)
            self.assertEqual(whole["at"], at)
            self.assertEqual(whole["portrait_area"], [817, 90, 1103, 900])
            self.assertNotIn("panels", whole)
            self.assertEqual(
                by_name["pair-" + name],
                {
                    **whole,
                    "png": str(folder / ("pair-" + name)),
                    "panels": [[0, 0, 817, 1080], [817, 0, 1103, 1080]],
                },
            )
        for filename, job in by_name.items():
            if job["cue"]:
                self.assertNotIn("portrait_area", job)
                self.assertEqual(filename.removeprefix("pair-"), job["cue"] + ".png")
