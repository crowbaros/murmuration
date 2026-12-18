import unittest

from adaptive import RATE, SIZES, check, survey


class Adaptive(unittest.TestCase):
    def test_detail_then_cap_then_recovery_at_the_same_refresh_rate(self):
        stamps = []
        notes = []
        plan = (
            (1, SIZES[0], "Full", RATE),
            (60, SIZES[0], "Medium", RATE),
            (120, SIZES[0], "Low", RATE),
            (180, SIZES[0], "Low", RATE / 2),
            (240, SIZES[1], "Low", RATE / 2),
            (300, SIZES[1], "Low", RATE),
            (360, SIZES[1], "Full", RATE),
        )
        for number, (w, h), quality, cap in plan:
            while len(stamps) < number:
                stamps.append(
                    {
                        "frame": len(stamps) + 1,
                        "width": w,
                        "height": h,
                        "detail": quality,
                    }
                )
            notes.append(
                f"panel=0 frame={number} time=0.0 paths=1 detail={quality} interval_ms=0 elapsed_ms=0 target_ms={1000 / cap:.5f}"
            )
        summary = survey(stamps, "\n".join(notes))
        self.assertEqual(summary, list(plan))
        check(summary)
        for edited in (
            summary[1:],
            summary[:-1],
            summary[:3] + summary[4:],
            summary[:4] + summary[5:],
            [*summary[:1], (60, SIZES[0], "Medium", RATE / 2), *summary[2:]],
        ):
            with self.assertRaises(ValueError):
                check(edited)
        for bad in (
            notes[1:],
            [*notes[:-1], notes[-1].replace("Full", "Low")],
            [notes[0].replace("5.55556", "3.00000"), *notes[1:]],
        ):
            with self.assertRaises(ValueError):
                survey(stamps, "\n".join(bad))
