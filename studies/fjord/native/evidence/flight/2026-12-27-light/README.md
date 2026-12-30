# The first light · 27 December 2026 UTC

Look to the right of the [moving view](sunset-moving.mp4) as the snow comes into the light. A dark bank pours across the ridge. At eight seconds a second flight meets it above the gap in the mountains. [From shore](sunset-shore.mp4) the two flocks cross above the band of gold on the water.

These are **live Wayland recordings**. The first picture already contains the landscape. The [display pass](../../../../../../engine/src/blit.rs) raises the level from three eighths to the chosen light in 1.2 seconds. The birds keep flying. The rise belongs to idle playback and is absent from an ordinary recording.

Open [the moving scene](sunset-moving.json) or [the fixed scene](sunset-shore.json) in [Studio](../../../../../../studio/README.md#preview-idle-playback). Press **Ctrl+I** for a silent fifteen-second visit. Try **Watch** to stay longer. Each file sets Changing weather, 2,048 steering birds and no spectacles. Screen layout, flight quality and the preview timer stay out of the files. The recorded flights used a sixteen-second timer and a 30 fps cap.

## What reached the virtual output

Each camera made a separate visit on one private 1920 × 1080 Sway output at 60 Hz and scale 1, with full detail. Both submitted 481 pictures. The compositor discarded the first in each visit. Both recordings contain the subsequent 480 distinct pictures at their reported presentation times.

| Camera and measurements | Median interval | p95 | p99 | Longest | Longest difference between clocks |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Moving](sunset-moving.csv) | 33.38 ms | 35.45 ms | 39.14 ms | 45.05 ms | 8.66 ms |
| [Fixed](sunset-shore.csv) | 33.35 ms | 34.83 ms | 36.53 ms | 40.87 ms | 5.52 ms |

One moving interval ending 15.444 seconds into the film exceeded 1.25 times the 30 fps budget. All fixed intervals were within that allowance. Capturing a screen adds work. These two short recordings describe the pictures in these files.

An independent client connected only to the temporary headless compositor. It read the single output with `ext-image-copy-capture-v1`, without a pointer. It used a shared memory buffer, recorded each image event time and saved top-first RGB. We dropped the black images before and after the landscape. Every remaining sample had a unique nearest `wp_presentation` report, with both clocks relative to their respective first picture. The greatest difference was less than half the shortest interval on either clock. The MP4 timestamps follow those reports to the nearest microsecond. The frame tables include the original RGB hashes, means and channel peaks before scaling or video encoding.

## Two screens in the same light

