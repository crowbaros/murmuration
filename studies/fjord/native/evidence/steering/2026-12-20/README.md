# Following the same birds · 20 December 2026 UTC

At the 2,048-bird setting used for [The split](../../flight/2026-12-20-span/README.md), the flock took a median of 0.80 ms to steer in a changing crosswind. Keeping each bird’s predicted position beside its ID in the search grid saved 12.4% of the steering time in paired trials. At every count, the birds took the same paths as before.

## Steering cost

The [grid](../../../../../../engine/src/flock.rs) already grouped the IDs of neighbouring birds into [rows](../2026-12-19/README.md). The **cache** stores a copy of the points the birds are flying towards, in the same order as those IDs. It costs 24 KiB at 2,048 birds and 96 KiB at 8,192. A crow can skip distant points before looking up each neighbour’s velocity. Near the edge of its four-metre sight range it still checks the relative motion of both birds. Wrapped rows and crowded grids retain the earlier search.

The following times are in **milliseconds per step**. Wall time measures a call to steer the flock. CPU time counts work across all threads in the process, including launch, warmup and writing the samples, divided by 1,860 steps. Neither measurement includes drawing or presenting a frame.

| Birds | Workers | Wall · rows | Wall · cache | Saved | CPU · rows | CPU · cache | Saved |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1,024 | 1 | 0.6657 | 0.5967 | 10.6% | 0.6774 | 0.6011 | 10.8% |
| 2,048 | 2 | 0.9510 | 0.8039 | 12.4% | 1.7955 | 1.4957 | 12.7% |
| 4,096 | 4 | 1.4194 | 1.1103 | 22.0% | 4.6794 | 3.6974 | 21.5% |
| 8,192 | 8 | 1.8075 | 1.5557 | 12.5% | 10.1919 | 8.4648 | 16.2% |

Each time is the median of six runs. For wall time, each run contributes its nearest-rank median. Each saving is the median percentage reduction **within the six pairs**, using unrounded readings. Both times fell in all 24 pairs. Among the 17 pairs with less than 2% system CPU pressure during both runs, the wall time reduction ranged from 4.1% to 19.9%, with a median of 12.1%.

Seven of 86,400 timed steps exceeded 16.67 ms. Six occurred in run order 5 with the earlier search, 4,096 birds and 24.58% CPU pressure. The longest took 35.988 ms. One occurred in order 40 with the cache, 8,192 birds and 3.74% pressure. It took 17.581 ms. At 8,192 birds the highest p99 was 4.6305 ms for rows and 5.4961 ms for the cache. The desktop was active and load changed between runs. A faster median cannot guarantee a smooth turn.

## Did the birds move?

A comparison ran the two [steering implementations](../../../../../../engine/src/flock.rs) from the same launch and supplied the same wind to both on every tick. It compared the bytes of every position, velocity and wing phase in bird ID order, starting at launch. All 1,423,499,264 poses matched. A separate [spacing survey](../../../../../../engine/examples/spacing.rs) of the revised flock reproduced the same pose digests and the earlier measurements of the closest passes.

| Replays | Poses | Previous spacing | Spacing and pose digests |
| --- | ---: | --- | --- |
| Nine launches, 1,024–8,192 birds, then twenty minutes at 2,048 | 243,834,880 | [Standard](../../flight/2026-12-19-return/spacing.csv) | [Standard](standard.csv) |
| Two twenty-minute visits at 8,192 | 1,179,664,384 | [Dense](../../flight/2026-12-20/dense.csv) | [Dense](dense.csv) |

The digest includes the starting flock and each subsequent 60 Hz sample. Each pose gives seven little-endian 32-bit floats in the order x, y, z, velocity along x, y, z, wing phase. The comparison ends before the player adds bank, perspective and light. Distance between centres cannot establish wingtip clearance.

## Through the camera

We compared the two Vulkan players every half second from launch, including the end of each shot. The [three flights](../../../../trial/shots.py) were Headland through 41 seconds, The split through 32 seconds and The Great Crow through 72 seconds. Both the moving camera and the camera on shore ran at 1920 × 1080 and on a pair of contiguous 1920 × 1080 views.

All 1,172 projection records matched. The [digests](projections.csv) cover each complete sequence. Of the [uncompressed pictures](renders.csv), 1,144 matched exactly. Across all 3,645,388,800 pixels, 557 differed in the other 28 pictures. The largest change in any colour channel was one level in 255. Alpha matched throughout.

