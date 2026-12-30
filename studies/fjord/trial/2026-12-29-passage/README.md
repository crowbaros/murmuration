# The Passage opens · 29 December 2026 UTC

[Follow the lowest birds](Moving.mp4) or [watch from shore](Shore.mp4). Look along the bottom of the flock as the near birds come through. The earlier flight is above, the revision below. Both silent details play at normal speed from 8.4 to 12.4 seconds in clearing weather.

This is a different flight from the ordinary banks in [Dark water and White ribbon](../2026-12-29-inlet/README.md#what-happens-to-the-line). To make room in the middle, the distant birds turn around a ring. Its lower arc used to flatten as the birds approached the lake together. The [new path](../../../../worlds/fjord/source/river/birds.vert) gives the turn time to travel across the inlet and through the ranks. Watch for individual birds still skimming the water.

## Open the whole picture

Use the [matching player](../../native/evidence/pair/2026-12-29-passage.json) and pack in [Studio](../../../../studio/README.md#watch-from-a-picture). The [Void build](../../native/evidence/pair/2026-12-29-passage-void.json) used the same pack on the same host. The [file list](../../native/evidence/pair/2026-12-29-passage-void.sha256) identifies its contents.

| Weather | Moving | From shore | What to watch |
| --- | --- | --- | --- |
| Clearing | [0:10:12](scenes/Clearing-Moving.json) | [0:10:12](scenes/Clearing-Shore.json) | Follow the last few wings between the bright pass and the dark water |
| Rain | [0:05:00](scenes/Rain-Moving.json) | [0:05:00](scenes/Rain-Shore.json) | Watch the edge begin to rise before the opening |

Dates in the file names are in UTC. The links give minutes, seconds and thirtieths from launch. In rain the sound programme begins at 5 seconds. Its picture at 8.6 seconds and the clearing picture at 10.4 seconds matched the corresponding uncompressed 60 fps frames in both editions and cameras.

## What reached the picture

The [earlier player](../../native/evidence/pair/2026-12-29-low-light.json) and the revision each recorded 18 seconds in clearing light and 15 seconds in rain in both cameras. We compared the uncompressed 1920 × 1080 pictures at 60 fps. The table covers the same 241 instants from 8.1 through 12.1 seconds in each pair.

| View | Deviation from a line in pixels, earlier → revised | Frames with more curvature |
| --- | ---: | ---: |
| Clearing, moving | 5.30 → 8.90 | 228 |
| Clearing, shore | 9.68 → 18.18 | 241 |
| Rain, moving | 6.52 → 9.78 | 227 |
| Rain, shore | 9.86 → 15.45 | 220 |

[The comparison](pixels.py) uses a 960 × 270 patch at (744, 686). It finds the pixels at least 16 luma levels darker in one version on a scale of 0 to 255. This leaves out most of the rock, water and near birds that both pictures share. It can still include a changed shadow or other detail. In ten vertical strips it finds the row containing the 99th percentile of those pixels. It measures the spread of the ten rows after removing the slope of a fitted line. The table gives the median of those spreads. The [full table](tables/pixels.csv.xz) keeps all 3,960 pairs. Eight frames from shore in clearing weather lacked 100 dark pixels in at least one strip in one or both takes. They lie outside the four seconds shown in the table.

## What happened to the flock

[The position survey](traces.py) follows the 29,196 centres in the distant ring for the pictured flight before the terrain hides any. It samples 33 poses an eighth of a second apart. Across the middle ten 160-pixel strips, the [median spread](tables/edge.csv.xz) rose from 4.70 to 19.72 pixels in flight and from 6.73 to 15.79 from shore. At least 2,928 centres in the frame stayed below 12 metres in flight and 3,269 from shore. The lowest birds now fly higher through part of the turn. The number of centres inside the frame and inside a circle of radius 108 pixels at its centre stayed the same at each sample in both cameras, including the reverse turn with seed 12.

For [seven seeds](tables/motion.csv.xz), we sampled the far ring every half second from 20 seconds before the turn through 21.5 seconds after it. For centres below 24 metres we took two more positions 86 milliseconds on either side to estimate speed and acceleration in three dimensions. Peak speed rose from 34.37 to 35.46 m/s. Peak acceleration rose from 10.25 to 10.76 m/s². The highest 95th percentile for speed fell from 21.66 to 21.59 m/s. The [crossing test](../../../../worlds/fjord/source/river/crossing_check.py) also checks the clear opening, speed and the entrances of the near birds across landscape, portrait and wide views.

## Repeat

Use each player at its own revision. Make separate files for each take and add `--locked` for shore. For rain change the weather to `rain`, the start to 0 and the count to 900. Use [the build instructions](../../../../engine/README.md#build) and keep the full recordings outside Git.

```sh
"$PLAYER" record --pack "$PACK" --seed 9801 --moment 691 --cue passage \
  --flock 2048 --weather clearing --from-launch --at 2 --size 1920x1080 \
  --fps 60 --frames 1080 > "$TAKE"
```

From this directory run the following checks. Python 3.11 or later and GNU coreutils suffice for the first two. Exact decoding uses FFmpeg 9.1. The image comparison needs NumPy. For the position survey, [prepare the study](../../FLIGHT.md#build) at each revision. Set `RIVER` to its `studies/fjord/source/river` directory and supply a new destination each time.

```sh
sha256sum --strict --quiet --check SHA256SUMS
python3 -BS verify.py
python3 -BS verify.py --decode
python3 pixels.py Clearing "$EARLIER" "$REVISED" "$OUT/paired.csv"
PYTHONPATH="$RIVER" python3 traces.py "$OUT/survey"
```

The [cut list](tables/cuts.csv) gives the start in seconds, count and offset in 60 fps frames, the mark in thirtieths from launch and SHA-256 digests of the take and marked RGBA and RGB pictures. In the position tables, `tick` counts eighths and `half` counts half seconds relative to 9.6 seconds from launch. Coordinates start at the top left. The [clip table](tables/detail.csv.xz) gives the two source digests, the decoded picture digest and each half’s RGB peak signal-to-noise ratio in dB. All measurements describe offline renders or the OpenGL study. They give no physical display timing.

## Credits

*The Fjord — The Passage opens*, Murmuration contributors, [CrowbarOS / Murmuration](https://github.com/crowbaros/murmuration). Original art under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. [Code under MIT](../../../../LICENSE). OpenAI GPT-6.3-astra in Codex revised the distant flock’s path and made these recordings and comparisons from the existing Fjord art. See [the concept studies](../../../../art/README.md), [landscape and lunar credits](../../FLIGHT.md#credits) and [rights policy](../../../../ASSETS.md).

Each half keeps 640 × 180 original pixels at (916, 752), starting at source frame 384 of the clearing take. The films contain 240 frames each. FFmpeg 9.1 encoded them with libx264, slow preset, CRF 11, BT.709 and 4∶2∶0 sampling. No scaling, interpolation, sound, captions or controls are in the pictures.
