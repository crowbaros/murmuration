# Sunlight in the trees · 27 December 2026 UTC

Watch the [two birds between the trees](moving.mp4) and the [flock above the falls](shore.mp4) with the highlight limit at **61%**. Both cameras follow the same twelve seconds of Low sun. The [earlier films](../2026-12-27-calendar/README.md) show the same flight at full brightness.

Look below the light between the trees in the three PNGs. At the limit, the sky softens and the birds keep their dark edges. Dim light also lowers the branches, the water and the rocks.

| [Original](original.png) | [Limit at 61%](limit.png) | [Dim light](dim.png) |
| --- | --- | --- |
| [![Original sky and spruce](original.png)](original.png) | [![Softer sky above the same dark spruce](limit.png)](limit.png) | [![Dimmer sky and foreground](dim.png)](dim.png) |
| Peak 239 | Peak 153 | Peak 146 |

Open the [moving scene](moving.json) or the [view from shore](shore.json) in [Studio](../../../../../../studio/README.md#limit-highlights). Choose **Limit…** to change the ceiling. A lower local setting stays in effect when you open the file. The flight uses the fictional inlet on 2 March 2026 at 16:50 UTC, Fair weather, 2,048 steering birds, seed 9801 and no spectacles.

## How much changes

These are **offline Vulkan captures** on a GeForce RTX 4090 with driver 620.85.02, using [this standalone build](../../pair/2026-12-27-highlights.json). The limit is in encoded 8-bit SDR channel values before video compression. It makes no prediction about physical brightness or HDR.

The [comparison](../../../../trial/check_highlights.py) recorded 16 flights twice, once with Dim light off and once with it on. Each used 960 × 540 at offsets 0, 2, 6.2, 9.6, 13.5, 19.5 and 24 world seconds. All 224 unrestricted RGBA pictures matched the [earlier player](../../pair/2026-12-27-inlet.json) byte for byte. The brightest channel reached 255 with Dim light off and 156 with it on.

With the limit at 61%, the brightest channel reached 155. All 116,121,600 pixels matched the reference curve. The 80,527,911 pixels whose brightest channel was 93 or below retained all their input values. At two seconds in Low sun the limit kept 282,319 such pixels unchanged. Dim light alone changed all 282,319. The [table](samples.csv) gives each peak and the SHA-256 of each sequence of seven RGBA frames.

The [Vulkan readback test](../../../../../../engine/tests/highlights.rs) presented a 256 × 256 colour ramp to RGBA and BGRA targets with and without sRGB conversion at 1, 20, 43, 61, 80, 99 and 100%. All 28 results matched the capture table with zero channel error on this driver. A real panel and compositor can apply further transforms.

### Encoded video

Each film has 360 distinct frames on a 30 fps grid and no audio. After H.264 compression and conversion back to full-range RGB, some channels exceeded 155. These counts cover every decoded channel in each picture, including the effect of the second encode for the review copies. Use the PNGs for exact levels.

| Camera | Resolution | Highest decoded channel | Values above 155 | Total channel values |
| --- | --- | ---: | ---: | ---: |
| Moving | 1920 × 1080 | 173 | 131,345 | 2,239,488,000 |
| Shore | 1920 × 1080 | 171 | 543,154 | 2,239,488,000 |
| Moving | 960 × 540 | 177 | 254,878 | 559,872,000 |
| Shore | 960 × 540 | 176 | 198,138 | 559,872,000 |

Repeating the commands reproduced all three PNGs, both review films, the full-size shore film and all four rows above. The full-size moving film grew by two bytes. Decoded frame 131 differed in 424 of 3,110,400 YUV samples by up to four levels. The other 359 frames matched. Keep the original encoded file if exact repeat viewing matters.

## Repeat the comparison

Set `PLAYER`, `REFERENCE` and `PACK` to absolute paths for this build, the earlier player and the common pack. From the [trial directory](../../../../trial/README.md) run the following with Python and NumPy. Add `--shot spring` to check just this opening. A different driver can produce different frame digests.

```sh
python3 -B check_highlights.py "$PLAYER" "$REFERENCE" "$PACK"
```

For the artwork, copy the two scene files into a fresh directory outside Git. Run there with Bash and FFmpeg with libx264.

```bash
set -euo pipefail
for view in moving shore; do
  "$PLAYER" record --pack "$PACK" --replay "$view.json" --frames 360 --fps 30 \
    --size 1920x1080 --mp4 "$view-full.mp4"
  ffmpeg -threads 3 -filter_threads 2 -v error -nostdin -n -i "$view-full.mp4" \
    -map 0:v:0 -vf scale=960:540:flags=lanczos -c:v libx264 -threads 4 -crf 20 \
    -preset slow -map_metadata -1 -an -movflags +faststart "$view.mp4"
done
for take in original limit dim; do
  flags=()
  if [[ "$take" == limit ]]; then flags=(--highlights 61); fi
  if [[ "$take" == dim ]]; then flags=(--dim); fi
  "$PLAYER" still --pack "$PACK" --sky fjord --moment 5244600 --natural --weather fair \
    --flock 2048 --size 960x540 --from-launch --at 2 "${flags[@]}" --output "$take.png"
done
for film in *.mp4; do
  echo "$film"
  ffmpeg -nostdin -v error -xerror -i "$film" -map 0:v:0 \
    -vf scale=in_color_matrix=bt709:in_range=tv:out_range=full,format=rgb24 -f rawvideo - |
    python3 -c 'import sys, numpy as np
peak = above = total = 0
while data := sys.stdin.buffer.read(1048576):
    a = np.frombuffer(data, dtype="uint8")
    peak = max(peak, int(a.max()))
    above += np.count_nonzero(a > 155)
    total += a.size
print(peak, above, total)'
done
```

## Credits

*The Fjord — Sunlight in the trees*, Murmuration contributors, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. The [Fjord credits](../../../../../../engine/README.md#credits), [landscape and lunar sources](../../../../FLIGHT.md#credits) and [sky model](../../../../../../engine/README.md#how-the-sky-is-calculated) apply. OpenAI GPT-6.3-astra in Codex directed Low sun from the original assets, applied the SDR curve and compared the renders with NumPy 2.5.5. The player wrote the PNGs. FFmpeg 9.1 encoded the silent BT.709 films and made half-size review copies. [Checksums](SHA256SUMS) cover the pictures, films, scenes and table.
