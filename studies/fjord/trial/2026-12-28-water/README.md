# Water in motion · 28 December 2026 UTC

[Fly over the inlet](Moving.mp4) or [watch from shore](Shore.mp4). **Earlier water is above, revised water below.** Follow the broken reflection under the pale gap in the mountains. Look to either side of the light as the camera descends. Now try the shore view and follow one patch of light along a crest.

Both films show the same six seconds in each half. The revision keeps the camera, light, wind and flock on the same clocks. The water moves more visibly from shore, and individual glints last longer during the descent.

## What moved so fast?

A row of pixels can cover many wave crests towards the horizon. Projecting a camera move through that row can cover several more in a single frame. The old slope samples used a fixed texture level. The surface taps were evenly spaced and had a limited reach. Bright reflections amplified small sampling changes into fast horizontal streaks. The effect showed up in raw moving-camera frames. A shore-only check missed it.

The [camera](../../../../worlds/fjord/source/river/currents.mjs) now estimates the sweep over 50 ms of world time. The [lake](../../../../worlds/fjord/source/river/lake.glsl) uses the footprint and direction of each ripple to attenuate detail a pixel cannot resolve. Overlapping scales of wind, waves travelling in several directions and a spread of reflected rays break up the parallel lines. The renderer needs no history buffer. A fixed camera still sees the wind and waves.

The [regression check](../../../../worlds/fjord/source/river/water_check.py) samples 61 poses per half second. It compares a real intermediate pose with the mean of its neighbours at intervals of 1/60 and 1/30 second. It measures short horizontal strips one row at a time and also checks for motion, spatial detail and light. In the 816 × 459 moving inlet, the 60 fps error fell from 1.852 to 0.212 in the reference renderer and from 1.873 to 0.241 in Vulkan. Both earlier renders failed the 0.45 limit.

## Five flights

The [previous player](../../native/evidence/pair/2026-12-28-sound.json) and [revised player](../../native/evidence/pair/2026-12-28-water.json) used the same pack. Both drew 1920 × 1080 SDR at full detail with four foreground samples, one pose per frame, seed 9801, changing weather and 2,048 steering birds. We advanced the flock from launch, including the approach to each excerpt. The first three flights omit spectacles. The last two use the named cues.

Each result below is the mean absolute midpoint error in 8-bit luma levels over the **entire shot**, before encoding. A 60 fps render supplies the intermediate pictures for the 30 fps test. The links are scenes for the revised native player. Times in the scene files use minutes, seconds and frames at 30 fps.

| Flight | Opening | World seconds after launch | Moving, earlier → revised | Fixed, earlier → revised | Pause in either camera |
| --- | ---: | --- | ---: | ---: | --- |
| Inlet | 383600 | 64–74 | 1.960 → 0.823 | 0.041 → 0.075 | [1:07:00](scenes/Inlet-Moving.json) · [Shore](scenes/Inlet-Shore.json) |
| Sunset | 1150 | 0–7 | 0.577 → 0.144 | 0.033 → 0.074 | [0:01:15](scenes/Sunset-Moving.json) · [Shore](scenes/Sunset-Shore.json) |
| Moonlight | 7632 | 33–40 | 2.278 → 0.283 | 0.022 → 0.043 | [0:35:00](scenes/Moonlight-Moving.json) · [Shore](scenes/Moonlight-Shore.json) |
| Cove | 28940 | 19–26 | 4.809 → 1.599 | 0.151 → 0.152 | [0:23:00](scenes/Cove-Moving.json) · [Shore](scenes/Cove-Shore.json) |
| Crosswind | 383600 | 52–65 | 0.559 → 0.407 | 0.069 → 0.090 | [0:58:15](scenes/Crosswind-Moving.json) · [Shore](scenes/Crosswind-Shore.json) |

All ten [marked frames](marks.csv) matched the uncompressed films byte for byte on both the revised player and its [Void build](../../native/evidence/pair/2026-12-28-water-void.json). Both rejected a scene requiring the earlier shader. Keep the corresponding player for each edition.

The [whole shots](takes.csv) and [individual seconds](seconds.csv) include detail, brightness, adjacent-frame change, worst midpoint and change over half a second. Each sample is a strip 56 pixels wide. A fixed rectangle can include a bird, a shadow or the shore as the camera moves. The upper-image check sampled every tenth frame and the last one, through row 459 or row 89 in Crosswind. Its largest change was two levels. The [quarter-speed takes](fast.csv) revisit the inlet at 66–68 s and Crosswind at 56.5–60.5 s with 240 separate poses per second. [All 1,440 shared frames](frames.csv) matched the corresponding 60 fps render exactly.

## How much light changes above 30 Hz?

A one-second sample at 240 Hz lets us separate slow changes from frequencies too fast for a 60 Hz sequence to reproduce faithfully. For each strip we removed its mean, applied a Hann window and summed the power in bins 31 through 120 Hz. Values are the square root of the mean strip power in this band, in 8-bit BT.709 luma levels. This measures rapid change, including real motion. It cannot distinguish every source of aliasing or predict what a particular display will show.

