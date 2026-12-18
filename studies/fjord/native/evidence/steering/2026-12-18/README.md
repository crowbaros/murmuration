# Steering a bank across the inlet · 18 December 2026

This CPU trial measures the time to advance a simulated bank by one sixtieth of a second. There is no rendering, visible bird count, Wayland connection or frame cap in this measurement. Each update includes the spatial index, social forces, wind, turns and wing phase.

On a 16-core Ryzen 9 5950X with 32 logical CPUs, Linux and Rust 1.99.1, I ran the [release example](../../../examples/steering.rs) three times per count on an active desktop. Each run started with seed 9801, warmed up for 60 ticks and timed the next 1,800 ticks. The synthetic wind varies along both horizontal axes. The first turn toward the far shore falls inside the sample. All values below are in milliseconds per tick. The [CSV](ticks.csv) preserves each run in order.

| Simulated birds | Workers | Median range | Highest p95 | Highest p99 | Longest tick | Largest bucket |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1,024 | 1 | 0.96–0.98 | 1.14 | 1.16 | 1.63 | 30 |
| 2,048 | 2 | 1.08–1.12 | 1.30 | 1.46 | 2.84 | 35 |
| 4,096 | 4 | 1.24–1.28 | 1.58 | 1.78 | 3.48 | 45 |
| 100,000 | 12 | 6.59–7.17 | 8.12 | 8.57 | 11.25 | 173 |

One worker means the calling thread. Above 8,192 birds, each bird refreshes neighbour forces every third tick. The grid, wind, lift and motion still update at 60 Hz. The largest bucket counts all birds assigned to a hash slot, including distant cells that share a slot. Each search examines at most 16 entries per slot. A crowded slot can hide a near bird, so close approaches remain possible.

The active desktop matters. During an earlier development run a 4,096-bird tick took 57.6 ms. The three runs above did not reproduce it. Leave time for presentation and measure the entire scene before setting a supported population. This short trial cannot establish sustained cadence, power, thermals, physical display timing or results on a smaller CPU.

## Repeat

From the [native crate](../../../README.md), run the following three times. The timer starts immediately before each call to `Flock::step`. Percentiles use the nearest rank.

```sh
cargo build --locked --release --example steering
for count in 1024 2048 4096 100000; do
    target/release/examples/steering --birds "$count" --warmup 60 --ticks 1800 --seed 9801
done
```

Build inputs, SHA-256

```text
90d65688ddcd8ce95b28166b483d6a2b88e21c8f275820967386d8327225af0e  src/flock.rs
36872c42cc4aa0fbc9dd470d424c1e1471f5093f230972b4acad9193e3b9f07e  examples/steering.rs
c7396d0c2bdac95cb806c9b4ac8d7e4921c10cddc7fcc0ee432b3299742430ac  Cargo.lock
```
