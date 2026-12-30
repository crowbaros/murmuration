# A bird across two fractional refresh rates · 28 December 2026 UTC

A 60 fps cap gives a 59.94 Hz panel a slightly longer interval than its 119.88 Hz neighbour. The two request schedules slip by a whole frame in about 16.7 seconds. In 18 pairs of short flights the [experiment](together.patch) reduced the mean difference between the times on screen in every pair. There were more late presentations overall.

## Watch the join

Follow the climbing bank out to the right. Watch the bird in the middle come back to the left. On the way back we swapped the faster screen to the left. Each row compares the first complete, replayable pair of visits in that screen order. These are **offline reconstructions from virtual Wayland presentation times**. The camera stays fixed.

| Crossing | Reference | Shared period |
| --- | --- | --- |
| Out · 59.94 Hz on the left | [Film](out-reference.mp4) · [Still](out-reference.png) · [Times](out-reference.csv) | [Film](out-together.mp4) · [Still](out-together.png) · [Times](out-together.csv) |
| Back · 119.88 Hz on the left | [Film](back-reference.mp4) · [Still](back-reference.png) · [Times](back-reference.csv) | [Film](back-together.mp4) · [Still](back-together.png) · [Times](back-together.csv) |

Each film stretches one second of flight to sixteen seconds. The top middle picture combines the two views as held. The outside pictures draw the whole crop at each panel’s time. The lower row magnifies the central 64 × 36 pixels six times. Pause at eight seconds to inspect the widest separation of the projected centres during the crossing. A player can skip very short pictures. Use the original PNGs and timing tables for those.

In the four pictured crossings both views briefly contain the projected centre. Look at the tiny dark bird in the middle. At native size there is one silhouette in each of the four stills. Enlarge the outward crossing to see the gap between two dark tips under the body in the reference. The tips are closer in the second view. The return is harder to tell apart. Visibility on a pair of physical displays is still open.

| Visit | Direction | Total overlap | Widest split | Time at that width | Frame at 8 s |
| --- | --- | ---: | ---: | ---: | ---: |
| 1 · Reference | Out | 16.862455 ms | 1.362 px | 0.173178 ms | 60 |
| 2 · Shared | Out | 0.197253 ms | 0.890 px | 0.197253 ms | 59 |
| 7 · Reference | Back | 15.972002 ms | 0.460 px | 15.972002 ms | 60 |
| 8 · Shared | Back | 10.109024 ms | 0.582 px | 10.109024 ms | 60 |

Frame numbers start at zero. The durations above are in real time. In visit 1 the overlap spans three pictures, frames 60 through 62. In the other three it lasts one picture. The return with a shared period has a shorter overlap and a **wider** split.

## Thirty-six visits at 59.94 and 119.88 Hz

The [shared-period player](builds.csv) uses the longer period when there are two configured outputs, both visible, with budgets within 0.2% of each other. Both still need their own compositor callbacks. Neither panel can ask the renderer to run faster. The reference keeps the two periods separate.

| Schedule | Same world time | Mean gap | p99 gap | Late intervals | Hitches | Panels below 99% |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Reference | 0.12% | 8.47 ms | 23.73 ms | 196 | 38 | 3 of 36 |
| Shared period | 68.02% | 4.27 ms | 17.37 ms | 462 | 44 | 4 of 36 |

The [world time gaps](separation.csv) give each pair of pictures the weight of its time on screen. The table averages the percentages and gaps over 18 visits per schedule, nine in each screen order. The final three columns give counts across all 36 panel measurements per schedule. In 17 of 18 pairs the p99 gap also fell. Excluding the reference visit that timed out changes its mean gap to 8.49 ms.

Each [panel](panels.csv) has its own interval allowance of 1.25 times the longer of the configured refresh interval and the 60 fps frame interval. A [hitch](hitches.csv) exceeds twice that base interval. These thresholds stay fixed for comparison. Full detail held on every panel. No measured presentations were discarded.

| Schedule and panel | Mean fps | Median ms | p95 ms | p99 ms | Late | Hitches |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Reference · 59.94 | 59.04 | 16.65 | 17.58 | 24.01 | 54 | 19 |
| Reference · 119.88 | 59.26 | 16.67 | 18.38 | 25.13 | 142 | 19 |
| Shared · 59.94 | 59.47 | 16.65 | 18.17 | 20.58 | 213 | 22 |
| Shared · 119.88 | 59.82 | 16.68 | 18.71 | 20.97 | 249 | 22 |

The interval columns average each panel’s quantiles across visits. Reference visit 43 had a 1.76 s stall. Shared-period visit 55 alone accounted for 256 late intervals. On the latter, the faster screen on the left reached 91.51% within allowance and the slower one 89.52%. The shared period had fewer late frames in seven of the 18 paired visits. We cannot attribute the stalls to the renderer or to desktop load from these runs.

The world advanced between 0.99947 and 1.00020 seconds per second. The reference had 53 steps shorter than half or longer than one and a half 60 fps world frames. The experiment had 145, including 118 in visit 55. A steady average speed can hide uneven individual steps.

### Did the bird jump?

We followed steering bird 1026 from the first submission, including any picture discarded during warmup. In this part of the flight it crosses the join once each way. A split lasts as long as both screens show the centre or neither does. A step measures the distance from the last projected centre on the departing panel to the first on the other. These are different quantities.

| Schedule | [Crossings](crossings.csv) | Median split out / back | Largest separation out / back | Median step out / back |
| --- | ---: | ---: | ---: | ---: |
| Reference | 15 each way | 10.68 / 8.62 ms | 1.39 / 1.19 px | 1.26 / 0.46 px |
| Shared period | 17 each way | 0.20 / 2.90 ms | 0.89 / 0.72 px | 0.88 / 0.71 px |

