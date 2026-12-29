# Four ways to fly at 4K · 27 December 2026 UTC

In twenty minutes on a virtual 4K60 screen, **Eco used 6.82 Wh above baseline on the graphics board and Balanced used 13.73 Wh**. Eco presented 99.91% of intervals within its allowance. Balanced reached 98.54%. The [provisional target](../../../../PERFORMANCE.md#repeatable-run) is 99%. These are live Vulkan runs on one active desktop. They leave the battery cost and an appropriate power ceiling for other hardware open.

## Twenty minutes with each setting

The desktop defaults change both the frame cap and the number of steering birds. We also tried changing each separately. The first two rows are the provisional settings. The last two show the other combinations. Allow 41.67 ms for a 30 fps request and 20.83 ms for 60 fps. A hitch takes more than two frame periods. The trial logged to memory to reduce interference from writing measurements.

| Setting | Presented | fps | Median ms | p95 ms | p99 ms | Longest ms | Within 1.25× | Hitches |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Eco · 1,024 at 30 | 36,000 | 30.00 | 33.32 | 35.24 | 36.74 | 56.40 | 99.9083% | 0 |
| Balanced · 2,048 at 60 | 69,807 | 58.17 | 16.92 | 18.62 | 23.18 | 131.05 | 98.5359% | 217 |
| 2,048 at 30 | 35,980 | 29.98 | 33.32 | 35.29 | 36.79 | 106.83 | 99.7943% | 9 |
| 1,024 at 60 | 70,995 | 59.16 | 16.71 | 18.18 | 19.84 | 94.02 | 99.5464% | 75 |

All four held Full detail. The compositor reported no discards in any measurement window. [Every hitch](hitches.csv) has a frame number and world time. The absolute difference between the world step and the presentation interval at p99 was 4.12 ms for Eco and 5.50 ms for Balanced. The [time beyond the allowance](delays.csv) added up to 0.15 seconds for Eco and 8.60 seconds for Balanced.

| Setting | First submission ms | CPU cores | Peak RSS MiB | Before W | Playing W | Extra W | Extra Wh | Peak °C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Eco · 1,024 at 30 | 1,162 | 0.108 | 734.7 | 13.19 | 33.64 | 20.46 | 6.82 | 47.25 |
| Balanced · 2,048 at 60 | 1,219 | 0.242 | 734.7 | 16.74 | 57.92 | 41.18 | 13.73 | 57.64 |
| 2,048 at 30 | 1,064 | 0.175 | 734.7 | 12.65 | 33.59 | 20.94 | 6.98 | 45.62 |
| 1,024 at 60 | 1,387 | 0.170 | 735.1 | 48.03 | 73.34 | 25.31 | 8.44 | 51.25 |

At 2,048 birds the 30 fps visit used 6.75 Wh less above baseline than the 60 fps visit. At 30 fps doubling the flock changed that estimate by just 0.16 Wh. Across the two 60 fps visits, the smaller flock drew **more** total board power but had a much higher baseline. Subtracting the full minute gives 25.31 W extra for that visit. Using just the last 30 seconds gives 39.48 W. This difference matters when estimating the cost of another thousand birds.

## Three five-minute repeats

| Setting | Within 1.25×, first | Second | Third | Hitches in each | Extra board W in each |
| --- | ---: | ---: | ---: | --- | --- |
| Eco · 1,024 at 30 | 99.22% | 98.56% | 99.41% | 0, 10, 0 | 19.74, 33.28, 18.19 |
| Balanced · 2,048 at 60 | 97.99% | 92.93% | 96.36% | 59, 499, 199 | 27.62, 39.50, 42.83 |
| 2,048 at 30 | 99.11% | 96.17% | 99.58% | 3, 139, 0 | 22.08, 14.97, 25.63 |
| 1,024 at 60 | 99.62% | 99.82% | 99.93% | 3, 0, 1 | 54.31, 42.88, 46.11 |

In the final minute of the second Balanced repeat, 443 of its 499 hitches occurred while system CPU pressure reached 30.61%. The player stepped down to Low and reported a 33.33 ms target. The second 2,048-bird run at 30 fps also reached Low. The longest interval in the memory series was 589.06 ms in that run. The third Balanced repeat reached Medium. The other nine short visits held Full detail. The board reported no hardware or software thermal slowdown in the complete samples.

Ten of the sixteen memory-backed visits met the timing target. Eco drew less board power than Balanced in each pair, with a 9.90–25.19 W difference during the short visits. Keep the existing settings provisional. Desktop load varied widely and the same counts and caps behaved differently from one visit to the next.

## When the log falls behind

The [earlier series on disk](disk/live.csv) includes fourteen visits with complete process and power samples. Nine met the timing target. The long Balanced visit reached 98.9856% with a longest interval of 123.41 ms. Eco reached 99.6825% and **still froze for 2.28 seconds**. Its estimated extra board energy was 6.69 Wh against 15.26 Wh for Balanced. See [power](disk/resources.csv), [pairs](disk/pairs.csv) and [individual delays](disk/hitches.csv).

In [four further pairs](initial/live.csv) a process and board reading fell outside its one-second slot in at least one member. The [sampling log](initial/sampling.csv) lists 12, 10, 22 and 5 late samples of each kind in the affected visits. Both members of those pairs contribute timing data only. Their longest [presentation gaps](initial/hitches.csv) were 13.674, 10.788, 18.603 and 6.037 seconds, respectively. Even a 13.674-second interruption left 99.9644% of intervals inside the allowance. It took 4.64% of the measured span in [excess delay](initial/delays.csv) across that visit.

Across all 22 disk visits, each of the nine gaps above 800 ms followed a frame divisible by 60. That is when the player reports statistics and flushes the timing log. No gap that long occurred in the memory series. This association cannot distinguish a blocked write from another system stall. Normal Studio playback leaves those periodic reports off. Report the longest interval and inspect the slowest minute alongside the percentage within budget.

An earlier attempt at the 1,024-bird long visit at 60 fps in memory ended after about 509 seconds of board sampling, without a summary. We excluded it and restarted that visit once. No intervals were joined across launches.

## What was measured

One private Sway 1.12 headless output, 3840 × 2160 at 60 Hz, scale 1, SDR. Vulkan on a GeForce RTX 4090, driver 620.85.02, with a Ryzen 9 5950X. The [standalone pair](../../native/evidence/pair/2026-12-27-screens.json) came from the same source and build for every visit. The desktop was active, including light development during some visits. The harness made no recording or screenshot requests. Sound was off.

Each launch used a fresh weather checkpoint, world second 165840, seed 9801, a moving camera and scheduled spectacles. Warmup lasted 60 seconds. The measured window began at approximately world second 165900. Profiles used adaptive detail. The named counts refer to steering birds in addition to the authored flights. These runs set the frame cap and count explicitly. They reproduce the two desktop profile settings and the other combinations available through Studio. They do not exercise the desktop launcher’s calendar-dependent choice of steering seed.

The [presentation table](live.csv) counts intervals between successive pictures the compositor reported as presented inside the measurement window. A hitch exceeds twice the original frame budget. [Motion](motion.csv) compares the passage of world time with time between presentations. [Delays](delays.csv) add the portion of each interval above 1.25 times budget and report its share of the measured span. `after` refers to an interval ending with a panel frame numbered 1 modulo 60. The [minute table](minutes.csv) assigns each interval to the minute of its second submission. System pressure measures the time at least one task was waiting for the resource.

[Board readings](resources.csv) come from one sample per second. The baseline is the minute before launch with the virtual desktop black. The estimate of extra board power subtracts that mean from the mean after warmup. The [sensitivity check](baselines.csv) uses the final 30 seconds of the baseline instead. Watt-hours use the measured duration. The [pair table](pairs.csv) subtracts the first setting from the second at the same repeat number. The percentage divides that difference by the second setting. The paired settings ran in sequence, with one interrupted attempt before the last long visit. Comparisons across pairs can be farther apart in time.

GPU board readings include other clients. They exclude the displays, processor and rest of the system. No per-frame GPU timing, quiet-desktop baseline, laptop or battery drain, physical scanout or HDR result was collected. These figures cannot set a portable power ceiling.

## How to repeat the comparison

Use Bash, Python 3.11 or newer and the [trial tools](../README.md#prepare), including NVIDIA board readings and Linux pressure counters. From the trial directory, point `PLAYER` and `PACK` at the [checked pair](../../native/evidence/pair/2026-12-27-screens.json). For this series the log directory was private tmpfs. Use a local filesystem for the second series. Run one player at a time.

```bash
set -euo pipefail
RUN=$(mktemp -d /dev/shm/inlet.XXXXXXXX)
profile_visit() {
  local name="$1" birds="$2" cap="$3" seconds=300
  if [[ "$name" == *-long ]]; then seconds=1200; fi
  python3 -BSu inlet.py "$PLAYER" "$PACK" "$RUN/$name" --layout uhd \
    --warmup 60 --seconds "$seconds" --baseline 60 --moment 165900 \
    --flock "$birds" --cap "$cap" --pressure --sensors
}
profile_visit balanced-long 2048 60
profile_visit eco-long 1024 30
profile_visit eco-2048-long 2048 30
profile_visit balanced-1024-long 1024 60
for i in 1 2 3; do
  if [[ "$i" == 2 ]]; then
    profile_visit "balanced-$i" 2048 60
    profile_visit "eco-$i" 1024 30
    profile_visit "eco-2048-$i" 2048 30
    profile_visit "balanced-1024-$i" 1024 60
  else
    profile_visit "eco-$i" 1024 30
    profile_visit "balanced-$i" 2048 60
    profile_visit "balanced-1024-$i" 1024 60
    profile_visit "eco-2048-$i" 2048 30
  fi
done
record=2026-12-27-profiles
build=../native/evidence/pair/2026-12-27-screens.json
python3 -BS inlet_report.py "$RUN/tables" "$RUN/"* --archive
PYTHONPATH=. python3 -BS "$record/energy.py" "$RUN" "$RUN/tables" "$build"
```

The disk series ran the desktop pair three times in the short order above, then Balanced and Eco for twenty minutes each. A repeat of the first short pair followed. The crossed settings followed the corresponding order for the three short pairs and one long pair, then repeated the second short pair and the long pair. For the complete short pairs we used the repeat in place of both original visits whenever one visit missed a sensor sample. The long crossed pair missed readings on both attempts.

## Check the archived data

The [memory](readings.tar.xz), [disk](disk/readings.tar.xz) and [interrupted](initial/readings.tar.xz) archives contain only the numerical logs and a visit description. Every archive includes [presentation feedback](../windows.py), the submission history, process readings and both board logs, even for the pairs with missing time slots. `targets_ms` comes from the periodic statistics. The logs omit local paths, raw driver reports, device names and weather files.

Use a fresh empty directory as `RUN`. These commands rebuild the [main tables](live.csv), the [disk tables](disk/live.csv) and the [interrupted pairs](initial/live.csv) from the same readings. `--timing-only` keeps the presentation results and omits resource estimates for both members of those pairs.

```bash
set -euo pipefail
record=2026-12-27-profiles
build=../native/evidence/pair/2026-12-27-screens.json
PYTHONPATH=. python3 -BS "$record/test_energy.py"
(cd "$record" && sha256sum --check --strict SHA256SUMS)
for set in main disk initial; do
  source="$record"
  extra=()
  mode=()
  if [[ "$set" == disk ]]; then source="$record/disk"; mode=(--disk); fi
  if [[ "$set" == initial ]]; then
    source="$record/initial"
    extra=(--timing-only)
    mode=(--interrupted)
  fi
  raw="$RUN/$set/raw"
  out="$RUN/$set/tables"
  mkdir -p "$raw"
  tar -xf "$source/readings.tar.xz" -C "$raw"
  python3 -BS inlet_report.py "$out" "$raw/"* "${extra[@]}"
  PYTHONPATH=. python3 -BS "$record/energy.py" "$raw" "$out" "$build" "${mode[@]}"
  for file in "$source/"*.csv; do cmp "$file" "$out/${file##*/}"; done
done
```