We repeated the four sequences with differences against each player’s own first rendering. Across 456 pictures per player, 921 pixels changed in 53 pictures with the earlier build, and 688 pixels changed in 40 pictures with the revised build. These repeats also differed by at most one level. The variation prevents a claim of identical pixels on every render.

The [individual frame readings](pixels.csv.xz) label the earlier build `R` and the revised one `C`. The suffix `2` marks a repeat. `sha256` covers the raw RGBA bytes. Each comparison counts pixels where at least one RGB channel changed, records the peak and sum of absolute channel differences, and gives the inclusive bounds of the changed area. Empty bounds use −1. The projection digest is SHA-256 over the concatenated binary SHA-256 values of the JSON records from `track`, each read and written with Python’s `json.dumps(record, sort_keys=True, separators=(',', ':'))` and encoded in UTF-8.

## Repeat the checks

Use a Linux release build on the same target. These runs used Rust 1.99.1, a 16-core Ryzen 9 5950X with 32 logical CPUs and an RTX 4090 for the offline pictures. The [earlier player](../../flight/2026-12-20/README.md#credits) and [revised player](../../pair/2026-12-20.json) use the same pack. The [steering example](../../../../../../engine/examples/steering.rs) runs as fast as it can with seed 9801 and a changing crosswind. Each simulation step represents 1/60 second.

| Build | Source revision | SHA-256 of the release example |
| --- | --- | --- |
| Rows | `52ee9945d8e6af7ae0803175f0355038a4abfd53` | `94eaa5ebee3f5ec6db4b03b730316f5d4f7c6c2348375ef4be15c45b0823479e` |
| Cache | `48c30e4057204ed632a7e6355d8f51d5f10cc33d` | `bb8e602f9afd51b041d42985a6f192305c90a4dd65232f0f7ce5ff70fc9bb0fe` |
| Spacing with `--poses` | `9949a78a6fcec8a9b318d02cf7ec4c583409a9a4` | `81b9b98872834b20eb3125ca3c5755ddc77a181ea4e8ce4a2ed0947408ee62cc` |

Run `cargo build --locked --release --example steering` in the [native crate](../../../../../../engine/README.md#build) at each steering revision. Keep the two executables separately. Set `ROWS` and `CACHE` to those paths. Use a fresh directory.

```bash
mkdir samples
for run in 1 2 3 4 5 6; do
  counts=(1024 2048 4096 8192)
  programs=(rows cache)
  if (( run % 2 == 0 )); then
    counts=(8192 4096 2048 1024)
    programs=(cache rows)
  fi
  for n in "${counts[@]}"; do
    for variant in "${programs[@]}"; do
      binary=$ROWS
      if [[ $variant == cache ]]; then binary=$CACHE; fi
      file="samples/${variant}_${n}_$run"
      "$binary" --rising --seed 9801 --birds "$n" --warmup 60 --ticks 1800 \
        --samples "$file.ns" > "$file.csv"
    done
  done
done
```

The [raw durations](durations.csv.xz) keep one column per invocation in this order, in nanoseconds. For the [run summaries](ticks.csv), the [sampler](../../../../../../engine/examples/steering.py) also checked Linux `VmHWM` every 100 ms. We measured the change in user plus system CPU time with `getrusage(RUSAGE_CHILDREN)` and recorded the change in each Linux `/proc/pressure` counter labelled `some` over the sampler call. Multiply `cpu_some_us` by 100,000 and divide by `elapsed_ns` for the percentage of time at least one task on the system waited for CPU.

To compare another steering change, set `PACK` to the same Fjord pack. Use the spacing revision above or copy its `examples/spacing.rs` into each build before compiling.

```sh
cargo run --locked --release --example spacing -- "$PACK" --poses > standard.csv
cargo run --locked --release --example spacing -- "$PACK" --dense --poses > dense.csv
```

For the camera comparison use [the recorded launches](../../../../trial/shots.py) with `track` and `record` at `--fps 2`. Set `--frames` to 83, 65 or 145 respectively. Add `--locked` for the view from shore. The single view uses `--size 1920x1080`. The pair uses `--size 3840x1080 --panels 1920x1080+0+0,1920x1080+1920+0`. Check the [archive digests](SHA256SUMS) with `sha256sum -c SHA256SUMS` in this directory.
