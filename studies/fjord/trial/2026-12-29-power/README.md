# Power on two quiet desktops · 29 December 2026 UTC

With spectacles scheduled, the discrete GPU used **5.34 Wh above its static baseline in Eco and 7.35 Wh in Balanced** over twenty minutes. On the integrated desktop the processor package used **9.07 Wh and 9.77 Wh extra**. Compare profiles within each meter. The package readings include other processor work.

## Twenty minutes on AC

Both desktops ran the same silent flight on one virtual 1920 × 1080 output at 60 Hz. **Eco** requested 30 fps and 1,024 steering birds. **Balanced** requested 60 fps and 2,048. The table follows the order of the visits on each meter.

Each playback window began after a minute of warmup. On integrated graphics, Balanced stepped down to Low detail and a 30 fps target within 21 seconds in both visits. With spectacles scheduled, Eco and Balanced presented **18.67 and 18.38 fps** at Low on integrated graphics and **30.00 and 60.00 fps** at Full on the discrete GPU. These rates use [Wayland presentation intervals](../windows.py) in the twenty minutes starting 60 seconds after the first submission.

| Desktop and meter | Visit | Mean W | Peak W | Total Wh | Extra W | Extra Wh |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Integrated · package | Static | 31.57 | 33.77 | 10.40 | — | — |
| Integrated · package | Eco · scheduled | 58.79 | 63.97 | 19.60 | 27.22 | 9.07 |
| Integrated · package | Balanced · off | 60.90 | 65.47 | 20.30 | 29.33 | 9.78 |
| Integrated · package | Balanced · scheduled | 60.89 | 65.69 | 20.30 | 29.32 | 9.77 |
| Integrated · package | Eco · off | 58.61 | 64.16 | 19.54 | 27.04 | 9.01 |
| Discrete · package | Static | 17.52 | 28.43 | 5.77 | — | — |
| Discrete · package | Eco · scheduled | 28.09 | 30.81 | 9.36 | 10.57 | 3.52 |
| Discrete · package | Balanced · off | 32.72 | 33.94 | 10.91 | 15.21 | 5.07 |
| Discrete · package | Balanced · scheduled | 32.73 | 34.32 | 10.91 | 15.22 | 5.07 |
| Discrete · package | Eco · off | 28.06 | 30.39 | 9.35 | 10.54 | 3.51 |
| Discrete · GPU | Static | 4.14 | 11.00 | 1.38 | — | — |
| Discrete · GPU | Eco · scheduled | 20.15 | 39.00 | 6.72 | 16.02 | 5.34 |
| Discrete · GPU | Balanced · off | 25.57 | 59.00 | 8.52 | 21.43 | 7.14 |
| Discrete · GPU | Balanced · scheduled | 26.18 | 59.00 | 8.73 | 22.04 | 7.35 |
| Discrete · GPU | Eco · off | 19.87 | 39.00 | 6.62 | 15.73 | 5.25 |

The static visit lasted 1,200 seconds. Package sampling began about 14 seconds late on both desktops, so each static package total covers **1,186 seconds**. The discrete GPU baseline and all playback totals cover 1,200 seconds. Extra watts subtract the static mean on the same meter. Extra watt-hours multiply that difference by the playback duration in hours. Calculations use unrounded readings.

## What the sensors cover

- **Integrated** used the Radeon graphics in a Ryzen 9 9900X. The Linux powercap package counter includes other processor work. It cannot isolate the cost of graphics. During scheduled Eco playback the GPU reported 100% busy in 1,090 of 1,200 samples, yet its `power1_input` readings at full load implied just 7–20 mW. We excluded this unreliable channel without rescaling it.
- **Discrete** used a Radeon RX 9060 XT with a Ryzen 9 9950X. The GPU's `power1_average` readings cover the device across clients. The processor package has a separate counter. The GPU reported a configured `power1_cap` of 150 W.
- **All readings exclude panel draw.** No wall meter covered the whole computer. Peak W is the largest observed one-second package average or sampled GPU reading. Neither these peaks nor the configured GPU limit establish a safe sustained power ceiling.

The [minute readings](minutes.csv) give elapsed time, energy and the highest reading in each minute. The two samplers ran independently.

- **Package.** Subtract consecutive RAPL `energy_uj` readings. At each wrap add the reported range of 65,532,610,987 µJ. Use only pairs inside the static visit, leaving 46 intervals in the first minute. For playback, take 1,200 consecutive intervals from the first sample at least 60 seconds after the visit's start marker.
- **Discrete GPU.** Convert microwatts to watts and count each reading for one second. Use samples 0–1199 of the static desktop and 60–1259 from player launch.

## The desktop during the visits

The idle artwork was disabled for the series. We left the virtual desktop static before starting the player. During that baseline, mean GPU busy time was 0.00% on the integrated device and 0.016% on the discrete device. Linux reported CPU pressure (`some`) for 0.136% and 0.019% of the time respectively. The compositor, samplers, background services and occasional diagnostic queries still ran. Each machine has one shared baseline. Changes in the rest of the desktop count toward the difference.

