# Below the high cloud · 29 December 2026 UTC

The recurring delay at **2:30–3:00** in [issue #28](https://github.com/crowbaros/murmuration/issues/28) comes from drawing the high cloud across the panorama. Once the ridge has gone, the cloud can still veil the coast. The revised flight sampled it even **behind** the visible shore and water. Stopping each ray at the surface saves time well before the last cloud fades.

The [moving study](../2026-12-29-moving/README.md) found 13 late intervals here in the earlier player and 3,328 in the revision. In its [ten-second readings](../2026-12-29-moving/tables/pressure.csv), sum the rows starting at 150, 160 and 170 seconds for visits 1–3. Scheduled flights went from 2 / 10,797 late to 1,519 / 9,942 and flights with spectacles off from 11 / 10,791 to 1,809 / 9,783. Those recordings have no pass timings. We returned to the same thirty world seconds, **166050 ≤ t < 166080**, measured from 165900 after warmup.

## Which pass ran late?

We ran the same player twice on two virtual 1080p outputs with spectacles off, changing only [the cloud shader](../../../../worlds/fjord/source/river/stratus.frag). Both runs used `--diagnostics` plus [extra timestamps](passes.patch) around each render pass. At **2:35–2:40** the high cloud (`uShelf`) occupied most of the GPU time with the previous shader. CPU scene preparation, including the steering bank, took about the same time with either shader.

| Median ms per submission | Previous shader | Current shader |
| --- | ---: | ---: |
| CPU scene | 2.99 | 3.05 |
| Of which steering | 1.02 | 1.04 |
| GPU scene | 10.98 | 5.72 |
| High cloud | 9.99 | 4.16 |
| Mountain terrain (`uPeaks`) | absent | absent |
| Low cloud (`uDeck`) | 0.07 | 0.16 |
| Output | 0.40 | 1.09 |

Why can 10 ms upset a 60 fps flight? The two panels send independent callbacks. [One submission](../../../../engine/src/window.rs) can serve both in 16.67 ms. When both are active but only one is ready, its share of the budget is about 8.33 ms. Each submission draws the shared cloud even if only one panel receives a picture. With the previous shader, 234 of the 350 submissions in these five seconds served one view. Their median GPU time was 10.94 ms. The panels recorded 215 late intervals in these five seconds with the previous shader and 12 with the current one.

Across the thirty seconds, **398 of 415** late intervals with the previous shader ended on submissions where the cloud alone exceeded 8.33 ms. All 48 hitches ended on single-view submissions in that group. With the current shader, the cloud never reached 8.33 ms. There were still 38 late intervals and six hitches. See the [phase medians and counts](tables/phases.csv) and [individual hitches](tables/hitches.csv). Attribution to the later picture lets us line up the records. A presentation interval can also contain waits for earlier work.

In particular, both panels waited about **891 ms** at submission 826 in the current shader trial. The CPU spent 866.64 ms polling the device and draining results, including the extra logging. The GPU scene for that submission took 7.71 ms. Submission 829 had another 438.48 ms in polling. The cause of those waits remains open. We kept these samples and measured ordinary playback separately.

## Where the time went

The [earlier shader](../../native/evidence/pair/2026-12-28-retakes.json) took up to 72 steps. The [revision](../../native/evidence/pair/2026-12-28-shelf.json) moved the samples onto planes travelling with the weather to [remove stripes and grain](../2026-12-28-ridge/README.md#the-high-cloud). The planes are 35.92 m apart with a loop limit of 191 and early exits. When the ridge altitude blend reached zero, the depth cap reverted to 10,420 m. Rays could traverse up to 6,810 m of cloud even with a nearer surface in view.

The [current player](../../../../engine/src/frame.rs) omits the mountain pass at zero altitude blend on this route. [The coast](../../../../worlds/fjord/source/river/coast.frag) retains the veil without the mountain lighting. The shader keeps the weather planes and clips rays against the water, far bank and two nearer layers of rock. The [route check](route.mjs) gives the same first 60 Hz ticks for both sizes and both spectacle settings. These are calculated world times.

| World second | Moving camera |
| ---: | --- |
| 166044.20 | Ridge altitude blend reaches zero before the measured window. |
| 166060.00 | Mountain opacity is still 35.28%. Only the depth change affects the march here. |
| 166064.77 | At 11% opacity the final fade of premultiplied light and alpha starts. |
| 166066.70 | At or below 5% opacity and 0.0001 altitude blend, the shader clears before sampling the volume. |
| 166072.20 | Zero opacity removes the entire cloud pass. |

We held the player, detail and world clock fixed and substituted each shader in turn. These [serial GPU measurements](tables/bench.csv) are median milliseconds over 120 frames per cell. Each entry gives **high cloud / whole scene**. A dash means the pass was absent.

| Each view | Start | Earlier | Revision | Current |
| --- | ---: | ---: | ---: | ---: |
| 1080p | 166060 | 5.83 / 6.95 | 9.45 / 10.56 | 3.36 / 4.46 |
| 1080p | 166068 | 6.21 / 7.29 | 9.57 / 10.67 | 0.012 / 1.16 |
| 1080p | 166074 | — / 1.12 | — / 1.14 | — / 1.14 |
| 4K | 166060 | 2.97 / 6.20 | 4.95 / 8.19 | 1.78 / 5.28 |
| 4K | 166068 | 3.13 / 6.17 | 4.98 / 8.02 | 0.006 / 3.28 |
| 4K | 166074 | — / 3.11 | — / 3.17 | — / 3.17 |

Both run orders reproduced the increase and recovery at both sizes, with the mountain pass absent. At 166060 the saving precedes the fade. At 166068 the tiny remaining cost is the clear. At 166074 all three paths converge. The larger panorama has a smaller Full cloud grid. Its stride changes from one to three, giving 3840 × 1080 and 2560 × 720 respectively. The output pass still draws at native size.

## What reached the screens?

We ran one pair of unmodified release players per condition, in the order below, alternating which player ran first. **Before** is the moving study’s revised build (`d3854e8`). **After** is `1772bfb`. Several changes separate them. We logged timing and presentation feedback alone. Counts combine both panels. Percentages show the share within budget on each.

| Each panel | Spectacles | Before, 60 / 120 Hz | After, 60 / 120 Hz | Late before → after | Hitches before → after |
| --- | --- | ---: | ---: | ---: | ---: |
| 1080p | Scheduled | 81.70 / 82.31% | 99.94 / 99.83% | 581 → 4 | 33 → 0 |
| 1080p | Off | 84.06 / 84.51% | 100 / 99.89% | 515 → 2 | 30 → 0 |
| 4K | Off | 91.01 / 92.19% | 97.52 / 97.81% | 292 → 83 | 0 → 3 |
| 4K | Scheduled | 95.51 / 95.63% | 100 / 100% | 156 → 0 | 3 → 0 |

Both 1080p visits previously fell through Medium to Low. The new player held Full in all four windows. The 4K visit with spectacles off still missed the [99% target](../../../../PERFORMANCE.md#repeatable-run) on both panels. The p99 intervals rose from 23.13 / 22.54 to 24.91 / 23.96 ms. All three new hitches landed during world second 166069, after the volume had cleared. System CPU pressure rose from 0.49% to 1.53% between these visits. Linux PSI *some* covers any task waiting for CPU time. It cannot identify the cause of these delays.

We also repeated the **original launch and warmup** on the 1080p pair with the current player and stock `--diagnostics`. In the same window the panels recorded **0 / 3,600** late intervals with spectacles scheduled and **2 / 3,598** with them off. Both late intervals fell on the 120 Hz side in the last five seconds. Both visits held Full with no hitches or discards here. At 2:35–2:40 median scene preparation took 3.03 / 3.00 ms on the CPU and the GPU scene took 5.21 / 5.76 ms, scheduled / off. These two checks cover the descent alone.

## What changed in the picture?

Watch [the moving descent](Moving.mp4) and [the view from shore](Shore.mp4). Follow the flock in from the left and look along the dark rock below it. Step between frames 161 and 162, counting from zero. The moving flight reaches the cutoff 2.70 seconds into the film. The locked camera is a steady comparison at the same time of day. These silent, four-second offline renders use the current player at Low, 1280 × 720, 60 fps, changing weather, seed 9801, 2,048 steering birds and spectacles off.

The [original mountain-exit measurement](../../native/evidence/performance/2026-12-27-mountain-exit/README.md) was at 1110 and 1112 seconds. Its two stills missed a [one-frame change](../../native/evidence/performance/2026-12-29-veil/README.md). We reran the [cloud checks](cloud-check.txt) for grain, banding, contrast and four crossings after easing. None of those crossings had a 40 × 40 block jump by two or more RGB levels after subtracting the mean of the neighbouring steps.

We applied [the same motion test](veil.py) to the 240 raw frames of each film with the previous and current shaders. It flags a step when at least 1% of blocks jump by two levels. The [largest jump](veil.csv) in the moving view went from 0.459 to 0.472 levels. No block reached two. At matching times the two moving renders differed by up to 3.50 levels in a block average. The fixed view, which stays clear of this mountain crossing, matched byte for byte across the two shaders. Block averages can miss small changes around a bird.

Low also changes the foreground. With the current shader at 166060, restoring four samples at Low and then using one gave median GPU scene times of 3.23 → 3.17 ms on the 1080p pair and 5.13 → 4.60 ms on the 4K pair. Both variants kept the same 80% terrain dimensions, half-size reflections and cloud grids of 3072 × 864 and 2560 × 720. This change could not account for the recovery at Full.

In [40 uncompressed comparisons](pictures.csv) we sampled ten moments in each camera at single-screen 1080p and 4K, including the frames bracketing the clear. Automatic Low matched the explicit one-sample control byte for byte. Against four samples the largest frame mean absolute RGB difference was 0.00249 levels out of 255. Under 0.020% of pixels in any picture differed by more than two in any channel, but individual differences reached 92.

Inspect [the wing edges](Edges.png). Four samples are on the left and one on the right. The top row shows the moving view at 166064.75, the bottom the locked view at 166066.70. [Each 1080p crop](pictures.py) covers 96 × 48 pixels magnified six times. Small silhouettes can become hard-edged or lose part of a wing. These fixed-tier checks leave live detail changes and physical display review open.

## Conditions and records

The release players used x86-64 Linux, rustc 1.99.1, a Ryzen 9 5950X and a GeForce RTX 4090 with Vulkan driver 620.85.02. Each live visit opened a private headless Sway 1.12 session on an active desktop. Two adjacent virtual SDR outputs at scale one formed a 3840 × 1080 or 7680 × 2160 panorama. The configured modes were 60 Hz left and 120 Hz right. Balanced capped **both** at 60 fps with the moving idle camera, adaptive detail, 2,048 additional steering birds, seed 9801, fresh weather state, no audio and no capture requests. Scheduled allows spectacles to occur. Off uses `--natural`. Neither forces a reveal.

[Panel results](tables/panels.csv) use compositor presentation feedback joined to window timings by panel, frame and submission. Each interval belongs to its later picture, including the first in the window. Late means over 1.25 frame periods (20.833… ms), a hitch over two (33.333… ms). The target is 99% within the first allowance **on each panel**. Process CPU and relative pressure samples cover the nominal thirty seconds on a separate clock. Peak memory is the process high-water mark. No quiet baseline, power source, energy, thermal, battery, integrated or lower-power GPU, physical scanout, mixed HDR/SDR or sustained qualification was measured.

The archive groups the new readings as follows.

- `stock` contains eight 43-second visits. Start at 166040 for ten seconds of lead-in and leave three seconds for feedback. This matches the world interval, with a shorter steering and weather history than the original visits.
- `long` uses the original launch at 165840 and a 243-second stop, including the minute of warmup, 150 seconds to reach the window and the same feedback tail. These two visits use the stock player with diagnostics. One attempt with spectacles off ended at 166041.6, before the window. We repeated it from launch and kept the complete visit.
- `probes` uses the short launch with extra pass queries and steering timing. The native diagnostic log records CPU phases and the GPU time from first scene pass to last. The [study patch](passes.patch) replaces the two outer timestamps with a pair per pass and times `bank.expose` inside scene preparation. It sums repeated pass names within a submission. Missing passes contribute zero. Match asynchronous results by submission, steering by world time. GPU scene time includes gaps between passes and excludes the later window copy and scanout. Individual medians need not add up. Added queries and logging can affect pacing.
- `bench` contains 44 uncapped serial runs with two views, changing weather and spectacles off. Each warms for 30 frames, restarts the flight and measures 60 frames over one world second. Pool two runs in opposite build order. Full uses four foreground samples. The Low control uses ordinary scene timestamps. These runs wait for completion and exclude the compositor. Their planning time includes scene preparation.

## Repeat the analysis

From this folder with Python 3.11+, Node.js and an empty private directory in `RUN`, check the [numerical archive](readings.tar.xz) and reproduce the four tables without a GPU. The archive contains 101 files from twelve live visits and 44 serial runs. It omits application logs, saved weather, desktop identifiers and absolute pressure counters.

```sh
sha256sum --strict -c SHA256SUMS
mkdir -m 700 "$RUN/readings"
tar -xJf readings.tar.xz -C "$RUN/readings"
PYTHONPATH=.. python3 -BS summary.py "$RUN/readings" "$RUN/tables"
diff -qr tables "$RUN/tables"
node route.mjs
```

[The analysis](summary.py) checks [binary and pack hashes](builds.json), layout, settings, callbacks, diagnostic joins and benchmark frame clocks, path counts, draw counts and buffer sizes. Rebuild at the recorded revisions for a fresh trial. Compiler and build paths can affect new binary hashes.

Use the [earlier](../../native/evidence/pair/2026-12-28-retakes.json) and [revision](../../native/evidence/pair/2026-12-28-shelf.json) records for source IDs. The history before the squash is in [the original branch of #49](https://github.com/crowbaros/murmuration/pull/49/commits). The short live pairs used the revision binary (`old-shelf`) and `1772bfb019b2eda6098b5142d618c2ae66d5a2ee` (`main`). Use that latter tree for every control. In a disposable copy apply `passes.patch` from its root with `git apply`. For `retakes-probe`, `shelf-probe` and `main-probe`, take **only** `studies/fjord/source/river/stratus.frag` from `6728ea4`, `d3854e8` and `1772bfb` respectively before each release build. For `main-low4`, start clean at `1772bfb` and change only `Self::Low => 1` to `Self::Low => requested` in [Detail::samples](../../../../engine/src/quality.rs). Keep the same pack throughout.

For a short scheduled visit in the configured private session, use the [trial window setup](../windows.py) and [process sampler](../screen_visit.py) with this player invocation. Give each visit a new `OUT` directory. Add `--diagnostics "$OUT/trace.csv"` for the instrumented visits and `--natural` for off. To repeat the serial example at 4K, double each dimension and the second view’s horizontal offset. Other starts and tiers are in the benchmark table.

```sh
"$PLAYER" watch --pack "$PACK" --span --idle --stats --adaptive --flock 2048 \
  --fps 60 --moment 166040 --seed 9801 --stop-after 43 --state "$OUT/weather" \
  --timings "$OUT/windows.csv" --feedback "$OUT/feedback.csv"
"$PLAYER" bench --pack "$PACK" --size 3840x1080 \
  --panels 1920x1080+0+0,1920x1080+1920+0 --moment 166060 --seed 9801 \
  --weather changing --natural --flock 2048 --fps 60 --uncapped \
  --detail full --frames 60 --warmup 30 > "$OUT/bench.csv"
```

In probe builds collect the `passes,` and `steering,` lines from stderr. For the serial rows skip 30 warmup pass records and match the remaining frame numbers and GPU times to stdout. For the picture checks use the stock `PLAYER`, the `shelf-probe` and `main-low4` controls in `SHELF` and `FOUR`, NumPy, OpenCV and Pillow. Add `--locked` and change the output name for the shore film.

```sh
python3 ../../../../worlds/fjord/source/river/stratus_check.py "$PLAYER" "$PACK"
python3 pictures.py "$FOUR" "$PLAYER" "$PACK" "$RUN/pictures.csv"
python3 veil.py "$SHELF" "$PLAYER" "$PACK" "$RUN/veil.csv"
"$PLAYER" record --pack "$PACK" --moment 166064 --seed 9801 --weather changing \
  --natural --flock 2048 --detail low --size 1280x720 --fps 60 --frames 240 \
  --mp4 "$RUN/Moving.mp4"
```

*The Fjord — Below the high cloud*, Murmuration contributors, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. See the [Fjord credits](../../../../engine/README.md#credits) and [asset notices](../../FLIGHT.md#credits). OpenAI GPT-6.3-astra in Codex ran the native player, used NumPy and Pillow for the raw comparisons and crops, and encoded the review films with FFmpeg 9.1 and libx264. The films use lossy compression. [Checksums](SHA256SUMS) cover the evidence and scripts.
