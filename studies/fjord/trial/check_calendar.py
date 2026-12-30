"""Compare the offline inlet sky with an independent, test-only ephemeris."""

import datetime as dt
import json
import math
import random
import statistics
import subprocess
from pathlib import Path

import ephem

EPOCH = dt.datetime(2026, 1, 1)
INLET = Path(__file__).resolve().parents[3] / "worlds/fjord/source/river"
SAMPLE = """
import { calendarSky } from './calendar.mjs'
import fs from 'node:fs'
for (const [t, lat, lon] of JSON.parse(fs.readFileSync(0))) {
  console.log(JSON.stringify(calendarSky(t, [lat, lon])))
}
"""


def cases():
    randomizer = random.Random(1026)
    start = int((dt.datetime(2000, 1, 1) - EPOCH).total_seconds())
    end = int((dt.datetime(2100, 1, 1) - EPOCH).total_seconds())
    for _ in range(2500):
        yield (
            randomizer.randrange(start, end),
            randomizer.uniform(-90, 90),
            randomizer.uniform(-180, 180),
        )
    for date in (
        "2026-01-03T10:03",
        "2026-01-18T19:52",
        "2026-01-26T04:47",
        "2026-03-20T14:46",
        "2026-06-21T00:00",
        "2026-06-21T12:00",
        "2026-08-12T17:55",
        "2026-12-21T12:00",
        "2028-02-29T18:00",
        "2080-09-13T16:38",
        "2082-02-27T16:22",
        "2090-09-23T17:05",
    ):
        seconds = (dt.datetime.fromisoformat(date) - EPOCH).total_seconds()
        for lat, lon in [(62, -6), (0, 0), (-90, 179), (90, -180)]:
            yield seconds, lat, lon


def vector(body):
    horizontal = math.cos(body.alt)
    return (
        horizontal * math.sin(body.az),
        horizontal * math.cos(body.az),
        math.sin(body.alt),
    )


def angle(a, b):
    return math.degrees(2 * math.asin(math.dist(a, b) / 2))


def overlap(sun, moon):
    """Integrate vertical strips through the two discs instead of using segments."""
    distance = ephem.separation(sun, moon) / sun.radius
    radius = moon.radius / sun.radius
    if distance >= 1 + radius:
        return 0.0
    count = 8192
    x = (-1 + (i + 0.5) * 2 / count for i in range(count))
    heights = (min(1 - p**2, radius**2 - (p - distance) ** 2) for p in x)
    return 4 * sum(math.sqrt(max(0, h)) for h in heights) / (math.pi * count)


def errors(input_case, sky):
    seconds, lat, lon = input_case
    observer = ephem.Observer()
    observer.pressure = 0
    observer.date = EPOCH + dt.timedelta(seconds=seconds)
    observer.lat = str(lat)
    observer.lon = str(lon)
    sun = ephem.Sun(observer)
    moon = ephem.Moon(observer)
    # PyEphem's phase field is geocentric. Reconstruct the bright fraction
    # for the actual observer using the two topocentric rays and distances.
    light = [
        a * sun.earth_distance - b * moon.earth_distance
        for a, b in zip(vector(sun), vector(moon), strict=True)
    ]
    fraction = (
        1 - sum(a * b for a, b in zip(light, vector(moon), strict=True)) / math.hypot(*light)
    ) / 2
    return (
        angle(vector(sun), sky["solar"]),
        angle(vector(moon), sky["lunar"]),
        abs(math.degrees(float(sun.radius) - sky["solarRadius"])),
        abs(math.degrees(float(moon.radius) - sky["radius"])),
        100 * abs(fraction - sky["fraction"]),
        100 * abs(overlap(sun, moon) - sky["covered"]),
    )


def main():
    samples = list(cases())
    result = subprocess.check_output(
        ["node", "--input-type=module", "-e", SAMPLE],
        cwd=INLET,
        input=json.dumps(samples).encode(),
        timeout=30,
    )
    rows = [
        errors(sample, json.loads(line))
        for sample, line in zip(samples, result.splitlines(), strict=True)
    ]
    print(f"PyEphem {ephem.__version__}, {len(rows)} cases, no refraction")
    limits = {
        "Sun (degrees)": 0.015,
        "Moon (degrees)": 0.025,
        "Solar radius (degrees)": 0.001,
        "Lunar radius (degrees)": 0.001,
        "Illuminated fraction (percentage points)": 0.025,
        "Solar obscuration (percentage points)": 2.5,
    }
    for (name, limit), values in zip(limits.items(), zip(*rows, strict=True), strict=True):
        peak = max(values)
        print(f"{name}  median {statistics.median(values):.6f}  maximum {peak:.6f}")
        if not all(math.isfinite(v) and v <= limit for v in values):
            raise ValueError(f"{name} exceeded {limit}")


if __name__ == "__main__":
    main()
