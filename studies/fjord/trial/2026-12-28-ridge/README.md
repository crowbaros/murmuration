# Above the water · 28 December 2026 UTC

[Climb above the cloud](Moving.mp4) or [stay on shore](Shore.mp4). **Earlier flight is above, revised flight below.** Follow the dark hollow in the cloud. Three seconds in, look for the lowest birds in the bank. At five seconds, watch them turn in front of the waterfall.

Both halves show the same instant. These are seven-second excerpts from offline Vulkan renders. The [previous](../../native/evidence/pair/2026-12-28-water.json) and [revised](../../native/evidence/pair/2026-12-28-ridge.json) players drew the same pack at 1920 × 1080 SDR with four foreground samples, one pose per frame and 60 fps. Both used seed 9801, changing weather and 2,048 steering birds advanced from launch. The high flights use the Divide cue. The four low flights have spectacles off.

## Six moments

Open a scene with the matching native player. Each pair has the same clock, light, weather and flock. The mark counts minutes, seconds and frames at 30 fps. The camera can continue from there.

| Flight | Start | Seconds in flight | Moving | Fixed |
| --- | ---: | ---: | --- | --- |
| The Divide | 990 | 94–102 | [1:37:00](scenes/Ridge-Moving.json) | [Shore](scenes/Ridge-Shore.json) |
| Over the valley | 990 | 107–113 | [1:49:00](scenes/Glacier-Moving.json) | [Shore](scenes/Glacier-Shore.json) |
| Dark water | 10776 | 8–17 | [0:12:00](scenes/Dusk-Moving.json) | [Shore](scenes/Dusk-Shore.json) |
| White ribbon | 383600 | 308–317 | [5:12:00](scenes/Waterfall-Moving.json) | [Shore](scenes/Waterfall-Shore.json) |
| Around the cape | 84584 | 8–17 | [0:12:00](scenes/Cape-Moving.json) | [Shore](scenes/Cape-Shore.json) |
| Lifting away | 37992 | 8–17 | [0:12:00](scenes/Turn-Moving.json) | [Shore](scenes/Turn-Shore.json) |

Each of the [twelve marked pictures](marks.csv) matched its raw 1080p frame byte for byte in both the revised host and [Void](../../native/evidence/pair/2026-12-28-ridge-void.json) builds. Both rejected a scene from the earlier flight. Keep the matching player for each edition. The [Void file list](../../native/evidence/pair/2026-12-28-ridge-void.sha256) identifies the staged files. Playback here used the host graphics stack.

## The high cloud

The old [cloud shader](../../../../worlds/fjord/source/river/stratus.frag) started its depth samples afresh at each ray’s entry into the cloud. It sampled only the middle of each interval, leaving repeated gaps that read as horizontal waves. A shifting offset broke the lines into specks. The new samples lie on planes travelling with the wind. Four neighbouring pixels together cover the interval between planes, right up to the mountain. The calculation uses one frame at a time.

The [regression test](../../../../worlds/fjord/source/river/stratus_check.py) measures cloud detail over 16 poses at 60 fps, including the view from shore. In the moving 960 × 540 Vulkan picture at 97 seconds, fine grain fell from 1.185 to 0.477, narrow horizontal bands from 1.158 to 0.436 and their frame-to-frame change from 0.162 to 0.046. Large forms still moved and retained their contrast.

For a separate comparison, [sample.py](sample.py) integrates up to 576 depth intervals at their midpoints in the OpenGL study. It uses the same terrain, weather, light and final colour as the flight under test. This is a numerical reference for the same cloud model. The films use the production shader. The measurements below are the mean per-picture root mean square differences in 8-bit BT.709 luma levels before encoding.

| 15 times in both cameras at 1080p | [Earlier](previous/clouds.csv) | [Revised](current/clouds.csv) |
| --- | ---: | ---: |
| Cloud and its edge | 3.500 | 0.724 |
| Dense interior | 3.020 | 0.713 |
| Outer cloud, 28 pictures | 4.342 | 0.746 |
| Fine grain in the interior | 0.842 | 0.307 |
| Narrow horizontal bands in the interior | 1.058 | 0.210 |

