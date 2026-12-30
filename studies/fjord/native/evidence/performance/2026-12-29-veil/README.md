# The last veil of cloud · 29 December 2026

Watch [the descent](moving.mp4) or [the view from shore](shore.mp4). The moving camera passes the end of the cloud just before the last half second. Both films start at 1,109.5 seconds and last three seconds. These are silent offline renders at 1280 × 720, 60 fps, Full detail, seed 9801 and no steering bank.

The [original cutoff](../2026-12-27-mountain-exit/README.md) cleared the cloud as soon as mountain opacity fell to 5%. In a moving sequence the last trace of cloud disappeared in one frame. The shader now eases premultiplied colour and opacity together between 11% and 5% with the ridge gone. It still skips the volume at the cutoff. The same curve works in reverse on approach.

## Check the motion

The [cloud regression](../../../../../../worlds/fjord/source/river/stratus_check.py) reads 34 uncompressed frames per crossing. Average each RGB channel in 40 × 40 pixel blocks. Compare each step to the mean of its two neighbours to remove steady motion. Count blocks with a difference of at least two levels out of 255 in any channel. The test fails if 1% of the picture changes this way in one step.

| Start in world seconds | Largest difference after easing | Largest affected area |
| ---: | ---: | ---: |
| 1,111.70 | 0.975 | 0% |
| 5,976.40 | 0.752 | 0% |
| 28,518.85 | 0.400 | 0% |
| 30,960.45 | 0.433 | 0% |

Before easing, the first sequence had a peak difference of 8.436 and 20.49% of blocks changed at once. The third sequence covers arrival. Two separate 1920 × 1080 Low-detail PNGs at 1,110 and 1,112 seconds with 2,048 steering birds matched their pre-easing counterparts byte for byte. These measurements cover the SDR picture on a GeForce RTX 4090 using Vulkan. They do not measure live pacing or scanout.

For the motion check, run the following from [the engine directory](../../../../../../engine/README.md) with NumPy and OpenCV. Set `player` and `pack` to the native binary and matching scene pack. Add `--locked` for the shore film.

```sh
python3 ../worlds/fjord/source/river/stratus_check.py "$player" "$pack"
"$player" record --pack "$pack" --moment 1109.5 --flock 0 --size 1280x720 \
  --fps 60 --frames 180 --mp4 moving.mp4
```

*The Fjord — The last veil of cloud*, Murmuration contributors, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. See the [Fjord credits](../../../../../../engine/README.md#credits) and [asset notices](../../../../FLIGHT.md#credits). OpenAI GPT-6.3-astra in Codex used the native renderer and FFmpeg 9.1 with libx264 to make these [review copies](SHA256SUMS).
