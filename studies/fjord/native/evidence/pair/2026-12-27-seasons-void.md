# The Fjord through the year · 27 December 2026 UTC

The [standalone](2026-12-27-seasons.json) and [Void](2026-12-27-seasons-void.json) players reproduced the [six seasonal openings](../flight/2026-12-27-seasons/README.md) on one GeForce RTX 4090 with Vulkan driver 620.85.02. Both builds used `d5276f81147f3edb448dd118ec74c75bbf19dea7` and the same pack. The Void build used the x86_64 Base reference root with glibc 2.41. Its executable requires glibc 2.39.

## Pictures and playback

The unpacked Void player and the standalone [Studio review folder](../../../../../studio/README.md#make-a-local-review-copy) wrote identical scene files for twelve openings and nine spectacles. Both players rendered identical full-size PNGs for the six seasonal illustrations. The Void render also matched all [21 published JPEGs](../../../../../studio/scenes/SHA256SUMS), including the fifteen made before seasons. This comparison is specific to the tested adapter and tools.

Both players ran on the build host, using two private Sway 1.12 outputs in SDR. Each passed the following checks.

- [Wayland](../../../../../engine/tests/wayland.py) exercised desktop v1 startup, cancellation, dismissal and stop while blanked. Standalone checks moved, rotated, scaled, removed and restored outputs, stopped both displays, recovered from compositor exit and opened in portrait.
- [Screens](../../../../../engine/tests/screens.py) checked the shared picture through seek, rotation and hotplug and left unselected outputs black.
- [Weather](../../../../../engine/tests/season.py) checked a single checkpoint for two displays, a paused return after a simulated day away, playback speed and seeking.
- [Audio](../../../../../engine/tests/audio.py) checked mute, volume, idle silence and a dark screen with a private PCM sink.
- [Snapshots](../../../../../engine/tests/snapshots.py) compared the paused and reframed picture on both sides of a measured gap. A black panel and dismissal with Escape returned no picture.
- [Timer](../../../../../engine/tests/timer.py) checked the deadline from the first picture through pause and output sleep, including early dismissal.

In a moved copy of Studio, a renamed June dawn file opened on the correct picture without starting playback. **Ctrl+E** returned to Seasons with June dawn selected. **Watch** and **Esc** returned to the same Studio window pixel for pixel. This directed scene left no weather checkpoint.

These are local checks. Physical scanout, HDR, battery, lower-power hardware, installation and real desktop lock and sleep policy still need separate review. No desktop policy changed.

## Repeat the comparison

Use the [build instructions](../../../../../engine/README.md#build), [Void toolchain settings](2026-12-27-highlights-void.md#repeat-the-build) and [staging and packaging checks](../../../../../engine/README.md#package-a-void-build) with the records above. Use Studio from `cd08c28b1b34d8b57b208598248f8a2270062bd7` and the Wayland check from `5012a6a9e16b6047df104ad8f30bc195486d31ba` or later. That check reads the opening panel dimensions after the player flushes the timing log.

From the repository root, use Bash, ImageMagick 7.1.2-39 and a private, empty `RUN`. Set `STUDIO` to the standalone review folder and `VOID` to the unpacked directory. Allow space for the full-size PNGs.

```bash
set -euo pipefail
for folder in "$STUDIO/player" "$VOID"; do
  (cd "$folder" && sha256sum --check --strict pair.sha256)
done
python3 -B studio/render_openings.py "$VOID/fjord" "$VOID/Fjord.pack" "$RUN/void"
python3 -B studio/render_openings.py "$STUDIO/player/fjord" "$STUDIO/player/Fjord.pack" "$RUN/standalone"
for file in "$RUN/void/"*.json; do cmp "$file" "$STUDIO/scenes/${file##*/}"; done
for name in winter-narrows above-the-snow spring-thaw june-dawn august-crossing october-turn; do
  cmp "$RUN/void/$name.png" "$RUN/standalone/$name.png"
done
cmp "$RUN/void/SHA256SUMS" studio/scenes/SHA256SUMS
```

## Local archives

GNU tar 1.35 and XZ Utils 5.8.5 produced identical bytes in two packaging runs of each staged folder. The archives stay outside Git. The executable and archive bytes can differ on a fresh build.

| Contents | Bytes | SHA-256 |
| --- | ---: | --- |
| Void review archive | 59,265,208 | `1869b8cc10efccb98465ecfa1378914c65b9a4ca0097ea4fe243c258c390633c` |
| [Nine unpacked files](2026-12-27-seasons-void.sha256) | 92,586,670 | `b5eaf58f0ffec1f5e75a602cbfefe1840b795ac1f9ad62b6e9a3d0944911cf17` for the list |
| Standalone Studio review archive | 61,965,456 | `9316827fac3fd4a66356ba5a8a026322f028f204c7500b7651fbc5459056b447` |

Build and review checks by OpenAI GPT-6.3-astra in Codex.
