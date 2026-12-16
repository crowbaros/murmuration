# The Fjord · Vulkan comparison

15 December 2026 UTC · Phase II · Linux x86-64 · SDR

**The native Rust player is the strongest candidate for the next desktop trial.** In twenty minutes of live playback it presented 59.92 frames per second at 4K60, peaked at 414 MiB of process memory and discarded no frames. It also handled joined displays, including three 4K views. On mixed displays, some refresh rates produced uneven motion even when the average frame rate looked steady.

Godot is worth testing with an artist in the editor. It had the lowest uncapped median in the 4K bank, the most even twenty-minute serial run and the lowest live board power in this sample. Unreal 5.9 rendered the same pictures and ran the full twenty minutes. Its live rate averaged 58.11 fps. This study drew the same scene directly through each engine. It gave Unreal little opportunity to show what its own lighting or geometry tools could add.

This is a recommendation for review on one class of GPU. The production engine, quality budgets and approval of the pictures remain open.

[Watch first](#watch-first) · [Live playback](#what-reaches-the-screen) · [Mixed displays](#five-minutes-at-mixed-rates) · [Flock size](#how-many-birds) · [Unreal recording](#long-recordings-in-unreal) · [Continuous flight](#twenty-minutes-without-a-cut) · [Near birds](#the-passing-crows) · [Building and sharing](#build-and-distribution) · [Limits](#before-production)

## Watch first

[Build the local screening](../screening/README.md) to follow these shots. Media and executables stay outside Git.

Start with Moonlit passage. At 0:24 the Witness banks under the Moon. Switch to shore and try to find it in the wide shot. Wait for the trees to move past at 2:14. At 3:21 the flock leaves a passage over the water. Those beats came from an uninterrupted world clock visit. The director received no request for an event.

In Blue hour, at 18.8 seconds the bill is level and the eye sits under a low brow. At 34.3 the Witness banks into the open. Switch players while paused. The three Vulkan versions share the flight. The Cycles reference has its own birds, camera and light. Judge the shape of the head and the weight of the wings across all four.

- Stop The Awakening at 22.8 seconds and press **Z**. Follow the two points of light through the blink at 24.18. Check the edge of the bill as the head turns.
- Watch the feet meet the rock in The Witness. At 21.7 seconds, look along the ridge from the nostril to the brow. Press **C** for the still camera.
- In Wings across the valley, switch from the centre panel to the whole coast with **0**. For a horizontal join try A door in the sky. Look up the vertical panel of The turning tide. In The crossing in full, use comma and period to follow the bird over the join.
- Let The long watch run. Come back to the same morning from shore at 11:38.5. For an unstaged visit, compare World clock at 1:24, 11:00 and 15:22 with and without spectacles. Continue live lets the weather carry on past the last frame.

## What was tested

The players use seed 9801, the same packed assets, QuickJS director, poses, meshes, GLSL scene and draw list. Native uses Rust with wgpu 31. Godot 4.8 uses RenderingDevice and a Rust extension. Unreal Engine 5.9.0 uses a C++ viewport, the Vulkan RHI and a Rust bridge. This compares implementations of the Fjord renderer. Nanite, Lumen and Godot’s built-in 3D scene renderer were outside this comparison.

The trials used a GeForce RTX 4090 class GPU with driver 620.73.04. The desktop remained in use. The timed trials ran separately, with no other study rendering or encoding at the same time. A private Sway 1.12 compositor with a GLES renderer supplied virtual outputs. The tests used four samples for the foreground except where indicated. See [build identities](builds.json) and the [measurement method](../README.md#measure).

Two clocks matter. **Completion** measures the gap between finished frames in serial rendering. **Presentation** measures the gap between pictures that Wayland reported showing, including time lost to discards. A presentation report from a virtual output cannot establish physical scanout. The films sample the scene at 60 Hz regardless of how long rendering took.

The trial target was 99% of intervals at or below 1.25 times the selected frame budget, or 20.83 ms at 60 fps. The records exclude the first interval, count strict misses too, and identify gaps above two budgets. Interval percentiles use linear interpolation. A high average can hide an uneven flight. In particular, a steady 58 fps can meet the interval tolerance for a 60 fps cap. Check both the rate and the missed intervals.

The main timing tables use the comparison builds. The separate passing crow study and live adaptation check use later native builds. The later review players can open on an exact frame. Their [bookmark results](resume.csv) and [Unreal recording checks](recording.csv) are separate.

## Opening picture

Each engine started three times with new application directories and a fresh driver cache directory, then again using the same directories. The order rotated. A private black 1080p output was sampled until the first landscape. The table gives median bounds in seconds from launch to the beginning of the last black sample and the end of the first picture sample. Sampling takes time. File caches could be warm and an image could fall between observations.

| Launch | Native | Godot | Unreal 5.9 |
| --- | ---: | ---: | ---: |
| Fresh directories | 1.77–1.85 | 6.80–6.89 | 5.56–5.66 |
| Reused directories | 1.07–1.16 | 2.41–2.48 | 3.69–3.78 |

All [18 first pictures](opening.csv) matched Blue hour within 0.65 RGB levels of 255 on average at 240 × 135. Each player prepared 27 pipelines and exited with the same count. The [paused views](controls.csv) check the gaze, dim light, shore, ordinary sky and gentle flight. The largest channel difference from the matching reduced still was one. The held and restored pictures stayed identical at this size.

[Native startup](loading.csv) has a memory trade-off. In a separate comparison with a process wrapper, overlapping texture preparation cut the median upper bound with fresh directories from 3.29 to 2.00 seconds. Peak process memory at the median rose from 568 to 836 MiB. In a [second test](warmup.csv) at 1080p30 with the shader disk cache disabled, the older on-demand build had eight gaps above two budgets across four launches. Preparing the pipelines up front had none. Both sample counts were exercised twice. These results cover the first five seconds of gentle flight at the bank. The earlier executables are controls for the whole startup path.

## What reaches the screen

Each moving-camera take ran for one minute on one virtual output after three seconds of warmup, with full detail and a 60 fps cap. Each cell gives **presentations per second / p99 gap in ms / share within tolerance**. The first six rows used 3840 × 2160.

| Live view | Native | Godot | Unreal 5.9 |
| --- | ---: | ---: | ---: |
| Blue hour | 59.98 / 17.66 / 99.97% | 59.95 / 17.63 / 99.97% | 59.99 / 17.97 / 99.97% |
| The Gathering | 60.00 / 17.91 / 99.97% | 59.91 / 17.88 / 100.00% | 59.98 / 18.15 / 99.94% |
| The Awakening | 59.90 / 17.33 / 99.92% | 59.64 / 17.28 / 100.00% | 59.75 / 18.06 / 99.97% |
| The Witness | 59.96 / 17.69 / 99.92% | 59.96 / 17.85 / 100.00% | 59.81 / 18.06 / 99.97% |
| The Passage | 59.92 / 17.50 / 100.00% | 59.71 / 17.71 / 99.97% | 59.36 / 18.74 / 99.75% |
| The Eclipse | 59.80 / 17.48 / 99.94% | 59.91 / 17.61 / 100.00% | 58.36 / 17.97 / 100.00% |
| The Gathering · 3440 × 1440 | 60.00 / 17.86 / 99.97% | 60.00 / 18.32 / 99.94% | 60.00 / 17.37 / 99.92% |
| The Gathering · 5120 × 1440 | 60.00 / 17.56 / 100.00% | 60.00 / 17.59 / 100.00% | 60.00 / 17.23 / 100.00% |

24 of 24 trials reached the interval target. Native recorded 0 discards across 28,775 requests. Godot recorded 0 discards across 28,746 requests. Unreal recorded 0 discards across 28,636 requests. [Per-window records](windows.csv) separate the client and compositor clocks. The clients mark different stages, so only presentation times share a common definition. The [delay log](window-hitches.csv) identifies the individual gaps above two budgets.

The largest presented gap in the short live trials was 82.87 ms in Unreal during The Passage. The native Eclipse also had a gap of 38.12 ms. Both takes still met the percentage target.

In films with **Live frame times**, select a peak or a quarter-second bar to inspect the closest recorded moving view. Each graph covers only the overlap between the film and the measured minute, so its counts can differ from the table. A narrow peak may come from the player, driver, other work or compositor. The recording preserves the scene at that instant and omits the pause.

### One landscape across outputs

Native opened a fullscreen surface per headless output. Each configuration ran for one minute after ten seconds of warmup. Values are in panel order, left to right or top to bottom. With two rates, the first output was 1920 × 1080 and the second 1440 × 900 at scale 1.25 unless indicated.

| Layout | fps | p99 ms | Within tolerance, % | Discards |
| --- | ---: | ---: | ---: | ---: |
| Two 4K | 60.00 / 60.00 | 17.83 / 17.76 | 99.97 / 100.00 | 0 / 0 |
| Three 4K | 60.00 / 60.00 / 60.00 | 18.05 / 17.91 / 17.88 | 99.97 / 99.97 / 99.97 | 0 / 0 / 0 |
| Stacked 4K | 60.00 / 60.00 | 17.86 / 17.85 | 99.94 / 99.97 | 0 / 0 |
| 5120 × 1440 | 59.97 | 17.97 | 99.89 | 0 |
| 4K + vertical 1440 × 2560 | 60.00 / 59.97 | 17.87 / 17.90 | 100.00 / 99.94 | 0 / 0 |
| 8K | 60.00 | 17.55 | 100.00 | 0 |
| 60 + 75 Hz | 59.98 / 73.35 | 18.95 / 16.65 | 99.75 / 99.05 | 0 / 0 |
| 60 + 120 Hz | 60.00 / 119.79 | 17.91 / 9.41 | 99.97 / 99.72 | 0 / 0 |
| 60 + 144 Hz | 60.00 / 143.52 | 18.67 / 13.39 | 99.97 / 94.48 | 0 / 0 |
| 60 + 144 Hz at scale 1 | 60.00 / 143.92 | 18.17 / 9.59 | 99.94 / 92.69 | 0 / 0 |
| 144 Hz alone | 144.00 | 8.42 | 99.56 | 0 |

The mixed 60 and 144 Hz pair missed the target on the faster output, even at integer scale. A [separate native build](refresh.patch) drew one picture, then copied the held texture to each new frame with `FJORD_REPEAT_TEXTURE=1`. The full-scene control used the same executable with that variable unset. Both ran at fixed full detail on `solo144` and `mixed144`.

Across three [one-minute repeats](refresh.csv) with the held texture and a 60 Hz neighbour, at least 99.98% of the fast window’s **client** intervals met the target. Only 91.23–91.82% of its **presentation** intervals did. Reusing a picture did not remove the problem. The compositor reported zero for the refresh period in feedback. This points to timing in the presentation path. The [delay record](refresh-hitches.csv) cannot apportion it between client, driver and compositor.

### Five minutes at mixed rates

These [longer tests](paired-rates.csv) start after a minute of warmup. The portrait layouts use a 3840 × 2160 view at 60 Hz and scale 1.5 with a 1440 × 2560 view at scale 1.25. Other pairs use the smaller panels above. The cap applies to both windows. The slower panel keeps its own 60 Hz ceiling. Each cell gives the two outputs in order.

| Output rates | Cap | fps | p99 ms | Within tolerance, % | Discards |
| --- | ---: | ---: | ---: | ---: | ---: |
| 60 + 144 Hz | 72 | 59.98 / 72.00 | 19.06 / 17.62 | 99.906 / 98.588 | 0 / 0 |
| 60 + 144 Hz | 60 | 60.00 / 60.00 | 18.00 / 18.47 | 99.983 / 99.428 | 0 / 0 |
| 4K + portrait 144 Hz | 72 | 59.69 / 72.00 | 33.12 / 17.60 | 98.213 / 98.606 | 0 / 0 |
| 4K + portrait 144 Hz | 60 | 59.99 / 60.00 | 17.60 / 22.48 | 99.972 / 94.744 | 0 / 0 |
| 4K + portrait 144 Hz | 30 | 30.00 / 30.00 | 37.36 / 40.58 | 99.967 / 99.622 | 0 / 0 |
| 4K + portrait 120 Hz | 120 | 59.94 / 119.46 | 17.76 / 9.74 | 99.822 / 99.445 | 0 / 0 |
| 4K + portrait 120 Hz | 60 | 60.00 / 60.00 | 17.36 / 24.96 | 99.994 / 63.557 | 0 / 0 |

At a 60 fps cap the 144 Hz portrait view averaged 60 fps, yet only 94.744% of its gaps were within tolerance. In [the sequence of draws](paired-transitions.csv), 891 of its 946 late gaps came when the player moved from drawing that panel alone to drawing both. That transition occurred 920 times. The suffix 12 means one panel in the earlier submission and two in the next. This is an association. The measurements do not identify a single cause.

At 30 fps on those same outputs, the player drew 8,999 of 9,000 pictures together and both panels met the target. With the portrait output at 120 Hz, both panels met the interval target at a cap of 120. At a cap of 60 the readings were 99.994% and 63.557%. A lower cap can help, but no one cap has been shown to work on every pairing. See [individual delays](paired-delays.csv). No refresh setting was changed on a physical display.

### What the two panels show at once

A late frame can leave the two halves of a bird at different points in a turn. [World time on the two panels](visible-time.csv) follows the most recently presented picture on each side until the next one replaces it. A discard leaves the old picture in place. This includes frames drawn in separate submissions. The measurement starts when both panels have presented a measured frame and ends at the earlier of their final measured presentations.

| Panel pair | Cap | Same time, % | Mean gap, ms | p95, ms | p99, ms | Worst, ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Two 4K, 60 + 60 Hz | 60 | 98.84 | 0.19 | 0.00 | 16.63 | 17.18 |
| 4K + portrait, 60 + 144 Hz | 60 | 57.66 | 5.91 | 16.68 | 16.75 | 33.35 |
| 4K + portrait, 60 + 144 Hz | 30 | 85.57 | 4.81 | 33.34 | 33.40 | 43.63 |
| 4K + portrait, 60 + 144 Hz | 72 | 6.39 | 9.45 | 22.16 | 27.69 | 38.82 |
| 4K + portrait, 60 + 120 Hz | 120 | 4.47 | 11.13 | 21.52 | 22.52 | 40.80 |
| 4K + portrait, 60 + 120 Hz | 60 | 58.93 | 5.40 | 16.68 | 16.72 | 21.77 |

The first row covers the one-minute trial. The others use the five-minute trials. The gap is the absolute difference in **world time** between the two pictures. Each gap is weighted by how long the compositor showed that combination. Each percentile gives the smallest gap covering at least that share of elapsed time. Equal world times can be rare on a pair that updates at different rates, even with smooth motion on both panels. These readings cannot predict how a physical join will look.

### Three ways to time the same turn

[Two experimental builds](cadence-builds.json) tried different schedules at 60 + 144 Hz on the 4K and portrait pair. Both used the original art. The first three [short tests](cadence-probes.csv) shared one executable, a 60 fps cap and 30 seconds of warmup. The standard run used the existing deadlines. The second waited briefly for a visible, recently active peer with the same deadline. The third moved the fast panel’s deadlines back by 8.2 ms. A separate five-minute test after a minute of warmup capped the portrait window at 48 fps, one frame per three refresh periods. Each condition ran once.

| Trial setting | Seconds | Within tolerance | Same time | Mean gap, ms | p99, ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Standard | 90 | 99.981% / 98.111% | 67.38% | 5.36 | 16.75 |
| Wait up to 4.7 ms | 90 | 100.000% / 98.815% | 67.74% | 5.38 | 16.73 |
| Offset by 8.2 ms | 90 | 100.000% / 100.000% | 0.00% | 8.49 | 24.58 |
| 48 fps on portrait | 300 | 99.761% / 79.186% | 12.46% | 7.33 | 20.91 |

The offset kept every measured interval within tolerance on this run, but its two pictures never showed the same world instant. The [time between the pictures](cadence-gaps.csv) reached 24.58 ms at p99. Waiting for the other window put all 5,400 pictures in common submissions without meeting the 99% target on the portrait panel. None of these settings is enabled in the review players.

### Following the Witness across the join

In [short live passes](plumage-handoff.csv) each panel drew its own half of Blue hour with the revised birds. Each run used five seconds of warmup and two seconds of measurement. Each repetition included a moving view and a view from shore, alternating which came first. The sampler projected the centre of the Witness into a 7680 × 2160 view at each presented world time in the second around the crossing.

| Pair of 4K views | Cap | Passes | Median, ms | Longest, ms | Both | Neither |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 60 + 60 Hz | 60 | 6 | 0.142 | 0.200 | 3 | 3 |
| 60 + 120 Hz | 60 | 6 | 0.178 | 0.221 | 6 | 0 |
| 60 + 144 Hz | 60 | 6 | 0.179 | 0.218 | 6 | 0 |

If the right panel presents a crossing first, the predicted centre appears on both panels until the left catches up. If the left is first, the centre is briefly on neither panel. The times measure that disagreement. The two time columns in the source table give the offsets in Blue hour for the pair of pictures with the largest separation during the disagreement. The wings can still span the seam. This uses virtual presentation timestamps and projected positions. It does not measure physical scanout or how often a person notices the join. The matched-time pixel test below measures a different effect.

### Unreal presentation

[Fourteen short controls](pacing.csv) played The Eclipse on a virtual 4K60 output after ten seconds of warmup. Each measured thirty seconds. FIFO held every frame and delivered 56.41–58.41 fps. Raising the cap, changing thread lag and switching off the RHI frame pacer did not restore 60 fps. Mailbox submitted about 60 fps but lost 23–44 frames per take. Retain FIFO for review.

## The cost of another view

The Gathering draws streams of 37,000, 32,000 and 31,000 paths, plus 75 other paths during the measured turn. Each uncapped run used 60 warmup frames and the same 360 steps from world second 628 to 633.983. Every frame matched across players in time, path and draw counts, detail and distant buffer dimensions. Each shot ran three times, with a different player going first.

Each cell shows **median / p99 milliseconds between completed frames**. Each statistic is the median of its three runs.

| Composition | Native | Godot | Unreal 5.9 |
| --- | ---: | ---: | ---: |
| 1920 × 1080 | 1.76 / 2.48 | 1.72 / 2.52 | 2.08 / 3.06 |
| 2560 × 1440 | 2.08 / 2.68 | 2.22 / 3.18 | 2.68 / 3.74 |
| 3440 × 1440 | 2.42 / 3.10 | 2.26 / 2.96 | 2.70 / 3.48 |
| 3840 × 2160 | 3.25 / 4.55 | 3.07 / 3.97 | 3.47 / 4.47 |
| 5120 × 1440 | 2.87 / 4.33 | 2.79 / 3.51 | 3.16 / 4.27 |
| 5120 × 2880 | 4.56 / 5.33 | 4.37 / 4.98 | 4.74 / 5.44 |
| 6144 × 2560 | 4.86 / 6.04 | 4.49 / 5.36 | 4.79 / 5.66 |
| 7680 × 2160 · one view | 4.63 / 5.48 | 4.39 / 5.34 | 4.83 / 6.34 |
| 7680 × 2160 · two views | 4.86 / 6.41 | 4.49 / 5.62 | 4.88 / 8.54 |
| 11520 × 2160 · three views | 6.34 / 7.29 | 6.03 / 6.79 | 6.36 / 7.11 |
| 4K and portrait with a gap | 3.83 / 4.56 | 3.71 / 4.25 | 4.05 / 5.14 |
| Two stacked 4K views | 5.43 / 6.66 | 5.38 / 7.06 | 5.73 / 7.09 |
| 7680 × 4320 | 8.11 / 9.21 | 7.82 / 8.90 | 8.06 / 9.22 |

Going from one 4K output to two 4K views added 1.60, 1.42 and 1.41 ms at the median, in column order. Splitting an existing 7680 × 2160 canvas changed the median by 0.22, 0.10 and 0.05 ms.

| 4K flight | Native | Godot | Unreal 5.9 |
| --- | ---: | ---: | ---: |
| Blue hour · opening | 2.79 / 3.51 | 2.68 / 3.42 | 3.09 / 3.91 |
| Blue hour · near pass | 3.57 / 4.40 | 3.34 / 4.09 | 3.90 / 4.53 |
| The Great Crow | 2.99 / 3.55 | 2.81 / 3.23 | 3.29 / 4.04 |
| The Awakening | 3.09 / 3.56 | 2.90 / 3.48 | 3.31 / 3.85 |
| The Witness | 3.73 / 4.50 | 3.46 / 4.09 | 4.40 / 5.37 |
| The Eclipse | 2.31 / 2.90 | 2.03 / 2.49 | 2.57 / 3.10 |
| The Passage | 7.70 / 9.52 | 7.54 / 8.95 | 7.64 / 9.18 |

The three uncapped gaps over 33.33 ms were in Unreal during The Narrows, the stacked view and the 6144 × 2560 view. The 8K output used a 6877 × 3868 distant buffer. Foreground geometry and output remained at native size. The three 4K views kept the full distant canvas. The views share the distant birds, shadows and reflections. See the [matrix](matrix.csv) for ranges and [completions](completions.csv) for every run, with CPU and GPU times and checksums of the frame plans.

CPU time covers planning and submission. Work time runs through GPU completion. GPU timestamps cover the scene draws. The Unreal submission timer stops at dispatch to another thread, so a short submission need not mean less CPU work. Internal load timers also start at different points. Use the separate opening results for visible startup.

## How many birds

[Four path surveys](paths.csv) sampled 97 instants each at 12 Hz. All 36 sampled identities persisted through The Gathering in both full and gentle flight. The highest projected count was 99,994 of 100,000 at full density and 22,988 of 23,000 in gentle flight. The Great Crow and The Awakening each kept 12 sampled identities and 38,170 centres in frame. The highest measured speed among these samples was 28.29 m/s during the turn toward the camera.

These counts describe projected centres before opacity, overlap, terrain and occlusion. The surveys exclude the near articulated birds and reflected copies. The distant birds follow analytic paths. Local steering between neighbours remains open.

A separate [stress build](../README.md#density) drew overlapping banks, each with three new seeds and 100,000 additional paths. The [66 trials](density.csv) cover uncapped sweeps through 3.2 million paths and repeated one-minute runs at 4K60. The count excludes scouts and near birds. At 2.1 million paths the projection survey found up to 2,099,888 centres in view before occlusion.

For each timed count, the table gives **lowest fps / lowest share within tolerance** across three full-detail takes after a minute of warmup. The two minima can come from different takes. Require at least 59.4 fps and 99% within tolerance on every take.

| Paths | Native | Godot | Unreal 5.9 |
| --- | ---: | ---: | ---: |
| 2,000,000 | 59.900 / 99.972% | 60.001 / 100.000% | 59.437 / 99.944% |
| 2,100,000 | 59.496 / 100.000% | 60.001 / 99.944% | 58.550 / 99.861% |
| 2,200,000 | 59.001 / 99.972% | 58.996 / 100.000% | 58.234 / 99.917% |

The largest tested one-minute counts meeting both criteria were 2.1 million for native and Godot and 2 million for Unreal. The [board samples](density-sensors.csv) reached mean power above 330 W on some takes. Godot recorded software thermal slowdown on seven samples at 2.1 million and three at 2.2 million. No engine reported hardware thermal slowdown. See [large gaps](density-hitches.csv).

Keep the authored bank at 100,000. Overlapping paths can obscure the air between the wings. These limits describe a particular turn in serial rendering. They say little about visual clarity, presentation or all-evening power use.

## Holding the shot

Each player completed three five-minute 4K60 takes and a twenty-minute take, with one minute of warmup per take. Each trial restarted Blue hour after warmup and then let the weather and flock continue. 9 of 12 trials reached the interval target at full detail. Each twenty-minute run drew 72,000 frames and carried 3,900 to 62,147 paths.

| Twenty minutes at 4K60 | Native | Godot | Unreal 5.9 |
| --- | ---: | ---: | ---: |
| Completions per second | 59.961 | 60.000 | 59.993 |
| Median / p95 / p99 interval, ms | 16.66 / 18.22 / 20.01 | 16.66 / 18.01 / 19.54 | 16.67 / 17.87 / 19.33 |
| Over one / 1.25 budgets | 34,940 / 376 | 34,550 / 213 | 35,823 / 346 |
| Within tolerance | 99.478% | 99.704% | 99.519% |
| Above two budgets / worst ms | 26 / 136.24 | 0 / 32.36 | 30 / 50.43 |
| Median CPU / GPU scene, ms | 1.75 / 4.46 | 1.56 / 4.10 | 1.10 / 4.88 |
| Peak process RSS, MiB | 544 | 1,535 | 4,679 |
| Peak total board memory, MiB | 4,684 | 4,763 | 22,978 |
| Mean board power / above baseline, W | 73.83 / 40.86 | 70.57 / 37.60 | 74.06 / 41.09 |
| Estimated board energy / above baseline, Wh | 24.62 / 13.63 | 23.52 / 12.53 | 24.69 / 13.70 |
| Peak GPU temperature, °C | 44.28 | 42.68 | 42.79 |

Across the 12 runs, 144 intervals exceeded twice the budget. The [hitch record](hitches.csv) lists individual gaps, their exact world times and corresponding scene work. Two native five-minute takes fell short at 98.44% and 98.86%, as did one Unreal take at 98.48%. The worst gap, 146.99 ms in the second native take, included 130.79 ms in submission. GPU timestamps covered 5.30 ms of scene work on that frame. The logs do not establish what delayed the submission.

Board readings include other GPU clients. They exclude monitors and the rest of the computer. The 60-second ambient sample before the session averaged 32.97 W. Samples were taken roughly once a second. Energy estimates multiply mean power by measured duration. See the [sensor summary](sensors.csv) for sample counts, temperatures, clocks and memory.

### Long recordings in Unreal

The comparison build ran all steps of a batch inside one engine frame. Its twenty-minute [serial run](recording.csv) reached 22,978 MiB of total board memory, while the [live run](window-sensors.csv) peaked at 3,886 MiB. The review build steps up to 24 flight frames per engine frame, then lets Unreal retire its resources. The 30-second case covers a turn at world second 1,331 where the reflection target changes size. The long case repeats all 72,000 measured steps after the same 3,600 warmup steps.

| Take | Recording | Peak RSS, MiB | Peak board, MiB | fps | Within tolerance, % | Over two budgets |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 30 seconds | One engine frame | 2,540 | 9,864 | 60.007 | 99.666 | 1 |
| 30 seconds | Bounded groups | 2,445 | 4,817 | 59.999 | 100.000 | 0 |
| 20 minutes | One engine frame | 4,679 | 22,978 | 59.993 | 99.519 | 30 |
| 20 minutes | Bounded groups | 1,382 | 4,922 | 60.000 | 99.932 | 0 |

The paired frame plans matched. [Memory samples](recording-memory.csv) include the process RSS and whole-board use. Each row summarises one second in the short run or thirty seconds in the long run. Other graphics clients contribute to the total. This is evidence about the batch path on this system. The runs occurred at different times and the review build also waits on the swapchain fence. [Intervals over two budgets](recording-hitches.csv) include time spent between engine frames.

The review run peaked at 4,922 MiB of total board memory, 78.6% below the comparison peak. The first minute averaged 3,483 MiB and the last 3,496 MiB in the review run. A separate attempt stopped after 13,687 measured frames. Its partial log is excluded. The complete run began again from warmup.

### The same flight on Wayland

Each player opened one 4K60 surface at full detail. We measured one minute with a black virtual output before each launch, warmed up in flight for a minute and measured twenty minutes. The clock continued through warmup. The first measured picture was near second 751 of the world, one minute further into the flight than in the completion tests. The table uses presentation timestamps. All three flights covered the same twenty minutes.

| Twenty minutes of playback | Native | Godot | Unreal 5.9 |
| --- | ---: | ---: | ---: |
| Presented / discarded | 71,902 / 0 | 71,531 / 0 | 69,729 / 0 |
| Presentations per second | 59.918 | 59.609 | 58.108 |
| Median / p95 / p99 interval, ms | 16.67 / 16.97 / 17.39 | 16.77 / 16.93 / 17.08 | 17.56 / 17.80 / 18.16 |
| Within tolerance | 99.987% | 99.999% | 99.999% |
| Over one / 1.25 budgets | 36,395 / 9 | 66,564 / 1 | 49,684 / 1 |
| Above two budgets / worst ms | 0 / 27.00 | 1 / 109.35 | 0 / 20.89 |
| Ambient / active board power, W | 23.12 / 67.67 | 23.13 / 64.92 | 26.77 / 73.31 |
| Above baseline, W / Wh | 44.55 / 14.85 | 41.79 / 13.93 | 46.54 / 15.51 |
| Process RSS, first / last minute, MiB | 413 / 413 | 1,308 / 1,311 | 1,338 / 1,362 |
| Peak process RSS, MiB | 414 | 1,311 | 1,399 |
| Peak total board memory, MiB | 3,362 | 3,675 | 3,886 |
| Peak GPU temperature, °C | 57.70 | 57.79 | 59.10 |

The [live sensor record](window-sensors.csv) covers the same output configuration before and during flight. Collection starts at the readiness message, which can differ slightly from the first recorded picture. Process memory is sampled once a second. The board totals include compositing and unrelated desktop activity. Godot’s one 109.35 ms gap in live playback stands out against an otherwise steady flight. Neither of the other players recorded a gap above two budgets in this live test. More repeats are needed before ranking power differences of a few watts.

### Motion and power

A separate 60-second baseline averaged 27.11 W. Each bank was measured for one minute after a minute of warmup. The table gives **mean board power / watts above baseline**. Only the first two rows cover the same flight at different frame caps. Gentle uses a fixed camera, a smaller flock and 48% of the world speed.

| 4K view | Native | Godot | Unreal 5.9 |
| --- | ---: | ---: | ---: |
| Bank · 60 fps | 81.42 / 54.30 | 75.92 / 48.81 | 75.62 / 48.51 |
| Bank · 30 fps | 51.18 / 24.07 | 48.69 / 21.57 | 57.13 / 30.01 |
| Gentle · 30 fps | 50.18 / 23.07 | 48.29 / 21.17 | 49.94 / 22.83 |

For this bank, dropping from 60 to 30 fps cut mean board power by 30.24 W in native, 27.23 W in Godot and 18.49 W in Unreal. None of the ordinary session or power trials reported a thermal slowdown. The much denser stress tests were different.

## Twenty minutes without a cut

A [seven-day survey](rhythm.json) found 7,238 distinct event seeds. It scheduled 573 principal appearances of The Great Crow, The Awakening, The Eclipse, The Leviathan or The Passage. The median interval was 16 minutes 50 seconds. The shortest was 8 minutes 55 seconds and the longest 49 minutes 10 seconds. These are opportunities in the director’s schedule. A camera can miss one.

Native started at world second 4820 and warmed for a minute. Both 4K windows then followed the world for twenty minutes. One run allowed the flock to transform. The other suppressed spectacles. The Eclipse and Great Crow were scheduled 84 and 924 seconds into the first run. The world clock samples both routes.

| Flight | Presented | Discarded | fps | Median / p95 / p99 ms | Within tolerance | p99 skew ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Open · left | 71,988 | 0 | 59.990 | 16.63 / 17.36 / 18.06 | 99.906% | 1.91 |
| Open · right | 71,985 | 0 | 59.988 | 16.64 / 17.26 / 18.01 | 99.906% | 1.91 |
| Ordinary sky · left | 71,990 | 0 | 59.992 | 16.62 / 17.38 / 18.16 | 99.886% | 1.38 |
| Ordinary sky · right | 71,986 | 0 | 59.989 | 16.63 / 17.29 / 18.14 | 99.874% | 1.38 |

Skew is the difference between reports for successful presentations in the same submission. It excludes independent submissions. The two long flights used different ambient baselines. The board readings below do not establish an energy saving from removing spectacles.

| Two 4K outputs | Ambient / active, W | Above baseline, W / Wh | Peak RSS, MiB | Peak GPU, °C |
| --- | ---: | ---: | ---: | ---: |
| Open | 32.01 / 109.70 | 77.69 / 25.90 | 550 | 57 |
| Ordinary sky | 23.59 / 109.89 | 86.30 / 28.77 | 551 | 54 |

### Would the same minute come back?

[Three visits](visits.csv) started at world seconds 4,880, 91,280 and 609,680. Each lasted twenty minutes. Each has moving and fixed views with and without spectacles. The screening contains 14,400 previews, one frame per second at 768 × 432. Corresponding fifteen-second sheets differed across visits. The [director samples](director.csv) also follow the three visits at 12 Hz and four compositions for a week at 1 Hz.

Across 22,640,424 [minute comparisons](recurrence.csv) at 32 × 18, none was identical. The closest pair started at 15:58 and 16:58 from shore on the second visit with spectacles off. Its root mean square RGB difference was 4.87 on a scale of 255. Changing light can hide repeated motion in this test.

A [seven-day check](minutes.json) set light and event identities aside. It tested 604,741 possible minute starts, one per second, in each view. It rounded one-second changes in camera position and log zoom to pixel units, and distant path counts to the nearest hundred. A repeat is a start with a match at least a minute earlier.

| Repeated starts | Camera alone | Distant count alone | Both |
| --- | ---: | ---: | ---: |
| 4K | 250 | 11,283 | 0 |
| 4K, ordinary sky | 250 | 12,173 | 0 |
| Three 4K | 250 | 11,283 | 0 |
| Portrait | 7,193 | 11,584 | 9 |
| 4K from shore | 604,681 | 11,296 | 11,296 |

We rendered [all nine portrait examples and the first twelve shore examples](minute-pairs.csv) at their original dimensions. All sixty full-size pictures per pair differed at corresponding seconds. After a tenfold reduction on each axis, the smallest root mean square difference between the one-second changes was 3.586 RGB levels. A constant difference in brightness cancels in this measure. The fixed view keeps the camera in one place by design. These checks can find exact matches and close examples within the sample. They cannot show that movement always feels new.

[Returning to 48 sheets](rejoins.csv) reproduced 42 byte for byte. Six fixed-camera sheets from a week later differed. Across 720 frames the worst mean absolute RGB difference was 0.4504, the largest channel difference was 19 and at most 0.00512% of pixels exceeded 12 in a channel. A repeatable world time does not guarantee identical encoded bytes.

### A visit in moonlight

The recordings follow world seconds 92,068 to 92,292 with no named cue. Each of the three players rendered both cameras at 4K60 for 3:44. [Comparisons with the second visit](moonlight.csv) cover all 1,344 whole seconds across the six films. The highest frame mean absolute RGB error at 768 × 432 was 2.643. Larger differences can occur at fine edges. Look for the same wing against the ridge in both cameras.

## Picture and movement

The [film audit](films.csv) covered 91 recordings, 358,548 decoded frames and 79,037,560,695 bytes. Software decoding verified the frame counts and timestamps. No adjacent frames matched at the reduced audit sizes. The largest mean change was 17.27 RGB levels entering frame 900 of `top-stacked-pass.mp4`. The largest mean difference between a matched Vulkan film and native was 1.365 at frame 483 of `godot-passage.mp4`. H.264 can soften small silhouettes near a keyframe.

- The largest mean difference between an overview section and its panel film was 1.572 levels. The [52 film bookmarks](bookmarks.csv) returned to native stills with at most 1.264 levels of mean error after reduction to one quarter of each dimension. They include negative cue time, both cameras in The long watch, the moonlit visit and individual panels.
- In [13 pictures at 1080p](egl.csv), the maximum mean absolute RGB error between native and the EGL reference was 0.221 of 255. Against native, [Godot and Unreal](agreement.csv) reached 0.217 and 0.216 respectively, including an unequal 817 / 1103 split.
- Among [eleven 4K pictures](uhd-stills.csv), the landing was the hardest. Mean error against native reached 0.125 in both other players. The worst local difference reached 112. In the Godot comparison 14,313 of 8,294,400 pixels differed by more than 12 in a channel, concentrated around feather edges. Godot and Unreal were within one level of each other in that picture. Inspect the tips of the feathers at actual size.
- [Nine layouts](joins.csv) cover stacked, portrait, wide, tiled 8K, dual and triple views. Edge differences reached one level. The gaps stayed black. The [moving crossing](flight.csv) compared 150 frames from each camera with a single 7680 × 2160 render. The centre crossed at 33.717 seconds moving and 33.683 from shore. In the 16 central columns, two of 10,368,000 pixels differed by more than five levels. Both were in the moving take. Peak differences there were 11 moving and two fixed. These measurements precede compression.

On a private Wayland compositor the native player paused once per layout, then changed camera without advancing time. The [30 panel captures](live-joins.csv) covered eight layouts. They included a rotated panel, a scaled pair and three 4K screens. Full-size comparisons reached 0.008 levels of mean absolute RGB error. Across all checks, including reductions for unequal scales, the worst mean was 0.479.

Each of the [three review players](resume.csv) opened paused at six bookmarks. All 18 first timestamps matched the requested world time within one microsecond. Each pair of 1080p screen captures half a second apart matched exactly. Against the corresponding native still, mean absolute RGB error reached 0.131 levels. After Space the largest initial step was 0.6 ms.

A separate [gentle flight check](gentle-clock.csv) starts without a bookmark, visits Blue hour and returns with **0**. The comparison Godot and Unreal players returned to the full-speed origin in gentle mode. The review players use the same 48% clock for launch and return. Explicit bookmarks keep their requested time.

## The desktop boundary

On virtual outputs the native player followed rotation, scale changes, disable, reconnect, unplug and replacement. One sleeping output left the other running. When both slept, no frames were queued during the settled 2.2-second sample. Pause stopped submissions. Escape, idle dismissal by key and forced process termination cleared the windows. These observations concern the renderer. The operating system retains authority over the session.

The native [adaptive quality check](quality.json) used Vulkan validation and an uncapped bank of at least 100,000 paths. In the 8K overload case the 240 fps budget forced medium detail at frame 420 and low at frame 900. At low detail the distant buffer shrank to 5502 × 3095. Median work was still 9.32 ms, above the 4.17 ms budget. A separate 1080p60 recovery case started at low detail and moved back through medium to full. Both cases rendered 1,200 frames without a reported validation error. This tests the transitions. It does not demonstrate 8K at 240 fps.

A separate [live adaptation check](adaptation.json) held a virtual display at 180 Hz. At 8K the player dropped to medium and then low detail. The first sample with a 90 fps cap came 10.28 seconds into the flight. That stretch presented 89.99 fps. After a change to 1280 × 720 the player kept the lower cap at first, restored 180 fps and brought detail back through medium to full. The first full-detail sample at 720p came at 37.97 seconds. The clock kept advancing at normal speed.

The log samples every 60 frames. The rate estimates omit gaps across changes. One frame was discarded in the first 8K stretch. These results show recovery on this run, with a deliberately large load change. They do not establish a sustainable 180 fps mode at 8K. The Godot and Unreal players use fixed quality.

## The passing crows

A separate art study follows an unmarked crow through a gap in the flock. The nearest birds turn their heads into the bank. Skylight picks out the brow, eye and bill. The next group uses the same anatomical sections with a lighter mesh, nine outer primaries on each wing, wrist flex and independent tail trim. The smaller silhouettes gain separate tips as they approach. Only the Witness carries a cyan feather.

[Eight native films](plumage-films.csv) sample two twelve-second flights with both cameras and both versions of the art. Each uses a 60 Hz world step. For the moving close pass use world second 92,267.1167. For the view from shore use The Passage, seed 9801, moment 691, offset 8.85. Motion checks included the two projected profiles, smooth changes in bill direction and 2,886 poses per vertex on the 860-vertex mesh.

[Sixteen 4K comparisons](plumage-stills.csv) paired Godot and Unreal with native at eight instants. The worst mean RGB error was 0.0292 of 255. A channel differed by as much as 98, and up to 3,907 pixels in one frame differed by more than 12 in any channel. All [eight paused Wayland captures](plumage-live.csv) matched their own player’s still exactly. The [nine display layouts](plumage-joins.csv) included 589,056 edge samples. The largest difference at a join was 1.

The revised native player repeated the [held panorama check](plumage-hold.csv) on eight layouts. The largest mean error in the 24 full-size captures was 0.0080 RGB levels. Six views at a different scale used the one-eighth comparison. Their largest mean error was 0.479 and their largest share over 12 levels was 0.0401%. The private Wayland check also passed changes in scale, rotation, removal, reconnection, blanking and recovery after the player stopped.

The [moving join test](plumage-crossing.csv) followed the Witness across two 4K views. The projected centre matched the original path through all 150 frames with each camera. It crossed at 33.7167 seconds with the moving camera and 33.6833 seconds from shore. Within eight pixels on either side of the join, two of 10,368,000 samples differed by more than five levels between the two-panel render and a single panorama. The largest channel difference was eleven. Both high samples came from the moving view.

The [paired native test](plumage.csv) alternated the first build in six pairs per shot. It used 120 warmup frames and 360 measured frames per run at full 4K, uncapped. World time, path count, draw count, detail and buffer sizes matched within each shot. In the [shot summaries](plumage-summary.csv), GPU time is the median of the six run medians. The change is the median of six differences within pairs. Gap is the median of six p99 serial completion intervals.

| 4K shot | Original GPU, ms | Revised GPU, ms | Paired change, ms | Range of changes, ms | Revised p99 gap, ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Moonlit passage | 2.379 | 3.051 | +0.672 | +0.624 to +0.695 | 8.72 |
| From shore | 2.444 | 2.978 | +0.532 | +0.517 to +0.558 | 8.92 |
| The Gathering | 2.021 | 2.817 | +0.797 | +0.777 to +0.809 | 4.75 |

One of 6,462 completion intervals with the revised birds exceeded 16.67 ms. None exceeded 20.83 ms. These are short tests. The twenty-minute engine comparison used the original birds. The [art build record](plumage-builds.json) identifies both packs and both native executables in the paired measurements. [A second record](profiles.json) gives the exact 96 crop positions per shot for the two passing profiles. This image test used the original comparison player on the left. The timing pairs used the later adaptive-capable build on the left, with adaptation off. The change in GPU time covers all the new drawing work together.

### Drawing the distant flock

Every distant bird has a patch of pixels in which it can draw its wings and body. A square wide enough for a full stroke can cover a great deal of empty sky. Two further native builds used the projected bill, tail, wrist and primaries to trim it. One kept the rectangle centred. The other fitted the four edges independently. Both used the revised birds. The [build record](quad-builds.json) gives the executable, pack and vertex shader digests.

The [72 timing runs](quad-cost.csv) use the same full-detail 4K flights and pairing method as the cost of the new birds. Both builds in each pair used the same pack. Each candidate had its own square control. The two times are medians of the run medians on the GPU. Both changes are medians of six individual comparisons.

| Bounds | 4K view | Square, ms | Fitted, ms | Change, ms | Change | Faster pairs of six |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Centred rectangle | Moonlight | 3.056 | 2.611 | -0.452 | -14.8% | 6 |
| Centred rectangle | From shore | 2.973 | 2.656 | -0.318 | -10.7% | 6 |
| Centred rectangle | Dense bank | 2.797 | 1.900 | -0.898 | -32.1% | 6 |
| Four fitted edges | Moonlight | 3.549 | 3.230 | -0.373 | -11.1% | 6 |
| Four fitted edges | From shore | 3.092 | 2.575 | -0.521 | -16.8% | 6 |
| Four fitted edges | Dense bank | 2.798 | 1.848 | -0.951 | -34.0% | 6 |

Each variant also drew [220 frames in 16 compositions](quad-pixels.csv), including portrait, 8K, a three-panel panorama and the rippling reflection. A pixel counts once if any RGB channel differs by more than one level out of 255. The worst mean is the largest frame mean absolute RGB difference.

| Bounds | Pixels | Over one level | Share | Worst mean | Peak channel |
| --- | ---: | ---: | ---: | ---: | ---: |
| Centred rectangle | 1,790,208,000 | 267,793 | 0.0150% | 0.01596 | 4 |
| Four fitted edges | 1,790,208,000 | 312,428 | 0.0175% | 0.01740 | 4 |

A separate shader check used the full square and tested whether the new boundary would have excluded a sample that contributed to the bird. It found no lost samples among 16,506,644 covered samples in 61,440 poses for either fit. Finite coverage checks cannot establish that every possible pose is safe. Timing here covers the whole GPU scene. It excludes presentation and power.

## Build and distribution

- A clean source archive at `f140d87` rebuilt the pack byte for byte. Native built offline in 85.5 seconds, Godot’s project and bridge in 117.3 seconds and Unreal’s Rust bridge in 66.3 seconds with cached dependencies. Building and staging a fresh Unreal project against the prepared engine took 33 minutes 22 seconds. Other production work ran during these builds. The times describe the workflow. They exclude the initial engine build.
- The rebuild produced 78 byte-identical 1080p PNGs, 26 per renderer. The staged Unreal shader set and layout matched all 37 inputs. Executable hashes varied with build context. The [build record](builds.json) distinguishes the measured players, independent rebuild, pressure builds and earlier capture executable. Four native films use the earlier capture executable, both cameras for The long watch and Across the join. The joined panoramas use the measured native player. All 90 Vulkan films in the engine comparison share the same pack. A third set of builds adds the live bookmarks. Those produced the same 78 PNGs as the comparison builds. The local viewing copy uses this later native executable.
- The scene pack is 67,434,770 bytes. The native comparison executable is 17,169,456 bytes. The review version is 17,170,776 bytes. Godot used a 138,918,352-byte editor, 7,307,832-byte bridge and 1,591,209 bytes of shaders and layout. The Unreal Linux Development stage was 648,277,170 bytes before the pack. Godot export templates and Unreal Shipping builds were not measured.
- Rust 1.99.1, Python 3.12, C/C++ tools, glslc and SPIR-V Tools were available. Unreal used its Linux v26 toolchain with Clang 20.1.8 and bundled .NET. The project cooked a minimal entry map. This workflow uses the Blender exports and shared shader build to change the bird or coast in both editors. Godot can inspect the scene and scripts. Unreal draws directly in its viewport, with no separate actors for the birds.
- [wgpu](https://github.com/gfx-rs/wgpu), [Godot](https://godotengine.org/license/) and [the Rust bindings](https://github.com/godot-rust/gdext) publish their sources. The three Cargo graphs contained 179 distinct registry packages including build tools. Local checks matched the locked archive digests, collected 135 distinct notices and retained eight corresponding MPL source archives. The asset manifest matched 32 pack entries, seven CC0 landscape files and two lunar inputs. The [libwebp-sys 0.9.6 manifest](https://github.com/NoXF/libwebp-sys/blob/4007a323c1dcc4ad11d70ddadffc51ecfa1dbb5e/Cargo.toml) names the authors and declares MIT. The viewing copy includes those credits and the standard terms. The archive lacks a separate wrapper notice. Confirm attribution before redistribution.
- [Epic’s 5.9.0 source](https://github.com/UnrealEngine/UnrealEngine/tree/3eff67728f3af055923319b71972e86b39cc77bd) is public under [Epic’s licence](https://github.com/UnrealEngine/UnrealEngine/blob/3eff67728f3af055923319b71972e86b39cc77bd/LICENSE.md). Section 17(a) covers standalone rendered films. Sections 3 and 4 impose separate source, object-code and language-integration terms. Review the bridge, end-user agreement, developer modules, notices, revenue and seat rules in sections 4, 7, 9, 17 and 19 before sharing a build. No commercial exception or seat eligibility is assumed. The screening includes Unreal pictures and credits. It excludes Epic code and the staged game.

## Attempts outside the timing tables

Four Godot matrix processes reached the final frame but timed out during shutdown. Their completed repeats used fresh processes. A separate interrupted Falls take stopped at frame count 301 of 360. One native 8K presentation run also had to be repeated. These attempts are outside the completed tables. The timings cannot predict reliability at shutdown.

### Capture and validation

The Godot capture path writes raw sections bounded by one second and 2 GiB. It checks the digest of each four-second encoded section before reusing it. An interrupted fixed-camera Moonlit passage resumed from its last verified section. The eventual file passed the same full decode as the other films. For offline jobs that report success and then stall at exit, the helper can change the refresh rate of the private headless output and restore it. It does this only after checking the job count, error log, command, compositor configuration and socket. Normal playback never uses that recovery.

The [Unreal validation checks](validation.csv) cover an empty control without a scene pack, a 26-picture batch and a live turn. The comparison build reported a synchronization hazard on its first image. Waiting on the swapchain image fence removed it. The review project also disables unused static lighting and physics fields and waits one frame before resource deletion. In the review build the Khronos layer reported no warnings or errors in these three checks through shutdown. The live check drew 369 frames. The empty control returned its expected missing-pack error.

[Separate traces at device destruction](destruction.csv) counted creates and destroys with shader cache precaching disabled and debug markers enabled. With immediate deletion, two pipelines and two shader modules remained in the empty control. In a paused window after 23 presents, 31 pipelines and 38 modules remained. With the one-frame deletion delay, the matched trials created the same numbers and had zero remaining. This concerns device teardown. It does not establish growth during live playback.

## Before production

Physical joins, bezel and angle calibration, curved panels, mirrors, independent worlds, integrated graphics, battery use and mixed HDR/SDR remain untested. No CrowbarOS adapter, authentication, real display sleep or secure return from lock was involved. Before choosing an engine, review the pictures, repeat the trials on a quiet desktop and on representative lower-power hardware, and set fallback quality and power budgets.
