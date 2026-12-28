# One flock at two refresh rates · 28 December 2026 UTC

How far apart are the two halves of a flight after twenty minutes? At a 60 fps cap, a 59.94 Hz screen requests a picture every 16.683 ms. A 119.88 Hz screen can request one every 16.667 ms. Even with a common start, the requests drift apart by a frame about every 17 seconds.

We tried the [longer period on both screens](../2026-12-28-fractional/together.patch). Each still waits for its own compositor callback. The mean and p99 gap between the pictures fell in all eight pairs of visits. In the twenty-minute flights the mean fell from **8.61 to 4.50 ms**. Only one of the two longer flights with the shared period met the initial pacing target on both screens. The worst hitch of the trial also came with the shared period.

These are virtual Wayland presentations on an active desktop. For an individual bird at the join, see [the short crossing films](../2026-12-28-fractional/README.md#did-the-bird-jump). The smaller time gap there reduced the widest split on just six of fourteen outward crossings.

## How often did the pictures agree?

Each time either screen presents, take the difference in world time between the two visible pictures. Weight it by the time the pair stayed visible. **Same** is the fraction of this common viewing time at exactly the same world time. **Over 8 ms** is the fraction more than about half a frame apart. The columns give means of per-visit results, including the mean of the individual p99 values.

| Flight and schedule | Both at target | Same | Mean gap (ms) | p99 gap (ms) | Over 8 ms | Late | Hitches |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 5 min · Reference | 3 of 6 | 2.10% | 8.19 | 23.67 | 42.24% | 5462 | 1599 |
| 5 min · Shared | 4 of 6 | 63.73% | 4.20 | 17.55 | 29.67% | 1995 | 235 |
| 20 min · Reference | 0 of 2 | 1.11% | 8.61 | 24.57 | 45.10% | 7493 | 1699 |
| 20 min · Shared | 1 of 2 | 61.80% | 4.50 | 16.96 | 31.82% | 3046 | 379 |

**Late** counts all presentation intervals over 1.25 times the slower of that screen's refresh interval and the 60 fps frame interval. **Hitches** are the subset over twice this base. We keep the original allowance for each panel throughout, even during adaptive changes. Both panels must have at least 99% of their own intervals within the allowance for a visit to meet the [initial target](../../../../PERFORMANCE.md). No measured frames were discarded. The four rows cover 210,854, 214,153, 281,486 and 285,323 intervals respectively.

A split can persist through many fresh pictures. In visit 06 the gap stayed above 8 ms for 7.708 seconds, starting 253.136 seconds in. The longest unchanged pair anywhere in that visit lasted only 20.945 ms. Compare [durations of splits](holds.csv) with the [reference](reference/separation.csv) and [shared](together/separation.csv) time differences. The 8 ms threshold is a way to inspect the flight. Visibility also depends on the bird, its speed and where the screens meet.

## Each visit in order

Visits are paired in adjacent rows. Both screens were 1920 × 1080 at scale one. The other screen ran at the remaining rate. Left and right give the proportion of presentation intervals within the allowance.

| Visit and schedule | Minutes | Left Hz | Mean gap (ms) | p99 gap (ms) | Left | Right | Hitches |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 01 · Reference | 5 | 59.94 | 8.06 | 23.64 | 99.82% | 99.47% | 1 |
| 02 · Shared | 5 | 59.94 | 3.31 | 16.72 | 99.97% | 99.94% | 0 |
| 03 · Shared | 5 | 119.88 | 4.85 | 21.59 | 97.65% | 96.56% | 167 |
| 04 · Reference | 5 | 119.88 | 9.24 | 23.68 | 99.86% | 99.94% | 0 |
| 05 · Reference | 5 | 119.88 | 7.80 | 22.88 | 99.56% | 99.64% | 13 |
| 06 · Shared | 5 | 119.88 | 4.45 | 16.72 | 99.91% | 99.94% | 0 |
| 07 · Shared | 5 | 59.94 | 4.09 | 16.70 | 99.97% | 99.93% | 0 |
| 08 · Reference | 5 | 59.94 | 7.82 | 22.94 | 98.14% | 97.91% | 73 |
| 09 · Reference | 5 | 59.94 | 8.27 | 24.02 | 94.88% | 95.24% | 529 |
| 10 · Shared | 5 | 59.94 | 4.24 | 16.79 | 97.84% | 97.88% | 63 |
| 11 · Shared | 5 | 119.88 | 4.28 | 16.76 | 99.59% | 99.52% | 5 |
| 12 · Reference | 5 | 119.88 | 7.97 | 24.90 | 91.56% | 91.90% | 983 |
| 13 · Reference | 20 | 119.88 | 8.45 | 24.46 | 97.09% | 97.48% | 1080 |
| 14 · Shared | 20 | 119.88 | 4.63 | 17.17 | 98.56% | 98.03% | 341 |
| 15 · Shared | 20 | 59.94 | 4.37 | 16.74 | 99.57% | 99.55% | 38 |
| 16 · Reference | 20 | 59.94 | 8.77 | 24.68 | 97.63% | 97.15% | 619 |

Seven pairs had fewer late intervals with the shared period. The exception was visit 03 with 1,015 late intervals against 36 in visit 04. In the earlier [24-second crossings](../2026-12-28-fractional/README.md), the shared period had 462 late intervals against 196 for the reference. The desktop load varied between runs. In the [ten-second sections](sections.csv), CPU pressure reached 21.1% during a stretch of late pictures in visit 10. The counters describe the whole system and cannot identify a cause.

The largest gap in world time was 149.409 ms in visit 14. At 803.843 seconds into the measured flight, intervals of 157.750 and 154.073 ms ended at the same world time on the two screens. See individual hitches for the [reference](reference/hitches.csv) and [shared period](together/hitches.csv).

## How did each screen move?

Interval columns give means across visits at each refresh rate, except **Peak** which gives the longest interval. **Uneven** counts advances of the world clock shorter than half or longer than one and a half base intervals. Average world speed stayed between 0.99998 and 1.00004 seconds per second.

| Flight and schedule | Hz | fps | Median (ms) | p95 (ms) | p99 (ms) | Peak (ms) | Uneven |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 5 min · Reference | 59.94 | 58.33 | 16.73 | 20.38 | 25.89 | 140.49 | 2121 |
| 5 min · Reference | 119.88 | 58.82 | 16.69 | 20.90 | 26.06 | 132.23 | 1767 |
| 5 min · Shared | 59.94 | 59.33 | 16.72 | 17.85 | 21.62 | 149.70 | 611 |
| 5 min · Shared | 119.88 | 59.65 | 16.69 | 18.36 | 21.50 | 132.84 | 323 |
| 20 min · Reference | 59.94 | 58.36 | 16.73 | 18.95 | 29.07 | 138.46 | 2397 |
| 20 min · Reference | 119.88 | 58.93 | 16.69 | 19.38 | 30.14 | 143.50 | 1992 |
| 20 min · Shared | 59.94 | 59.22 | 16.72 | 17.79 | 22.29 | 157.75 | 943 |
| 20 min · Shared | 119.88 | 59.67 | 16.69 | 18.44 | 21.01 | 154.07 | 433 |

The [reference](reference/live.csv) and [shared period](together/live.csv) logs include actual detail counts. The reference reported a 30 fps target during parts of visits 09, 12 and 13. In visit 14 both views reached Low detail and sampled targets stayed at the usual cadence. [Target reports](targets.csv) cover the first frame and every sixtieth submission for each panel. No transition is inferred between samples. Compare the world steps with presentation intervals for the [reference](reference/motion.csv) and [shared period](together/motion.csv).

## Power and memory

Each visit starts with 60 seconds of GPU readings before launch. After a further 60 seconds of flight warmup, we sample once a second over the measured window. The table gives mean CPU cores used by the player, highest observed process RSS including startup, mean board power before and during playback, the difference between those means, estimated energy per visit and the hottest measured GPU sample.

| Flight and schedule | Cores | Peak MiB | Before W | Flying W | Extra W | Total Wh | Extra Wh | Peak °C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 5 min · Reference | 0.389 | 856.3 | 13.70 | 46.51 | 32.81 | 3.88 | 2.73 | 49.7 |
| 5 min · Shared | 0.293 | 864.4 | 14.54 | 41.65 | 27.11 | 3.47 | 2.26 | 49.3 |
| 20 min · Reference | 0.377 | 853.2 | 11.38 | 44.50 | 33.12 | 14.83 | 11.04 | 49.9 |
| 20 min · Shared | 0.278 | 859.2 | 11.17 | 40.64 | 29.47 | 13.55 | 9.82 | 47.8 |

Before launch the board drew between 10.64 and 30.23 W on average across individual visits. No sampled GPU thermal flag was active. The readings cover the entire board, including the desktop. See the [reference](reference/resources.csv) and [shared](together/resources.csv) samples by visit. Physical scanout, panel joins, HDR, quiet-desktop draw, lower-power devices and battery life remain unmeasured here.

## Repeating the comparison

1. Use the two [player builds and pack](../2026-12-28-fractional/builds.csv) from the [short flights](../2026-12-28-fractional/README.md#repeating-the-short-flights). The reference is `8a5f45b`. The second build is that revision with only the shared-period patch. The trial used a GeForce RTX 4090, Vulkan driver 620.85.02 and private headless Sway 1.12 in SDR. Numerical readings went to a memory filesystem.
2. From the trial directory, follow the rates, durations and order in [the plan](plan.json). Use a new destination per visit. The [runner](../inlet.py) starts each flight at 165840 with a fresh weather checkpoint, seed 9801, 2,048 steering birds, adaptive detail, fixed camera, sound off and spectacles off. Measurement starts near 165900. For the first visit use

   ```sh
   python3 inlet.py "$REFERENCE" "$PACK" "$RUN/01-reference" \
     --layout hdpair --refresh 59.94 119.88 --cap 60 --warmup 60 --seconds 300 \
     --pressure --sensors --baseline 60 --natural --locked
   ```

3. To recompute without a GPU, check [the hashes](SHA256SUMS), unpack the [reference](reference/readings.tar.xz) and [shared](together/readings.tar.xz) numerical files together and use a fresh directory for the results.

   ```sh
   study=2026-12-28-sustained
   (cd "$study" && sha256sum --strict -c SHA256SUMS)
   mkdir "$RUN/readings"
   for method in reference together
   do
     tar -xf "$study/$method/readings.tar.xz" -C "$RUN/readings"
     python3 inlet_report.py "$RUN/$method" "$RUN/readings"/??-"$method" --archive
     diff -qr "$study/$method" "$RUN/$method"
   done
   PYTHONPATH=. python3 "$study/sections.py" "$RUN/sections" "$RUN/readings"/??-*
   for table in holds sections
   do
     cmp "$study/$table.csv" "$RUN/sections/$table.csv"
   done
   ```

The reports, archives and both [section tables](sections.py) reproduced byte for byte. The numerical archives omit the runtime logs. On fresh runs, use `PYTHONPATH=. python3 "$study/targets.py" "$RUN/targets.csv" "$RUN"/??-*` with the original visit directories to [group the target reports](targets.py).

The [first attempt at visit 02](interrupted02.tar.xz) stopped before the measurement ended. It has 30,206 submissions, 30,092 complete feedback rows and two trailing bytes, 60 readings before launch, 253 during flight, an empty process file and no summary. It is separate from all results above. The table uses the complete replacement visit.
