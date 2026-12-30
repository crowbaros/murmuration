# From the film to a live wingbeat · 28 December 2026 UTC

In the [four-programme kit](../../../trial/README.md#keep-the-films-and-studio-together), pause **After rain** with **P**. Press **W** twice, **C** and then `.` to reach the clearing. **Ctrl+T** opens [Watch from](../../../../../studio/README.md#watch-from-a-picture) at `0:09:01`. Choose **Save scene…** or **Open paused**. Look for the first birds to turn across the snow. Tap `.` to follow them, **C** for the other camera and **Space** to fly on.

We used the [standalone](2026-12-28-flight.json) and [Void](2026-12-28-flight-void.json) players from `47f705c38d5053066ccd4bb4641a5838e9b7a695` with the same pack. The x86_64 Void player needs glibc 2.39. The local Base root supplied 2.41. These tests ran on a GeForce RTX 4090 with Vulkan driver 620.85.02, Sway 1.12 and private headless outputs in SDR.

## What reached the screen

On the moved standalone build, all [40 pictures](2026-12-28-flight-marks.csv) matched across two 1920 × 1080 mirrors at 60 and 120 Hz and the PNG returned by **F12**. The [comparison](../../../trial/README.md#compare-a-live-picture-with-a-film) used the uncompressed PNG selected from the recorder’s input. The video itself is lossy.

| Programme | Exact RGB matches | Pictures checked |
| --- | ---: | ---: |
| After rain | 12 | 12 |
| Ten flights | 19 | 20 |
| Light | 8 | 8 |

At `0:16:00` in Winter narrows, moving camera, **20 colour channels in 19 pixels differed by one level out of 255**. The check returned a nonzero status for that group. We kept this result and the original picture. The two late crossings at `17:40:09` matched exactly.

The earlier paused player from `5b705ea` gave the same 40 rows. We also repeated the original 360-frame Narrows cut from `0:10:00` using the player named in the recording credits, SHA-256 `3177d33cc52c74bdbb655dbe3e972430cc1f9dcbeb6cd1fe6cddc7ca918d012c`. We kept its raw stream and fed it through the [recorder’s filters](../../../trial/render_selections.py). Frame 180 of that stream, the new PNG, the gallery render and the live picture all agreed. The [earlier replay study](../../../trial/2026-12-27-replay/README.md) also observed one-level differences between two runs of one executable. The reason for the small difference in the archived PNG is unknown.

## From the viewer

The relocated kit checked all 16 films and 44 scenes. In each of the following visits mpv paused for Studio and showed the same frame and track on return. **Ctrl+Shift+S** in Watch from saved the expected scene at each time. The visits left the private weather directory empty.

- **After rain** opened at `0:09:01`. A step gave frame 272. We changed cameras, returned to the moving camera and resumed.
- **Ten flights** opened the crossing from shore at `17:40:09`, framed at 160%. Escape cancelled the approach before a native window opened.
- **Light** opened The Eclipse in the original light from shore at `0:12:18`. F12 matched the panel and the recorder’s input.
- **Long evening** switched cameras and opened the last frame, `19:59:29`. F12 matched the full panel. We used mpv’s local control socket to seek to frame 35,999 and check the return time.

All four example scenes in `moments/` also opened from renamed copies. In After rain, frame 271 matched the visit from the film. Frame 272 matched independent stills in both cameras. During The Stillness, frame 243, the following frame and its fixed view matched separate renders. Last light and the Long evening crossing matched the original pictures from Ten flights. The three PNGs saved from the renamed scenes matched their panels.

## Replay and capture

At 640 × 360 we steered two flights from launch through 20:00, drawing 35 pictures from each. For each one we compared a one-second clip at 30 fps and a second clip opened from a marked scene with the corresponding 30 unencoded frames. All four comparisons matched byte for byte. The two independent stills also matched.

| Flight | Clip start | Still | SHA-256 of 30 consecutive RGBA frames |
| --- | --- | --- | --- |
| Moving · spectacles off · 100% | `17:40:09` | `17:40.3` | `98105f3e6d0853fa7b1e63644b4b35085fb6e709250814d041e2248162ec1f90` |
| Shore · scheduled · 25% | `7:40:16` | `20:00` | `83a7d6be2b7e09c50cd254d5467fffc62a4a63dcd076fd32a0dded1d023f8344` |

Use the [long evening check](../../../../../studio/README.md#checks) with `--long-evening`. We ran its steps separately. The [shorter checks](../../../../../studio/check_capture.py) covered all six sizes through 3840 × 2160. In one comparison with a crop of the full render, 16 channels differed by more than one level, with a maximum difference of eight. The explicit panel and split views matched exactly.

On both builds the [Wayland checks](../../../../../engine/README.md#check-a-build) exercised desktop cancellation and dismissal, blanking, display changes, the visit timer, simulated battery changes, audio and F12. Both builds reproduced all 29 gallery images, illustrations and scenes. Both replayed 77 scenes including the four marked openings. The GTK checks covered the two cameras and both flock settings at launch and during the turn at 19.5 seconds.

The clean source passed 243 Rust tests, 23 native Python tests, 84 Studio tests and 187 JavaScript tests with the three binary bakes. The trial suite ran 356 tests with 15 skipped. Formatting, Clippy, Studio lint and 620 local links and anchors passed. We ran the two opt-in Rust checks separately and seven additional replay and shutter tests with the player. The separate CPU clearance probe used the trial lattice with seed 9801. It saw no water contact. It counted 16 missed close neighbours in 1,142,626 observations in the 2,048-bird downdraft and 552 in 10,799,666 in the 100,000-bird crosswind trial. The live steering limit remains 8,192.

## Local review files

Two archive passes of each staged folder produced identical bytes. Use the [Void instructions](../../../../../engine/README.md#package-a-void-build), [build settings](2026-12-27-highlights-void.md#repeat-the-build) and [Studio archive command](2026-12-28-light-void.md#repeat) with this revision and `Murmuration-Studio-Flight`. The last row identifies the checksum list in the uncompressed review kit.

| Contents | Bytes | SHA-256 |
| --- | ---: | --- |
| Void archive | 59,295,936 | `8246d662022ace1932de558378e61e12872c7ca0bf8fda10f651286629477984` |
| [Void checksum list](2026-12-28-flight-void.sha256) for nine files | 92,618,790 unpacked | `cc9967e2a7f9d55e4b23a10bf18260cf34141508e7564723858a50a4cefb8f45` |
| Standalone Studio archive | 63,000,460 | `74ea1572f815d1ab3385d476df02a5534b4f56c8f24222b3477cf02c6e37818d` |
| Studio checksum list for 90 files | 97,058,763 unpacked | `aa059002cd3a866497a77cd64582a81be09da9c5dd015b339e62bdb6cd068cc7` |
| Four-programme kit checksum list for 218 files | 6,437,394,914 | `a19bb484584fe3e41f076c34e37aea232ade846740b8e7c4979c093c16c9c2b1` |

This edition returns a PNG after F12. The picture menu and reuse of the paused flock came later. No CrowbarOS pin changed. These checks leave physical presentation, mixed HDR and SDR, real lock and sleep, a quiet desktop, power consumption and lower-power GPUs for separate review.

Builds, checks and comparisons by OpenAI GPT-6.3-astra in Codex.
