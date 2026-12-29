# The Fjord · Low sun in Studio · 29 December 2026 UTC

Watch [one minute over the inlet](../../../../trial/2026-12-29-inlet/Moving.mp4) or [stay on shore](../../../../trial/2026-12-29-inlet/Shore.mp4). Stop at 0:22 for the lowest turn. The [six shots](../../../../trial/2026-12-29-inlet/README.md#watch-either-side) use the same [Low sun player](../2026-12-29-low-light.json) as the films in this record. The later change to [The Passage](../../../../trial/2026-12-29-passage/README.md) has its own comparison.

## From a film into Studio

This edition contains [34 films](films.csv) with 238,920 pictures at 1920 × 1080 and 30 fps. Thirty-two have no audio. Two eight-second views of [The Passage](../../sound/2026-12-28-passage/README.md#choose-what-to-hear) carry five environmental mixes each. The viewer starts silent. The full-size films stay outside Git.

The [edit list](edits.csv) records each shot on the film clock and the flight clock. In Ridge, Dark water starts at film frame 720. Its illustrated moment is at frame 900, six seconds into the shot and twelve seconds into the flight. Press **Ctrl+T** to [open it in Studio](../../../../../../studio/README.md#watch-from-a-picture).

The [routes](routes.csv) cover 104 Studio files and 126 picture times. All opened at the same times as in the [preceding library](../../../../trial/2026-12-29-library/README.md). There are 45 routes into an uninterrupted flight. Across [19 links](../../../../trial/2026-12-29-library/README.md#where-can-a-shot-continue) from the shorter films, Studio opened a paused native picture matching the original RGB in every case. The film kept its place.

The [opening files](openings.csv) use eight combinations of player features. Both the host and [unpacked Void player](../2026-12-29-low-light-void.json) reproduced all 104 files. Their direction and times survived the change of flight identifier. Of the [83 JPEG illustrations](gallery.csv), 55 changed and 28 stayed byte-identical.

## Which pictures agreed?

We retained [2,190 uncompressed pictures](retained.csv.xz) from four twenty-minute visits. The [independent takes](marked.csv.xz) of The Last Bird matched the continuous recordings in all 900 frames per camera. At each of the [eleven marked views](guide.csv), three ways of reaching the picture agreed. After encoding, every frame in the short take was [closer to its matching frame](decoded.csv.xz) than to either neighbour. The comparison uses mean square error in luma.

The [quietest half-minute](quiet/passages.csv) in each four-minute section began at 3, 6, 9, 13 and 16 minutes. The calculation gives [each camera and schedule](quiet/changes.csv) equal weight. The tables also cover [sustained light](quiet/light.csv), [rapid changes](light/changes.csv) and [brief rises and dips](light/areas.csv). They measure changes in the recorded pictures. Physical brightness and viewing comfort require separate review.

For a closer look at the dark bands, compare the [moving water](../../../../trial/2026-12-28-water/README.md), [high cloud and low flocks](../../../../trial/2026-12-28-ridge/README.md) and [all 34 films](../../../../trial/2026-12-29-waterline/README.md#looking-farther-afield).

## Check the record

From this directory with GNU coreutils and Python 3.11 or later, run

```sh
sha256sum --check --strict --quiet SHA256SUMS
python3 -BS verify.py
```

The [verifier](verify.py) checks the published files, counts, digest formats and recorded matches. It does not need the film masters. To repeat the playback checks, [build the review kit](../../../../trial/README.md#keep-the-films-and-studio-together) with the matching player and pack.

These were offline Vulkan renders and private Wayland checks on one Linux x86-64 system with a GeForce RTX 4090 and driver 620.85.02. Both players used the host graphics stack. This leaves physical scanout, mixed HDR and SDR, lower-power hardware, battery use and the installed CrowbarOS session untested here.

OpenAI GPT-6.3-astra in Codex directed the recordings and checks using the existing Fjord artwork. FFmpeg 9.1 encoded the review films. See the [asset policy](../../../../../../ASSETS.md), [picture credits](../../../../../../studio/scenes/README.md) and [sound credits](../../sound/2026-12-28-passage/README.md).
