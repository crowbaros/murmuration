# Two screens for twenty minutes · 28 December 2026 UTC

Both virtual screens kept at least 99% of their presentation intervals within budget in **all six five-minute visits**. Both missed that target in **each twenty-minute visit**. The longest wait for a new picture was a quarter of a second.

The flock crossed a pair of 1080p outputs set to 60 and 120 Hz. Both views were capped at 60 fps, so the request periods already matched. This trial used one [player](../../native/evidence/pair/2026-12-28-guide.json) throughout. The [fractional refresh comparison](../2026-12-28-sustained/README.md) tested two schedules separately.

## When did the flight hesitate?

Each row is a whole visit, in run order. The name starts with the side of the faster screen. The last two visits lasted twenty minutes. [Left](left.txt) and [right](right.txt) list each presentation hitch, the step in world time and the step that followed it. Their first row is a setup check.

| Visit | Left Hz | Right Hz | Left within | Right within | Late | Hitches | Longest interval |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| right1 | 60 | 120 | 99.97% | 99.85% | 32 | 0 | 23.82 ms |
| left1 | 120 | 60 | 99.96% | 99.98% | 10 | 0 | 22.41 ms |
| left2 | 120 | 60 | 99.95% | 99.95% | 18 | 1 | 34.05 ms |
| right2 | 60 | 120 | 99.19% | 99.36% | 259 | 20 | 82.04 ms |
| right3 | 60 | 120 | 99.96% | 99.93% | 20 | 0 | 24.85 ms |
| left3 | 120 | 60 | 99.88% | 99.96% | 29 | 0 | 22.98 ms |
| left4 | 120 | 60 | 98.62% | 98.02% | 2,383 | 360 | 250.21 ms |
| right4 | 60 | 120 | 98.37% | 98.47% | 2,240 | 311 | 191.90 ms |

At 60 fps, **late** means over 1.25 frame periods (20.83 ms) and a **hitch** exceeds two periods (33.33 ms). The [target](../../../../PERFORMANCE.md) applies separately to each screen. Counts include both screens. A single interruption can affect both. Across the short visits 368 of 215,561 intervals were late, including 21 hitches. Across the long visits 4,623 of 284,060 were late, including 671 hitches. No measured presentations were discarded.

The [minute counts](minutes.csv) show how much depends on when you look. In left4 neither screen hitched in the first seven minutes. Minutes 13 and 14 accounted for 265 of its 360 hitches. In right4 the first two minutes accounted for 209 of 311. Neither screen hitched in its last twelve minutes. Each screen’s minutes start at its first measured submission. An interval counts in the minute of the later submission. These runs cannot identify the cause of a stall.

| Visit | Screen | Presented fps | Median | p95 | p99 | Hitches | Pictures at Medium |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| left4 | Left | 59.48 | 16.67 ms | 18.67 ms | 22.47 ms | 144 | 1,043 |
| left4 | Right | 58.83 | 16.72 ms | 18.08 ms | 25.84 ms | 216 | 1,006 |
| right4 | Left | 59.06 | 16.72 ms | 17.80 ms | 24.00 ms | 146 | 2,838 |
| right4 | Right | 59.36 | 16.68 ms | 18.65 ms | 23.28 ms | 165 | 2,935 |

The other measured pictures used Full detail. [Medium](../../../../engine/src/quality.rs) changes cloud sampling and uses three quarters of each reflection dimension. The main buffer kept its full dimensions. Peak player RSS ranged from 849.30 to 864.05 MiB across the sustained visits. Player CPU use averaged 0.263 to 0.304 cores per visit.

## Did the two halves agree?

When either output presented, we measured the gap in world time between the visible pictures and weighted it by how long that pair stayed on screen. The [eight visits](visits.csv) include the duration of each visit’s longest stretch over 8 ms apart. The threshold is a way to inspect the join. The impression depends on what is moving there.

| Visit | Same time | Mean gap | p99 gap | Largest gap | Over 8 ms apart |
| --- | ---: | ---: | ---: | ---: | ---: |
| left4 | 60.82% | 4.46 ms | 16.82 ms | 150.46 ms | 31.54% |
| right4 | 59.67% | 4.60 ms | 16.72 ms | 136.58 ms | 32.53% |

In left3 the two views stayed more than 8 ms apart for 9.33 seconds, starting 235.20 seconds into the common viewing window. Pictures kept changing throughout. Across all its stretches over 8 ms apart, the longest unchanged pair lasted 21.00 ms. That visit had no hitches.

## A single bird