We chose a fixed view at world second 383600 with Clearing weather, spectacles off, quarter speed, a 30 fps cap and a [61% highlight limit](../../../../../../engine/README.md#limit-highlights). We mirrored the scene on two virtual 640 × 360 screens at 60 and 75 Hz. Each cell gives the brightest encoded channel on a 0–255 scale. Both screens gave the values shown at all four targets.

| Player | First visible | 300 ms | 600 ms | 1,200 ms |
| --- | ---: | ---: | ---: | ---: |
| 1 · Earlier standalone | 155 | 155 | 155 | 155 |
| 2 · Revised standalone | 58 | 73 | 106 | 155 |
| 3 · Revised Void | 58 | 73 | 106 | 155 |

All [78 samples](light.csv) include the start and end of the read relative to receiving the first submission report. We read the panels in succession. Some intermediate samples differ by one level between builds. The light reached the same ceiling even at quarter speed. These measurements cannot establish simultaneous physical scanout or panel brightness in nits.

## The first 1.2 seconds at 4K

For the timing run we removed screen capture. We played the [snow ridge opening](../2026-12-27-arrival/README.md) six times per build at each setting on one 3840 × 2160 virtual 60 Hz display, scale 1. Each adaptive visit started at 209076, with seed 9801 and spectacles off. The two settings used 1,024 steering birds at 30 fps and 2,048 at 60 fps. All 24 four-second visits stayed at full detail and discarded the initial picture. The [per-visit table](play.csv) and [submission and presentation rows](frames.csv) retain all 4,344 submissions.

| Cap | Player | Median first submission | Intervals | Median | p95 | p99 | Longest | Over nominal budget |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 30 | 1 | 1,028 ms | 215 | 33.29 ms | 34.16 ms | 34.58 ms | 34.89 ms | 94 |
| 30 | 2 | 1,010 ms | 216 | 33.29 ms | 34.23 ms | 34.72 ms | 35.04 ms | 89 |
| 60 | 1 | 1,003 ms | 432 | 16.61 ms | 17.07 ms | 17.55 ms | 20.35 ms | 173 |
| 60 | 2 | 1,019 ms | 432 | 16.61 ms | 16.94 ms | 17.31 ms | 19.79 ms | 175 |

The first-submission value comes from the player's elapsed clock. The remaining columns pool presentation intervals ending within 1.2 seconds of the first presented picture, before rounding. The light itself starts at the first presentation request. All 1,295 measured intervals were within 1.25 times budget. The sample is too short to draw a conclusion about sustained performance.

## Leaving during the rise

The [desktop protocol](../../../../../../ARCHITECTURE.md#desktop-idle-session-v1) ran on a 1920 × 1080 output at 60 Hz and a 1440 × 900 output at 75 Hz and 125% scale. In Balanced mode we withdrew the visit as soon as both panels reported a picture, or after power went off on both virtual outputs for half a second. Four visits per case alternated a byte on the private pipe with end of file. Every visit exited successfully and left one weather checkpoint.

| Stop | Earlier median and range | Revised median and range |
| --- | --- | --- |
| Both panels submitted | 107.81 ms (105.29–110.92) | 105.13 ms (102.58–117.80) |
| Blanked | 110.07 ms (108.44–121.82) | 109.45 ms (102.96–111.61) |

These [16 measurements](leave.csv) run from withdrawal to process exit including cleanup. The desktop can return or lock independently of that cleanup. No authentication, physical display sleep or lock policy was exercised.

## Repeat

The tests ran on an active Linux desktop with one GeForce RTX 4090, Vulkan driver 620.85.02, Sway 1.12 with headless outputs and SDR. Both standalone players and the unpacked Void player ran on this host. No measurements of power, thermals, lower-power hardware, physical joins or HDR were made here.

| Input | Revision | SHA-256 |
| --- | --- | --- |
| 1 · Earlier | `d5276f8` | `dd9bba9234eb7d307053f4dd11ab96e1520ab408a061350930759771d0f4bc0f` |
| 2 · Revised | `4568968` | `d26e875eca0ce65d4009bba26cd308870329ece0fb8cd019b24a9fab091a5d8f` |
| 3 · Void | `4568968` | `7e7918cb27283808b89f5e13325c31705a85f88ba5fdd6d4a206ecad80a2d372` |
| Fjord.pack | All | `7599397113be1b607d7bc65ad6c6a8a8d1b264339f8786ba1550249b9cecde9a` |

Run from this directory with Python 3.11+, FFmpeg and ffprobe. The [verification](verify.py) checks the review films against the measured times, counts distinct decoded frames and recomputes the opening statistics.

```sh
sha256sum --check --strict SHA256SUMS
python3 -B verify.py
```

To repeat the [trials](visits.py), set the input paths below and choose a new parent directory for the results. Use Sway with GLES, swaymsg and grim. The final command shows the moving shot on your Wayland display. Add `--locked` to watch it from shore. The player will also stop on input.

```sh
mkdir "$OUT"
python3 -B visits.py light "$OUT/light" "$PACK" "$EARLIER" "$REVISED" "$VOID"
python3 -B visits.py play "$OUT/play" "$PACK" "$EARLIER" "$REVISED" --rounds 6
python3 -B visits.py leave "$OUT/leave" "$PACK" "$EARLIER" "$REVISED"
"$REVISED" watch --pack "$PACK" --idle --fullscreen --moment 386529 \
  --flock 2048 --seed 9801 --natural --fps 30 --stop-after 16
```

## Credits

*The Fjord — The first light*, Murmuration contributors, [CrowbarOS / Murmuration](https://github.com/crowbaros/murmuration), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. See the [native credits](../../../../../../engine/README.md#credits) and [Fjord sources and notices](../../../../FLIGHT.md#credits). OpenAI GPT-6.3-astra in Codex directed and measured both visits with the existing Fjord assets and player 2. FFmpeg 9.1 and libx264 encoded the silent SDR films directly from the live pictures. The 960 × 540 review copies use Lanczos reduction, 4:2:0 colour and limited-range BT.709. We corrected the colour tags without changing the decoded pixels, timestamps or durations. Fine detail is softer than the original. [Checksums](SHA256SUMS) cover both films, the two Studio scenes, scripts and measurements. Full-size masters stay outside Git.
