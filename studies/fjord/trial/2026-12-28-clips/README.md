# One picture from The Last Bird · 28 December 2026 UTC

**The first still from a finished clip took a median 1.32 seconds with the flock held, down from 44.56 seconds after a fresh approach.** The wait fell in all six pairs. Keeping the flock cost a median 223 MiB of resident memory while the player waited after recording.

Watch [the moving camera](../../native/evidence/flight/2026-12-28-guide/Moving.mp4) or [the view from shore](../../native/evidence/flight/2026-12-28-guide/Shore.mp4). At six seconds, look for the wing opening in one and the flock crossing the Moon in the other. These are half-size viewing copies of the thirty-second films. The trial used the first twelve seconds at full size.

## A clip and three pictures

The [same player](../../native/evidence/pair/2026-12-28-playback.json) recorded from `13:30:10` with 2,048 steering birds, changing weather, seed 9801 and scheduled spectacles. In one take it exited after the film. In the other it kept the starting flock for [pictures from the paused film](../../../../studio/README.md#play-a-clip-before-saving). The first still came one frame after the turn, the second one frame before it. We changed cameras for the third.

| Request | Fresh approach | Held from the clip | Pairs faster when held |
| --- | ---: | ---: | ---: |
| Record a twelve-second film | 53.795 s | 53.756 s | 3 of 6 |
| Picture 182 at `13:36:11` | 44.561 s | 1.322 s | 6 of 6 |
| Picture 180 at `13:36:09` | 1.125 s | 1.010 s | 6 of 6 |
| Picture 181 at `13:36:10`, opposite camera | 1.495 s | 1.533 s | 0 of 6 |
| Whole sequence | 101.856 s | 57.568 s | 6 of 6 |

The [readings](timings.csv) alternate which method went first across three pairs per camera. Picture numbers start at one. The fresh player kept its flock after the first still, so both methods could step straight to the second and third pictures. Each row gives the median of the six waits or six sequence totals. Timing ends at process exit or `shot-ready` after the renderer releases its resources. It excludes Studio display and time spent choosing a picture.

After the first still the fresh player used a median 204 MiB and the held player 462 MiB. After the third the medians were 511 and 531 MiB. These Linux resident sizes exclude dedicated video memory and other processes. The machine was active, with builds running during some captures. The run measures offline waits and cannot establish live cadence, power or a quiet-desktop baseline.

## What matched

Every one of the twelve MP4 files and 36 PNGs matched the corresponding file saved through Studio, byte for byte. Each decoded still also matched the original [uninterrupted flight](../../native/evidence/flight/2026-12-28-guide/README.md#what-matched). The interactive moving-camera check ended at a missing test setting after saving the files. The separate file and frame checks below used those saved files. A separate return to the viewer left no weather checkpoint.

| Studio clip | Raw pictures matching the flight | Decoded luma identical to the longer film | Nearest in time by luma error | Lowest luma PSNR |
| --- | ---: | ---: | ---: | ---: |
| [Moving](Moving.csv.xz) | 360 of 360 | 323 | 360 | 48.61 dB |
| [Shore](Shore.csv.xz) | 360 of 360 | 320 | 360 | 46.92 dB |

For each Studio recording we copied the 1920 × 1080 RGBA frames sent to FFmpeg. Starting at zero-based frame 24,310 of the flight, every digest matched. After H.264 compression we compared each decoded luma plane to its counterpart in the [full-size master](../../native/evidence/flight/2026-12-28-guide/video.csv) and to the immediate neighbours available in that film. All 720 planes were closer to the correct instant. A luma match alone cannot establish identical colour.

## Repeat

Use the [timing check](../README.md#time-a-still-from-a-finished-clip) with three repeats and the [decoded comparison](../README.md#check-the-saved-mp4-against-a-longer-film) with both cameras. Run `sha256sum --strict -c SHA256SUMS` and `python3 -BS verify.py` here to check the readings, recalculate the medians and compare the saved hashes with the flight. The [compressed tables](verify.py) add the flight frame and encoder input digest to each decoded comparison.

The standalone build used Rust 1.99.1 in release mode on x86-64 Linux, a GeForce RTX 4090 with Vulkan driver 620.85.02 and FFmpeg 9.1 with libx264. The films used 30 fps, limited-range BT.709 SDR and no audio. The [Void build](../../native/evidence/pair/2026-12-28-playback-void.json) and [its file list](../../native/evidence/pair/2026-12-28-playback-void.sha256) identify the companion archive. The timing comparison used only the standalone player.

[Checksums](SHA256SUMS) · Measurements by OpenAI GPT-6.3-astra in Codex.
