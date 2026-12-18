# Phase III playback measurements

These records measure the native player from the merged Phase III code with the
matching offline Fjord pack. The player hash is
`5a61d7ce6088a6381f02a22e47d44c9af35280175b9d51379406f9409a41564d` and the
pack hash is
`7599397113be1b607d7bc65ad6c6a8a8d1b264339f8786ba1550249b9cecde9a`.

## Twenty-minute visit

`visits/` contains one ordinary and one natural visit at 3840 × 2160 on one
virtual SDR Wayland output. Each used a 60-second warmup, 1,200 measured
seconds, seed 9801, inlet moment 165840, `--adaptive`, a 60 fps cap and 2,048
steering birds. The ordinary visit included thirteen private stills at the
named events. The natural visit used the same sample points. The timing and
power tables exclude those images, and the archive contains only CSV readings
and the two `visit.json` records.

Both visits kept the full detail tier and discarded no presentation frames.
Ordinary playback averaged 57.7717 fps, with median/p95/p99/maximum intervals
of 16.9770/19.5362/23.7901 ms and 97.6473% within 1.25 times the 60 fps
budget. Natural playback averaged 57.6646 fps, with
16.9861/19.5842/22.7409/144.1728 ms and 97.5764%. The initial Phase III goal
is 99%, so these visits do not meet that goal. They ran on an active desktop
with a virtual compositor. They are playback evidence, not a quiet-machine or
physical-display result.

The active-minus-ambient board-power estimates were 34.442 W (11.4806 Wh)
for ordinary flight and 33.311 W (11.1035 Wh) for natural flight. GPU thermal
flags were inactive in all samples. Peak RSS was 718.527 MiB and 721.227 MiB.
The full sensor readings are in `readings.tar.xz`. SHA-256 values are listed
below.

```sh
sha256sum visits/*
# fdc94c30e1137deec67ca7fda38a99e1df3523839af91059a63c0ce1906f54f7  visits/resources.csv
# 72e09ead7ecfdd7bd2a7a893e7fb462e4b9d172e4f78132ad50fd993df74a9d8  visits/live.csv
# 64f566b7c2dbffdb8d791e7291e48547d742f842751567c91a864f8f482f1d  visits/hitches.csv
# c978640d29d1b785fa2d602914345daa71d723160b7a584cee316e1b173c5880  visits/readings.tar.xz
```

## Layout survey

`layouts.csv` records four short natural-flight surveys with the same 2,048-bird
flock, seed 9801, 15-second warmup and 60-second measurement. The virtual
Wayland output was full detail at 1,920 × 1,080, 2,560 × 1,440, 3,440 × 1,440
and 3,840 × 2,160. Each presented 3,600 frames, discarded none and kept every
presentation interval within 1.25 times the 60 fps budget. These are short
layout checks on the same virtual compositor, not sustained physical-display
results.

## Thermal repeat

`thermal.csv` records three five-minute natural-flight repeats at the same
virtual 3,840 × 2,160 output, after a 60-second warmup. Eco used 1,024 birds
at a 30 fps cap. Two Balanced runs used 2,048 birds at 60 fps. No presentation
feedback frame was discarded. Eco stayed within 1.25 times its 30 fps budget
for 99.98% of presentation intervals. Balanced repeats were
97.33% and 99.69% within the 60 fps threshold. The sensor samples reported no
software or hardware thermal flags. Power is an active-minus-ambient estimate
from the virtual Wayland desktop, not a quiet-machine or physical-display
measurement.

```sh
sha256sum layouts.csv thermal.csv
# 992e8f5e4c5d1ea326c93d72c4f646e9c5a56d03d9a673b522ed44cadd560d0b  layouts.csv
# 66773848027d6560fa12b5b951264b0aba5d2003f9e7093ba759eeeba446e24c  thermal.csv
```
