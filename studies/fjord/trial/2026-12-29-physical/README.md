# One output on each desktop · 29 December 2026 UTC

**Each CrowbarOS desktop exposed one Wayland output.** The KVM copied the
main picture. Linux counted two connected, enabled DRM connectors on each
desktop, but Fulcrum and Fjord each listed a single screen. We tested
Panorama, Mirror and live mode changes on both desktops. The two screens
below never formed a pair.

| Layout | Current mode | Scale | Logical size | Orientation | Fjord screens |
| --- | --- | ---: | --- | --- | ---: |
| Wide | 6144 × 2560 at 119.991 Hz | 125% | 4915 × 2048 | Landscape | 1 |
| UHD | 3840 × 2160 at 59.982 Hz | 150% | 2560 × 1440 | Landscape | 1 |

The [layout readings](layouts.csv) compare `crowbar displays list --json`,
the current modes and logical sizes from `wayland-info` and the pixel sizes
from [`fjord --list-screens`](../../../../engine/README.md#compose). Scale is the
desktop percentage. The CSV gives the current refresh in millihertz.

## What appeared on the KVM

| Desktop | Panorama · moving camera | Mirror · fixed camera, 1920 × 1080 film |
| --- | --- | --- |
| Wide | ![Birds above the inlet with black bands above and below the wide picture.](wide-span.webp) | ![A complete 16:9 view centred within the wide desktop with black bars at both sides.](wide-mirror.webp) |
| UHD | ![The flock and waterfall fill the 16:9 capture, with a pale outline at the outer edge.](uhd-span.webp) | ![The complete fixed view fills the UHD capture, with a pale outline at the outer edge.](uhd-mirror.webp) |

These are four separate 16-second standalone visits. The KVM fitted Wide
into its 3840 × 2160 feed with bands above and below. Mirror also left
space on either side of the film. Both UHD pictures filled the feed, though both show a pale, nearly uniform outline at the outer edge. Wide mirror also shows a narrow grey line outside its black bars. Its source is unknown from these captures, so old desktop content, compositor framing and KVM handling remain open checks.
One sample per visit shows the framing after startup. It cannot establish
when a physical panel scanned out a wing.

**All six visits started below native resolution**, including the two
visits with mode changes. The player logged the first buffer at scale 1
and the logical size in the table. The compositor marked that frame as
presented each time. Frame two used the full output size. In Mirror the
film stayed at 1920 × 1080 throughout. These records cannot tell us
whether a viewer noticed the first frame.

## Changes during playback

Two more Panorama visits ran for 25 seconds each. Four seconds into each
flight we started a temporary mode with `crowbar displays configure` and
used `crowbar displays revert` about seven seconds later. Fulcrum chose the
new UHD scale automatically. We did not change scale in isolation. The
display layout and idle settings matched their starting values after each visit.

| Visit | Temporary mode | Interval entering it | Interval returning to the original |
| --- | --- | ---: | ---: |
| Wide · refresh only | 6144 × 2560 at 59.991 Hz, 125% | 418.765 ms | 236.102 ms |
| UHD · resolution and scale | 1920 × 1080 at 60 Hz, 100% | 201.208 ms | 167.627 ms |

Each interval ends at the first presentation feedback record with the
changed refresh period. On UHD the submitted buffer size changed one
frame later in each direction. In both visits the player kept one output,
the submitted world times increased and the sampled steering ticks
advanced. We could not tell whether individual birds kept their course
or whether the desktop flashed during a change. Neither visit tested
unplugging a cable.

## Losing the only output

In an [earlier physical visit](disconnect.txt) on 26 December UTC, the
[Void player](../../native/evidence/pair/2026-12-20-waterfall-void.json)
started with one 6144 × 2560 view, 2,048 steering birds, adaptive detail,
spectacles off and a 30 fps cap. After the report for frame 25,380 the
player logged `outputs=0`. The excerpt retains the opening and final reports.
The visit ended without a reconnect and its presentation log ends mid-row.
This records detection of the loss of the sole output. Recovery and
continued flight on a surviving display remain open.

## Check the readings

The [Void v1 player and pack](../../native/evidence/pair/2026-12-29-v1-void.json)
matched both SHA-256 digests before and after playback on x86-64 Linux.
Wide used Vulkan on a GeForce RTX 5060 with driver 620.85.02. UHD used
a Radeon RX 9060 XT with Mesa 26.2.8. RADV printed a non-conformance
warning on all three UHD visits. These short checks give no sustained
pacing, power or HDR result.

Each 29 December launch used `watch --moment 383600 --weather clearing --natural --seed 9801`
with `--flock 2048 --adaptive --fps 60 --stats`, sound off and the visit
duration in `--stop-after`. Panorama used `--span` and Mirror used
`--mirror --size 1920x1080 --locked`. Detail stayed at Full. Of 6,781
submissions, 6,776 received presentation feedback. Five visits ended
with one final submission unreported. There were no reported discards.

The [readings](readings.tar.xz) contain display observations (`events.jsonl`),
player reports (`stats.txt`), submissions (`windows.csv` from `--timings`)
and compositor feedback (`feedback.csv` from `--feedback`) for each visit.
Observation times start just before launch. Presentation times are relative
to the first presentation. To check the [digests](SHA256SUMS), then
[recompute the counts and intervals](check.py) with Python 3.11 or later,
run these commands in this directory.

```sh
sha256sum --check --strict SHA256SUMS
python3 -BS check.py
```

*The Fjord*, Murmuration contributors, [CrowbarOS / Murmuration](../../../../README.md).
Original art under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
where rights exist. See the [landscape and lunar credits](../../FLIGHT.md#credits),
[native credits](../../../../engine/README.md#credits) and [rights policy](../../../../ASSETS.md).
OpenAI GPT-6.3-astra in Codex captured the four full KVM JPEG frames during
playback and used ImageMagick to resize them to 960 × 540, remove metadata
and convert them to WebP.

## What still needs a physical pair

For [issue #32](https://github.com/crowbaros/murmuration/issues/32), start
with two independently addressable screens on **one** Wayland desktop.
Confirm both in the player's screen list and [Studio's map](../../../../studio/README.md#choose-screens).
Keep connector names and raw desktop diagnostics private.

| Physical check still open | What to look for | Existing comparison |
| --- | --- | --- |
| Panorama and Mirror | Span one flight across both screens, then fit the complete picture on each. Check framing and black bars on unequal shapes. | [Virtual screens](../../native/evidence/pair/2026-12-27-screens-void.md#at-the-displays) |
| Mixed scale and orientation | Put a portrait beside a landscape at different scales. Check each native buffer and the size, speed and direction of a crossing bird. | [Virtual rotation and scale](../../../../engine/tests/screens.py) |
| Measured bezel gap | In [Measure](../../../../studio/README.md#measure-a-panorama), enter the lit widths and top-left positions in millimetres from one origin. Compare the desktop fit with the measured gap. Watch both ways for a duplicated bird, a missing strip, clipped wings or a jump in exposure. Photograph the join and keep both views at a common time. | [Offline crossing with a 20 mm gap](../../native/evidence/flight/2026-12-27-measured/README.md) |
| 60 Hz and 120 Hz together | Cap both at 60 fps. Record feedback on each side, swap the fast side and compare the visible flight at the join. | [Two virtual modes](../2026-12-28-screens/README.md) |
| Live changes and a dark screen | Unplug and reconnect one screen, rotate it, change its scale and leave it black in Studio. Check the surviving flight for a reset and both screens for an old desktop frame. Repeat through lock under normal host policy. | [Virtual layout changes](../../../../engine/tests/wayland.py) |

Use a [screen visit](../README.md#measure-playback-on-the-current-desktop)
for each stable layout. Keep display changes in a separate visit. For
two adjacent 1080p screens at scale one, the [return flight](../README.md#try-the-join-on-an-existing-desktop)
also measures the same bird crossing in both directions.
