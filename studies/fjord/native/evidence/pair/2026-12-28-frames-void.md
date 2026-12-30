# From a paused picture to a clip · 28 December 2026 UTC

Open `moments/long-evening.json` in the [Studio review copy](../../../../../studio/README.md#make-a-local-review-copy). Choose **Open paused** and wait for the bank to cross the water. Press **F12**. Open **17:40:09** beside the picture, choose **Record clip…** and preview the first frame. The birds have already flown the first seventeen minutes.

The [standalone](2026-12-28-frames.json) and [Void](2026-12-28-frames-void.json) players came from `8a5f45bafcecf8094a28b0e01263736ef0144b4b`. Both used the same pack on a GeForce RTX 4090 with Vulkan driver 620.85.02. Live checks used private headless Sway 1.12 outputs in SDR on an active desktop.

## One approach

The [capture check](../../../../../studio/check_capture.py) used `--from-picture` from `00d4010` with the relocated standalone player and from `c58aa48` with the unpacked Void player. Two separate reference flights steered 2,048 birds from launch through 20:00, drawing 35 pictures each. The player then opened each selected picture paused on 640 × 360 mirrors at 60 and 120 Hz. Both mirrors, the PNG returned by F12 and the second preview matched the corresponding frame. Both windows closed before the preview. Only one approach appeared in the progress log per visit.

| Player | Flight | Mark | To first picture | Another preview | One-second clip |
| --- | --- | --- | ---: | ---: | ---: |
| Standalone | Moving · spectacles off · 100% | `17:40:09` | 59.17 s | 3.77 s | 4.17 s |
| Void | Moving · spectacles off · 100% | `17:40:09` | 59.40 s | 4.18 s | 4.42 s |
| Standalone | Shore · scheduled · 25% | `7:40:16` | 29.99 s | 4.74 s | 5.47 s |
| Void | Shore · scheduled · 25% | `7:40:16` | 27.00 s | 4.01 s | 4.27 s |

These are single wall-clock observations, including renderer setup. Other checks ran during the Void visit, so the numbers cannot rank the builds. We measured the first picture to the player’s readiness report. For the clip, we copied all 30 RGBA pictures entering FFmpeg and compared them byte for byte with consecutive reference samples. The two SHA-256 values match the [previous direct recordings](2026-12-28-flight-void.md#replay-and-capture). The encoded MP4 uses lossy compression.

## Checks on the unpacked builds

The clean archive passed 250 Rust tests with two opt-in checks omitted, 23 native Python tests, 86 Studio tests and 187 JavaScript tests with the three bakes. The trial suite ran 356 tests with 15 skipped. Formatting, Clippy, Studio lint and 630 local links and anchors passed.

Both unpacked players passed twelve checks each. These covered returns after rain, Wayland and screen changes, seasons, a private audio sink, F12, the timer, simulated power changes, scene files, artwork, the Studio controls and capture. Both round-tripped 77 scenes and reproduced all 29 gallery pictures. For each player **Ctrl+S** matched continuous flight at launch and at 19.5 s with both cameras, with 2,048 steering birds and with steering off. All six picture sizes passed the turn, preview and one-second clip comparisons.

In the relocated four-programme kit, mpv reached the same reference frame in each programme after changing the view. In **After rain**, **Ctrl+T** opened Studio at `0:09:01`. The saved scene contained the same choices and mark. The F12 PNG matched every RGB pixel on the 1920 × 1080 panel. After closing Studio we found the same paused picture in mpv and no weather checkpoint.

A later check found a small discrepancy in this player at `0:08:03` of The Stillness. A moving 1024 × 576 picture with 2,048 steering birds and the weather cycle at minute 240 differed from a continuous recording. The air clock moves by less than a microsecond as the birds stop. The player could reuse an earlier fraction of a steering tick. The [exposure regression test](../../../../../engine/src/flight/steps/tests.rs) and fix arrived in `33d4c70`, along with stepping backwards.

## Local files

Two archive passes of each staged folder produced identical bytes. See the [Void instructions](../../../../../engine/README.md#package-a-void-build), [build settings](2026-12-27-highlights-void.md#repeat-the-build) and [Studio archive command](2026-12-28-light-void.md#repeat) with this revision and `Murmuration-Studio-Frames`. The Void build needs glibc 2.39. The checked Base root supplied 2.41. The Studio directory contains its checksum list and 89 entries. The film kit includes a root list of 107 entries and four programme lists covering the remaining 110 files. The final row identifies the checksum list for the [four programmes and Studio](../../../trial/README.md#keep-the-films-and-studio-together).

| Contents | Bytes | SHA-256 |
| --- | ---: | --- |
| Void archive | 59,301,260 | `32d714e1627eac744414c90e374c4dfbd7cec2338c6dab685aefa79c383bcbb0` |
| [Void checksum list](2026-12-28-frames-void.sha256) for nine files | 92,637,814 unpacked | `681d91e6830f69da1b70b34edf7bf44028dbaaa6a292f4b5ddbafd0ce4e4be42` |
| Standalone Studio archive | 63,011,984 | `45258e15b7d283797651db87f490b91c6cb84b3685e7ef1c2a2ab5d8c41f416a` |
| Studio checksum list · 90 files in folder | 97,088,725 unpacked | `5b49d78b822e58e107913924d6f63673e7d0c1984c9f956175ef0221d282866a` |
| Four-programme checksum list · 218 files in folder | 6,437,426,670 | `aa49391cc8218da1e3cecbe843445e001cd445feea4742ac4461ad37995429bc` |

These were local builds. No CrowbarOS pin changed. Physical presentation, HDR, real lock and sleep, battery drain, quiet-desktop power and lower-power GPUs remain open.

Builds and comparisons by OpenAI GPT-6.3-astra in Codex.
