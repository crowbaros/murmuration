# Coming out below the cloud · 29 December 2026 UTC

Follow [the descent](../2026-12-28-ridge/Moving.mp4) and look back at the flock [from shore](../2026-12-28-ridge/Shore.mp4). Those are offline comparisons. This study asks whether the revised sky, water and low banks play smoothly when a live camera spans two screens.

The short visits show a repeatable cost. Between **2:30 and 3:00** the earlier player had 13 late presentation intervals in six visits. The revision had **3,328**, including 24 of its 25 hitches. Each revised visit dropped to Medium and Low detail before recovering. This happened with spectacles both on and off. The twenty-minute visits also caught long interruptions elsewhere in the flight.

## Which part of the flight ran late?

We measured from world second 165900 after a minute of warmup. Both screens had a 60 fps cap. A presentation was **late** after 20.833… ms and a **hitch** after 33.333… ms. The [initial target](../../../../PERFORMANCE.md#repeatable-run) requires at least 99% of intervals within the first allowance **on each screen**. Left and right show that percentage. Counts combine the two panels. The longest interval and the CPU pressure cover the whole scored visit.

Rows are in run order. Each pair used the same settings. The first three visits of each kind lasted five minutes. Visit 4 lasted twenty minutes. **Off** leaves the birds in ordinary flight. **Scheduled** allows the spectacles.

| Player and visit | Left 60 Hz | Right 120 Hz | Late at 2:30–3:00 | Late elsewhere | Hitches | Longest ms | CPU pressure |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Before · scheduled1 | 99.86% | 99.60% | 0 | 97 | 0 | 28.43 | 0.17% |
| Revised · scheduled1 | 98.44% | 98.33% | 442 | 136 | 12 | 38.16 | 0.18% |
| Revised · off1 | 98.24% | 98.07% | 528 | 130 | 1 | 35.66 | 0.10% |
| Before · off1 | 99.79% | 99.58% | 10 | 104 | 0 | 32.44 | 0.14% |
| Before · off2 | 99.68% | 99.41% | 1 | 163 | 0 | 28.24 | 0.14% |
| Revised · off2 | 97.43% | 97.40% | 752 | 166 | 3 | 37.24 | 0.10% |
| Revised · scheduled2 | 98.03% | 97.73% | 586 | 169 | 7 | 38.19 | 0.09% |
| Before · scheduled2 | 99.88% | 99.84% | 0 | 50 | 0 | 27.49 | 0.09% |
| Before · scheduled3 | 99.91% | 99.81% | 2 | 49 | 0 | 25.50 | 0.09% |
| Revised · scheduled3 | 98.45% | 98.40% | 491 | 71 | 2 | 38.34 | 0.09% |
| Revised · off3 | 98.40% | 98.33% | 529 | 55 | 0 | 27.56 | 0.08% |
| Before · off3 | 99.92% | 99.88% | 0 | 36 | 0 | 27.12 | 0.09% |
| Before · off4 | 99.81% | 99.66% | 0 | 376 | 4 | 45.95 | 0.15% |
| Revised · off4 | 97.67% | 97.54% | 496 | 2910 | 161 | 112.99 | 1.37% |
| Revised · scheduled4 | 95.90% | 95.78% | 639 | 5211 | 333 | 134.77 | 2.87% |
| Before · scheduled4 | 96.45% | 96.49% | 994 | 3973 | 481 | 372.37 | 3.39% |

In the first six pairs, 13 of 21,588 intervals in the descent were late before the changes and 3,328 of 19,725 afterwards. Outside those thirty seconds the counts were 499 of 194,210 and 727 of 194,140. The [ten-second windows](tables/pressure.csv) never reached 0.6% CPU pressure in these twelve visits. This comparison includes several changes between builds. It cannot assign the difference to one draw or shader.

The desktop was busier during the two long scheduled flights. The worst ten seconds reached 23.81% CPU pressure in the revision and 32.94% in the earlier build. In the long revised flight with spectacles off, 154 of 161 hitches fell in windows with at least 1% CPU pressure. Only five occurred in the descent. Linux PSI **some** measures time when at least one task was waiting for the resource across the system. The counters cannot identify the task or establish what caused a particular delay. Process samples and picture times are aligned to the nominal visit, with separate clocks.

## How did the two screens move?

The table gives the number of visits that met the pacing target on both screens, the mean of per-visit world-time gaps between their visible pictures, the fraction of time showing the same world instant and the total late intervals. Each gap is weighted by the time that pair of pictures stayed visible. The two screens have independent callbacks.

| Player | Length | Both at target | Mean gap | Same time | Late | Hitches |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Before | 5 min | 6 of 6 | 2.65 ms | 79.64% | 512 | 0 |
| Revised | 5 min | 0 of 6 | 2.87 ms | 75.14% | 4,055 | 25 |
| Before | 20 min | 1 of 2 | 3.48 ms | 72.01% | 5,343 | 485 |
| Revised | 20 min | 0 of 2 | 3.98 ms | 66.40% | 9,256 | 494 |

[Visits](tables/visits.csv) and [panels](tables/panels.csv) cover 996,845 intervals with no reported discard in the measured windows. They include median, p95 and p99 intervals, detail changes and time apart. The names `original` and `current` in the files mean Before and Revised in this study. Use the [hitch list](tables/hitches.csv) to compare the advance in world time across a stall and the very next advance. [Minutes](tables/minutes.csv) and [named moments](tables/moments.csv) assign an interval to its later picture. The [scheduled](current/scheduled-hitches.txt) and [ordinary](current/off-hitches.txt) reports include startup and resource samples. Across both builds the process averaged 0.235 to 0.354 CPU cores per visit. Peak resident memory ranged from 836 to 862 MiB.

## One wing at the join

Watch bird 1026 [fly right](motion/current/cross/right.mp4) and [return left](motion/current/cross/left.mp4) from a fixed camera. At eight seconds in each film, inspect the middle picture. The outside pictures show the same strip at each screen’s time. The lower row magnifies the central 64 × 36 pixels sixfold. Step through with comma and period. The middle picture uses the actual pair of world times throughout.

These are separate 24-second live flights in clearing weather after three seconds of warmup. They use a [different opening](../return_crossing.py) at 383600 and the same 2,048 steering birds. The silent films reconstruct one second of the reported presentations at one sixteenth speed. The projected centre can fall on both halves or neither for a short time even when the separation is less than a pixel. The time below is the sum of such holds in the excerpt. The distance is the largest separation of the two projected centres during them.

| Player | Left / right Hz | Outward | Widest | Returning | Widest |
| --- | --- | ---: | ---: | ---: | ---: |
| Before | 60 / 120 | [Both 0.691 ms](motion/original/cross/right.csv) | 0.882 px | [Neither 9.293 ms](motion/original/cross/left.csv) | 0.616 px |
| Revised | 60 / 120 | [Both 8.151 ms](motion/current/cross/right.csv) | 0.748 px | [Neither 6.212 ms](motion/current/cross/left.csv) | 0.711 px |
| Before | 120 / 60 | [Neither 2.430 ms](motion/original/return/right.csv) | 0.884 px | [Both 2.906 ms](motion/original/return/left.csv) | 0.710 px |
| Revised | 120 / 60 | [Neither 9.850 ms](motion/current/return/right.csv) | 0.694 px | [Both 11.258 ms](motion/current/return/left.csv) | 0.578 px |

Across 698 replayed poses the synchronised strips differed from a single panorama by at most one RGB level. We checked all eight film clocks and decoded all eight films. Two films and the [measurements](motion/current/cross/crossing.json) for that orientation are included here. Playback can skip very brief holds. A physical join and the visibility of a split remain untested.

## Conditions

The [earlier player](../../native/evidence/pair/2026-12-28-retakes.json) and [revised player](../../native/evidence/pair/2026-12-28-shelf.json) used the same pack and [screen kit](../README.md#carry-the-checks-to-another-desktop) from `909aab6`. They ran on x86-64 Linux with a Ryzen 9 5950X, GeForce RTX 4090 and Vulkan driver 620.85.02. Each visit opened a private headless Sway 1.12 session on an active desktop. Two adjacent virtual 1920 × 1080 SDR outputs at scale one formed a 3840 × 1080 panorama. The rates describe configured modes. We measured compositor presentation feedback.

The sustained visits used Balanced, adaptive detail, the moving idle camera, seed 9801, 2,048 steering birds, a fresh weather state at 165840 and no sound or captures. The weather, authored banks and steering continue through warmup. A three-second tail allows feedback to arrive. Three ten-second setup runs per player compare [profiles](current/profile.txt) and [spectacles](current/turns.txt) separately. They do not count towards the target.

The desktop was in use. Power source was undeclared. No energy, temperature, per-pass GPU time, quiet baseline, battery, lower-power graphics, physical scanout or mixed HDR/SDR result follows from these visits. The separate [earlier Void package record](../../native/evidence/pair/2026-12-28-retakes-void.json) and [file digests](../../native/evidence/pair/2026-12-28-retakes-void.sha256) identify a companion build. These measurements used the standalone players.

## Repeat the analysis

Use Python 3.11+, FFmpeg with `-enc_time_base demux`, ffprobe and a new private directory in `RUN`. From this folder, check the [archive of earlier readings](original/readings.tar.xz) and the [archive of revised readings](current/readings.tar.xz). Each contains 52 numerical files for 13 flights. The archives omit desktop names, weather state, application logs and absolute system counters.

```sh
sha256sum --strict -c SHA256SUMS
mkdir -m 700 "$RUN/original" "$RUN/current"
for player in original current
do
  tar -xJf "$player/readings.tar.xz" -C "$RUN/$player"
done
PYTHONPATH=.. python3 -BS summary.py "$RUN" "$RUN/tables"
diff -qr tables "$RUN/tables"
PYTHONPATH=.. python3 -BS verify_motion.py "$RUN"
```

[Rebuild the tables](summary.py) from the submissions, feedback and process samples. [Check the two films](verify_motion.py) against the holds derived from the same readings. The script also checks the timing and poses for the six crossings supplied as tables. To generate all eight films again, use the [motion replay instructions](../README.md#watch-a-crossing-in-slow-motion) with the corresponding kit for each player. Save the four output folders under a new directory as `original/cross`, `original/return`, `current/cross` and `current/return`. Pass the directory to `verify_motion.py` with `--films`.

*The Fjord — Coming out below the cloud*, Murmuration contributors, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. See the [Fjord credits](../../../../engine/README.md#credits) and [asset notices](../../FLIGHT.md#credits). OpenAI GPT-6.3-astra in Codex ran the native player, replayed the poses with NumPy and encoded the two variable-rate 1152 × 432 films with FFmpeg 9.1 and libx264. The films use lossy compression and no frame interpolation. [Checksums](SHA256SUMS) cover the readings, tables, reports, films and analysis scripts.
