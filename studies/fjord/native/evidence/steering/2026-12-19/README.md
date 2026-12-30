# The rising flock · 19 December 2026 UTC

How much of a 16.67 ms frame does the [player’s flock](../../../../../../engine/README.md#a-steering-flock) need to steer? The 2,048 birds took a median of 0.67 ms per tick in the last of these three studies. The slowest tick across those three runs at 2,048 birds took 1.62 ms. These are CPU measurements of a 60 Hz simulation. The renderer, weather sampler, display and compositor are outside the measurement.

## Searching the same neighbourhood

The [spatial index](../../../../../../engine/src/flock.rs) stores bird IDs in cell order. The first version visits each of 27 cells separately. The second walks three adjacent cells in a single slice where possible. Wrapped rows and crowded grids retain the original cell visits. Both versions add the steering forces in the same order.

Each timing below is the middle of three run medians in milliseconds. The percentage compares the first two columns. The last column includes a later change to the birds’ preferred heights and distances from shore. That change also changes the search workload.

| Birds | Workers | Separate cells | Rows | Reduction | Higher crest |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1,024 | 1 | 0.7590 | 0.5840 | 23.1% | 0.5183 |
| 2,048 | 2 | 1.0283 | 0.8230 | 20.0% | 0.6733 |
| 4,096 | 4 | 1.6258 | 1.1489 | 29.3% | 0.9859 |
| 8,192 | 8 | 1.9780 | 1.5567 | 21.3% | 1.3808 |

One of the 21,600 timed steps with separate cells exceeded 16.67 ms, at 4,096 birds (18.3993 ms). No step exceeded that budget in either later sweep. Across the three runs of the higher crest at 8,192 birds the highest p99 was 2.1248 ms, the longest step was 3.5335 ms and peak process memory was 4.77 MiB.

For the cell and row versions, positions, velocities and wing phases of every bird matched byte for byte in a separate replay. It sampled 40 seconds at 10 Hz for both seeds (9801 and 1) at all four counts in clearing weather, then 20 minutes at 1 Hz with 2,048 birds and seed 9801 in the ordinary inlet wind. The original feeding route also reproduced the [earlier neighbour counts and clearance measurements](../2026-12-18/coverage48.csv), including the missed neighbours at 100,000 birds. That larger trial staggers social updates. Every bird here steers every tick.

## Repeat

These runs used a 16-core Ryzen 9 5950X with 32 logical CPUs, Linux, Rust 1.99.1 and an active desktop. The [release example](../../../../../../engine/examples/steering.rs) steps the rising bank in a changing crosswind, seed 9801. The [sampler](../../../../../../engine/examples/steering.py) runs one count at a time, in ascending order, three times. Each run warms for 60 ticks and measures the next 1,800. One worker is the calling thread. At higher counts the flock owns a worker pool. Process memory is the largest observed Linux `VmHWM`, sampled every 100 ms.

From the [native crate](../../../../../../engine/README.md), use a fresh output directory for each revision.

```sh
cargo build --locked --release --example steering
python3 examples/steering.py target/release/examples/steering results --rising
```

The summaries give nearest-rank percentiles in milliseconds. The raw columns give nanoseconds in tick order, labelled by count and run. Check the [file digests](SHA256SUMS) with `sha256sum -c SHA256SUMS` from this directory.

| Study | Summary | Raw ticks | SHA-256 of the steering executable |
| --- | --- | --- | --- |
| Separate cells | [Runs](before/ticks.csv) | [Durations](before/durations.csv) | `9dd8861701156f2a94eced01f0a19574e44d9233a261e742e62594ca1cc13d34` |
| Rows | [Runs](rows/ticks.csv) | [Durations](rows/durations.csv) | `d57b1504b6e56c876825961b487d9c2c10d4c60cb594a905cc6840225915d838` |
| Higher crest | [Runs](flight/ticks.csv) | [Durations](flight/durations.csv) | `80ee6428e98014b061550fdb362156b5b2c3468ffe508928a8fa0c53f3c03501` |

SHA-256 of the corresponding source revisions

```text
fad1057cfaf8e07bc06ccb6d742e02b8e163bfc885b2c5c5d1e0a72cd5b193ed  src/flock.rs (separate cells)
6b11410ad499e74df69271625150783bb5a168fbb1689d29d23415749faafbe4  src/flock.rs (rows)
c7f3e4d0b204e9e3d42f6811cf5f670c81c96e228dcc2c5f0b2727d63a7555da  src/flock.rs (higher crest)
e07beb859be494dd9cf7286eec2e4089b4cc0e65e3fa8ecf84bd749ee2f69d73  examples/steering.rs
f6855122e1af54afbc396bb6c6f7cbf12c8b30750aff74b6ae213dbc84cd6195  examples/steering.py
c7396d0c2bdac95cb806c9b4ac8d7e4921c10cddc7fcc0ee432b3299742430ac  Cargo.lock
```
