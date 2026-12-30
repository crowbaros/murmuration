# Leaving during startup · 27 December 2026 UTC

A [desktop visit](../../../../ARCHITECTURE.md#desktop-idle-session-v1) can end before the first picture. The new player checks the pipe while reading the pack and preparing graphics. In these [112 starts](starts.csv) it finished none of the 32 interrupted graphics loads. The earlier build finished all 32 before stopping. Neither build submitted a picture or wrote a weather checkpoint in the 80 interruptions during loading.

## How long until the process exited?

Elapsed milliseconds from closing the pipe or writing one byte to process exit, including cleanup. Each cell is the median of eight launches, followed by the slowest.

| Stop request | Earlier | With cancellation |
| --- | ---: | ---: |
| 36 ms after sending the start line | 140.9 / 143.8 | 4.0 / 4.4 |
| 50 ms after the pack report | 990.1 / 1,003.8 | 56.7 / 59.6 |
| 160 ms after the pack report | 885.4 / 943.0 | 59.7 / 70.2 |
| 380 ms after the pack report | 659.3 / 664.7 | 74.9 / 76.5 |
| 540 ms after the pack report | 494.5 / 521.7 | 84.2 / 91.4 |
| Both outputs have a first submission | 93.5 / 100.9 | 100.0 / 104.1 |
| Both outputs then blanked for half a second | 96.5 / 106.5 | 103.8 / 337.9 |

After launch the earlier build exited slightly faster at the median. One stop with both screens off took 338 ms in the new build. An in-progress driver call can still delay exit. The desktop must handle locking, blanking and dismissal independently of the player.

For the 16 launches per build that reached both panels, median time to first submission fell from 1,195 to 940 ms. The first such visits took 1,190 and 929 ms respectively. Median graphics preparation took 880 and 626 ms. Median peak process RSS fell from 736 to 719 MiB. Every one of these visits left one checkpoint. They lasted at most three submissions. The readings cannot establish sustained memory, power or frame pacing.

## Repeat

Run the [probe](../../../../engine/tests/startup.py) on Linux with Python 3.10+, Sway and swaymsg. Give it two [release players](../../../../engine/README.md#build) and one identical pack. Each process gets a fresh private state directory. The players alternate order across rounds for each kind of stop. Odd rounds close the writer. Even rounds send `?` with the pipe still open. The player uses its ordinary idle clock, so birds and weather can differ across launches.

```sh
python3 -Bu ../../../../engine/tests/startup.py "$PACK" "$EARLIER" "$NEW" --rounds 8 > visits.csv
```

The probe runs in one private Sway session. It starts timing at the desktop start line, after the greeting. `before_ms` gives the time to the request. Numbered triggers are delays after the player reports pack decoding, so the two builds may be doing different work at the same trigger. Read `graphics_ms`, `first_ms`, `submissions` and `checkpoint` to see how far each got. A faster system may already have a picture. Empty timing fields mean the player never reported completion of that stage. `exit_ms` uses a Linux process descriptor. The CPU and peak resident memory columns come from wait4 over the child's entire lifetime. The player's own elapsed times start when it accepts the line.

This run used release builds with Rust 1.99.1 on a GeForce RTX 4090 with Vulkan and Sway 1.12. Both virtual SDR outputs shared a panorama at 3,840 × 1,350. The 1,920 × 1,080 surface ran at nominal 60 Hz and the 1,440 × 900 surface at 75 Hz with 1.25 scale. Balanced requested 60 fps, adaptive detail and 2,048 steering birds. Driver and filesystem caches had already seen the scene. No cache was flushed. This was an active desktop, with no other flight running. Submission times do not measure physical scanout or the host's response to a key.

| Input | Revision | SHA-256 |
| --- | --- | --- |
| 1 · Earlier | `7f7d939` | `f626c52e576aa6e6eac940d40e52596a5598a165d1f74fe24bad38585bef33eb` |
| 2 · With cancellation | `ba21401` | `acd2fcaa3522c2d252da650cd676f958f128f08182ab9c94c6581142ad801d45` |
| Fjord.pack | Both | `7599397113be1b607d7bc65ad6c6a8a8d1b264339f8786ba1550249b9cecde9a` |
