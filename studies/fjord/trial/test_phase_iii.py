"""Check the Phase III summary against the dated, offline trial records."""

import csv
import hashlib
import re
import unittest
from pathlib import Path
from urllib.parse import unquote, urlsplit

TRIAL = Path(__file__).resolve().parent
ROOT = TRIAL.parents[2]


class PhaseIII(unittest.TestCase):
    def test_local_links_and_headings(self):
        # These guides use inline links and ATX headings with unique anchors.
        for name in (
            "README.md",
            "ROADMAP.md",
            "PERFORMANCE.md",
            "RELEASING.md",
            "studies/fjord/REVIEW.md",
        ):
            source = ROOT / name
            for link in re.findall(r"\]\(([^()\s]+)\)", source.read_text()):
                url = urlsplit(link)
                if url.scheme:
                    continue
                with self.subTest(document=name, link=link):
                    file = source.parent / unquote(url.path) if url.path else source
                    self.assertTrue(
                        file.resolve().is_relative_to(ROOT), "Outside checkout"
                    )
                    self.assertTrue(file.is_file(), "Missing local file")
                    if url.fragment:
                        titles = re.findall(
                            r"^#{1,6} (.+)$", file.read_text(), re.MULTILINE
                        )
                        anchors = {
                            re.sub(r"[^\w -]", "", title.lower()).replace(" ", "-")
                            for title in titles
                        }
                        self.assertIn(unquote(url.fragment), anchors)

    def readings(self, study, name):
        folder = TRIAL / study
        data = (folder / name).read_bytes()
        self.assertIn(
            f"{hashlib.sha256(data).hexdigest()}  {name}",
            (folder / "SHA256SUMS").read_text().splitlines(),
        )
        return list(csv.DictReader(data.decode().splitlines()))

    def result(self, study, profile=""):
        rows = (ROOT / "PERFORMANCE.md").read_text().splitlines()
        [row] = [s for s in rows if s.startswith("|") and study in s and profile in s]
        return row.split("|")[-2]

    def test_4k_profiles_use_twenty_minute_memory_logs(self):
        study = "2026-12-27-profiles"
        live = self.readings(study, "live.csv")
        power = self.readings(study, "resources.csv")
        defaults = (ROOT / "PERFORMANCE.md").read_text().splitlines()
        for profile in ("Eco", "Balanced"):
            with self.subTest(profile=profile):
                key = profile.lower() + "-long"
                [run] = [r for r in live if r["visit"] == key]
                [board] = [r for r in power if r["visit"] == key]
                self.assertEqual(run["duration_s"], "1200")
                self.assertEqual(run["full"], run["presented"])
                [default] = [
                    s
                    for s in defaults
                    if s.startswith(f"| {profile} |") and "fps |" in s
                ]
                self.assertIn(
                    f"| {run['cap']} fps | {int(run['steering']):,} |", default
                )
                self.assertEqual(
                    re.findall(
                        r"\d+(?:\.\d+)?(?: fps|%| ms| hitches| Wh?)",
                        self.result(study, profile),
                    ),
                    [
                        f"{float(run['fps']):.2f} fps",
                        f"{float(run['within_125_pct']):.2f}%",
                        f"{float(run['p99_ms']):.2f} ms",
                        f"{run['hitches']} hitches",
                        f"{float(board['delta_w']):.2f} W",
                        f"{float(board['delta_wh']):.2f} Wh",
                    ],
                )

    def test_fixed_camera_and_mixed_refresh(self):
        study = "2026-12-28-fixed"
        runs = self.readings(study, "live.csv")
        self.assertEqual(len(runs), 4)
        self.assertTrue(all(float(r["within_125_pct"]) >= 99 for r in runs))
        self.assertTrue(all(r["full"] == r["presented"] for r in runs))
        longest = max(float(r["maximum_ms"]) for r in runs)
        self.assertIn(f"{longest:.2f} ms", self.result(study))

        study = "2026-12-28-screens"
        visits = self.readings(study, "visits.csv")
        short = [r for r in visits if r["seconds"] == "300"]
        long = [r for r in visits if r["seconds"] == "1200"]
        self.assertEqual(len(long), 2)
        passes = sum(int(r["both_at_target"]) for r in short)
        self.assertIn(f"{passes} of {len(short)}", self.result(study))
        longest = max(float(r["longest_interval_ms"]) for r in long)
        self.assertIn(f"{longest:.2f} ms", self.result(study))
        self.check_both_missed(long)

    def check_both_missed(self, visits):
        for visit in visits:
            for side in ("left", "right"):
                self.assertLess(float(visit[f"{side}_within_pct"]), 99)

    def test_moving_camera_counts_only_the_revised_long_visits(self):
        study = "2026-12-29-moving"
        runs = [
            r
            for r in self.readings(study, "tables/visits.csv")
            if r["build"] == "current" and r["seconds"] == "1200"
        ]
        self.assertCountEqual([r["visit"] for r in runs], ["scheduled4", "off4"])
        self.check_both_missed(runs)
        for field in ("late", "hitches"):
            total = sum(int(r[field]) for r in runs)
            self.assertIn(f"{total:,} {field}", self.result(study))