We used the dense reference’s opacity above 1/255 and expanded it by five pixels. For the interior we took opacity above 160/255 and removed four pixels at its edge. Two views were entirely inside. The whole-cloud error fell in 29 of 30 views. At 57 seconds in the moving camera it rose from 0.558 to 0.759, concentrated in the thinner cloud.

We compared [earlier motion](previous/motion.csv) with [revised motion](current/motion.csv) in 960 × 540 pictures at 60 fps, with a three-pixel margin. It includes both ends of each interval. From 55 to 59 seconds the error rose from 0.517 to 0.736. During a rainy climb at 91280 + 15–17 s, seed 11322, it rose from 0.260 to 0.339. On the moonlit descent at 165900 + 140–142 s it fell from 0.432 to 0.380. The average error in the change between successive frames was under half a level in all six samples. In 15 more Divide flights, each at 30% of its own duration, all 15 seeds improved. Their mean fell from 3.143 to 0.614.

## Where the black line came from

The [flight path](../../../../worlds/fjord/source/river/birds.vert) squeezed the lowest birds towards a shared height just under six metres. At a distance that put thousands of birds on the same two rows. The turn now travels across the bank and through its depth. Each bird has its own clearance. A deeper dive brings the bird up on the far side of the turn. The change preserves the birds and their opacity.

The [flight check](../../../../worlds/fjord/source/river/crossing_check.py) follows individuals through all six ordinary bank shapes. We sampled eight crossings in each camera at 17 instants spanning one second, centred on the turn. The table shows the largest number of projected centres in two adjacent rows anywhere in the picture during that second. The last column gives the fewest revised centres below 24 m over the same interval in the fixed view.

| Flight | Birds in bank | Moving, earlier → revised | Fixed, earlier → revised | Still low |
| --- | ---: | ---: | ---: | ---: |
| Dark water | 19,732 | 5,655 → 430 | 5,655 → 435 | 10,361 |
| White ribbon | 7,663 | 1,098 → 178 | 1,189 → 240 | 4,100 |
| Around the cape | 22,977 | 4,264 → 363 | 5,577 → 591 | 13,186 |
| Lifting away | 18,916 | 2,346 → 319 | 3,047 → 456 | 6,260 |

In all sixteen views the [revised banks](current/crossings.csv) had lower peaks than the [earlier banks](previous/crossings.csv). The number of in-frame centres at the marked instant stayed the same in every pair. The fastest revised vertical speed was 12.52 m/s and the largest vertical acceleration 7.99 m/s², estimated by finite differences.

We also sampled one world day from shore every four seconds, with spectacles off. At 6,080 of the 21,600 instants, 6,792 ordinary bank samples had centres between 64% and 85% down the picture. The [earlier](previous/day.csv.xz) and [revised](current/day.csv.xz) passes had the same banks and the same in-frame counts. Both had about 7.63 million centres in the strip. The median two-row peak stayed at 25. The 99th percentile fell from 547 to 405 and the maximum from 5,453 to 754. Thirty samples reached 1,000 before the change and none did afterwards. These counts describe the authored banks before terrain occlusion. They exclude the separate steering flock and do not measure visible black pixels.

## Frame cost

The [serial Vulkan runs](timing.csv.xz) used a GeForce RTX 4090, driver 620.85.02, at full detail. We ran each pair twice in opposite order. Each run used 45 warmup frames and 180 measured frames. The clock advances by 1/60 s each frame. The benchmark waits for each frame to complete, with no frame cap, window or presentation. Each percentile uses the lower observation at index `floor((n − 1) p)` in the 360 pooled observations for that build, size and shot.

| View and offset | 1080p p50 / p95 ms, earlier → revised | 4K p50 / p95 ms, earlier → revised |
| --- | ---: | ---: |
| Climb, 20 s | 5.53 / 6.29 → 5.99 / 6.74 | 5.35 / 6.09 → 5.71 / 6.95 |
| In cloud, 39 s | 5.95 / 6.66 → 5.69 / 6.45 | 5.89 / 6.64 → 5.72 / 6.33 |
| Divide, 96 s | 4.92 / 5.87 → 5.27 / 6.32 | 4.75 / 5.79 → 5.37 / 6.49 |
| Descent, 304 s | 6.01 / 6.69 → 7.40 / 8.05 | 6.10 / 6.79 → 6.87 / 7.55 |
| Divide from shore, 96 s | 4.05 / 5.35 → 4.26 / 5.96 | 4.29 / 5.49 → 4.31 / 6.21 |
| Dark water, 10 s | 3.71 / 4.88 → 3.78 / 4.95 | 4.13 / 4.93 → 3.96 / 4.61 |
| White ribbon, 310 s | 4.64 / 5.66 → 4.78 / 6.32 | 5.21 / 6.22 → 4.93 / 6.11 |

