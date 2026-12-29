# Mountain exit optimization · 27 December 2026

This record measures the stratus tail cutoff in the native Vulkan player. When
the ridge altitude channel is clear and mountain opacity is at most 5%, the
stratus pass clears its target before entering the volumetric loop. The visible
ridge transition remains on the full path. The same guard covers the symmetric
opening tail at the same opacity because the scene uniforms do not carry a
direction bit.

## Matched GPU trial

Both runs used the same working-tree candidate, pack, seed, 6,144 × 2,560
canvas, Low detail, 2,048 steering birds, Vulkan and one view. Each run warmed
for 30 frames and recorded the next 40 uncapped frames. The summary excludes
the first 10 measured rows while the driver settles.

| World instant | Build | Median GPU ms | p95 GPU ms | Median work ms |
| ---: | --- | ---: | ---: | ---: |
| 1,112 s | Full stratus path | 4.80 | 4.81 | 7.25 |
| 1,112 s | 5% mountain-tail cutoff | 2.99 | 3.00 | 5.51 |
| 1,110 s | Full stratus path | 4.79 | 4.99 | 7.35 |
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
The small difference is confined to the nearly invisible mountain tail.

## Repeat

Build the native player in release mode, place it beside the matching offline
pack and run the following. The `--moment` values select the two mountain-exit
instants.

```sh
./fjord bench --pack Fjord.pack --moment 1112 --size 6144x2560 \
  --detail low --flock 2048 --frames 40 --warmup 30 --uncapped > tail.csv
```

The cutoff is guarded by the shader compilation regression test and the full
native Rust test suite.
