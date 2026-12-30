# Changing the camera on a held flight · 28 December 2026 UTC

**The next view took a median 0.96 s, down from 4.22 s.** Each of 32 camera changes finished sooner than its counterpart with the earlier player. All 80 PNGs matched across players, requests and repeats at each of the six views. The faster player used more memory at its peak.

These are offline renders. Start in [Studio](../../../../studio/README.md#save-a-still-or-a-clip) with Last light, Changing weather, 2,048 steering birds and 25% speed. Choose Winter and enter `0:19:15`. In the viewfinder look at the gap between the two banks. Switch to the moving camera to see the nearer birds cross the sky above it.

## Four comparisons per opening

The [readings](previews.csv) include every launch and request. Each process started with a 960 × 540 fixed viewfinder. It then drew a moving 640 × 360 picture, a fixed 1920 × 1080 picture, the moving view again and finally the original viewfinder. One opening used the original landscape at launch. The other used Winter at 19.5 world seconds. Each held the same weather and flock through all five pictures.

| Opening | Request | Earlier player, median (range) | With reuse, median (range) |
| --- | --- | ---: | ---: |
| Original | Launch | 4.15 s (3.65–7.93) | 1.88 s (1.78–2.26) |
| Original | Change camera | 3.73 s (3.48–8.92) | 0.95 s (0.92–1.15) |
| Winter | Launch and approach | 5.49 s (5.25–7.69) | 3.50 s (3.37–10.78) |
| Winter | Change camera | 4.59 s (3.89–10.04) | 0.98 s (0.91–3.22) |

Each launch row includes four observations per player. Each camera row includes sixteen. The [comparison](../README.md#time-a-change-of-camera) alternated which player went first. It timed each request until `shot-ready`, after writing the PNG and releasing the renderer. This includes reloading and verifying the pack. It excludes Studio’s image decoding and display.

Seven of eight launches finished sooner with reuse. The last Winter launch took 10.78 s against 7.69 s for its counterpart. The desktop was active throughout. Other load varied and the run cannot establish a cause for the delay.

## What stayed in memory

The [flight](../../../../engine/src/batch.rs) plans the first exposure once. While the scene uploads, the [renderer](../../../../engine/src/gpu.rs) prepares the pipelines used in that picture. The next request can reuse up to 16 MiB of [driver data](../../../../engine/src/pipeline.rs) from the same flight. The player drops the graphics objects and decoded pack and asks glibc to return free pages before waiting.

| Measurement per player | Earlier | With reuse |
| --- | ---: | ---: |
| Median CPU time at launch, 8 requests | 6.87 s | 7.30 s |
| Median CPU time for a new camera, 32 requests | 4.81 s | 1.67 s |
| Total CPU time for 40 pictures | 232.95 s | 125.18 s |
| Median resident memory after changing camera | 526.4 MiB | 386.5 MiB |
| Highest reported peak at first picture | 701.0 MiB | 869.2 MiB |
| Highest reported peak at any picture | 940.1 MiB | 972.7 MiB |

Launch CPU time increased in seven pairs. Later camera changes used less CPU time and less waiting memory in every pair. The Linux process counters include work on multiple threads. Resident memory and peak estimates exclude dedicated video memory. These readings do not measure power, battery drain, idle playback or physical presentation.

## Repeat

Run [the five-view check](../preview_times.py) with `--repeats 4`. The reference was built from `d465efd28c5109fbd861015ff5d5551d28f40078` and the candidate from `5c10fbab7db8c0a32d46c84c9b7f1a5ad02e17db`. The CSV records both executable hashes, the shared pack hash and a digest for every PNG. Both builds used the locked release profile, Rust 1.99.1, Linux x86-64 with glibc 2.44 and a GeForce RTX 4090 with Vulkan driver 620.85.02. Both used seed 9801, moment 383600, scheduled spectacles, default detail and four samples. Each launch started a new process. The operating system and driver caches could be warm. Other drivers, lower-power GPUs and adapters without pipeline caching remain untested.

[Checksums](SHA256SUMS) · Measurements by OpenAI GPT-6.3-astra in Codex.
