# Reading the waterline · 29 December 2026 UTC

Watch [Dark water in flight](../2026-12-29-inlet/Moving.mp4#t=18) or [hold the camera still](../2026-12-29-inlet/Shore.mp4#t=18). At 0:18, follow the low birds over the inlet. At 0:27 they cross the white ribbon of the falls. The [earlier and revised turns](../2026-12-28-ridge/README.md) show how the line formed. The [water comparison](../2026-12-28-water/README.md) shows another source of moving stripes.

## Where does a dark stroke survive?

An abrupt change in brightness can pick up the whole shore. To look for a narrow dark edge in one film at a time, [scan.py](scan.py) looks for brighter pixels **both above and below**. In each column the pixels 12 rows above, 4 below and 8 below must exceed the centre by at least 13, 21 and 18 levels respectively. We used the limited-range BT.709 luma plane of each full-size film, without scaling or converting to RGB. The search covers rows 378 through 1007, counting from zero at the top.

We tried two questions on every picture. Do **192 columns** meet those conditions along one row anywhere in the picture? Do **96 of 192 neighbouring columns** meet them within any part of one row? Gaps between birds are allowed. The densest part of a row can be on a different row from the largest overall count.

| Camera | Pictures per version | Whole row, earlier → revised | Local, earlier → revised | Strongest local count, earlier → revised |
| --- | ---: | ---: | ---: | ---: |
| Moving | 1,080 | 767 → 0 | 847 → 0 | 192 → 64 |
| Shore | 1,080 | 646 → 0 | 863 → 0 | 192 → 81 |

These are seconds 18–36 of the [full 60 fps films](../2026-12-29-inlet/tables/prints.csv), starting at frame 1,080 and stopping before 2,160. The [readings](tables/inlet.csv.xz) count from the first picture of Dark water. The [paired test](../2026-12-29-inlet/README.md#what-happens-to-the-line) compares two uncompressed frames directly and uses a different threshold.

## Looking farther afield

We ran the same search over all **238,920 pictures** in the [34 Studio films](../../native/evidence/pair/2026-12-29-studio/films.csv). These are offline 1920 × 1080 recordings at 30 fps from the [low-sun revision](../../native/evidence/pair/2026-12-29-low-light.json), before the subsequent change to The Passage. The [130 cuts](../../native/evidence/pair/2026-12-29-studio/edits.csv) include four uninterrupted twenty-minute flights.

The whole-row test picked out 3,996 pictures in 57 stretches. The local test picked out 2,259 in 73 stretches. Both picked the same picture 499 times. We joined hits up to 30 frames apart within each cut. For each test we inspected the strongest picture in every occupied five-second interval from the start of a stretch. For a film with no whole-row hit we also took its strongest row. This gave [93 whole-row and 83 local selections](tables/inspected.csv.xz), or 169 distinct pictures.

Rocks, wings, shadows, cloud and ripples all caught the eye in these pictures. These counts tell us where to look. They cannot tell us whether a flock has reached an artificial floor. A separate low arc stood out as the ring opened in [The Passage](../2026-12-29-passage/README.md). We followed the individual birds and compared clearing light with rain before changing that turn.

In the [film readings](tables/films.csv.xz) and the inspection list, `track` counts data rows in the linked film list starting at **one**, across the entire collection. The list’s own track numbers restart in each programme. Frames and pixel positions start at zero. The fields `row` and `columns` describe the strongest row, `band_row`, `left` and `support` the densest 192-column interval. The two `step` fields count just the four-row change for comparison.

## Is the reflection moving too fast?

We went back to the player for **eleven one-second visits** to Cove, Crosswind and June morning. Each visit has a moving and fixed camera at both 1920 × 1080 and 3840 × 2160. The [earlier](../../native/evidence/pair/2026-12-28-sound.json) and [revised](../../native/evidence/pair/2026-12-29-low-light.json) builds use the same pack. We turned off the steering flock. Authored birds, rocks and moving shadows can still enter a patch. June uses an unzoomed view from shore to keep water in sight.

Each second contains 240 distinct poses before encoding. [The sampler](patches.py) measures rows in four adjacent strips, 56 pixels wide at 1080p or 113 at 4K, with heights of 112 or 224 pixels. It uses [the water study’s spectrum](../2026-12-28-water/sample.py) with a Hann window. For each visit we sum the power strictly above the chosen frequency and take its square root. The table gives the mean of the 22 results in each camera, in 8-bit luma levels.

| Camera | Above 15 Hz, earlier → revised | Lower in | Above 30 Hz, earlier → revised | Lower in |
| --- | ---: | ---: | ---: | ---: |
| Moving | 1.48506 → 0.41434 | 22 of 22 | 0.64265 → 0.20755 | 20 of 22 |
| Shore | 0.04182 → 0.06467 | 2 of 22 | 0.02831 → 0.04584 | 1 of 22 |

Crosswind at 56 seconds was the exception in flight at both sizes. At 1080p the reading above 30 Hz rose from 0.098 to 0.118. From shore, watch the moving reflection at 58 seconds, where it rose from 0.079 to 0.162. The waves are more active with the camera still. Rapid change includes real motion and can alias at slower playback rates. The measurement alone cannot separate the two. In flight, mean vertical contrast between neighbouring rows fell from 10.10 to 5.99 levels. From shore it stayed near 10.8.

[Samples](tables/samples.csv.xz) gives each crop, elapsed start second, measurements and SHA-256 of the raw RGBA. The frame identifies the picture that prompted the sample in Water or Openings. The second gives the actual start of the measurement. [Power](tables/power.csv.xz) contains the bins from 0 through 120 Hz. These are selected reflections on a Linux RTX 4090 Vulkan system. They give no live cadence or physical display result.

## Repeat

Run the first two commands in this directory with GNU coreutils and Python 3.11 or later. The picture checks also use NumPy, OpenCV, FFmpeg and ffprobe. Use the full-size films for scanning and a fresh output directory for each native player.

```sh
sha256sum --check --strict --quiet SHA256SUMS
python3 -BS verify.py
python3 test_scan.py
python3 scan.py "$MINUTE/Moving.mp4" --start 18 --frames 1080 > "$RUN/inlet.csv"
python3 scan.py "$KIT/water/Moving.mp4" > "$RUN/water.csv"
python3 patches.py "$PLAYER" "$PACK" "$RUN/patches"
```

The [moving-camera regression check](../../../../worlds/fjord/source/river/water_check.py) tests the reflection before encoding. The [low-turn check](../2026-12-28-ridge/README.md#where-the-black-line-came-from) follows the birds themselves. Keep the exact build with its scenes when comparing a new recording.