The largest increase in median frame time was 1.39 ms on the 1080p descent. The median fell inside the cloud at both resolutions. The largest revised p99 was 8.94 ms at the 4K waterfall. The high cloud uses a separate buffer whose sampling density depends on the output height. These results measure short sequences on one board. They do not establish sustained cadence, battery use, noise, HDR or performance on lower-power hardware.

Each benchmark starts steering at its first frame. The first five use opening 990 with `--cue divide`. Add `--locked` for shore. For Dark water and White ribbon use `--natural` at openings 10776 and 383600. Times, path counts and draws matched across the two builds and both passes at each resolution.

The [native reference check](../../../../engine/tests/reference.py) compared [19 pictures](reference.json) at 1080p. The largest mean difference from OpenGL was 0.310 levels. A split Vulkan render differed from its whole frame by at most four levels in the 16 columns around the join. One pixel outside that strip in Gaze differed by more than five. The [large OpenGL panel check](../../../../worlds/fjord/source/river/panel_check.py) compared 432 crops at four canvas sizes, including 11520 × 2160 and a landscape and portrait pair. The largest difference at a join was six levels. A rendered join cannot establish physical scanout timing.

## Repeat

Use Python 3.11 or later, FFmpeg and ffprobe. The [verifier](verify.py) checks the [digests](SHA256SUMS), raw-frame identities, measurements, times and native build records. It decodes both movies. For fresh measurements use a [baked copy](../../FLIGHT.md#build) of each revision with Node.js, ModernGL, OpenCV, NumPy and EGL. Set `RIVER` to its `studies/fjord/source/river` directory. Set `PLAYER` to the verified player, `PACK` to its pack and `RUN` to a private work directory.

```sh
python3 -BS verify.py
python3 sample.py "$RIVER" "$RUN/observations"
python3 "$RIVER/stratus_check.py" "$PLAYER" "$PACK"
python3 "$RIVER/crossing_check.py"
"$PLAYER" watch --pack "$PACK" --replay scenes/Ridge-Moving.json --at-mark
"$PLAYER" record --pack "$PACK" --replay scenes/Waterfall-Shore.json --at-mark \
  --size 1920x1080 --fps 60 --frames 1 | sha256sum
"$PLAYER" bench --pack "$PACK" --size 1920x1080 --flock 2048 --seed 9801 \
  --weather changing --moment 990 --cue divide --at 96 --fps 60 \
  --warmup 45 --frames 180 --uncapped > "$RUN/ridge.csv"
```

For the films, use `record` with the openings and offsets above, `--from-launch`, the full length at 60 fps and `--locked` for shore. Use `--natural` instead of `--cue divide` for the four low crossings.

*The Fjord — Above the water*, Murmuration contributors, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. OpenAI GPT-6.3-astra in Codex adapted the project’s cloud shader and flight paths, directed and measured these offline studies and cropped the films. The [concept studies](../../../../art/README.md) informed the light. See the [source and lunar credits](../../FLIGHT.md#credits), [native credits](../../../../engine/README.md#credits) and [asset policy](../../../../ASSETS.md). The Moon uses Ernie Wright’s [CGI Moon Kit at NASA’s Scientific Visualization Studio](https://svs.gsfc.nasa.gov/4720/), the LROC WAC Color Mosaic from Arizona State University and Lunar Orbiter Laser Altimeter elevation data from NASA Goddard. The visible hemisphere was reprojected and graded for The Fjord.

FFmpeg 9.1 and libx264 encoded the silent 60 fps BT.709 films. Each half is an unscaled 896 × 304 crop. The Divide runs from 95.5 to 98.5 seconds at moving origin (246, 674) or fixed (417, 776). Dark water runs from 11 to 13 seconds at (684, 498) or (672, 594). White ribbon runs from 311 to 313 seconds at (1024, 674) or (1004, 618). Coordinates count from the upper left.
