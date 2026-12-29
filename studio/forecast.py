"""A guide to the first twelve hours of one freshly seeded Fjord."""

import json
from dataclasses import dataclass

from scene import MAX_AWAY

FULL = 65535
CHANNELS = {"rain", "wetness", "cover", "fog", "wind", "heading"}


def duration(minute):
    hours, minutes = divmod(minute, 60)
    if not hours:
        return f"{minutes} min"
    return f"{hours} h {minutes:02} min" if minutes else f"{hours} h"


@dataclass(frozen=True)
class Conditions:
    rain: float
    wetness: float
    cover: float
    fog: float

    @property
    def description(self):
        if self.rain >= 0.7:
            return "Heavy rain"
        if self.rain > 0.18:
            return "Rain"
        if self.wetness - self.rain >= 0.24:
            return "After rain"
        if self.rain >= 0.05:
            return "Light rain"
        if self.fog >= 0.45:
            return "Mist"
        if self.cover >= 0.65:
            return "Cloudy"
        return "Fair"


def forecast(data, seed):
    """Validate the complete guide before offering a single time from it."""
    item = json.loads(data)
    if (
        not isinstance(item, dict)
        or type(item.get("seed")) is not int
        or item["seed"] != seed
        or not isinstance(item.get("minutes"), list)
        or len(item["minutes"]) != MAX_AWAY + 1
    ):
        raise ValueError("Expected twelve hours for the selected seed.")
    samples = []
    for row in item["minutes"]:
        if (
            not isinstance(row, dict)
            or row.keys() != CHANNELS
            or any(type(v) is not int or not 0 <= v <= FULL for v in row.values())
        ):
            raise ValueError("Expected six weather readings per minute.")
        samples.append(Conditions(*(row[k] / FULL for k in ("rain", "wetness", "cover", "fog"))))
    return tuple(samples)


def shows_rain(samples):
    return any(sample.rain > 0.18 for sample in samples)


def landmarks(samples):
    """Offer a few memorable return times, even if this inlet stays dry."""
    choices = {"Start": 0}
    # Prefer a whole half hour when it falls inside the heaviest shower.
    peak = max(range(len(samples)), key=lambda m: samples[m].rain)
    if shows_rain(samples):
        half = round(peak / 30) * 30
        if samples[half].rain >= 0.95 * samples[peak].rain and samples[half].rain > 0.18:
            peak = half
        if peak:
            choices["Rain"] = peak
        # Look for the break in the cloud while the coast is still wet.
        after = []
        for minute in range(peak + 1, len(samples)):
            if samples[minute].description == "After rain":
                after.append(minute)
            elif after:
                break
        if after:
            breaks = [m for m in after if m % 30 == 0] or after
            choices["After rain"] = min(breaks, key=lambda m: samples[m].cover + samples[m].rain)
    else:
        # A bright interval and a cloud bank make useful pictures too.
        for name, select in (("Clearest", min), ("Cloudiest", max)):
            minute = select(range(len(samples)), key=lambda m: samples[m].cover)
            if minute not in choices.values():
                choices[name] = minute
    return choices
