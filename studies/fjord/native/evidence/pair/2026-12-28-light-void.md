# Keep the turn while changing cameras · 28 December 2026 UTC

Follow [the crossing](../../../trial/2026-12-27-crossings/README.md) in Long evening with **Spectacles → None**. Press **Ctrl+S** in [Studio](../../../../../studio/README.md#save-a-still-or-a-clip), enter `17:40.3` and press **Ctrl+F**. Frame the bank at **160%** zoom, **60%** across and **70%** down. Set the picture size to 1920 × 1080. Preview the still and go back to try the other camera. Once the flock reaches the turn, [the player keeps it there](../../../../../engine/README.md#keep-a-shot-for-another-camera) between previews.

The [standalone build](2026-12-28-light.json), [Void build](2026-12-28-light-void.json) and Studio came from a clean source archive of `14fb8487521fe42f0a5c9f994e07ed7adfea8038`. Both builds used the same pack. Compare [The Eclipse and The Passage](../flight/2026-12-28-softer/README.md) for the two lighting treatments.

## Capture from Studio

In four private GTK sessions we opened Save still or Record clip by keyboard, entered the time and used the fixed viewfinder. Each session kept one native player through framing, both full-size previews and the local file chooser. The second preview used the camera we saved. The opening in Studio stayed unchanged.

| Saved view | First viewfinder | Other camera | Chosen camera | Encode |
| --- | ---: | ---: | ---: | ---: |
| Moving still | 74.89 s | 4.24 s | 4.36 s | — |
| Shore still | 71.08 s | 4.89 s | 4.57 s | — |
| Moving clip | 71.69 s | 5.07 s | 5.95 s | 16.41 s |
| Shore clip | 73.60 s | 7.31 s | 5.06 s | 10.97 s |

Times run from Studio starting the request to the entry of its completion callback. The first column includes steering 2,048 birds from launch and drawing a 960 × 540 viewfinder. The two previews draw at full size. Encoding includes rendering the clip, recording a copy of the raw input for verification and writing the MP4. Each still was saved directly from the preview. During three seconds of waiting after each viewfinder, the player used zero measured CPU ticks at 100 ticks per second and its open descriptor count stayed constant.

Each row is one observation on a Ryzen 9 5950X with other rendering and tests running. The first preview of a late shot can still take over a minute. These timings do not predict the wait on another machine.

Both PNG files were byte-identical to their previews and matched frame 90 of their own clip before compression. With seed 9801, Changing weather and full speed, all 480 encoder inputs from `17:37.3` matched the [independent flight and sequence digests](2026-12-27-clock-void.md#pictures) in the earlier study. Each silent BT.709 film contained 240 pictures at 30 fps. The moving file was 6,153,898 bytes and the shore file 8,069,234 bytes.

A separate pair of twelve-second edits started at `17:34.3`. Of the 240 common raw frames per camera, 225 matched the reference byte for byte in flight and 229 from shore. For every common frame in both edits, the decoded RGB picture was closer to its own reference than to the preceding or following picture. The mean absolute difference per channel at the correct instant ranged from 1.25 to 1.46 levels out of 255.

In a fresh comparison we read both the twelve-second recording and the sampled flight as raw RGBA. The locations of the differences changed. Two moving frames differed at 11 pixels in total and two shore frames at 12 pixels, with a peak of one colour level. We kept only hashes for most raw frames of the first edits, so these counts apply only to the fresh comparison.

## Playback and checks

The players ran locally with a GeForce RTX 4090, Vulkan driver 620.85.02 and private Sway 1.12 outputs in SDR. Both reproduced all 23 scene files, full-size PNGs and [published illustrations](../../../../../studio/scenes/SHA256SUMS). The 21 earlier scenes and illustrations were unchanged.

- Each player passed the [two-screen checks](2026-12-27-seasons-void.md#pictures-and-playback). With softer light, [F12](../../../../../engine/tests/snapshots.py) matched the still and both mirrored views for The Eclipse and The Passage.
- The [power test](../../../../../engine/tests/power.py) simulated battery changes. Both displays followed caps of 60, 30 and 60 fps. Pause and display sleep stopped reads. Escape ended a visit even during a blocked read.
- The [GTK checks](../../../../../studio/check_wayland.py) passed with fixtures and the moved standalone bundle. All eight stills saved with **Ctrl+S** at launch and 19.5 seconds matched uninterrupted flight in both cameras with 2,048 steering birds and with steering off. Comfort defaults survived restart, stricter scenes and an explicit Forget. Opening a timecode offered the editor without starting playback.
- On a 320 × 360 output we opened June dawn from a renamed scene. Pointer movement ended the first idle preview. With motion ignored the second returned in 15.14 seconds. A click ended the third. **F12** in ordinary playback returned a picture. This directed opening left no weather checkpoint.
- The [capture checks](../../../../../studio/check_capture.py) exercised all six picture sizes. The two framed views matched their explicit panels and split renders. In the first crop, 16 colour channels differed from the full picture by more than one level, with a peak of eight. The second crop matched. At 640 × 360 the long check matched both stills at 17:40.3 and 20:00, all 30 frames from 17:40.3 and all 30 quarter-speed frames starting at `7:40:16`.

The Void binary needs glibc 2.39. The reference x86_64 Base root provided 2.41. Installation, actual lock and display sleep, physical joins, mixed HDR and SDR, a quiet desktop, real battery drain and lower-power hardware still need separate trials. No Base pin changed.

## Repeat

Use the [staging instructions](../../../../../engine/README.md#stage-a-tested-pair), [Void settings](2026-12-27-highlights-void.md#repeat-the-build), [gallery comparison](2026-12-27-seasons-void.md#repeat-the-comparison) and [Studio checks](../../../../../studio/README.md#checks) with this revision. Include `--long-evening`. To repeat the independent comparison, use the [offsets in the earlier study](2026-12-27-clock-void.md#pictures). For the longer edit, compare samples 0 through 239 with frames 90 through 329 of the twelve-second recording.

[Bundle Studio](../../../../../studio/README.md#make-a-local-review-copy) as `Murmuration-Studio-Light`. In its parent directory run

```sh
tar --format=gnu --sort=name --mtime=@0 --owner=0 --group=0 --numeric-owner \
    -cf - Murmuration-Studio-Light | xz -T1 -6 > Studio.tar.xz
```

GNU tar 1.35 and XZ Utils 5.8.5 gave identical archives on two runs of each staged directory. The archives stay outside Git. A new build can produce different bytes.

| Contents | Bytes | SHA-256 |
| --- | ---: | --- |
| Void review archive | 59,271,512 | `639886b183fa24d1300b21d5e8065045b6171590dbe2008a90af008f0118264b` |
| [Nine unpacked files](2026-12-28-light-void.sha256) | 92,510,390 | `35180394abd922cb0d60fe7daa4585add895b4a4a45f5df7b57a910052a40dca` for the checksum list |
| Standalone Studio review archive | 62,313,948 | `9e11df217768e88042fe2389f98c31d08529e2b88d1d6af5926a4937c47dded8` |

Build, captures and checks by OpenAI GPT-6.3-astra in Codex.
