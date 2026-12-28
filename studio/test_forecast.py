"""Check the weather guide independently of the player or the desktop."""

import json
import unittest

from forecast import CHANNELS, FULL, Conditions, duration, forecast, landmarks, shows_rain
from scene import MAX_AWAY


class ForecastTest(unittest.TestCase):
    def test_guide_includes_the_first_visit_and_the_last_supported_return(self):
        row = dict.fromkeys(CHANNELS, 0)
        raw = {"seed": 0, "minutes": [row] * MAX_AWAY + [dict.fromkeys(CHANNELS, FULL)]}
        samples = forecast(json.dumps(raw).encode(), 0)
        self.assertEqual(samples[0], Conditions(0, 0, 0, 0))
        self.assertEqual(samples[-1], Conditions(1, 1, 1, 1))
        self.assertEqual(landmarks(samples), {"Start": 0, "Rain": 720})
        self.assertTrue(shows_rain(samples))
        for bad in (
            None,
            [],
            {"seed": 0, "minutes": {}},
            {**raw, "seed": False},
            {**raw, "seed": 1},
            {**raw, "minutes": raw["minutes"][1:]},
            {**raw, "minutes": [row] + raw["minutes"]},
        ):
            with self.assertRaises(ValueError):
                forecast(json.dumps(bad), 0)
        for bad in (
            "rain",
            [0] * 6,
            {"rain": 0},
            {**row, "unknown": 1},
            {**row, "fog": 0.0},
            {**row, "rain": True},
            {**row, "heading": -1},
            {**row, "wind": FULL + 1},
        ):
            raw["minutes"][0] = bad
            with self.assertRaises(ValueError):
                forecast(json.dumps(raw), 0)

    def test_jump_to_the_break_in_the_same_storm_even_if_later_skies_are_brighter(self):
        fair = Conditions(0, 0, 0.2, 0.1)
        rain = Conditions(0.98, 0.99, 0.8, 0.5)
        clearing = Conditions(0.01, 0.46, 0.35, 0.52)
        rows = [fair] * 721
        rows[140:161] = [rain] * 21
        rows[159] = Conditions(1, 0.99, 0.81, 0.4)
        rows[161:240] = [Conditions(0.05, 0.85, 0.84, 0.6)] * 79
        rows[240] = clearing
        rows[500] = Conditions(0.8, 0.9, 0.8, 0.4)
        rows[510] = Conditions(0, 0.5, 0, 0.1)
        self.assertEqual(landmarks(rows), {"Start": 0, "Rain": 150, "After rain": 240})
        self.assertEqual(rain.description, "Heavy rain")
        self.assertEqual(clearing.description, "After rain")

    def test_short_showers_and_dry_inlets_have_distinct_valid_choices(self):
        fair = Conditions(0, 0, 0.3, 0.1)
        rows = [fair] * 721
        self.assertEqual(landmarks(rows), {"Start": 0})
        rows[401] = Conditions(0, 0, 0.15, 0.2)
        rows[52] = Conditions(0.08, 0.1, 0.81, 0.2)
        self.assertFalse(shows_rain(rows))
        self.assertEqual(landmarks(rows), {"Start": 0, "Clearest": 401, "Cloudiest": 52})
        rows[5] = Conditions(0.4, 0.5, 0.7, 0.2)
        rows[6] = Conditions(0.03, 0.35, 0.55, 0.4)
        self.assertEqual(landmarks(rows), {"Start": 0, "Rain": 5, "After rain": 6})

    def test_the_readout_does_not_confuse_weather_minutes_with_clip_seconds(self):
        for minute, label in ((0, "0 min"), (61, "1 h 01 min"), (150, "2 h 30 min"), (720, "12 h")):
            self.assertEqual(duration(minute), label)


if __name__ == "__main__":
    unittest.main()
