# One film on two screens · 27 December 2026 UTC

The [standalone](2026-12-27-screens.json) and [Void](2026-12-27-screens-void.json) players produced the same 448 raw RGBA pictures on one GeForce RTX 4090 with Vulkan driver 620.85.02. Both came from `b4fdb1bddd9a3793fa9e05cefd862c1888ab98ec`, used the same pack and passed the same checks on two private Sway 1.12 outputs. No installation or desktop policy changed.

## At the displays

- The [screen check](../../../../../engine/tests/screens.py) read 900 × 1440 pixels after a 1440 × 900 output at 125% rotated. It compared a 1024 × 576 mirrored flight pixel for pixel on a second 1024 × 768 output with black bars. Both views held the picture through a seek, rotation and reconnection. A new output stayed black while the flight was assigned elsewhere.
- The [Wayland check](../../../../../engine/tests/wayland.py) exercised desktop v1 startup, cancellation, dismissal and stop while blanked, followed by layout changes and compositor recovery during standalone playback.
- The [weather check](../../../../../engine/tests/season.py) found a single checkpoint for both screens. It advanced the recorded absence by a day and verified the changed weather on a paused return. [Volume, mute and silence](../../../../../engine/tests/audio.py) were measured at a private PCM sink. A dark output alone kept no listener running.
- In [Studio](../../../../../studio/check_wayland.py) with the standalone player, the keyboard followed the selected monitor when it moved across the other screen. Escape on the black screen returned to Studio. We also opened a scene by relative filename from another working directory using the [review folder](../../../../../studio/README.md).

These are virtual SDR results. Physical panel joins, HDR, installation, lock and sleep on CrowbarOS need their own checks.

## Compare the pictures

Use the [build and staging instructions](../../../../../engine/README.md#build) and the [compiler settings for the earlier Void check](2026-12-27-highlights-void.md#repeat-the-build) with the records above. The x86_64 Void reference root provided glibc 2.41, the loader and all directly linked libraries. The Void player requires glibc 2.39. Both executables ran on the build host.

From the [trial directory](../../../trial/README.md), set `VOID` and `PLAYER` to the unpacked and standalone players, `PACK` to the matching pack and `RUN` to an empty directory. With Python and NumPy, run the [comparison](../../../trial/check_highlights.py) in both directions.

```bash
set -euo pipefail
python3 -B check_highlights.py "$VOID" "$PLAYER" "$PACK" > "$RUN/void.csv"
python3 -B check_highlights.py "$PLAYER" "$VOID" "$PACK" > "$RUN/standalone.csv"
cmp "$RUN/standalone.csv" "$RUN/void.csv"
cmp "$RUN/void.csv" ../native/evidence/pair/2026-12-27-screens.csv
```

The [two matching tables](2026-12-27-screens.csv) cover sixteen launches with Dim light off and on. Each row hashes seven 960 × 540 pictures at full brightness and seven with highlights limited to 61%. Both runs checked the limited pixels against the independent curve. A different driver may produce different pixels.

## Review archive

Following the [packaging instructions](../../../../../engine/README.md#package-a-void-build), we packed the same stage twice. The two archives matched. The unpacked pair passed its checksum check and `fjord inspect` matched the staged manifest. The archive stays outside Git.

| Contents | Bytes | SHA-256 |
| --- | ---: | --- |
| Local tar.xz | 59,172,028 | `0a8ee917e8b77d6912f9a01d02214d046fc96b397c028dacd98d242a516d4a92` |
| [Nine unpacked files](2026-12-27-screens-void.sha256) | 91,507,958 | `0cde47d423ae02558bd25ca3e2b470ab95d824cc53d6c32775449a108aef0ca1` for the list |

Build and review checks by OpenAI GPT-6.3-astra in Codex.
