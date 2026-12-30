# One bird at 60 and 120 Hz · 29 December 2026 UTC

A small change to the **next** redraw request shortened the longest stretch of disagreement in all four pairs of short flights. With the adjustment limited to 0.52 ms, the average gap between the pictures on two virtual screens fell from **3.45 to 2.31 ms**. Both screens met the pacing target in all four revised visits. The bird still crossed at different instants on the two screens.

## Did the bird jump?

Stepping through these four reconstructions at native size, we could not pick out a distinct jump in either direction. In the enlargement the dark silhouette changes shape slightly at the join. On the return there is still a bird there when neither view holds its projected centre. We have no observation of a physical bezel or panel scanout.

Follow steering bird 1026 through the middle of the picture. These are visits 25 and 26, the first pair with the smaller adjustment. The 60 Hz screen is on the left. The camera stays fixed.

| Flight | Original | 0.52 ms limit |
| --- | --- | --- |
| Out to the right | [Film](out-baseline.mp4) · [Still](out-baseline.png) · [Times](out-baseline.csv) | [Film](out-smaller.mp4) · [Still](out-smaller.png) · [Times](out-smaller.csv) |
| Back to the left | [Film](back-baseline.mp4) · [Still](back-baseline.png) · [Times](back-baseline.csv) | [Film](back-smaller.mp4) · [Still](back-smaller.png) · [Times](back-smaller.csv) |

Each film stretches one second of flight to sixteen seconds. The top middle crop joins the pictures held at the two times reported by the compositor. The outside columns show the entire crop at each screen’s time. The lower row magnifies the central 64 × 36 pixels sixfold. Pause at eight seconds for the widest split. A player may skip a brief picture, so check the lossless still too.

| Visit and direction | Centre on | Time split | World times apart | Widest split | Frame at 8 s |
| --- | --- | ---: | ---: | ---: | ---: |
| 25 · Out | Both | 1.441478 ms | 16.645 ms | 0.881 px | 61 |
| 26 · Out | Both | 9.102631 ms | 16.594 ms | 0.879 px | 60 |
| 25 · Back | Neither | 6.129223 ms | 16.697 ms | 0.712 px | 61 |
| 26 · Back | Neither | 0.123704 ms | 16.661 ms | 0.711 px | 61 |

The outward overlap **lasted longer** with the adjustment. The return gap was shorter. In each of these four examples the split lasted just one pair of held pictures. Frame numbers start at zero. The table gives real durations before slowing.

The [film checks](film-checks.csv) cover all 487 pictures. Every MP4 timestamp and duration matched its table. At the selected frame the mean absolute difference between the BT.709 decode and the source was 1.62 to 1.69 RGB levels out of 255. Across 125 poses in visit 25 and 123 in visit 26, synchronised tiles differed from the whole canvas by at most one RGB level in the middle 128 columns.

### All the mixed-rate crossings

A split lasts while the projected centre falls on both screens or neither. Its width measures the distance between those projections. The step measures movement from the last centre on the departing screen to the first on the receiving screen. See the [individual crossings](crossings.csv) for both screen orders.

| Series and schedule | Visits | Median split out / back | Widest split out / back | Median step out / back |
| --- | ---: | ---: | ---: | ---: |
| First · Original | 8 | 1.509 / 1.345 ms | 1.435 / 1.147 px | 0.883 / 0.710 px |
| First · 2.08 ms limit | 8 | 0.377 / 3.466 ms | 0.886 / 0.711 px | 0.882 / 0.710 px |
| Second · Original | 4 | 1.683 / 4.497 ms | 0.886 / 0.712 px | 0.881 / 0.711 px |
| Second · 0.52 ms limit | 4 | 1.174 / 0.155 ms | 0.892 / 0.711 px | 0.881 / 0.711 px |

The second series has lower medians in both directions, but comparing adjacent visits, the split shortened in only one of four outward crossings and two of four returns. Timing across the full flight cannot predict the result at one wingbeat.

## How far apart were the two views?

At a 60 fps cap both screens already have the same request period. When only the 120 Hz view has its callback at the deadline, the two can keep drawing separately for many frames. The [player](../../../../engine/src/timing.rs) draws each ready view immediately. If the slower callback follows within half a period, it moves the next common request later by the delay up to a limit. A steady 2 ms offset in the regression test split all 120 redraws on the original schedule. With the 0.52 ms limit it split the first four.

Compare each limit with the original schedule in its own series. Visits 01–08 and 17–24 give eight pairs for the first limit. Visits 25–32 give four for the second. Adjacent visits use the same rates in the same positions. We varied which build ran first and which screen was on the left. The [earlier experiments](../2026-12-27-join/README.md) tried reusing a world sample or preparing two views in advance.

