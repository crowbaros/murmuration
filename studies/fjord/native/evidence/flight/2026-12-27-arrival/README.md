# Over the headland · 27 December 2026 UTC

Watch the birds come in from the right [above the snow](ridge-moving.mp4). At nine seconds the leading edge folds back and a gap opens in the middle of the flock. [From shore](ridge-shore.mp4) the camera stays with the inlet. Look for the darker line of birds in the last light above the water.

In [the portrait view](sound-moving.mp4), follow the birds up the face of the mountain and out over the peak. Stay for the waterfall. [From shore](sound-shore.mp4), look for a few closer birds passing in front of the flock at fourteen seconds.

These four **offline renders** start at the first picture of a standalone [idle flight](../../../../../../engine/README.md#the-first-fifteen-seconds). The moving camera follows the outer coast. A small bank of birds takes an authored course through the pan. The steering flock is still flying over the inlet. Switching to a fixed camera leaves that flock in view and skips the extra crossing.

| Opening | World seconds | Size | Moving camera | Fixed camera |
| --- | ---: | --- | --- | --- |
| Snow ridge | 209076 | 1280 × 720 | [Over the ridge](ridge-moving.mp4) | [Evening inlet](ridge-shore.mp4) |
| The sound | 250453 | 720 × 1280 | [Up the face](sound-moving.mp4) | [Across the light](sound-shore.mp4) |

## The first fifteen seconds

We sampled 48 starts, 1,799 world seconds apart from 165900. At each start we recorded the paths with and without `--idle` once a second from zero through fifteen. Both runs had 2,048 steering birds, seed 9801 and spectacles off. Five starts gained a crossing. The other 43 kept the same flight. Every existing band kept its counts and sampled positions.

For those five, two already busy views and two fixed views we also compared the raw pictures before encoding. In all three shapes the first difference of at least 16 levels in one RGB channel came by second seven for each added crossing. The table gives that first sampled second. Zero means some of the birds were already in view.

| World seconds | Extra birds | 1920 × 1080 | 1080 × 1920 | 3840 × 1080 |
| ---: | ---: | ---: | ---: | ---: |
| 169498 | 1,045 | 0 | 1 | 0 |
| 209076 | 1,081 | 0 | 3 | 0 |
| 225267 | 1,346 | 2 | 6 | 0 |
| 237860 | 1,004 | 3 | 5 | 0 |
| 250453 | 771 | 5 | 7 | 1 |

At second nine on the ridge, all 1,081 centres fell inside the landscape picture and 17,071 pixels changed by at least 16 levels. At the same point in the portrait flight over the sound, 465 of the 771 centres fell inside the picture. Twelve sampled birds from each crossing kept the same identities and world positions in all three shapes.

The two busy openings at 174895 and 246855 were identical with and without `--idle` at every sample in all three shapes. Both fixed views in their respective shapes were also identical. The [measurements](crossings.csv) include 368 picture comparisons. A blank second marks a start checked only with `track`. The `centres` count precedes occlusion and opacity. The `peak` column is the largest absolute channel change, and `d16` and `d32` count pixels reaching each threshold. The counts can vary with the graphics driver.

These samples cover one seed and part of the weather cycle. They cannot tell us how often a person will notice a crossing. The [desktop protocol](../../../../../../ARCHITECTURE.md#birds-and-air) also varies the steering flock by the minute. These captures use the standalone player with a fixed seed. Live timing, physical screens and the desktop transition need separate checks.

## Repeat

The [native player](../../../../../../engine/README.md) at revision `5d42483e63ca00f31a30ee2f5fd7b2f43b2cf940` ran on a GeForce RTX 4090 with Vulkan in SDR. Each silent film and its review copy decoded to 540 distinct pictures in 18 seconds at 30 fps, H.264 with limited-range BT.709 colour. Compression softens the smallest birds.

| File | SHA-256 |
| --- | --- |
| fjord | `f626c52e576aa6e6eac940d40e52596a5598a165d1f74fe24bad38585bef33eb` |
| Fjord.pack | `7599397113be1b607d7bc65ad6c6a8a8d1b264339f8786ba1550249b9cecde9a` |

Run these commands in Bash from this directory. Set `PLAYER` and `PACK` to absolute paths and `OUT` to a new empty directory. The [check](verify.py) needs Python 3.10+ and NumPy. Omit `--sweep` for just the two filmed moments.

```bash
set -euo pipefail
sha256sum --strict --check SHA256SUMS
python3 verify.py "$PLAYER" "$PACK" --sweep > "$OUT/crossings.csv"
for shot in ridge sound; do
  if [[ "$shot" == ridge ]]; then
    moment=209076
    size=1280x720
  else
    moment=250453
    size=720x1280
  fi
  for view in moving shore; do
    camera=()
    if [[ "$view" == shore ]]; then camera=(--locked); fi
    file="$OUT/$shot-$view"
    "$PLAYER" record --pack "$PACK" --idle --moment "$moment" --seed 9801 \
      --natural --flock 2048 --size "$size" --frames 540 --fps 30 \
      "${camera[@]}" --mp4 "$file-full.mp4"
    ffmpeg -nostdin -v error -xerror -n -threads 3 -i "$file-full.mp4" \
      -map 0:v:0 -map_metadata -1 -an -c:v libx264 -threads 4 \
      -preset slow -crf 19 -movflags +faststart "$file.mp4"
  done
done
```

## Credits

*The Fjord — Over the headland*, Murmuration contributors, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. See the [native credits](../../../../../../engine/README.md#credits) and [Fjord sources and notices](../../../../FLIGHT.md#credits). OpenAI GPT-6.3-astra in Codex designed the additional flight using the existing flock, sky and coast and directed both pairs of shots. The native renderer drew the pictures. FFmpeg 9.1 with libx264 encoded the films and the smaller review copies at the original dimensions. The [checksums](SHA256SUMS) cover the four copies, measurements and verification script. The masters stay outside Git.
