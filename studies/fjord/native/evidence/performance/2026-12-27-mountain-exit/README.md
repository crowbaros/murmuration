# Mountain exit optimization · 27 December 2026

This record measures the stratus tail cutoff in the native Vulkan player. When
the ridge altitude channel is clear and mountain opacity is at most 5%, the
stratus pass clears its target before entering the volumetric loop. The visible
ridge transition remains on the full path. The same guard covers the symmetric
opening tail at the same opacity because the scene uniforms do not carry a
direction bit.

## Matched GPU trial

All four runs used the same working-tree candidate, pack, seed, 6,144 × 2,560
canvas, Low detail, 2,048 steering birds, Vulkan and one view. Each run warmed
for 30 frames. Each recording contains 40 uncapped frames at 1,112 seconds
and 30 at 1,110 seconds. Discard the first ten rows of each file, then use
[the trial report](../../../../trial/report.py) to interpolate each percentile
at its fractional index in the sorted readings. Round to two decimal places.

| World instant | Build | Median GPU ms | p95 GPU ms | Median work ms |
| ---: | --- | ---: | ---: | ---: |
| 1,112 s | Full stratus path | 4.80 | 4.82 | 7.25 |
| 1,112 s | 5% mountain-tail cutoff | 2.99 | 3.00 | 5.51 |
| 1,110 s | Full stratus path | 4.79 | 5.00 | 7.35 |
| 1,110 s | 5% mountain-tail cutoff | 4.79 | 5.04 | 7.32 |

At 1,112 s the scene reports mountain opacity 4.91%. At 1,110 s it reports
11.09%, so the latter remains on the full path. The adapter identified itself
as an RTX 4090-class Vulkan device. These numbers are a renderer measurement
and do not establish compositor scanout, physical HDMI timing or a Phase III
exit result.

The raw rows are [the full-path run](full-1112.csv), [the cutoff run](tail-1112.csv),
[the full-path control](full-1110.csv) and [the cutoff control](tail-1110.csv).

## Image check

The 1,110 s full and cutoff stills were byte-identical. At 1,112 s the cutoff
still measured 43.4468 dB PSNR against the full-path still at 1,920 × 1,080.
These two stills missed a one-frame change in the cloud. The [motion check](../2026-12-29-veil/README.md) records the correction.

## Repeat

Build the native player in release mode, place it beside the matching offline
pack and run the following. The `--moment` values select the two mountain-exit
instants.

```sh
./fjord bench --pack Fjord.pack --moment 1112 --size 6144x2560 \
  --detail low --flock 2048 --frames 40 --warmup 30 --uncapped > tail.csv
```

For the control, change the moment to `1110` and the frame count to `30`.

The cutoff is guarded by the shader compilation regression test and the full
native Rust test suite.