| Series and schedule | Same | Mean gap | p99 gap | Over 8 ms | Longest run | Both at target |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| First · Original | 66.91% | 4.28 ms | 19.09 ms | 29.52% | 3,239.81 ms | 7 of 8 |
| First · 2.08 ms limit | 76.75% | 3.63 ms | 17.52 ms | 21.37% | 173.91 ms | 2 of 8 |
| Second · Original | 73.57% | 3.45 ms | 17.32 ms | 23.34% | 847.40 ms | 2 of 4 |
| Second · 0.52 ms limit | 84.68% | 2.31 ms | 16.74 ms | 14.27% | 466.25 ms | 4 of 4 |

Match each successful `wp_presentation` event to its submitted frame and read the frame’s world time. Hold that picture until the next presentation on that panel. At every change on either panel, weight the absolute gap in world times by how long those two pictures remain visible. **Same** measures the share of this time with identical world times. The first four columns of numbers average [per-visit results](gaps.csv) equally, including the individual p99 values.

**Longest run** gives the maximum continuous time more than 8 ms apart, even through several changes of picture. The longest such run with the smaller limit lasted 466.25 ms. The longest individual presentation interval with that limit was 27.07 ms. In the second series, the number of runs lasting longer than 16 ms fell from 50 to 9. The mean gap fell in three of the four pairs. The exception had 120 Hz on the left, with a 3.16 ms gap in visit 27 against 2.60 ms in the original player’s visit 28.

## Pacing on each screen

The [panel readings](panels.csv) use the compositor’s presentation timestamps. The interval columns average each panel’s quantiles across visits. **Late** counts intervals above 1.25 times the 60 fps frame budget, about 20.83 ms. [Hitches](hitches.csv) exceed twice the budget. Each screen needs at least 99% of its own intervals within the first allowance. **Uneven** counts world steps outside half to one and a half frames.

| Series and schedule | Hz | fps | Median ms | p95 ms | p99 ms | Late | Hitches | Uneven |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| First · Original | 60 | 59.76 | 16.61 | 17.81 | 19.23 | 23 | 2 | 6 |
| First · Original | 120 | 59.96 | 16.67 | 18.45 | 19.91 | 54 | 2 | 3 |
| First · 2.08 ms | 60 | 59.29 | 16.64 | 18.34 | 21.32 | 133 | 14 | 63 |
| First · 2.08 ms | 120 | 59.54 | 16.68 | 19.26 | 22.04 | 236 | 13 | 31 |
| Second · Original | 60 | 59.49 | 16.62 | 17.91 | 20.83 | 51 | 9 | 21 |
| Second · Original | 120 | 59.81 | 16.66 | 18.57 | 21.45 | 88 | 5 | 11 |
| Second · 0.52 ms | 60 | 59.84 | 16.62 | 17.53 | 19.08 | 9 | 0 | 2 |
| Second · 0.52 ms | 120 | 59.93 | 16.67 | 18.30 | 19.73 | 23 | 0 | 0 |

The larger correction produced 369 late intervals against 77 in its control. That prompted the smaller limit. The second series had 32 late intervals out of 11,490 with the change and 139 out of 11,447 with the original. Across all 60 panel readings including controls, the world advanced by 0.99948 to 1.00008 seconds per second. All kept Full detail with zero measured discards.

The player records submissions in `windows.csv`. The compositor reports presentations in `feedback.csv`. With the smaller limit, 96.31% of measured panel presentations came from shared submissions. Even in that subset the average p99 difference between the two presentation timestamps was 8.09 ms. The table keeps the submission p99 and this skew separate from presentation intervals and visible gaps.

### Desktop load and interruptions

Only one test ran on the GPU at a time. Other desktop work continued. The system-wide CPU pressure counter (`some`) ranged from 0.13% to 6.55% across completed visits, sampled from launch through exit. It averaged 1.04% for the second series’ original and 0.30% with the smaller limit. This cannot identify the cause of a stall.

Visit 31 contributed 96 of the original’s 139 late intervals and 13 of its 14 hitches. If we leave out **both** visits 31 and 32, the mean gaps are 3.09 and 2.22 ms, with 43 and 24 late intervals. Visit 29 had no separate submissions during measurement, so the adjustment itself cannot explain its small gap on that evidence alone.