We followed bird 1026 for 24 seconds after three seconds of warmup in each screen order. The [60 and 120 Hz](whole.txt) and [59.94 and 119.88 Hz](fractional.txt) reports use the same crossing flight. The camera was fixed, the weather clearing and the opening 383600. These are separate flights from the sustained visits. Each row covers one crossing out and back.

| Left and right Hz | Mean world gap | Both or neither on the way out | Widest split out | Both or neither on the way back | Widest split back |
| --- | ---: | --- | ---: | --- | ---: |
| 60 and 120 | 2.740 ms | Both for 0.164 ms | 0.882 px | Neither for 0.142 ms | 0.709 px |
| 120 and 60 | 3.368 ms | Neither for 0.198 ms | 0.882 px | Both for 0.192 ms | 0.711 px |
| 59.94 and 119.88 | 3.759 ms | Both for 0.151 ms | 0.883 px | Neither for 0.139 ms | 0.711 px |
| 119.88 and 59.94 | 3.482 ms | Neither for 0.252 ms | 0.883 px | Both for 0.222 ms | 0.710 px |

The centre was briefly on both sides of the join or missing from both. The distances come from [projecting the bird](../return_crossing.py) at the two world times the compositor reported as visible. They describe the centre alone. They cannot tell us how the wings look across two physical panels. The earlier [slow-motion reconstructions](../2026-12-28-join/README.md) show how to inspect one crossing. The [paired timing study](../2026-12-28-sustained/README.md) compares two schedules at fractional refresh rates.

## Conditions

The [standalone edition](../../native/evidence/pair/2026-12-28-guide.json) ran on x86-64 Linux with a Ryzen 9 5950X, GeForce RTX 4090, Vulkan driver 620.85.02 and private headless Sway 1.12 on an active desktop. We used two adjacent 1920 × 1080 SDR outputs at scale one and the relocated [screen kit](../README.md#carry-the-checks-to-another-desktop). The refresh rates describe configured modes. We measured compositor presentation feedback. Panel scanout, a visible jump at a physical join, lower-power hardware, battery, energy use, GPU time and temperature were outside this trial.

Each sustained visit used Balanced, adaptive detail, a 60 fps cap, 2,048 steering birds, seed 9801, fixed camera, sound off and spectacles off. Each started at 165840 with a fresh private weather state. We allowed 60 seconds to warm up, measured from about 165900 and allowed three seconds after the window for feedback. Logs went to a memory filesystem during playback. The [profile comparison](profiles.txt) and [two Eco checks](two.txt) are ten-second setup runs. They use five seconds of warmup. Setup runs do not count towards the target.

## Check the numbers

Verify [SHA256SUMS](SHA256SUMS) here. With Python 3.11+ and a new private directory `$RUN`, unpack the [numerical readings](readings.tar.xz). The archive contains submissions, presentation feedback, process samples and settings for each flight. It omits weather checkpoints, runtime logs and screen names.

```sh
sha256sum --strict -c SHA256SUMS
mkdir -m 700 "$RUN/screens"
tar -xJf readings.tar.xz -C "$RUN/screens"
PYTHONPATH=.. python3 -BS summary.py "$RUN/screens" | cmp - visits.csv
PYTHONPATH=.. python3 -BS summary.py --minutes "$RUN/screens" | cmp - minutes.csv
```

The [summary script](summary.py) reads the player and pack digests from the build record. It recomputes the steady visits without launching the player. For the full reports, set `CHECK` to the absolute path of the matching kit’s `Check` launcher. Compare the original reports from this directory.

```sh
here=$PWD
cd "$RUN/screens"
"$CHECK" report --hitches --gap-ms 8 balanced right1 right2 right3 right4 | cmp - "$here/right.txt"
"$CHECK" report --hitches --gap-ms 8 balanced-reverse left1 left2 left3 left4 | cmp - "$here/left.txt"
"$CHECK" report eco-two eco/readings --hitches | cmp - "$here/two.txt"
"$CHECK" compare eco balanced --gap-ms 8 | cmp - "$here/profiles.txt"
"$CHECK" compare --crossings out60 back60 --gap-ms 8 | cmp - "$here/whole.txt"
"$CHECK" compare --crossings out back --gap-ms 8 | cmp - "$here/fractional.txt"
```

The two crossing commands run the matching native player to reconstruct the bird. To make new measurements, follow the [visit instructions](../README.md#carry-the-checks-to-another-desktop) with `--profile balanced --gpu discrete --locked --natural` and `--length five` or `--length twenty` in the order above. Declare `virtual` inside a test compositor. Give each visit its own new folder.

Measurements and comparison by OpenAI GPT-6.3-astra in Codex.
