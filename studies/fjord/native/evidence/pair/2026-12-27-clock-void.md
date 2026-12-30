# Two cameras at 17:40.3 · 27 December 2026 UTC

Open **Long evening** in Studio. Set **Spectacles** to **None**. Press **Ctrl+S** and enter `17:40.3`. Choose **Preview still**. A bird glides in front of the bank. Choose **Back**, press **Ctrl+F**, zoom to **160%** and set **Across** to **60%** and **Down** to **70%**. Look for the turn between the spruce and the falls. Keep the landscape picture at 1920 × 1080.

The [standalone](2026-12-27-clock.json) and [Void](2026-12-27-clock-void.json) players come from `76875b51ff28bf83c0a59654870a4373f4912e2a`. Both use the same pack. Studio at `48b3a7e82467093d648758a63387907cb883d981` adds the choice of camera to [still and clip export](../../../../../studio/README.md#save-a-still-or-a-clip). The native source is unchanged between those revisions.

## Pictures

To reach the turn, the player steers 2,048 birds from the start of the evening. In each camera, record eight seconds from `17:37.3` and save a separate still at `17:40.3`. Use Changing weather, full speed and seed 9801. Frame 90 of each recording, counting from zero, is the instant of the still.

In a private GTK session we opened the two export dialogs by keyboard, entered the times, chose the fixed frame in the viewfinder and saved through the local file chooser. Each PNG matched the preview file byte for byte. Its pixels matched frame 90 at the encoder input.

For an independent check, replay each camera’s opening with `record --size 1920x1080 --sample-at`. Supply a comma-separated list of world offsets. Begin with 0, 60, 120, 452, 817 and 1046. Append `1057.3 + i / 30` for `i` from 0 through 239, then 1199 and 1200. Use the shortest round-trip decimal for each number. This steers the birds from launch without drawing every intermediate picture.

All 480 RGBA frames at the FFmpeg input matched the corresponding samples. To compare the sequence, write the lowercase SHA-256 of each of the 240 raw frames on its own line, including a final LF. The SHA-256 of this list was `e0c88ac20608c05913d18078f7ba1b4b43b0c2e501212dd7c439a3d0d7b2f2fb` in flight and `b03c3925a43b4769e967ce4b3d2186cbc606f7be4dc515a194e7e0b231dae394` from shore.

Each silent BT.709 MP4 decoded to 240 distinct pictures at 30 fps. Across frames 0, 30, 60, 90, 120, 150, 180, 210 and 239, the mean absolute difference per RGB channel after encoding and decoding ranged from 1.27 to 1.50 levels out of 255. The largest individual difference was 36. Switching cameras at every frame in a local mpv viewer matched separate decodes in both directions. The two films and full-size pictures stay outside Git.

The [long capture check](../../../../../studio/check_capture.py) also ran at 640 × 360. All 30 raw frames of a normal-speed clip from `17:40.3` and a quarter-speed clip from `7:40:16` matched separate flights steered through 20:00. Stills at 17:40.3 and 20:00 matched too. In the shorter check all six picture sizes encoded and decoded. Both framed pictures matched their explicit panels and split renders exactly. Compared with an independent full image, 16 colour channels differed by more than one level in the first crop, by at most 8 out of 255. The second crop matched.

## Live checks

Both players ran on the build host with a GeForce RTX 4090, Vulkan driver 620.85.02 and private Sway 1.12 outputs in SDR. Each passed the [two-screen checks](2026-12-27-seasons-void.md#pictures-and-playback) and reproduced all 21 gallery scene files, full-size PNGs and [published illustrations](../../../../../studio/scenes/SHA256SUMS).

The [power check](../../../../../engine/tests/power.py) simulated mains and battery changes in a private filesystem. The two outputs followed 60 → 30 → 60 fps caps with the same 2,048 steering birds. Manual limits held. Pause and simulated display sleep stopped supply reads. Escape ended the visit even with a read blocked.

The moved Studio passed the [private GTK checks](../../../../../studio/check_wayland.py) with the standalone player. All eight stills saved with **Ctrl+S** at launch and 19.5 seconds matched continuous flight with both cameras, with steering on and off. On a 320 × 360 output we opened June dawn from a file and started the idle preview. Mouse movement dismissed the first visit. With movement ignored, Studio returned about 15.15 seconds after the player appeared. A click ended a third visit. **F12** returned a picture during ordinary flight. The directed opening left no weather checkpoint.

The captures are offline renders. These checks leave physical display sleep, scanout, mixed HDR and SDR, real battery drain, a quiet desktop and lower-power hardware for separate trials. The Void executable requires glibc 2.39. The reference x86_64 Base root provided 2.41. Installation and lock still need review on CrowbarOS. No Base pin changed.

## Repeat

Use the [staging instructions](../../../../../engine/README.md#stage-a-tested-pair), [Void build settings](2026-12-27-highlights-void.md#repeat-the-build) and [gallery comparison](2026-12-27-seasons-void.md#repeat-the-comparison) with the revisions and records above. Run the [Studio checks](../../../../../studio/README.md#checks), including `--long-evening`. [Bundle Studio](../../../../../studio/README.md#make-a-local-review-copy) under the name `Murmuration-Studio-Fjord`. From its parent directory use

```sh
tar --format=gnu --sort=name --mtime=@0 --owner=0 --group=0 --numeric-owner \
    -cf - Murmuration-Studio-Fjord | xz -T1 -6 > Studio.tar.xz
```

GNU tar 1.35 and XZ Utils 5.8.5 gave identical archives on two runs of each staged folder. The archives stay outside Git. Rebuilding can change the bytes.

| Contents | Bytes | SHA-256 |
| --- | ---: | --- |
| Void review archive | 59,265,188 | `0939aa07afb6c55e8de6f335d560f152a149bf09cac1c5a391fa90e9ebbfec19` |
| [Nine unpacked files](2026-12-27-clock-void.sha256) | 92,470,710 | `6817edcb45ae307819e651bfefdff6c750a89a839b7c3ddd4d1e3b249f871186` for the list |
| Standalone Studio review archive | 61,991,628 | `f2b72ff74bd161e3582f515a33de1098263a89cee29167d86111d3cfae6578ae` |

Build, captures and checks by OpenAI GPT-6.3-astra in Codex.