Both recordings could be reconstructed in 14 pairs. The shared period reduced the duration of the split on all 14 outward crossings and 13 returns. It reduced the widest separation in only six outward crossings and eight returns. A smaller timing gap can still leave an individual wing divided.

## Twenty controls

The change leaves the periods unchanged on these layouts. The spread between builds gives some indication of the variation between visits. There were two repeats of each 60/120 order per player. Matched pairs and single screens each had two 60 Hz visits and one 59.94 Hz visit per player.

| Layout | Schedule | Mean fps | Late | Hitches | Longest | Mean world gap |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 60 and 120 | Reference | 55.57 | 57 | 21 | 6,188.75 ms | 6.50 ms |
| 60 and 120 | Shared | 59.63 | 110 | 5 | 38.50 ms | 5.74 ms |
| Matched | Reference | 59.21 | 84 | 10 | 63.11 ms | 2.11 ms |
| Matched | Shared | 59.82 | 6 | 0 | 21.84 ms | 2.13 ms |
| Single | Reference | 59.19 | 34 | 11 | 119.41 ms | — |
| Single | Shared | 59.48 | 10 | 1 | 34.59 ms | — |

In visit 22 the reference stalled on both panels. The intervals were 6,188.75 and 6,184.14 ms. For the three replayable 60/120 reference flights the median centre split was 1.05 ms outward and 5.02 ms on return. In the four test flights it was 1.53 and 1.94 ms respectively. See also the [earlier 60/120 experiments](../2026-12-27-join/README.md).

## Repeating the short flights

We used a GeForce RTX 4090, Vulkan driver 620.85.02 and private headless Sway 1.12 on an active Linux desktop. The outputs were 1920 × 1080 at scale one in SDR. The compositor returned zero refresh predictions and presentation flags. The measured windows give no physical scanout, bezel, HDR, battery or quiet-desktop power result.

1. Build [the native player](../../../../engine/README.md#build) at `8a5f45bafcecf8094a28b0e01263736ef0144b4b` with Rust 1.99.1 for x86_64-unknown-linux-gnu and the locked dependencies. For the second copy, apply only [together.patch](together.patch) with `git apply` at the same revision. The [build table](builds.csv) identifies each player, the pack and the two changed source files.
2. Use the [crossing check](../README.md#a-steering-bird-on-the-way-back) with `--measure-only` and the rates in [panel order](panels.csv). Visits 1–12 used three pairs each way. Visits 13–32 were the controls. Visits 33–56 added six pairs each way. Each visit warmed for three seconds and measured 24 with a 60 fps cap, adaptive detail, 2,048 steering birds, seed 9801, moment 383600, Clearing, no spectacles and a fixed camera.
3. [Unpack the numerical readings](readings.tar.xz) into a fresh directory. Each ordinary visit contains the submissions, feedback, measurement summary and offline crossing result. Keep a copy of the originals. Use [Compare two crossings](../README.md#compare-two-crossings) with two visits from **one** player. To render the films with the matching executable and pack, use [motion replay](../README.md#watch-a-crossing-in-slow-motion) with visits 1, 2, 7 and 8.
4. Visits 4, 6, 22, 43 and 54 skipped live steering ticks. The first affected submissions were 840, 1198, 183, 2380 and 122. These visits count towards timing. No bird position is inferred for them.

Visit 43 timed out at shutdown. Its separate `segment.json` and `partial.json` preserve the recovered interval. All 3,129 complete submission rows have matching feedback. Both streams cover the whole measurement, with 1,139 left and 1,131 right presentations in the window. The archive omits a truncated line and ten trailing callbacks after the last complete submission. The harness checked modes before launch. No missing transform or projection was filled in.

### Checking the pictures

[Film checks](film-checks.csv) include both directions for each of the four visits. All eight edits match their timing tables down to each MP4 timestamp and duration. The pictures cover exactly one second before slowing and sixteen seconds after. `anchor` gives the frame at eight seconds. `held_ns` is its real duration. `poses` counts distinct instants across **both** directions for that visit. At synchronised instants the two tiles differed from the whole canvas by at most one RGB level in the central 128 columns. At the anchor the mean absolute difference between the BT.709 decode and the source was 1.62 to 1.70 levels out of 255. `mae_native` and `mae_detail` separate the two rows.

For the [visibility check](visibility.csv) apply only [omit.patch](../2026-12-27-join/omit.patch) to the reference revision. Redraw the same poses with bird 1026 hidden after steering. Compare uncompressed RGB pixels against the original crops. Count a pixel when any channel differs by more than five levels inside a 24 × 24 square at the centre. The left and right crops each use a single time. The held crop uses both times, broken down by screen in `l_gt5` and `r_gt5`. Hiding the bird changed 7 + 5 pixels in the first outward still, 8 + 5 in the second and 4 + 4 in each return. No pixels outside the square exceeded the threshold. The offline visibility player’s SHA-256 was `e8e5cc36d16176e0d99cec55faf50e969223f29dcea268e6b44c518d598f19fc`.

*The Fjord — A bird across two fractional refresh rates*, Murmuration contributors, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. See the [Fjord credits](../../../../engine/README.md#credits) and [asset notices](../../FLIGHT.md#credits). OpenAI GPT-6.3-astra in Codex measured and reconstructed the original flights with the native player and NumPy. FFmpeg 9.1 with libx264 encoded the silent 1152 × 432 variable-rate films without interpolation. [Checksums](SHA256SUMS) cover the review copies, patch and measurements.
