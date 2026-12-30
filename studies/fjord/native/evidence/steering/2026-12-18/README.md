# Steering a bank across the inlet · 18 December 2026 UTC

This CPU trial measures one sixtieth of a second of simulated flight. It includes indexing, steering, wind, lift, bounded turns and wing phase. There is no renderer, visible count, presentation, pack or Wayland connection in the trial.

## Cost per tick

I ran the [release example](../../../../../../engine/examples/steering.rs) three times per count on a 16-core Ryzen 9 5950X with 32 logical CPUs, Linux and Rust 1.99.1. The desktop was active, with other work including compilation during the last pass. Each run used seed 9801 and varying horizontal wind. It warmed for 60 ticks and timed the next 1,800. The first shore turn falls in that interval. At 2,048 and 100,000 birds the third run, during compilation, set the highest p95, p99 and maximum.

The timing columns are milliseconds. The [summaries](ticks.csv) include the maximum observed process high-water mark in KiB, sampled from Linux `VmHWM` every 100 ms. The [raw durations](durations.csv) are in nanoseconds, one row per timed tick. Each column names a population and run number, such as `2048_2`. Percentiles use the nearest rank.

| Simulated birds | Workers | Median range | Highest p95 | Highest p99 | Longest tick | Peak MiB | Largest bucket |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1,024 | 1 | 1.00–1.00 | 1.24 | 1.27 | 1.96 | 3.73 | 30 |
| 2,048 | 2 | 1.09–1.32 | 2.50 | 3.02 | 6.95 | 3.85 | 37 |
| 4,096 | 4 | 1.20–1.45 | 1.93 | 2.23 | 3.81 | 4.14 | 41 |
| 8,192 | 8 | 1.43–1.52 | 2.01 | 2.35 | 4.16 | 4.68 | 30 |
| 8,193 | 8 | 0.68–0.72 | 0.93 | 1.41 | 3.29 | 4.67 | 30 |
| 100,000 | 12 | 7.12–8.38 | 12.23 | 19.71 | 48.66 | 13.05 | 61 |

One worker means the calling thread. Each larger flock owns its pool. The trial runs one flock at a time. Above 8,192 birds the model refreshes each bird's social forces every third tick after the initial step. This explains the drop at 8,193. The grid, wind, lift and motion update every tick.

At 100,000 birds, 30 ticks in the third run exceeded 16.67 ms. The 489th timed tick after warmup took 48.66 ms. All ticks were below that budget in the first two runs. These results leave open the cost of full playback, competing worlds, sustained heat, power and slower processors.

## Clearance and neighbours

The feeding route shrinks with the radius of the initial bank, keeping all lane targets at least 12 m inside the 220 m turn radius. At seed 9801 the route uses 87.5%, 81.7%, 75.0%, 70.7%, 70.7% and 22.4% of the full path dimensions respectively, in population order above. The horizontal speed along the route stays the same at each phase, so larger banks turn sooner. The turn itself is soft. A bird can overshoot a target. The separate [clearance trial](coverage48.csv) checked every bird after every step. In crosswind the 2,048-bird bank stayed between 32.35 and 114.02 m above the water over four simulated minutes. Under a constant 20 m/s downdraft the minimum was 17.13 m over two minutes. At 100,000 birds the crosswind run reached a minimum height of 11.67 m and a maximum horizontal radius of 218.64 m in 35 seconds. This checks the water plane and inlet radius. Terrain and cliff clearance in the rendered scene require separate inspection.

The search visits 27 hash slots. Distant cells can share a slot. Each observer takes at most 48 other identities per slot, starting at its own offset and rotating by 48 each refresh. Every identity in an unchanged slot gets a turn. Moving birds can still miss one another. At the end of each simulated second the trial compared sampled neighbours with every neighbour within 1.5 m. It counted each direction separately and covered all three refresh groups on consecutive ticks above 8,192.

| Birds | Wind | Seconds | Close observations | Missed |
| ---: | --- | ---: | ---: | ---: |
| 2,048 | Cross | 240 | 2,387,342 | 0 |
| 2,048 | Down | 120 | 1,142,626 | 16 |
| 8,192 | Cross | 35 | 1,034,230 | 0 |
| 8,193 | Cross | 35 | 1,029,302 | 0 |
| 100,000 | Cross | 35 | 10,799,666 | 552 |

With a [16-bird rotating window](coverage16.csv), 135,351 of 2,360,644 observations were missed in the four-minute run. The different windows produce different paths. The counts measure search coverage. They cannot establish a collision rate. The [earlier timing runs](initial.csv) and [development pass](development.csv), including a 57.60 ms outlier, used a fixed route and the first 16 entries in each linked list. Only summary timings survive for those runs. Their largest bucket reached 173.

## Repeat

From the [native crate](../../../../../../engine/README.md), choose a fresh output directory. The [Linux sampler](../../../../../../engine/examples/steering.py) runs three sweeps, reads process memory and joins the raw tick files by population and run number. The clearance probe runs separately in the test harness so its uncapped search stays outside the timed loop.

```sh
cargo build --locked --release --example steering
python3 examples/steering.py target/release/examples/steering steering-results
cargo test --locked --release --lib measure_clearance_and_neighbour_coverage -- --ignored --nocapture
```

Build inputs, SHA-256

```text
35c7b78d92b4c4643e50f50b5812eba673f0ef2a0a52bc2be4a2e5e2b29b3132  src/flock.rs
80b47833067c0de395dcf39842358cf16c31959710a410426e55f24d25dcf4b4  examples/steering.rs
c7396d0c2bdac95cb806c9b4ac8d7e4921c10cddc7fcc0ee432b3299742430ac  Cargo.lock
```
