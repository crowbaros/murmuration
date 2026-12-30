# Across the gap · 27 December 2026 UTC

[From shore](shore.mp4), follow the right edge of the high flock. It crosses the snow ridge and disappears behind the two screen frames. By the seventh second the birds are visible above the waterfall. Watch them turn back across the ridge with the [moving camera](moving.mp4). Below them, a second flight traces a darker arc through the mist.

These two **offline renders** show the [Studio measurement example](../../../../../../studio/README.md#measure-a-panorama). The black areas represent the space outside the two pictures. They belong to the review copies. In live playback each screen draws only its own view.

## Follow one bird

The landscape picture is 480 × 270 mm at (0, 40). The portrait picture is 200 × 320 mm at (500, 0). The gap between lit edges is 20 mm. In both clips, the same steering bird crosses that gap twice. It is a few pixels wide and hard to distinguish against the dark rock. [Its path](crossing.csv) records the projected centre in millimetres from the top left of the common frame. L and R are the two lit areas. A dash marks the gap.

| View | Direction | Last frame on the first screen | Frames in gap | First frame on the other screen |
| --- | --- | ---: | ---: | ---: |
| Moving | Right | 110 | 26 | 137 |
| Moving | Left | 379 | 15 | 395 |
| Shore | Right | 86 | 33 | 120 |
| Shore | Left | 372 | 16 | 389 |

Frame numbers start at zero in each clip. Divide by 30 for seconds. The table follows the centre of bird 1197. Its wingtips can remain visible for longer. At the first crossing in the moving view the centre travels from (479.91, 110.81) to (500.36, 119.71) mm in 0.90 seconds. The projection continues through the gap. Time passes while the bird is out of sight.

## Check the join

The [native player](../../../../../../engine/README.md#measure-a-flat-panorama) at revision `ed7c231732be02eb65660c4686fbd497df47109c` ran on a GeForce RTX 4090 with Vulkan in SDR. Both films use Last light, Clearing, 2,048 steering birds, seed 9801 and no spectacles. The fixed view uses 150% zoom, Across 40 and Down 62. Motion starts 18 seconds before the cut. Each film shows seconds 18 through 34, ending just before 34.

- For each camera, all twelve sampled steering birds kept the same projected centres and individual tags through all 480 pictures as in a continuous 36-second flight.
- We compared a pair of independently drawn crops against a whole 2100 × 960 film before encoding. The grid has three pixels per millimetre. All pixels outside the two areas were black in every cropped picture. Each camera supplied 836,352,000 lit pixels for comparison.
- In the moving view, 99 lit pixels differed on one pass and 1,594 on a second pass. All but one differed by a single level in at least one channel. The largest difference was four levels. On shore, 204 pixels differed on both passes. Of those, 200 differed by one level at most and the largest difference was six. These are 8-bit RGB values. The check reports differences so another driver or run can be compared.
- The full films and 1400 × 640 review copies each decoded to 480 distinct pictures of silent H.264 at 30 fps, limited-range BT.709. The smaller encodes lose detail in the distant flock.

The [separate virtual Wayland check](../../../../../../engine/tests/screens.py) compared a paused 1920 × 1080 screen and a rotated 900 × 1440 screen with the explicit crops at their own buffer sizes. It also tested rotation and reconnect. The [snapshot check](../../../../../../engine/tests/snapshots.py) covered the lower-density screen. These checks leave physical size, scanout timing and a real join across two bezels for hardware review. See the [mixed-refresh trials](../../../../trial/2026-12-27-join/README.md) for live timing on virtual screens.

## Repeat

Use the player and pack below. The [verification script](verify.py) needs Python 3.11+ and NumPy. It reads the tracks and streams the raw pictures from two player processes. Use `--tracks-only` to skip the picture comparison. Run these commands in Bash from this directory with absolute paths in `PLAYER` and `PACK`. Set `OUT` to a new empty directory for the films.

| File | SHA-256 |
| --- | --- |
| fjord | `1cd5c71b6f2c7605a1820cbd70123f10c5f7f2b401ac3edf94dccb04abe0271a` |
| Fjord.pack | `7599397113be1b607d7bc65ad6c6a8a8d1b264339f8786ba1550249b9cecde9a` |

```bash
set -euo pipefail
sha256sum --check --strict SHA256SUMS
python3 verify.py "$PLAYER" "$PACK"
for view in moving shore; do
  camera=()
  if [[ "$view" == shore ]]; then camera=(--locked --framing 150,40,62); fi
  "$PLAYER" record --pack "$PACK" --moment 383600 --weather clearing \
    --seed 9801 --flock 2048 --natural --size 2100x960 --portrait-area 1440x810+0+120 \
    --panels 1440x810+0+120,600x960+1500+0 "${camera[@]}" \
    --at 18 --from-launch --frames 480 --fps 30 --mp4 "$OUT/$view-full.mp4"
  ffmpeg -nostdin -v error -xerror -n -threads 4 -i "$OUT/$view-full.mp4" \
    -filter_threads 2 -vf scale=1400:640:flags=lanczos \
    -c:v libx264 -threads 4 -preset slow -crf 18 -map_metadata -1 \
    -movflags +faststart -an "$OUT/$view.mp4"
done
```

## Credits

*The Fjord — Across the gap*, Murmuration contributors, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. See the [native credits](../../../../../../engine/README.md#credits) and [Fjord sources and notices](../../../../FLIGHT.md#credits). OpenAI GPT-6.3-astra in Codex directed the existing Last light opening, framed the fixed camera and chose the cut and two panel rectangles. The native renderer drew both flights. FFmpeg 9.1 with libx264 encoded the films and reduced the review copies with Lanczos filtering. The [checksums](SHA256SUMS) cover both clips, the track and the verification script. The full-size films stay outside Git.
