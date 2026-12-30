# A portrait between two landscapes · 28 December 2026 UTC

Keep the [shared period](../../../../ARCHITECTURE.md#time-sound-and-replay) for pairs only. Matching the request periods across three virtual screens narrowed the mean gap between the visible pictures in five of six comparisons. The portrait screen missed too many deadlines. In one five-minute visit it showed the flock at 59.9 frames per second but held only 61.13% of the intervals within budget.

## Two joins in one flight

Read each pair of rows together. The left gap compares the left landscape with the portrait. The right gap compares the portrait with the right landscape. **All three** measures the spread in world time across the entire picture. Gaps are means in milliseconds. The [on-time target](../../../../PERFORMANCE.md#repeatable-run) is 99% on each screen. Visits 05–08 held the camera still. The other eight used the moving camera.

| Visit | Schedule | Hz, left to right | Left gap | Right gap | All three | On time, left to right | Hitches |
| --- | --- | --- | ---: | ---: | ---: | --- | ---: |
| 01 | Reference | 59.94 / 119.88 / 60 | 6.73 | 4.84 | 8.79 | 99.82% / 96.06% / 99.82% | 1 |
| 02 | Grouped | 59.94 / 119.88 / 60 | 4.22 | 4.10 | 4.50 | 99.81% / 61.13% / 99.75% | 1 |
| 03 | Grouped | 60 / 119.88 / 59.94 | 4.55 | 4.35 | 5.19 | 99.81% / 64.24% / 99.69% | 1 |
| 04 | Reference | 60 / 119.88 / 59.94 | 5.10 | 6.83 | 9.27 | 99.78% / 87.52% / 99.80% | 3 |
| 05 | Grouped | 119.88 / 59.94 / 60 | 11.56 | 10.06 | 11.81 | 99.66% / 88.83% / 99.82% | 1,177 |
| 06 | Reference | 119.88 / 59.94 / 60 | 7.68 | 7.29 | 8.16 | 99.82% / 99.36% / 99.75% | 20 |
| 07 | Reference | 60 / 59.94 / 119.88 | 7.41 | 7.75 | 7.82 | 99.89% / 99.69% / 99.88% | 13 |
| 08 | Grouped | 60 / 59.94 / 119.88 | 4.27 | 4.48 | 4.75 | 99.86% / 99.66% / 99.89% | 24 |
| 09 | Reference | 59.94 / 119.88 / 50 | 6.91 | 12.36 | 15.45 | 99.07% / 95.12% / 99.03% | 0 |
| 10 | Grouped | 59.94 / 119.88 / 50 | 3.81 | 10.87 | 13.30 | 98.68% / 88.97% / 99.31% | 0 |
| 11 | Grouped | 50 / 119.88 / 59.94 | 11.98 | 4.69 | 13.40 | 99.55% / 93.69% / 98.73% | 0 |
| 12 | Reference | 50 / 119.88 / 59.94 | 12.21 | 6.90 | 15.15 | 98.96% / 94.14% / 99.20% | 2 |

## What happened on the portrait screen?

In 01–04, with the fast portrait in the middle, grouping improved the mean gap across all three screens from 9.03 to 4.84 ms, averaging the two visits per schedule. It also increased the count of late intervals on the portrait screen from 2,955 to 13,414.

Look at [visit 02](holds.csv). A late picture followed by a short one occurred 6,237 times on the portrait. The two median intervals were 23.42 and 9.94 ms. In 6,209 of those cases the player’s corresponding calls to `present` returned between 12.50 and 20.83 ms apart for both intervals. Counting the player’s calls alone would miss this uneven motion. The readings cannot identify where between submission and presentation the spacing changed.

In 05 and 06 the fast screen moved to the left. With grouped requests, the 59.94 Hz portrait fell to 53.96 fps and hitched 1,177 times. With separate requests it ran at 59.76 fps and hitched 20 times. With the fast screen on the right in 07 and 08, all six panel results reached the target. One run per schedule in each layout leaves the effect of desktop load unresolved.

In 09–12 one landscape ran at 50 Hz. Grouping the other two panels brought the mean gap at their join down from 6.91 to 4.25 ms. Neither schedule met the target across the panorama in either layout.

## The full hour

Each schedule accounts for thirty minutes after warmup. The reference kept 13 of 18 individual screen visits at target, with 5,916 late intervals out of 316,314 and 39 hitches. Grouping kept 11 at target, with 19,334 late intervals out of 314,249 and 1,203 hitches. Visit 05 accounts for 1,177 of those hitches. The longest single interval was 46.72 ms on the reference and 42.45 ms with grouping.

All 630,599 measured presentations used Full detail at native buffer size. The compositor reported no discarded pictures in the measured windows. Each screen’s world clock advanced within 0.005% of real time over each visit. The reference used an average of 0.384 CPU cores across its six visits and peaked at 851.7 MiB resident. Grouping used 0.313 cores and peaked at 862.1 MiB.

## Reading the joins

Two 1920 × 1080 landscapes at scale one flank a 900 × 1440 portrait at 125%. The three top edges line up. The [flight settings](flight.py) keep the positions fixed and exchange the rates. Each pair flew once with each executable. We changed the order between pairs. The two ten-second setup runs are separate from the five-minute visits.

The player normally shares a request period when the two visible windows of a pair are within 0.2% of each other after the frame cap. Three windows normally keep separate periods. In the [experiment](three.patch) we started with the longest capped period and aligned each period within 0.2% of it. We repeated that rule for any windows outside the first group. Each panel still waited for its own compositor callbacks. A group could slow a request slightly and could never make one faster.

At a 60 fps cap, this makes a 59.94 Hz panel, a 60 Hz panel and a 119.88 Hz panel all request a picture every 16.68335 ms. A 50 Hz screen keeps its 20 ms period. In the experiment the new request times survived rotation, changes of mode, disconnection, reconnection and mirroring. The same test failed as expected on the reference build. Those checks only establish which deadlines the player used.

The [gap table](gaps.csv) reconstructs which picture was showing on each screen whenever any of the screens presented. Each row covers the common time available for the screens in that row. The whole-wall gap is the difference between the earliest and latest world times visible together. The two adjacent gaps use the common coverage of just that pair. The mean, percentiles and fractions weight each set of pictures by how long it stayed on screen. The 8 ms threshold helps locate stretches to investigate. A fast bird and a distant mountain can look quite different across the same gap.

We scored [presentation intervals](panels.csv) against the slower of the original 60 fps cap and each advertised refresh rate. Late means longer than 1.25 times that period. A [hitch](hitches.csv) exceeds two periods. For a [long then short sequence](holds.csv), the second interval is below three quarters of a period. The last four columns give the medians of the two presentation intervals and of the corresponding intervals between returns from the player's calls to present. No timestamp here measures physical scanout.

## Conditions and limits

Both [executables](builds.csv) used the same pack on x86-64 Linux with a GeForce RTX 4090, Vulkan driver 620.85.02 and three virtual SDR outputs in a private headless Sway 1.12 session on an active desktop. These are configured modes. The compositor supplied presentation feedback. The reference is the [standalone player](../../native/evidence/pair/2026-12-28-sound.json) at `c87c9af`. The experiment applied the patch to `96af3fb`, whose player sources were unchanged since that build. Both predate the [water](../2026-12-28-water/README.md) and [cloud and flight](../2026-12-28-ridge/README.md) changes.

Each sustained flight started at 165840 with seed 9801, its own weather state, 2,048 steering birds, Balanced, adaptive detail, silent idle playback and spectacles off. After 60 seconds to warm up we measured 300 seconds and allowed three seconds for feedback. The setup runs used five seconds of warmup. Logs went to memory during playback. The [resource readings](resources.csv) cover the player process. No GPU time, energy, temperature, battery, quieter desktop, lower-power adapter, HDR or physical display results were collected. These visits measure timing. For the geometry of a bird crossing a single join, see the [crossing films](../2026-12-28-join/README.md).

The first visit finished after its supervising process ended. We checked the complete numerical files and rebuilt its report. The [initial attempt at visit 05](interrupted05.tar.xz) stopped early. Its last submission was 318.54 seconds after launch. The archive keeps 55,899 submissions, 55,852 complete feedback rows, two trailing bytes and the empty process file. Only the completed replacement contributes to the tables.

## Rebuild the tables

From this directory, with Python 3.11+ and a new private directory `$RUN`, verify [the file list](SHA256SUMS) and unpack the [anonymous readings](readings.tar.xz). The archive contains relative event times, process samples and the numerical visit settings. The runtime logs and local weather checkpoints were left out.

```sh
sha256sum --strict -c SHA256SUMS
mkdir "$RUN/readings"
tar -xJf readings.tar.xz -C "$RUN/readings"
PYTHONPATH=.. python3 -BS compare.py "$RUN/readings" "$RUN/tables"
for name in panels gaps resources hitches holds
do
  cmp "$name.csv" "$RUN/tables/$name.csv"
done
```

To inspect the experiment, apply [the patch](three.patch) with `git apply` at the root of a separate checkout at `96af3fb3504f611d475ec3f69b9b62b6ef908250`. Use the [native build instructions](../../../../engine/README.md) for both players. From this directory, set `REFERENCE` and `GROUPED` to their respective executables, `PACK` to the verified pack and `TMPDIR` to a private directory on a memory filesystem. For example, the following measures the first pair in two new directories.

```sh
PYTHONPATH=.. python3 -BS flight.py "$REFERENCE" "$PACK" "$RUN/one" 1
PYTHONPATH=.. python3 -BS flight.py "$GROUPED" "$PACK" "$RUN/two" 2
```

Use the settings in [flight.py](flight.py) to choose the executable for each visit from 1 to 12. The optional `--check` selects the short setup. New measurements should have their own build records and destination.