| Moving 1080p sample | Start in flight | Earlier | Revised |
| --- | ---: | ---: | ---: |
| Inlet | 67 s | 1.000 | 0.289 |
| Sunset | 0 s | 0.392 | 0.061 |
| Moon, away from the glint | 35 s | 0.775 | 0.054 |
| Moonlight, through the glint | 35 s | 1.006 | 0.074 |
| Cove | 23 s | 1.874 | 0.766 |
| Crosswind | 56 s | 0.115 | 0.131 |
| Bank into Crosswind | 53 s | 0.323 | 0.052 |
| Descent | 121 s | 1.259 | 0.397 |
| Wind | 38 s | 0.161 | 0.071 |

At 3840 × 2160 the moving inlet fell from 1.009 to 0.340. **Crosswind is the exception at 1080p and 4K.** Between 56 and 57 seconds the 4K result rose from 0.086 to 0.104. The moving 30 fps midpoint error still fell over the thirteen seconds. More light travels across the fixed view. In the 1080p shore inlet the average change over half a second rose from 0.78 to 4.30 levels.

The [earlier](previous/samples.csv) and [revised](current/samples.csv) samples cover nine views in each camera at 816 × 459, 1920 × 1080 and 3840 × 2160. These are uncompressed panel crops with the extra steering flock off. Authored birds can still enter the frame. Pitch is the canvas width divided by 34 and rounded. [Earlier](previous/power.csv) and [revised](current/power.csv) power tables preserve all 121 bins. The Void build reproduced the RGBA digests and measurements for both views of Inlet, Moonlight, Cove and Bank at 1080p.

The [reference check](../../../../engine/tests/reference.py) compared 19 Vulkan stills against the OpenGL study and against two adjoining Vulkan panels. The largest mean RGB difference from the reference was 0.310 levels. Across the 16 columns at the join the peak channel difference was four. One pixel elsewhere in Gaze differed by six levels between whole and split versions. See the [readings](reference.json). A split render cannot measure a physical join.

## What did it cost?

These [serial Vulkan measurements](timing.csv.xz) used a GeForce RTX 4090, driver 620.85.02. Each pair ran twice in opposite order with 45 warmup frames followed by 180 measured frames per run. Each frame advances 1/60 s. The benchmark waits for completion with no frame cap, window or presentation. The two runs per build and view are pooled. Percentiles use the lower observation at index `floor((n − 1) p)` for probability `p`.

| Shot | 1080p p50 / p95 ms, earlier → revised | 4K p50 / p95 ms, earlier → revised |
| --- | ---: | ---: |
| Inlet | 2.89 / 3.66 → 3.10 / 4.11 | 4.57 / 5.25 → 4.45 / 7.43 |
| Cove | 3.49 / 4.63 → 4.07 / 5.14 | 5.82 / 6.43 → 5.36 / 6.00 |
| Crosswind | 4.77 / 6.47 → 4.64 / 6.16 | 6.19 / 6.79 → 6.17 / 6.76 |
| Inlet from shore | 2.83 / 3.54 → 3.02 / 3.89 | 4.37 / 5.18 → 4.05 / 5.12 |

The median planning cost rose about 0.2–0.3 ms for moving views and stayed within 0.03 ms from shore. GPU times varied. The largest revised p99 for the whole frame was 8.62 ms in the 4K inlet. These brief trials cannot establish sustained playback, power draw, quiet operation, HDR or performance on a lower-power GPU.

## Repeat

Use Python 3.11 or newer, FFmpeg and ffprobe in this directory. [Verification](verify.py) checks the digests, recomputes the three frequency bands and serial percentiles, matches the frame indices and decodes both films. For a new spectrum, use [sample.py](sample.py) with NumPy and a fresh destination. This run used Python 3.12.15 and NumPy 2.5.5. Set `PLAYER` to the verified native executable, `PACK` to its pack and `RUN` to a private working directory outside the checkout.

```sh
python3 -BS verify.py
python3 sample.py "$PLAYER" "$PACK" "$RUN/spectrum"
python3 ../../../../worlds/fjord/source/river/water_check.py "$PLAYER" "$PACK"
"$PLAYER" watch --pack "$PACK" --replay scenes/Inlet-Moving.json --at-mark
"$PLAYER" record --pack "$PACK" --replay scenes/Inlet-Shore.json --at-mark \
  --size 1920x1080 --fps 60 --frames 1 | sha256sum
"$PLAYER" bench --pack "$PACK" --size 1920x1080 --flock 2048 --seed 9801 \
  --weather changing --moment 383666 --natural --fps 60 --frames 180 \
  --warmup 45 --uncapped > "$RUN/inlet.csv"
```

For Shore add `--locked`. To time Cove or Crosswind replace `--moment 383666 --natural` with `--moment 28940 --cue cove --at 22` or `--moment 383600 --cue crosswind --at 55`. Repeat at `3840x2160`. These timing runs start steering at the benchmark frame. For the films, use `record` with the openings and offsets above, `--from-launch` at nonzero offsets, and the full shot lengths at 60 fps.

*The Fjord — Water in motion*, Murmuration contributors, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. OpenAI GPT-6.3-astra in Codex adapted the project’s lake shader, directed and measured these offline studies and cropped the two review films. The [first concepts](../../../../art/README.md) informed the light. See the [source and credits](../../FLIGHT.md#credits), [native credits](../../../../engine/README.md#credits) and [asset policy](../../../../ASSETS.md). FFmpeg 9.1 with libx264 encoded the silent BT.709 films at 60 fps. Both stack 960 × 336 unscaled crops starting at row 744, column 384 moving or 412 fixed, for frames 90–449 of the inlet. No interpolation. [Checksums](SHA256SUMS) cover the films, scenes, measurements and scripts.