These were live Vulkan visits on CrowbarOS using Mesa RADV 26.2.8 and a headless Sway session at scale 1 in SDR. The Sway package version was not recorded in these traces.. The discrete driver emitted a Vulkan non-conformance warning. The player wrote timing, presentation and diagnostic logs. Separate short cold launches and the [earlier active-desktop 4K results](../2026-12-27-profiles/README.md) are outside the table.

We ran the Void candidate directly with `watch --span --adaptive --idle --stats --moment 165840 --seed 9801`, a fresh weather checkpoint per visit and the moving camera. Each visit set its own cap and flock. “Off” added `--natural` to skip spectacles.

## Studio on changing power

For **Automatic**, [Studio](../../../../studio/scene.py) passes [`--follow-power`](../../../../engine/README.md#follow-power) to the player during Watch and idle preview. In the [two-screen test](../../native/evidence/pair/2026-12-27-clock-void.md#live-checks), a [simulated system battery](../../../../engine/tests/power.py) changed from charging to discharging and back during playback. Both targets went **60 → 30 → 60 fps** with the same 2,048 steering birds. Refresh rate and adaptive limits still apply. The [repeat](../../native/evidence/pair/2026-12-28-rain-void.md#returning-to-the-inlet) also found no new supply reads during pause or display sleep.

The AC visits above used explicit caps. Neither desktop had a battery. Live unplug and reconnect in Studio, battery drain, battery-powered panels and an AC versus battery comparison on the same device remain untested. The [battery procedure](../README.md#measure-playback-on-the-current-desktop) describes which panels a discharge measurement can include.

## When both outputs went dark

The [Wayland check](../../../../engine/tests/wayland.py) used two virtual outputs in a separate panorama. When the second went dark, the player sent 115 pictures to the first between submissions 106 and 222. After both screens were switched off, the test allowed 0.6 seconds to settle and checked the next **2.2 seconds**. Both screens received pictures again on wake. An earlier attempt timed out waiting for the initial idle panorama, before the blanking test.

| Work | Evidence during virtual blanking |
| --- | --- |
| Frame submissions | **Zero** on either output in the checked interval. The [client trace](blanking.csv) matches 769 per-window present calls to 747 queue submissions. Between submissions 553 and 554 the last present call and the next were 2,841.59 ms apart. This gap includes the transition. |
| Simulation ticks | **No independent count.** The player skips scene preparation without a ready view. It reports steering ticks on the first picture and every 60th picture. No report appeared during blanking. The trace cannot rule out intervening ticks. |
| Audio | In a [separate playback check](../../native/evidence/pair/2026-12-27-seasons-void.md#pictures-and-playback), the [private PCM sink](../../../../engine/tests/audio.py) exited, stayed absent for 0.4 seconds and restarted on wake. Idle playback opened no sink. Physical speakers were untested. |
| CPU wakeups | **Unmeasured.** No scheduler wakeup trace was collected. The [player](../../../../engine/src/window.rs) still schedules an output scan every 500 ms in panorama and mirror modes. Stopped battery reads and an empty frame log cannot establish zero wakeups. |

In a [desktop session](../../../../ARCHITECTURE.md#desktop-idle-session-v1) the host cancels playback for blanking, lock or suspend. The virtual test stopped an Eco desktop visit while both outputs were off. The [unpacked Void v1 player](../../native/evidence/pair/2026-12-29-v1-void.md#stage-and-check) also passed that check. The [earlier cancellation trial](../2026-12-27-startup/README.md) measured exit latency. Physical display sleep, wake and the timing of a panel's last scanout remain untested here.

## Check the record

The AC visits and the blanking trace used different working builds made before the [cloud fade revision](../../native/evidence/performance/2026-12-29-veil/README.md). The linked tests of sound and simulated batteries identify their own builds.

| Input | SHA-256 |
| --- | --- |
| AC visits · Void player | `046ff7d3c196a97ac405f6a69616b2b12d6328548666154ffcf1bdcbc2e3de83` |
| Blanking · host player | `469b56927501ea43af9e98b62b61d85ae2be5f5b687af64506c1684474005c19` |
| Fjord pack for both | `7599397113be1b607d7bc65ad6c6a8a8d1b264339f8786ba1550249b9cecde9a` |

Run these commands here with GNU coreutils and Python 3.11 or later.

```sh
sha256sum --check --strict --quiet SHA256SUMS
python3 -BS verify.py
```

The [verifier](verify.py) recomputes the table from the minute aggregates and checks the gap between client calls. The trace pairs [timings and diagnostics](../../../../engine/README.md#capture-and-measure) by submission. Empty panel cells indicate no call for that window. The trace uses elapsed milliseconds and contains no power-off timestamps. The 2.2-second assertion came from the running Wayland test.
