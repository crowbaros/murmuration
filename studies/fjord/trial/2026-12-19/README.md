# The travelling turn · 19 December 2026 UTC

The [short films](../../native/evidence/flight/2026-12-19-return/README.md) show how the flock moves. Here the [native player](../../../../engine/README.md#a-steering-flock) drew straight to private Wayland outputs with no recording or screenshot requests. The question was whether it could keep that flight continuous through twenty minutes of the Fjord.

**Keep 2,048 steering birds as the provisional Balanced default.** On a virtual 4K output with an RTX 4090, all five twenty-minute visits of the revised player met the interval target at full detail. Later five-minute visits missed it even at the lower counts. On mixed displays the faster panel could show uneven motion despite a good average frame rate. These [limits](#conditions-and-limits) matter when choosing a setting.

## Two evenings

Each [build](#builds-and-readings) made one scheduled visit and one natural visit with spectacles disabled. Higher crest is the earlier build with the faster birds flying above the bank. Revised adds the closer turn, jointed wings, changes to The Great Crow and the camera, and an updated single-window schedule. The same seed, clock, weather setup and 2,048 steering birds served both builds. The camera could move. Each visit warmed for 60 seconds and measured the next 1,200 seconds on one 3840 × 2160 virtual SDR output at 60 Hz and scale 1. The player requested 60 fps with adaptive detail.

| Visit | Shown | Discarded | fps | Median ms | p95 ms | p99 ms | Max ms | Within 1.25× | Hitches |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Higher crest · scheduled | 70,604 | 0 | 58.837 | 16.897 | 18.107 | 19.779 | 29.060 | 99.598% | 0 |
| Higher crest · natural | 70,865 | 0 | 59.054 | 16.883 | 17.707 | 19.635 | 33.000 | 99.817% | 0 |
| Revised · scheduled | 70,793 | 0 | 58.995 | 16.906 | 17.453 | 19.513 | 26.650 | 99.994% | 0 |
| Revised · natural | 70,827 | 0 | 59.023 | 16.895 | 17.254 | 19.492 | 26.886 | 99.993% | 0 |

The intervals above come from Wayland presentation feedback. The [trial target](../../../../PERFORMANCE.md#repeatable-run) is 99% within 1.25 times the selected frame budget, or 20.833 ms at 60 fps. The live tables include counts above one budget and above 1.25 budgets. The hitch tables identify individual intervals above two budgets, with the world time and number of active paths. The application’s own submission intervals are a separate clock.

Both builds met the presentation target in these visits. The revised player kept full detail throughout. Of its 70,792 scheduled intervals, four exceeded 20.833 ms. Of its 70,826 natural intervals, five did. The median was slightly longer than one refresh, giving about 59 fps even with every submitted picture presented.

The test process was interrupted during one scheduled visit and the first Eco repeat, after about 13 minutes and five minutes of playback respectively. Each of those visits was restarted with a fresh ambient reading and weather state. The tables use complete visits only.

## Motion between pictures

Two pictures can arrive on time and still show a lurch if the birds travel much farther in one interval than in the next. The [motion table](../README.md#how-much-the-flock-moves-between-pictures) compares the world time advanced between successive presented pictures with the elapsed presentation time. A discarded frame contributes no new picture. The difference is absolute.

| Visit | World p99 ms | Within 1.25× | Difference p95 ms | Difference p99 ms | Largest difference ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Higher crest · scheduled | 24.841 | 98.011% | 1.943 | 6.024 | 12.573 |
| Higher crest · natural | 24.769 | 98.397% | 1.816 | 6.677 | 16.310 |
| Revised · scheduled | 19.498 | 99.992% | 1.336 | 2.769 | 10.014 |
| Revised · natural | 19.492 | 99.993% | 0.988 | 2.729 | 10.221 |

At the higher crest, roughly one in fifty scheduled steps exceeded 20.833 ms even though few presentations were that late. The [single-window schedule](../../../../engine/src/timing.rs) now carries a deadline forward, allowing a late callback to recover up to a quarter of an interval. Six scheduled steps and five natural steps exceeded the threshold on the revised build. The 99th percentile of the absolute difference fell below 2.8 ms in both visits. The builds also differ in flight, wings and camera, and each visit had its own desktop load.

## Twenty minutes at each flock size

The revised player ran the same natural visit at each [Studio count](../../../../studio/README.md). The first column gives the number of steering birds and the requested fps. The 2,048-bird row is the revised natural visit above. The 1,024-bird run uses the provisional desktop Eco count and 30 fps cap. Its budget is 33.33 ms and its 1.25× threshold is 41.67 ms.

| Visit | Shown | Discarded | fps | Median ms | p95 ms | p99 ms | Max ms | Within 1.25× | Hitches |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1,024 at 30 | 36,000 | 0 | 30.000 | 33.321 | 35.522 | 36.747 | 53.991 | 99.969% | 0 |
| 2,048 at 60 | 70,827 | 0 | 59.023 | 16.895 | 17.254 | 19.492 | 26.886 | 99.993% | 0 |
| 4,096 at 60 | 70,796 | 0 | 58.996 | 16.901 | 17.263 | 19.457 | 27.580 | 99.977% | 0 |
| 8,192 at 60 | 70,848 | 0 | 59.041 | 16.895 | 17.366 | 19.484 | 33.065 | 99.960% | 0 |

All four counts stayed at full detail with no discarded frames or intervals longer than two budgets. At 8,192 birds the longest interval was 33.06 ms, close to that limit. The 2,048-bird count remains the Balanced default. The larger flocks can keep pace here, but increasing the count from 2,048 to 8,192 raised mean process CPU use from 0.208 to 0.663 cores.

## Five-minute repeats

Each setting had three more natural visits with the same one-minute warmup. The last number in the first column is the run number. The order varied across the three rounds.

| Visit | Shown | Discarded | fps | Median ms | p95 ms | p99 ms | Max ms | Within 1.25× | Hitches |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1,024 at 30 · 1 | 9,000 | 0 | 30.000 | 33.328 | 35.352 | 36.632 | 43.513 | 99.967% | 0 |
| 1,024 at 30 · 2 | 9,000 | 0 | 30.000 | 33.316 | 35.463 | 36.662 | 43.054 | 99.967% | 0 |
| 1,024 at 30 · 3 | 9,000 | 0 | 30.001 | 33.318 | 35.912 | 39.665 | 47.921 | 99.867% | 0 |
| 2,048 at 60 · 1 | 17,715 | 0 | 59.051 | 16.892 | 17.256 | 19.485 | 20.222 | 100.000% | 0 |
| 2,048 at 60 · 2 | 17,685 | 0 | 58.950 | 16.912 | 17.292 | 19.512 | 22.364 | 99.989% | 0 |
| 2,048 at 60 · 3 | 17,883 | 0 | 59.611 | 16.687 | 17.373 | 19.618 | 26.269 | 99.955% | 0 |
| 4,096 at 60 · 1 | 17,711 | 0 | 59.037 | 16.899 | 17.260 | 19.520 | 22.056 | 99.994% | 0 |
| 4,096 at 60 · 2 | 17,717 | 0 | 59.057 | 16.916 | 17.285 | 19.387 | 20.570 | 100.000% | 0 |
| 4,096 at 60 · 3 | 17,208 | 0 | 57.361 | 16.803 | 20.680 | 27.099 | 129.247 | 95.194% | 46 |
| 8,192 at 60 · 1 | 17,736 | 0 | 59.118 | 16.912 | 17.287 | 19.402 | 21.061 | 99.989% | 0 |
| 8,192 at 60 · 2 | 17,408 | 0 | 58.027 | 16.918 | 18.596 | 28.762 | 53.301 | 98.236% | 92 |
| 8,192 at 60 · 3 | 17,482 | 0 | 58.273 | 16.689 | 19.336 | 29.320 | 57.670 | 97.552% | 107 |

All three 1,024-bird and 2,048-bird repeats cleared the target at full detail. One 4,096-bird repeat and two 8,192-bird repeats fell short. All three are in the [hitch log](final/hitches.csv). The longest interval among these twelve repeats was 129.25 ms in the third 4,096-bird repeat. That visit stayed at full detail.

In the second 8,192-bird repeat, 64 of the 92 intervals over two budgets fell between 01:14 and 01:22 of the measured visit. The GPU clock sampled at 420 MHz at 01:17. At the same second it read 840 MHz in the first repeat and 945 MHz in the long visit. The player stepped from full to medium detail at 01:18, to low at 01:21, back to medium at 01:31 and to full at 01:39. In the third repeat the corresponding changes came at 02:01, 02:05, 02:16 and 02:24. Both kept the 60 fps cap.

The visits had different ambient loads. For example, the ambient board readings averaged 17.97, 17.90 and 30.47 W before the three 8,192-bird repeats. The timing and sensor logs cannot tell us how much of any one delay came from the player, other desktop activity or the compositor.

## Keeping the larger flocks at 30 fps

Studio lets someone keep their flock count and choose Eco to change the cap. After the missed repeats, the player ran three more five-minute visits per larger count at 30 fps with two 60 fps checks interleaved. The series ended with a fresh visit at each provisional desktop setting. The rows follow the order of the tests. The camera, itinerary, warmup and power sampling match the earlier repeats.

| Visit | Shown | Discarded | fps | Median ms | p95 ms | p99 ms | Max ms | Within 1.25× | Hitches |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 8,192 at 30 · 1 | 8,989 | 0 | 29.963 | 33.322 | 36.296 | 40.563 | 59.081 | 99.255% | 0 |
| 4,096 at 30 · 1 | 8,994 | 0 | 29.979 | 33.339 | 36.027 | 39.923 | 143.943 | 99.288% | 3 |
| 8,192 at 60 · check | 17,153 | 0 | 57.182 | 16.704 | 19.691 | 36.620 | 168.909 | 96.385% | 230 |
| 4,096 at 30 · 2 | 8,707 | 0 | 29.024 | 33.355 | 42.267 | 70.892 | 282.835 | 94.613% | 100 |
| 8,192 at 30 · 2 | 8,327 | 0 | 27.756 | 33.384 | 43.085 | 118.421 | 486.841 | 94.439% | 172 |
| 4,096 at 60 · check | 17,426 | 0 | 58.085 | 16.837 | 19.192 | 23.952 | 206.545 | 98.382% | 60 |
| 8,192 at 30 · 3 | 8,997 | 0 | 29.990 | 33.329 | 36.348 | 39.896 | 73.016 | 99.489% | 1 |
| 4,096 at 30 · 3 | 8,991 | 0 | 29.970 | 33.348 | 36.542 | 40.983 | 91.500 | 99.144% | 3 |
| 2,048 at 60 · check | 17,603 | 0 | 58.674 | 16.753 | 18.723 | 20.966 | 531.958 | 98.972% | 19 |
| 1,024 at 30 · check | 8,983 | 0 | 29.943 | 33.348 | 37.846 | 44.973 | 139.175 | 98.185% | 14 |

Each large flock met the target twice in three tries at 30 fps. The second run at each count fell short, as did both interleaved checks at 60 fps. All four of those visits used all three detail levels. The second 8,192-bird visit at 30 fps fell to 27.76 fps, with a longest interval of 486.84 ms.

The later checks at 2,048 and 1,024 also missed the threshold, both at full detail. The longest pause across the trials was 531.96 ms at 2,048 birds, 268 seconds into this last Balanced check. Before it, ambient board power averaged 39.79 W, compared with 17.07 W before the twenty-minute natural visit. Changing the cap alone did not reliably prevent stalls. The repeats support keeping the larger flocks optional and testing under a controlled desktop load before choosing a supported limit.

### Steering after a stall

During the longest pause, the world advanced 515.64 ms between pictures 19,260 and 19,261. That crossed 31 steering ticks. The [live bank](../../../../engine/src/live.rs) took eight steps and skipped 23, so the birds continued from their last positions without making up the whole absence. Each of the next two pictures took one steering step.

The four twenty-minute natural visits skipped no steering ticks. Five shorter visits reached the catch-up limit and dropped one or more ticks. These counts cover the measured intervals only.

| Visit in the archive | Pictures that skipped ticks | Ticks skipped | Most skipped at once |
| --- | ---: | ---: | ---: |
| `balanced60` | 1 | 23 | 23 |
| `medium60` | 3 | 8 | 4 |
| `dense60` | 1 | 2 | 2 |
| `medium30-2` | 15 | 62 | 9 |
| `dense30-2` | 65 | 346 | 21 |

To reproduce this count, use the single-output natural visits in the revised [archive](final/readings.tar.xz). In each `windows.csv`, subtract the first `world_s` from every timestamp, including the warmup. Multiply by 60 and round down, allowing 0.00001 of a tick for rounding at the boundary. For successive rows the excess over eight whole ticks is the number skipped, with a minimum of zero. Use the same [measurement window](../windows.py) as the presentation report.

The reconstructed tick counts matched all 10,378 player counter readings across the 26 visits, including warmup. The archive retains the last reported tick for each visit. The calculation excludes multiple outputs, which can share an update, and scheduled visits, where The Stillness has its own time curve.

## Across two screens

Each pair ran natural flight with 2,048 steering birds, 15 seconds of warmup and one measured minute. The first pair used two scale-1 UHD outputs at 60 Hz. The mixed desk combined 1920 × 1080 at 60 Hz and scale 1 with 1440 × 900 at 75 Hz and scale 1.25. The 2:1 desk raised the right output to 120 Hz. The mixed desks each ran with a 60 fps cap, then with a 120 fps cap that let each output use its own rate. The last check followed the larger-flock repeats at 30 fps.

| Visit | Shown | Discarded | fps | Median ms | p95 ms | p99 ms | Max ms | Within 1.25× | Hitches |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| UHD left | 3,600 | 0 | 59.998 | 16.614 | 17.239 | 17.959 | 23.034 | 99.917% | 0 |
| UHD right | 3,600 | 0 | 59.997 | 16.617 | 17.250 | 18.110 | 22.841 | 99.917% | 0 |
| Mixed left | 3,597 | 0 | 59.962 | 16.578 | 17.565 | 18.564 | 22.180 | 99.972% | 0 |
| Mixed right | 3,585 | 0 | 59.743 | 13.403 | 29.558 | 32.129 | 36.332 | 78.711% | 7 |
| Mixed at own rates left | 3,592 | 0 | 59.848 | 16.553 | 17.783 | 18.845 | 24.252 | 99.889% | 0 |
| Mixed at own rates right | 4,450 | 0 | 74.155 | 13.261 | 14.526 | 15.964 | 27.549 | 99.753% | 3 |
| Mixed at 2:1 left | 3,592 | 0 | 59.878 | 16.538 | 17.642 | 18.982 | 44.096 | 99.777% | 2 |
| Mixed at 2:1 right | 3,595 | 0 | 59.912 | 16.760 | 25.708 | 27.155 | 45.569 | 62.604% | 5 |
| 2:1 at own rates left | 3,549 | 0 | 59.158 | 16.632 | 18.502 | 20.505 | 31.776 | 99.324% | 0 |
| 2:1 at own rates right | 6,333 | 0 | 105.596 | 8.544 | 15.375 | 19.836 | 28.374 | 85.076% | 275 |

Both UHD panels met the interval target. They presented 3,583 shared submissions with a p95 time difference of 0.29 ms. The [moving bird survey](../../native/evidence/flight/2026-12-19-return/README.md#following-a-crow) checks that the same flock continues across the join at a common time.

At a 60 fps cap, the right panel of the 60/75 Hz desk averaged 59.74 fps but only 78.71% of intervals met the target. At its own 75 Hz target, 99.75% did. The number of shared submissions fell from 2,431 to 685. Their p95 presentation difference fell from 13.18 ms to 5.56 ms. That statistic covers only pictures submitted together. It cannot tell us the alignment at every crossing.

On the 2:1 desk, the right output averaged 59.91 fps under the 60 fps cap but met the target in only 62.60% of intervals. Raising the cap yielded 105.60 fps there, with 85.08% of intervals within 1.25 times the shorter 120 Hz budget. That visit spent most of the time at low detail on both panels. The virtual outputs cannot establish how the join would look on a physical desk.

## Desktop load

These are the twenty-minute visits. The [resource table](final/resources.csv) also covers the shorter visits. The two-screen tests did not sample power or temperature.

| Visit | CPU cores | Peak MiB | Idle W | Mean W | Extra W | Extra Wh | Peak °C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Higher crest · scheduled | 0.225 | 711.4 | 20.52 | 52.85 | 32.34 | 10.78 | 52.21 |
| Higher crest · natural | 0.195 | 721.0 | 17.88 | 51.32 | 33.44 | 11.15 | 53.73 |
| Revised · scheduled | 0.204 | 724.0 | 17.41 | 54.03 | 36.62 | 12.21 | 54.62 |
| 1,024 at 30 | 0.099 | 723.0 | 17.49 | 31.16 | 13.67 | 4.56 | 47.93 |
| 2,048 at 60 | 0.208 | 723.3 | 17.07 | 51.67 | 34.60 | 11.53 | 53.62 |
| 4,096 at 60 | 0.360 | 723.3 | 17.05 | 52.39 | 35.34 | 11.78 | 51.70 |
| 8,192 at 60 | 0.663 | 717.7 | 18.26 | 53.87 | 35.61 | 11.87 | 55.47 |

The revised natural visit at 2,048 birds used an estimated 11.53 Wh above ambient over twenty minutes. The 1,024-bird visit at 30 fps used 4.56 Wh. No software or hardware thermal flag was active in the 27 revised visits with sensor readings. The highest sampled GPU temperature was 61.07 °C, including the shorter checks. The largest observed process high-water mark was 761.20 MiB.

The desktop was in use. In the final 1,024-bird check, the ambient mean reached 51.81 W, close to the active mean of 52.92 W. Treat this difference with particular care. It cannot isolate the player’s contribution.

## Rendering without a frame cap

Each build also ran [twelve offscreen shots](../uncapped.py) with a 60 Hz world clock and no compositor. Each shot warmed for 120 frames before measuring 720 frames at full 3840 × 2160. Five start on the same fair-weather crossing with zero through 8,192 steering birds. The remaining seven have 2,048 and include the three principal spectacles, the Witness, The Gathering, The Stillness and the opening of the ordinary visit. The path count includes the authored flight and omits the steering bank during its hold out of sight.

| Shot | Higher crest fps | Revised fps | CPU p95 ms | GPU p95 ms | Work p99 ms | Work above budget |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 steering | 354.8 | 357.0 | 1.38 | 1.72 | 3.28 | 0 |
| 1,024 steering | 280.3 | 278.3 | 2.15 | 1.76 | 4.28 | 0 |
| 2,048 steering | 258.5 | 256.6 | 2.43 | 1.82 | 4.54 | 0 |
| 4,096 steering | 233.3 | 236.7 | 2.88 | 1.78 | 4.92 | 0 |
| 8,192 steering | 194.6 | 204.1 | 3.49 | 1.99 | 5.77 | 0 |
| The Great Crow | 251.2 | 249.2 | 2.20 | 2.18 | 4.71 | 0 |
| The Eclipse | 303.3 | 298.1 | 2.09 | 1.64 | 3.94 | 0 |
| The Passage | 146.7 | 153.9 | 4.78 | 2.87 | 8.10 | 0 |
| Witness | 214.5 | 223.4 | 2.60 | 2.45 | 5.63 | 0 |
| The Gathering | 235.6 | 233.5 | 2.51 | 2.16 | 4.91 | 0 |
| The Stillness | 158.1 | 163.6 | 4.76 | 2.71 | 8.42 | 0 |
| Opening | 231.8 | 271.6 | 2.61 | 1.49 | 4.46 | 0 |

The last four columns give the revised flight’s timings and count frames taking more than 16.67 ms of work. CPU time here sums planning and submission. The GPU column uses Vulkan timestamp queries. The work column includes waiting for completion. Those figures overlap. Offscreen throughput cannot predict when a compositor or a physical panel will show a frame.

All 8,640 measured frames of the revised flight finished within a 60 Hz work budget. For the fair-weather crossing, increasing the steering bank from 2,048 to 8,192 took the 99th percentile of work from 4.54 ms to 5.77 ms. The Passage was the slowest of the twelve shots by average throughput.

The [separate CPU survey](final/ticks.csv) runs the rising flock without rendering. The middle of three run medians was 0.5679, 0.7454, 0.9922 and 1.2292 ms per tick in order of increasing count. The longest of all 21,600 ticks took 4.3887 ms. The steering example had SHA-256 `98579782512725d3aca0eb7543c0434790658b0c71a9eff10d0d7ac812b67240`.

## Conditions and limits

Both release builds used Rust 1.99.1 on Linux, a Ryzen 9 5950X, an RTX 4090 with driver 620.85.02, Vulkan and private headless outputs under Sway 1.12. The desktop remained active. The live clock reaches inlet moment 165900 after warmup. Each fresh weather state starts with seed 9801. In the offline [framing survey](../../native/evidence/flight/2026-12-19-return/README.md#twenty-minutes) the birds start at that moment without a minute of prior steering or a persistent weather front.

For each power reading the harness sampled GPU board draw with `nvidia-smi` once per second, starting with a separate 60-second ambient baseline. Incremental watts subtract that baseline from the mean measured draw. Energy uses the measured duration. The readings include other desktop GPU use and exclude the panel and the rest of the computer. Peak resident memory comes from the process high-water mark. First submission time and decode and preparation times are reported separately. File and driver caches may have been warm.

The [18 December visits](../2026-12-18/README.md) included private event captures and used a different player. They remain a separate record. These measurements cannot establish a quiet-desktop power budget, integrated GPU performance, an AC versus battery comparison, physical scanout, a mixed HDR/SDR join or visual acceptance.

### With steering switched off

To check the authored flight, both players recorded 49 frames at 4 fps in each of four views at 1280 × 720, with seed 9801 and no steering flock. The clearing at moment 383600 with spectacles disabled matched exactly. Across The Passage, The Great Crow and The Eclipse, 357 of 135,475,200 pixels changed. The largest channel difference at 356 of those pixels was one level in eight bits. At the remaining pixel it was two levels.

For each build use `record --size 1280x720 --fps 4 --frames 49 --seed 9801` with the same pack. Compare the RGBA bytes before encoding. Add `--moment 383600 --weather clearing --natural` for the crossing. For the three directed shots use `--at 3.6` with `--cue passage --moment 691`, `--cue great --moment 691` and `--cue eclipse --moment 7632` respectively. Within the revised build the [steering check](../../../../engine/tests/steering.py) separately compares the formed figures with the steering birds enabled and disabled.

## Builds and readings

| Build | Native source | Player SHA-256 |
| --- | --- | --- |
| Higher crest | `41f4a1a862eade1ccfde26957b7aea67d57e688d` | `3db7bb91fdc57a799a096ecdee51019d2c797144f9aa55f786c4439d3188af33` |
| Revised flight | `4e1c1ced9f7de98d0e10b002d2085f85c512270c` | `95f0e00f603f8062bdbd605e902fd87d53dd65ff7d160587c0b37ef1247e7a3e` |

Both used the [same pack](../../native/evidence/pair/2026-12-18.json) with SHA-256 `7599397113be1b607d7bc65ad6c6a8a8d1b264339f8786ba1550249b9cecde9a`.

| Reading | Higher crest | Revised flight |
| --- | --- | --- |
| Presentation intervals | [Live](baseline/live.csv) | [Live](final/live.csv) |
| World time between pictures | [Motion](baseline/motion.csv) | [Motion](final/motion.csv) |
| Individual hitches | [Hitches](baseline/hitches.csv) | [Hitches](final/hitches.csv) |
| CPU, memory, thermals and board draw | [Resources](baseline/resources.csv) | [Resources](final/resources.csv) |
| Visit settings and samples | [Archive](baseline/readings.tar.xz) | [Archive](final/readings.tar.xz) |
| Offscreen work | [Uncapped](baseline/uncapped.csv) | [Uncapped](final/uncapped.csv) |
| Individual offscreen frames | [Samples](baseline/frames.csv.xz) | [Samples](final/frames.csv.xz) |
| Steering on the CPU | [Ticks](../../native/evidence/steering/2026-12-19/flight/ticks.csv) | [Ticks](final/ticks.csv) |
| Individual CPU ticks | [Durations](../../native/evidence/steering/2026-12-19/flight/durations.csv) | [Durations](final/durations.csv) |
| SHA-256 digests | [Files](baseline/SHA256SUMS) | [Files](final/SHA256SUMS) |

## Repeat

Use the [trial setup](../README.md#prepare) with a fresh output directory per build. Run from the trial directory. Use the matching `PLAYER` and `PACK`, leave the desktop settings unchanged and run each measurement on its own. Use the [CPU instructions](../../native/evidence/steering/2026-12-19/README.md#repeat) for the tick tables.

```bash
mkdir -p "$RUN/visits"
python3 uncapped.py "$RUN/raw" "$RUN/work" --capture "$PLAYER" "$PACK"
measure_flight() {
  local name=$1
  shift
  python3 inlet.py "$PLAYER" "$PACK" "$RUN/visits/$name" --moment 165900 "$@"
}
single=(--layout uhd --warmup 60 --sensors --baseline 60)
measure_flight ordinary "${single[@]}" --seconds 1200 --cap 60 --flock 2048
measure_flight natural "${single[@]}" --seconds 1200 --cap 60 --flock 2048 --natural

# Revised flight only
for visit in dense-long eco-long medium-long \
             balanced-1 medium-1 dense-1 eco-1 \
             medium-2 eco-2 balanced-2 dense-2 \
             eco-3 dense-3 medium-3 balanced-3; do
  cap=60
  seconds=300
  if [[ $visit = *-long ]]; then seconds=1200; fi
  case $visit in
    eco-*)      flock=1024; cap=30 ;;
    balanced-*) flock=2048 ;;
    medium-*)   flock=4096 ;;
    dense-*)    flock=8192 ;;
  esac
  measure_flight "$visit" "${single[@]}" --seconds "$seconds" --natural --cap "$cap" --flock "$flock"
done
for layout in pair mixed; do
  name=pair
  if [[ $layout = mixed ]]; then name=wall; fi
  measure_flight "$name" --layout "$layout" --warmup 15 --seconds 60 --natural --cap 60 --flock 2048
done
measure_flight wall-open --layout mixed --warmup 15 --seconds 60 --natural --cap 120 --flock 2048
measure_flight wall-double --layout mixed120 --warmup 15 --seconds 60 --natural --cap 60 --flock 2048
for visit in dense30-1 medium30-1 dense60 medium30-2 dense30-2 medium60 dense30-3 medium30-3; do
  cap=30
  flock=4096
  if [[ $visit = *60 ]]; then cap=60; fi
  if [[ $visit = dense* ]]; then flock=8192; fi
  measure_flight "$visit" "${single[@]}" --seconds 300 --natural --cap "$cap" --flock "$flock"
done
measure_flight balanced60 "${single[@]}" --seconds 300 --natural --cap 60 --flock 2048
measure_flight eco30 "${single[@]}" --seconds 300 --natural --cap 30 --flock 1024
measure_flight wall-fast --layout mixed120 --warmup 15 --seconds 60 --natural --cap 120 --flock 2048

python3 inlet_report.py "$RUN/live" "$RUN"/visits/* --archive
```

To check the readings without running a player, use a new `RUN` directory. The [report tool](../inlet_report.py) reads the archived visit settings directly. The archive contains only timing, process and sensor tables and one settings record per visit.

```bash
for build in baseline final; do
  data=2026-12-19/$build
  (cd "$data" && sha256sum -c SHA256SUMS)
  here="$RUN/$build"
  mkdir -p "$here/visits"
  tar -xf "$data/readings.tar.xz" -C "$here/visits"
  python3 inlet_report.py "$here/live" "$here"/visits/*
  python3 uncapped.py "$data/frames.csv.xz" "$here/work"
  for table in live hitches resources motion; do
    cmp "$data/$table.csv" "$here/live/$table.csv"
  done
  cmp "$data/uncapped.csv" "$here/work/uncapped.csv"
done
```
