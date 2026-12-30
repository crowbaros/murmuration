# The living flock at 4K · 20 December 2026 UTC

**Keep 2,048 steering birds as the provisional Balanced setting.** At 4K on an RTX 4090, both twenty-minute flights from the filmed launch held full detail and met the presentation target. The scheduled flight with a minute of warmup missed it, with a pause of 283 ms. The larger flocks cost more CPU, and every count above 1,024 missed the target in at least one five-minute repeat.

The [films](../../native/evidence/flight/2026-12-20/README.md) and [panoramas](../../native/evidence/flight/2026-12-20-span/README.md) are offline renders. The live visits cover the [native player](../../../../engine/README.md#a-steering-flock) running on private virtual Wayland outputs in SDR. Timing runs include no capture requests. The separate startup check samples the first picture.

## Twenty minutes

The first two rows use the [filmed launch](../README.md#measure-the-filmed-flights) at inlet time 165900, with 2,048 steering birds and no saved weather. The table includes playback from the first submission. Evening follows the ordinary schedule. Open sky has spectacles off.

For the other five visits the flock starts one minute earlier with a fresh persistent weather clock. The measured part still begins at 165900. These visits repeat the [earlier protocol](../2026-12-19/README.md#two-evenings) with the revised camera. Only the scheduled visits include spectacles. The counts describe the steering flock alone. Authored flocks and individual close birds share the picture.

| Visit | Shown | Discarded | fps | Median ms | p95 ms | p99 ms | Max ms | Within 1.25× | Hitches |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Evening · launch | 71,123 | 1 | 59.269 | 16.738 | 18.142 | 19.759 | 60.357 | 99.896% | 8 |
| Open sky · launch | 70,892 | 1 | 59.077 | 16.766 | 18.539 | 19.780 | 70.644 | 99.841% | 7 |
| Scheduled · warm | 68,159 | 0 | 56.799 | 16.643 | 20.791 | 36.166 | 283.303 | 95.028% | 1,027 |
| Open sky · warm | 71,168 | 0 | 59.307 | 16.663 | 17.844 | 19.941 | 96.348 | 99.348% | 74 |
| 1,024 · 30 | 36,000 | 0 | 30.000 | 33.334 | 36.033 | 38.091 | 57.832 | 99.919% | 0 |
| 4,096 · 60 | 71,600 | 0 | 59.666 | 16.548 | 17.552 | 19.542 | 138.911 | 99.314% | 79 |
| 8,192 · 60 | 71,543 | 0 | 59.618 | 16.557 | 17.722 | 19.775 | 106.167 | 99.451% | 50 |

The [target](../../../../PERFORMANCE.md#repeatable-run) is 99% of presentation intervals within 1.25 times the frame budget. On the single 3840 × 2160 output that means 20.833 ms for 60 fps and 41.667 ms for 30 fps. The hitch count uses twice the budget, with [each longer interval](hitches.csv) recorded separately. A frame can miss its budget without the compositor discarding it.

Six of the seven visits met the target. The warmed scheduled visit spent 94.5% of submissions at full detail. It stepped down near 07:48 and 11:12 and returned to full detail by 08:11 and 12:21 respectively. Of 1,027 hitches, 626 fell in the minute starting at 11:00, when The Great Crow approaches and leaves. The player lowered its target to 30 fps for part of that minute. The table still uses the requested 60 fps, so a deliberate slowdown can count as a miss or a hitch.

At 4,096 and 8,192 birds the player switched to medium detail briefly. Both visits from the filmed launch, warmed Open sky and the 30 fps visit stayed at full detail. The [earlier five long visits](../2026-12-19/README.md#two-evenings) all held full detail. Desktop load varied between visits.

### How far the birds travel

The [motion survey](../README.md#how-much-the-flock-moves-between-pictures) compares each world-clock step with the elapsed time between the same two presentations. The difference is absolute. Percentages here refer to world time. They do not count towards the presentation target.

| Visit | Step p99 ms | Within 1.25× | Difference p95 ms | Difference p99 ms | Largest difference ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Evening · launch | 19.743 | 99.918% | 1.852 | 2.942 | 39.633 |
| Open sky · launch | 19.772 | 99.860% | 2.070 | 3.003 | 41.179 |
| Scheduled · warm | 34.013 | 94.862% | 4.186 | 14.233 | 197.387 |
| Open sky · warm | 19.917 | 99.382% | 1.487 | 3.397 | 79.844 |
| 1,024 · 30 | 33.779 | 100.000% | 3.557 | 5.550 | 24.477 |
| 4,096 · 60 | 18.865 | 99.411% | 1.020 | 3.365 | 118.459 |
| 8,192 · 60 | 19.433 | 99.567% | 1.205 | 3.192 | 83.535 |

The world clock can run while the flock holds in The Stillness. After a long pause the steering bank takes at most eight ticks before the next picture. None of the five long flights without spectacles needed to skip a steering tick. On the short 3440 × 1440 Headland visit, the compositor held a picture for 728.45 ms. The next pair of world samples differed by 778.44 ms. The bank took eight of 47 ticks and dropped the other 39.

To check the tick count on this single-output flight, subtract the first `world_s` in `take-headland-wide/windows.csv` from each sample, multiply by 60 and take the integer part, snapping values within 0.00001 of a tick. Frames 1,523 and 1,524 land at ticks 2,072 and 2,119 before the [catch-up limit](../../../../engine/README.md#a-steering-flock). Count each increment up to eight, including the lead-in. This calculation assumes continuous flight without spectacles.

### CPU, memory and board power

| Visit | CPU cores | Peak MiB | Ambient W | Playing W | Extra W | Extra Wh | Peak °C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Evening · launch | 0.278 | 720.8 | 61.28 | 74.78 | 13.50 | 4.50 | 45.56 |
| Open sky · launch | 0.272 | 721.5 | 29.78 | 67.65 | 37.87 | 12.62 | 53.04 |
| Scheduled · warm | 0.353 | 720.5 | 38.29 | 75.57 | 37.28 | 12.43 | 58.47 |
| Open sky · warm | 0.296 | 719.5 | 27.09 | 75.61 | 48.52 | 16.17 | 51.84 |
| 1,024 · 30 | 0.126 | 770.1 | 47.45 | 64.97 | 17.52 | 5.84 | 58.27 |
| 4,096 · 60 | 0.492 | 720.9 | 55.59 | 82.87 | 27.27 | 9.09 | 46.73 |
| 8,192 · 60 | 0.856 | 712.0 | 47.60 | 80.47 | 32.87 | 10.96 | 53.13 |

Process CPU includes drawing and submission. One core means one second of CPU time per elapsed second. Peak resident memory covers launch through the final process sample. The GPU readings come from one NVIDIA board on an active desktop, sampled once a second. Each instrumented visit started with 60 seconds of ambient readings. Extra watts subtract that mean from the mean while playing. Extra watt-hours multiply the difference by the measured duration in hours. These estimates exclude display and CPU energy.

At 8,192 birds the process used 2.9 times the CPU of warmed Open sky and 1.7 times that of the 4,096-bird visit. Ambient GPU power before the long visits ranged from 27.09 to 61.28 W. That variation is larger than the difference between the playing averages. These readings cannot rank the settings by energy use. The board reported no thermal slowdown in the sampled visits.

## Five-minute visits

Each visit starts with a fresh weather clock and a minute of steering. The first fifteen launches start at 166260 and measure from 166320. They cover 07:00–12:00, including the approach to the Moon. Scheduled visits use 2,048 steering birds at a 60 fps cap. Numbered rows with a bird count give the cap for that flight with spectacles off. The two dawn visits start at 166620 and measure from 166680, covering 13:00–18:00 with 2,048 birds and a 60 fps cap. The birds and the weather have had less time to develop than in the uninterrupted twenty-minute visits.

| Visit | Shown | Discarded | fps | Median ms | p95 ms | p99 ms | Max ms | Within 1.25× | Hitches |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Scheduled · 1 | 17,768 | 0 | 59.224 | 16.760 | 18.156 | 19.732 | 21.977 | 99.978% | 0 |
| 2,048 · 60 · 1 | 17,518 | 0 | 58.397 | 16.932 | 19.080 | 19.924 | 27.110 | 99.891% | 0 |
| 1,024 · 30 · 1 | 9,000 | 0 | 29.999 | 33.323 | 35.841 | 39.716 | 59.894 | 99.500% | 0 |
| 4,096 · 60 · 1 | 17,793 | 0 | 59.310 | 16.696 | 18.040 | 19.869 | 49.520 | 99.573% | 8 |
| 8,192 · 60 · 1 | 17,812 | 0 | 59.374 | 16.713 | 17.982 | 19.706 | 33.425 | 99.837% | 1 |
| Scheduled · 2 | 17,858 | 0 | 59.529 | 16.662 | 17.787 | 19.699 | 62.251 | 99.793% | 5 |
| 2,048 · 60 · 2 | 17,501 | 0 | 58.336 | 16.850 | 18.852 | 21.678 | 113.663 | 98.623% | 43 |
| 1,024 · 30 · 2 | 8,999 | 0 | 30.000 | 33.335 | 35.774 | 38.177 | 49.774 | 99.800% | 0 |
| 4,096 · 60 · 2 | 17,781 | 0 | 59.269 | 16.747 | 18.104 | 19.721 | 24.579 | 99.927% | 0 |
| 8,192 · 60 · 2 | 17,845 | 0 | 59.483 | 16.690 | 17.879 | 19.697 | 35.482 | 99.832% | 2 |
| Scheduled · 3 | 17,712 | 0 | 59.041 | 16.843 | 18.097 | 19.763 | 38.160 | 99.774% | 2 |
| 2,048 · 60 · 3 | 17,804 | 0 | 59.349 | 16.759 | 17.715 | 19.627 | 27.492 | 99.848% | 0 |
| 1,024 · 30 · 3 | 9,000 | 0 | 29.999 | 33.332 | 36.051 | 38.171 | 69.899 | 99.722% | 1 |
| 4,096 · 60 · 3 | 17,465 | 0 | 58.220 | 16.816 | 19.131 | 24.045 | 90.924 | 97.910% | 47 |
| 8,192 · 60 · 3 | 17,497 | 0 | 58.325 | 16.899 | 19.084 | 22.665 | 61.987 | 98.600% | 27 |
| Dawn · scheduled | 17,056 | 0 | 56.853 | 17.136 | 19.923 | 25.251 | 73.056 | 96.998% | 43 |
| Dawn · open sky | 17,582 | 0 | 58.608 | 16.886 | 18.781 | 20.701 | 71.919 | 99.061% | 9 |

All seventeen visits held full detail. Twelve of the first fifteen met the target, including all three scheduled flights and all three visits at 30 fps. The three misses were flights without spectacles at 2,048, 4,096 and 8,192 birds. A busy minute around 11:00 can occur without the formation.

During 17:00–18:00 the warmed twenty-minute Open sky visit had 48 hitches. The matching minute from the filmed launch had one. The shorter dawn repeat without spectacles had none, while the scheduled dawn repeat had 30. The close pass at 17:44 alone cannot explain this variation.

## From the filmed launch

We repeated the [three short flights](../../native/evidence/flight/2026-12-19-return/README.md) on one 4K screen and on a pair. Headland includes 13 seconds of steering before the measured 28 seconds. The split has four seconds before its 28. The Great Crow runs for 72 seconds from launch. The single-screen excerpts use all or part of those windows. Each uses the launch settings and seed of the recording. A live player can draw at different times from the recorder.

| Visit | Shown | Discarded | fps | Median ms | p95 ms | p99 ms | Max ms | Within 1.25× | Hitches |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Headland · moving | 1,609 | 0 | 57.446 | 17.098 | 19.564 | 22.835 | 46.577 | 98.321% | 1 |
| Headland · shore | 1,160 | 0 | 41.425 | 17.480 | 51.298 | 106.832 | 341.444 | 70.406% | 152 |
| Split · moving | 1,404 | 0 | 50.158 | 17.943 | 28.679 | 45.301 | 147.258 | 79.758% | 40 |
| Split · shore | 1,533 | 0 | 54.756 | 17.311 | 22.048 | 35.040 | 74.008 | 93.146% | 18 |
| Great Crow · moving | 4,064 | 1 | 56.447 | 17.275 | 19.978 | 23.480 | 51.805 | 97.219% | 11 |
| Great Crow · shore | 3,824 | 1 | 53.124 | 17.266 | 27.218 | 42.934 | 97.966 | 87.601% | 92 |
| Headland · moving · pair · 1 | 725 | 0 | 25.898 | 34.312 | 63.376 | 108.411 | 235.658 | 1.381% | 401 |
| Headland · moving · pair · 2 | 647 | 0 | 23.096 | 37.539 | 71.903 | 136.939 | 267.881 | 0.774% | 454 |
| Headland · shore · pair · 1 | 788 | 0 | 28.147 | 33.572 | 60.150 | 85.727 | 184.208 | 9.530% | 407 |
| Headland · shore · pair · 2 | 755 | 0 | 26.953 | 33.884 | 63.565 | 100.419 | 230.609 | 9.151% | 408 |
| Split · moving · pair · 1 | 1,456 | 0 | 52.020 | 17.290 | 27.994 | 39.404 | 95.689 | 80.275% | 30 |
| Split · moving · pair · 2 | 1,422 | 0 | 50.837 | 17.444 | 29.207 | 44.327 | 93.894 | 77.129% | 44 |
| Split · shore · pair · 1 | 1,528 | 0 | 54.593 | 16.735 | 25.677 | 34.648 | 111.258 | 87.295% | 17 |
| Split · shore · pair · 2 | 1,504 | 0 | 53.704 | 16.885 | 26.708 | 38.025 | 92.852 | 84.764% | 24 |
| Great Crow · moving · pair · 1 | 4,014 | 0 | 55.769 | 16.655 | 23.884 | 32.248 | 175.402 | 91.154% | 36 |
| Great Crow · moving · pair · 2 | 3,972 | 1 | 55.206 | 16.672 | 25.070 | 35.212 | 164.051 | 89.398% | 50 |
| Great Crow · shore · pair · 1 | 4,311 | 0 | 59.878 | 16.522 | 17.644 | 18.949 | 29.553 | 99.629% | 0 |
| Great Crow · shore · pair · 2 | 4,309 | 1 | 59.864 | 16.535 | 17.500 | 18.957 | 32.583 | 99.559% | 0 |

All six single-screen flights missed the target in this series. Across the pair, only The Great Crow from shore met it on both screens. The player reduced the target to 30 fps during the two paired Headland visits. The moving view ran at low detail throughout its measured stretch.

## Wide and mixed displays

The [headland turn](../../native/evidence/flight/2026-12-20-span/README.md) also ran from the moving camera at 8,192 birds and a 60 fps cap on the following [virtual layouts](../windows.py).

| Visit | Shown | Discarded | fps | Median ms | p95 ms | p99 ms | Max ms | Within 1.25× | Hitches |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1920 × 1080 | 767 | 0 | 27.402 | 32.135 | 80.096 | 147.448 | 368.596 | 22.846% | 340 |
| 2560 × 1440 | 999 | 0 | 35.676 | 17.829 | 73.261 | 173.039 | 320.994 | 65.932% | 156 |
| 3440 × 1440 | 865 | 0 | 30.902 | 19.448 | 52.826 | 281.516 | 728.447 | 56.944% | 191 |
| 5120 × 1440 | 391 | 0 | 13.956 | 61.683 | 156.850 | 239.615 | 312.944 | 0.000% | 378 |
| 5120 × 2880 · 1.25× | 710 | 0 | 25.370 | 34.250 | 68.137 | 98.808 | 238.838 | 0.282% | 415 |
| 7680 × 2160 | 1,596 | 0 | 56.975 | 16.708 | 21.747 | 29.598 | 73.956 | 94.295% | 11 |
| 7680 × 4320 | 1,668 | 0 | 59.575 | 16.623 | 17.422 | 20.616 | 32.052 | 99.040% | 0 |
| HD + portrait · 1 | 1,183 | 0 | 42.245 | 17.935 | 36.921 | 60.484 | 225.175 | 60.068% | 178 |
| HD + portrait · 2 | 1,168 | 0 | 41.709 | 17.881 | 37.598 | 61.412 | 216.932 | 58.612% | 195 |
| Triple 4K · 1 | 1,675 | 0 | 59.815 | 16.410 | 18.044 | 19.720 | 29.662 | 99.403% | 0 |
| Triple 4K · 2 | 1,673 | 0 | 59.742 | 16.486 | 18.097 | 19.947 | 31.085 | 99.222% | 0 |
| Triple 4K · 3 | 1,673 | 0 | 59.743 | 16.463 | 17.916 | 19.827 | 31.085 | 99.342% | 0 |
| 4K + portrait · 1 | 1,489 | 0 | 53.200 | 16.470 | 33.936 | 66.286 | 191.592 | 93.011% | 80 |
| 4K + portrait · 2 | 1,443 | 0 | 51.525 | 16.531 | 36.159 | 66.739 | 177.092 | 90.499% | 120 |
| Stacked 4K · 1 | 1,677 | 0 | 59.905 | 16.421 | 17.794 | 19.146 | 35.869 | 99.463% | 1 |
| Stacked 4K · 2 | 1,672 | 0 | 59.727 | 16.470 | 17.726 | 20.105 | 43.207 | 99.222% | 1 |

Only the 8K output, triple 4K and stacked 4K met the target on every panel in this series. All three held full detail. The smaller 1080p output spent the entire measured interval at low detail, and no measured interval on the 5120 × 1440 output met the target. These visits ran in sequence on a changing desktop. They cannot establish a resolution limit.

For the next five visits the player ran a separate 2,048-bird flight without spectacles. Each visit had 15 seconds of warmup and 60 seconds of measurement from 165900. Pair uses two 4K outputs at 60 Hz. The mixed layouts put a 1920 × 1080 output at 60 Hz beside a 1440 × 900 output at 75 or 120 Hz with 1.25× scaling. A 120 fps cap allows each panel to run up to its own rate. The threshold uses the lower of cap and refresh for each panel.

| Visit | Shown | Discarded | fps | Median ms | p95 ms | p99 ms | Max ms | Within 1.25× | Hitches |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Pair · 1 | 3,587 | 0 | 59.783 | 16.520 | 17.743 | 19.316 | 29.696 | 99.610% | 0 |
| Pair · 2 | 3,582 | 0 | 59.700 | 16.524 | 17.719 | 19.920 | 32.506 | 99.358% | 0 |
| 60 + 75 Hz · cap 60 · 1 | 2,688 | 0 | 44.802 | 16.999 | 37.166 | 48.063 | 174.558 | 68.627% | 394 |
| 60 + 75 Hz · cap 60 · 2 | 2,554 | 0 | 42.576 | 17.528 | 40.538 | 58.899 | 201.684 | 58.363% | 479 |
| 60 + 75 Hz · cap 120 · 1 | 3,471 | 0 | 57.838 | 16.861 | 19.624 | 22.987 | 29.533 | 97.723% | 0 |
| 60 + 75 Hz · cap 120 · 2 | 4,066 | 0 | 67.757 | 13.875 | 17.326 | 29.522 | 33.422 | 93.038% | 147 |
| 60 + 120 Hz · cap 60 · 1 | 3,321 | 0 | 55.348 | 16.866 | 23.585 | 40.935 | 93.135 | 92.560% | 51 |
| 60 + 120 Hz · cap 60 · 2 | 3,314 | 0 | 55.240 | 17.738 | 27.391 | 39.227 | 116.007 | 74.072% | 70 |
| 60 + 120 Hz · cap 120 · 1 | 2,774 | 0 | 46.231 | 16.920 | 37.198 | 63.339 | 201.574 | 74.612% | 315 |
| 60 + 120 Hz · cap 120 · 2 | 2,965 | 0 | 49.408 | 17.319 | 38.455 | 64.492 | 201.506 | 11.775% | 1,839 |

### Are the panels showing the same moment?

[Separation](separation.csv) measures the difference between the earliest and latest world times on display, weighted by how long each combination lasted. A panel keeps its picture until its next presentation. The comparison includes independent submissions and stops at the end of the shared observation window. The last column measures a different interval, the time between presentations of pictures submitted together.

| Visit | Panels | Same time | Mean ms | p95 ms | p99 ms | Max ms | Shared p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Headland · moving · pair | 2 | 49.24% | 13.842 | 44.279 | 105.674 | 151.870 | 4.688 |
| Headland · shore · pair | 2 | 52.37% | 11.824 | 42.806 | 76.218 | 142.752 | 5.626 |
| Split · moving · pair | 2 | 44.22% | 6.221 | 17.222 | 26.891 | 95.896 | 4.822 |
| Split · shore · pair | 2 | 56.75% | 4.289 | 16.505 | 20.471 | 86.519 | 2.966 |
| Great Crow · moving · pair | 2 | 61.17% | 3.887 | 16.475 | 21.936 | 121.774 | 3.439 |
| Great Crow · shore · pair | 2 | 93.54% | 0.561 | 3.588 | 16.631 | 28.892 | 0.424 |
| HD + portrait | 2 | 41.87% | 7.585 | 25.218 | 54.001 | 163.859 | 2.607 |
| Triple 4K | 3 | 95.19% | 0.560 | 0.000 | 16.661 | 46.205 | 0.663 |
| 4K + portrait | 2 | 44.17% | 9.150 | 34.155 | 81.442 | 108.956 | 1.236 |
| Stacked 4K | 2 | 94.07% | 0.591 | 3.931 | 16.665 | 22.847 | 1.232 |
| Pair | 2 | 86.63% | 1.293 | 11.023 | 16.670 | 27.317 | 0.979 |
| 60 + 75 Hz · cap 60 | 2 | 25.08% | 11.846 | 33.424 | 42.428 | 175.810 | 16.501 |
| 60 + 75 Hz · cap 120 | 2 | 3.65% | 7.320 | 15.363 | 21.382 | 38.793 | 6.419 |
| 60 + 120 Hz · cap 60 | 2 | 19.74% | 8.139 | 17.899 | 31.074 | 82.511 | 9.091 |
| 60 + 120 Hz · cap 120 | 2 | 36.12% | 9.702 | 33.371 | 50.497 | 195.886 | 9.788 |

On the matched 4K pair, both panels met the target in the one-minute visit. They showed the same moment for 86.63% of the shared time. Pictures submitted together arrived within 0.98 ms of one another at p95, yet the visible world times were as much as 27.32 ms apart. On the mixed desks neither panel met the interval target in any of the four visits. The largest separation was 195.89 ms on the 60 + 120 Hz desk with the cap at 120.

The [offline join test](../../native/evidence/flight/2026-12-20-span/README.md#at-the-join) compares pixels at one instant. Even a perfect match there cannot keep a moving bird continuous across two panels showing different moments.

## First picture

The [startup check](../README.md#first-picture) ran on a separate, initially black 1920 × 1080 output. It used the [launch settings](../shots.py) for Open sky and the fixed view of Headland. For each flight, three pairs of visits began with new application and driver cache directories. The second launch in each pair reused them. Filesystem caches could stay warm.

| Flight | Cache | Run 1 | Run 2 | Run 3 |
| --- | --- | ---: | ---: | ---: |
| Open sky | Fresh | 2,618.2–2,685.4 | 2,325.3–2,390.5 | 2,297.6–2,361.8 |
| Open sky | Reused | 1,320.5–1,386.8 | 1,358.5–1,422.6 | 1,281.9–1,365.4 |
| Headland · shore | Fresh | 2,331.7–2,408.4 | 2,802.4–2,881.8 | 2,575.4–2,656.8 |
| Headland · shore | Reused | 1,287.3–1,353.7 | 1,371.9–1,468.5 | 1,367.4–1,451.8 |

The first non-black sample arrived within 2.89 seconds on every fresh launch and 1.47 seconds on every repeat. All twelve pictures matched the expected opening within 0.71 levels out of 255 on average. The player prepared 29 pipelines before the first picture and reported the same count at exit.

These are observation bounds in milliseconds from process launch to the beginning of the last black sample and the end of the first non-black sample. The capture overhead is inside the bounds. A brief intermediate image could fall between samples. The [individual readings](starts.csv) include the mean absolute RGB difference from the corresponding native still after reduction to 240 × 135.

## Separate rendering and steering tests

The [offscreen test](../uncapped.py) used full detail at 3840 × 2160 with an uncapped renderer and a 60 Hz world clock. Each case had 120 frames of warmup and 720 measured frames. CPU and GPU timings can overlap. Work includes completion and readback. These rates exclude the compositor.

| Shot | fps | CPU p95 ms | GPU p95 ms | Work p99 ms | Work max ms | Over 16.67 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 steering | 319.9 | 2.140 | 1.549 | 4.114 | 4.330 | 0 |
| 1,024 steering | 254.8 | 3.122 | 1.559 | 5.190 | 5.583 | 0 |
| 2,048 steering | 244.7 | 3.026 | 1.573 | 5.221 | 6.558 | 0 |
| 4,096 steering | 192.6 | 4.089 | 2.028 | 6.600 | 7.416 | 0 |
| 8,192 steering | 174.8 | 4.605 | 1.978 | 7.238 | 7.978 | 0 |
| The Great Crow | 217.0 | 3.280 | 1.910 | 6.459 | 11.218 | 0 |
| The Eclipse | 274.6 | 2.706 | 1.417 | 4.509 | 5.543 | 0 |
| The Passage | 122.4 | 6.790 | 3.109 | 10.660 | 11.279 | 0 |
| The Witness | 201.4 | 3.669 | 2.301 | 7.101 | 21.181 | 1 |
| The Gathering | 210.9 | 3.459 | 1.915 | 6.145 | 8.725 | 0 |
| The Stillness | 149.4 | 5.635 | 2.968 | 9.315 | 11.976 | 0 |
| Opening | 242.6 | 3.603 | 1.448 | 6.147 | 7.377 | 0 |

The [steering example](../../../../engine/examples/steering.rs) ran the rising flock separately without drawing. For 1,024, 2,048, 4,096 and 8,192 birds the middle of the three run medians was 0.6526, 1.0853, 1.5323 and 2.1018 ms per tick respectively. The longest of 21,600 measured ticks took 8.7358 ms.

## Conditions and limits

The release build used Rust 1.99.1 on Linux, a 16-core Ryzen 9 5950X, an RTX 4090 with driver 620.85.02, Vulkan and headless Sway 1.12. All live trials ran with adaptive quality, one shared flock, sound off and the default four foreground samples. Each visit started a new process. An interrupted warm Open sky visit was set aside and repeated from launch.

The [archive](readings.tar.xz) covers 52 completed visits and 68 panel measurements. An independent calculation from the raw readings verified 826,472 presentations, six discards, 8,979 hitches, the interval and motion percentiles, all 15 multi-panel comparisons and the CPU and board-power summaries. The board measurements include 13,500 samples during playback. Only the seven long and seventeen five-minute visits include power measurements.

The desktop remained active throughout. These observations cannot establish quiet-desktop or battery power, performance on a lower-power GPU, physical scanout, real bezels or mixed HDR and SDR output. The [Phase III review](../../../../ROADMAP.md#iii--create) still needs the project owner and physical hardware.

## Build and readings

The release player used revision `52ee9945d8e6af7ae0803175f0355038a4abfd53`. The measurement scripts used `da1c5d6c2716288c962677b9e3db1c9d9fc290dc`. The [pack](../../native/evidence/pair/2026-12-18.json) and player match the [film credits](../../native/evidence/flight/2026-12-20/README.md#credits).

```text
84f45167719de01554858386320368eb7b21081516ba6154681f178be6e6ead3  fjord
7599397113be1b607d7bc65ad6c6a8a8d1b264339f8786ba1550249b9cecde9a  Fjord.pack
```

- [Presentation](live.csv), [motion](motion.csv), [separation](separation.csv) and [individual hitches](hitches.csv)
- [Resources](resources.csv) and [archived settings and readings](readings.tar.xz)
- [First picture](starts.csv), [offscreen timings](uncapped.csv) and [individual frames](frames.csv.xz)
- [CPU steering](ticks.csv) and [individual ticks](durations.csv)
- [SHA-256 checksums](SHA256SUMS)

## Repeat

Use the [trial setup](../README.md#prepare) with a fresh `RUN` directory. From the trial directory, recompute the tables without a GPU.

```bash
set -euo pipefail
data=2026-12-20
(cd "$data" && sha256sum --strict -c SHA256SUMS)
mkdir -p "$RUN/again/visits"
tar -xf "$data/readings.tar.xz" -C "$RUN/again/visits"
python3 inlet_report.py "$RUN/again/live" "$RUN/again/visits/"*
python3 uncapped.py "$data/frames.csv.xz" "$RUN/again/work"
for table in live hitches resources motion separation; do
  cmp "$data/$table.csv" "$RUN/again/live/$table.csv"
done
cmp "$data/uncapped.csv" "$RUN/again/work/uncapped.csv"
```

For new measurements, use absolute paths to the matched `PLAYER` and `PACK`. Repeat the startup check separately with `grim` installed.

```bash
python3 - "$PLAYER" "$PACK" "$RUN/starts" <<'PY'
import csv, subprocess, sys, tempfile
from pathlib import Path
from PIL import Image
from opening import observe, reduced
from shots import FLOCK_TAKES

player, pack, root = map(Path, sys.argv[1:])
root.mkdir(parents=True)
flights = {"open": [], "headland": ["--locked"]}
rows = []
for name, flags in flights.items():
    args = ["--pack", pack, *FLOCK_TAKES[name].launch(), *flags]
    still = root / (name + ".png")
    subprocess.run([player, "still", *args, "--size", "1920x1080", "--output", still], check=True)
    with Image.open(still) as im:
        reference = reduced(im)
    live = [player, "watch", *args, "--span", "--stats", "--fps", "60", "--adaptive"]
    for i in range(1, 4):
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp)
            (cache / "driver").mkdir()
            for state in ("fresh", "reuse"):
                run = root / f"{name}-{i}-{state}"
                result = observe(live, run, cache, reference)
                rows.append({"flight": name, "repeat": i, "cache": state, **result})
with (root / "starts.csv").open("x") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
PY
```

Run the [CPU survey](../../native/evidence/steering/2026-12-19/README.md) with `--rising` separately. Then run each of the following in turn, without a simultaneous capture.

```bash
set -euo pipefail
python3 uncapped.py "$RUN/raw" "$RUN/work" --capture "$PLAYER" "$PACK"
mkdir "$RUN/visits"
flight_visit() {
  local name=$1
  shift
  python3 inlet.py "$PLAYER" "$PACK" "$RUN/visits/$name" "$@"
}
flight_visit take-open --take open --sensors
flight_visit take-evening --take evening --sensors
long_watch=(--moment 165900 --warmup 60 --seconds 1200 --layout uhd --sensors)
flight_visit natural "${long_watch[@]}" --natural
flight_visit ordinary "${long_watch[@]}"
flight_visit eco-long "${long_watch[@]}" --natural --flock 1024 --cap 30
flight_visit medium-long "${long_watch[@]}" --natural --flock 4096
flight_visit dense-long "${long_watch[@]}" --natural --flock 8192

for visit in evening-1 quiet-1 medium-1 dense-1 eco-1 \
  dense-2 eco-2 evening-2 medium-2 quiet-2 \
  medium-3 quiet-3 eco-3 evening-3 dense-3; do
  options=(--natural)
  case "$visit" in
    evening-*) options=() ;;
    eco-*) options+=(--cap 30 --flock 1024) ;;
    medium-*) options+=(--flock 4096) ;;
    dense-*) options+=(--flock 8192) ;;
  esac
  flight_visit "$visit" --moment 166320 --sensors --seconds 300 "${options[@]}"
done
flight_visit dawn-open --moment 166680 --sensors --seconds 300 --natural
flight_visit dawn-evening --moment 166680 --sensors --seconds 300

for layout in uhd pair; do
  suffix=
  if [[ $layout == pair ]]; then suffix=-pair; fi
  for take in headland split crow; do
    flight_visit "take-$take$suffix" --take "$take" --layout "$layout"
    flight_visit "take-$take$suffix-shore" --take "$take" --layout "$layout" --locked
  done
done
for layout in hd qhd wide ultrawide 5k doublewide 8k desk triple portrait stacked; do
  flight_visit "take-headland-$layout" --take headland --layout "$layout"
done
pair_visit=(--moment 165900 --warmup 15 --seconds 60 --natural)
flight_visit pair "${pair_visit[@]}" --layout pair
flight_visit wall "${pair_visit[@]}" --layout mixed
flight_visit wall-open "${pair_visit[@]}" --layout mixed --cap 120
flight_visit wall-double "${pair_visit[@]}" --layout mixed120
flight_visit wall-fast "${pair_visit[@]}" --layout mixed120 --cap 120
python3 inlet_report.py "$RUN/report" "$RUN/visits/"* --archive
```