The first attempt at 31 timed out before the measurement closed, with a recorded 2.90 s presentation interval. The following attempt at 32 was interrupted after about four seconds of submissions. We repeated the full pair. The [separate archive](other-visits.tar.xz) preserves both incomplete attempts as recorded, including the truncated last line of each feedback file. Neither contributes to the tables.

### Controls

Visits 09–16 used one 60 Hz screen or two matched 60 Hz screens, two visits per layout and build. Neither layout enters the mixed-rate branch. The later refinement changes only the limit inside that branch and its tests. All twelve control panel readings met the 99% target.

| Layout | Build | Mean fps | Median ms | p95 ms | p99 ms | Late | Hitches |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Single | Original | 59.76 | 16.52 | 17.70 | 19.52 | 11 | 1 |
| Single | 2.08 ms | 59.70 | 16.61 | 17.52 | 19.42 | 11 | 2 |
| Matched | Original | 59.87 | 16.58 | 17.62 | 19.00 | 13 | 0 |
| Matched | 2.08 ms | 59.72 | 16.60 | 17.87 | 19.49 | 18 | 0 |

In a separate 15-second virtual flight with the smaller limit, we blanked each output in turn. During the 60 Hz screen’s 2.01 s gap, its neighbour presented 121 pictures. During the 120 Hz screen’s 2.01 s gap the other presented 120. Both resumed. We then changed the second output to 60 Hz and back to 120 Hz. World time increased on each of the 781 submissions per screen. See `independent` in the [separate archive](other-visits.tar.xz).

## Repeating the comparison

We used private headless Sway 1.12 on an active Linux desktop, Vulkan on a GeForce RTX 4090 with driver 620.85.02 and virtual 1920 × 1080 SDR screens at scale one. The pair sits side by side with no rotation or bezel compensation. The compositor reported zero for presentation flags and predicted refresh intervals.

1. Start with the [original player](../../../../engine/README.md#build) at `a05f9f9371e20b17ee8beaad14374e3059d73038`. Build `baseline` unchanged. Apply [the first patch](aligned.patch) with `git apply` at the repository root to build `aligned` (2.08 ms), then apply [the second patch](smaller.patch) on top to build `smaller` (0.52 ms). The [three builds](builds.csv) used Rust 1.99.1 for x86_64-unknown-linux-gnu, the locked dependencies, the [review build path mapping](../../../../engine/README.md#waterfall-review-builds) and the same pack.
2. From the trial directory, use the [crossing check](../README.md#a-steering-bird-on-the-way-back) with `--measure-only` in [visit order](panels.csv). Each visit starts a fresh compositor. Keep the same fixed camera, seed 9801, moment 383600, Clearing, 2,048 steering birds, 60 fps cap, adaptive detail, spectacles off and sound off. Allow three seconds of warmup before the measured 24 seconds. Finish each series before replaying its flights.
3. For each visit use `--replay` with the matching executable and pack. The sparse survey follows bird 1026 from the first submitted picture, even if discarded in warmup. It checks steering continuity before reconstructing the two crossings. To reproduce a film, use [motion replay](../README.md#watch-a-crossing-in-slow-motion) on that visit. For the still, run `--replay --strips` separately on a copy.
4. To check the original readings without a GPU, unpack [the numerical archive](readings.tar.xz) into an empty directory. From the trial directory run the commands below. The [table script](tables.py) checks the recorded player and pack digests, recomputes pacing and gaps from both logs, and reads the crossing measurements from the saved survey results.

```sh
study=2026-12-29-join
RUN=$(mktemp -d)
mkdir "$RUN/readings"
tar -xJf "$study/readings.tar.xz" -C "$RUN/readings"
PYTHONPATH=. python3 -BS "$study/tables.py" "$RUN/readings" "$RUN/recount"
for table in panels gaps crossings hitches
do
    cmp "$study/$table.csv" "$RUN/recount/$table.csv"
done
```

These short runs cannot establish sustained pacing. The [longer virtual trials](../2026-12-28-screens/README.md) saw stalls that shorter flights missed. Physical scanout, perception at a real bezel, HDR, power and three-screen playback remain open. Use [two adjacent physical displays](../README.md#try-the-join-on-an-existing-desktop) for a separate viewing.

*The Fjord — One bird at 60 and 120 Hz*, Murmuration contributors, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. See the [Fjord credits](../../../../engine/README.md#credits) and [asset notices](../../FLIGHT.md#credits). OpenAI GPT-6.3-astra in Codex measured the visits and reconstructed the original flight with the native renderer, NumPy and Pillow. FFmpeg 9.1 with libx264 encoded the silent 1152 × 432 variable-rate films without interpolation. [Checksums](SHA256SUMS) cover the readings, patches and review copies.
