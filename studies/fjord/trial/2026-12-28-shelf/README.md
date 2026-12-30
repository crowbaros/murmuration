# Cloud at reduced detail · 28 December 2026 UTC

[Fly across the pass](Moving.mp4) or [watch from shore](Shore.mp4). The upper picture is the earlier Low setting. The lower picture is Low with the revised sampling. Both use the [new wind and cloud](../2026-12-28-ridge/README.md#the-high-cloud). The change here is subtle. For the comparison with the original horizontal waves, use the [earlier study](../2026-12-28-ridge/Moving.mp4).

At Low, the player reduces the distant terrain to 80% in each direction. The cloud in the valley uses its own grid. Scaling the terrain could take the height across a rounding boundary, so the player drew **more** cloud when trying to save time. The [new limit](../../../../engine/src/frame.rs) keeps that grid within the dimensions used at Full. Moving between detail levels now preserves the sample locations in the two affected views below.

| Output | Full or Medium cloud | Earlier Low | Revised Low |
| --- | --- | --- | --- |
| 1920 × 1080 | 1920 × 1080 | 1536 × 864 | 1536 × 864 |
| 1920 × 1200 | 960 × 600 | 1536 × 960 | 960 × 600 |
| 2560 × 1440 | 1280 × 720 | 1024 × 576 | 1024 × 576 |
| 3840 × 2160 | 1280 × 720 | 1536 × 864 | 1280 × 720 |

## How close does Low stay to Full?

The [picture table](pictures.csv) compares complete RGBA frames at 0, 20, 39, 57, 97, 109, 150 and 304 seconds. All 128 Full and Medium pictures matched byte for byte across builds, as did all 32 Low pictures at 1080p and 1440p. The moving flight begins below the cloud and the fixed view opens above it. Only Low at 1200p and 2160p changed, in 30 of 32 pictures. The [Void player](void.csv) matched the revised player in all 192 cases on the same host.

The [motion check](motion.csv) compares a patch of uninterrupted cloud in 60 consecutive frames, starting at 97 seconds and advancing at 60 fps. For each frame we subtracted Full from Low in 8-bit BT.709 luma levels before encoding. Error is the root mean square of the difference. Change measures how that difference evolved from one frame to the next. The table averages 60 errors and 59 changes per view. This comparison measures agreement with the Full renderer. It cannot establish how closely either version resembles natural cloud.

| Camera | Error, earlier → revised | Change, earlier → revised |
| --- | ---: | ---: |
| 1200p moving | 0.489 → 0.041 | 0.419 → 0.055 |
| 1200p fixed | 0.463 → 0.036 | 0.181 → 0.026 |
| 2160p moving | 0.461 → 0.032 | 0.413 → 0.044 |
| 2160p fixed | 0.438 → 0.027 | 0.181 → 0.019 |

All 240 frames came closer to Full. Average contrast stayed within 0.001 levels of Full in each revised view. The [sampling script](clouds.py) uses the rectangles from the [cloud regression check](../../../../worlds/fjord/source/river/stratus_check.py), scaled independently along the two axes. These are separate runs at fixed detail. They do not measure automatic switching during a live visit.

The [join check](panels.csv) compares 64 strips from the revised Low player. We split 1920 × 1200 at column 817 and 3840 × 2160 at 1839. We also drew both joins of a 11520 × 2160 panorama with three equal panels. The largest RGB channel difference from the whole frame in the central 16 columns was one level. The largest mean of per-pixel maxima in those columns was 0.0024 levels. These are rendered joins.

## Time per frame

The [Vulkan benchmark](timing.csv.xz) used a GeForce RTX 4090 with driver 620.85.02, four foreground samples, one view and 2,048 steering birds. Each of 14 conditions ran twice per player, in opposite order, with 45 warmup frames and 180 measured frames per run. We pooled each pair of runs and used the observation at index `floor((n − 1) p)`. The serial work time includes the wait for GPU completion. The flight advances by 1/60 s each frame with no cap or presentation.

| Low, moving unless marked | 1200p p50 / p95 ms, earlier → revised | 2160p p50 / p95 ms, earlier → revised |
| --- | ---: | ---: |
| Climb at 20 s | 5.00 / 5.64 → 3.98 / 4.77 | 5.81 / 6.17 → 5.21 / 5.50 |
| Inside at 39 s | 5.41 / 7.37 → 5.37 / 6.85 | 5.94 / 6.16 → 5.60 / 5.86 |
| Pass at 96 s | 5.16 / 5.96 → 5.29 / 5.97 | 5.00 / 5.38 → 4.86 / 5.50 |
| Fixed at 96 s | 3.86 / 4.26 → 3.78 / 4.36 | 3.95 / 6.28 → 4.42 / 5.73 |
| Descent at 304 s | 6.16 / 6.39 → 4.72 / 4.94 | 7.08 / 7.38 → 6.48 / 6.66 |

Median time was lower in eight of the ten affected views. The moving 1200p pass and the 4K fixed view were slower. The worst revised p99 was 8.38 ms inside the cloud at 1200p. Even the four control views with identical pictures varied by −0.75 to +0.51 ms at the median. The trials do not establish a sustained frame rate or power saving. Physical displays, battery, lower-power GPUs, HDR and quiet-desktop conditions remain untested here.

## Repeat

Use the [earlier](../../native/evidence/pair/2026-12-28-harbour.json) and [revised](../../native/evidence/pair/2026-12-28-shelf.json) players, their shared pack and a private folder outside Git. Both players use changing weather with seed 9801 and The Divide at 990. The pictures omit the extra steering flock. The [Void record](../../native/evidence/pair/2026-12-28-shelf-void.json) and [file list](../../native/evidence/pair/2026-12-28-shelf-void.sha256) identify the second build. Both copies of the Void archive matched byte for byte. Playback used the host drivers.

The [verifier](verify.py) needs Python 3.11+ and ffprobe. The other two scripts use NumPy for the raw picture comparisons. Run these commands in this directory with fresh output paths.

```sh
python3 -BS verify.py
python3 clouds.py "$EARLIER" "$PLAYER" "$PACK" "$RUN/pictures"
python3 panels.py "$PLAYER" "$PACK" "$RUN/panels.csv"
"$PLAYER" bench --pack "$PACK" --size 1920x1200 --detail low --flock 2048 \
  --seed 9801 --weather changing --moment 990 --cue divide --at 20 \
  --fps 60 --warmup 45 --frames 180 --uncapped > "$RUN/climb.csv"
```

Repeat with the listed offsets, both resolutions and `--locked` for fixed. For the pass controls use Low at 1920 × 1080 and 2560 × 1440 and Full and Medium at 3840 × 2160. Use `clouds.py` with the Void build as `$PLAYER` to compare the other executable. See also the [frame planning test](../../../../engine/src/quality.rs) for odd dimensions and a three-panel canvas.

*The Fjord — Cloud at reduced detail*, Murmuration contributors, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. OpenAI GPT-6.3-astra in Codex adapted the frame planner and prepared these offline studies using the project’s [Fjord source](../../FLIGHT.md#credits) and [art direction](../../../../ART_DIRECTION.md). See the [native credits](../../../../engine/README.md#credits) and [rights policy](../../../../ASSETS.md). The two silent BT.709 films use FFmpeg 9.1 with libx264, 240 frames each at 60 fps, from 95 to 99 seconds. Each half is an unscaled 1152 × 384 crop of a 4K frame at (786, 1330) moving or (332, 1752) fixed, counted from the upper left. Compression can obscure differences this small. [Checksums](SHA256SUMS) cover the measurements, scripts and films.
