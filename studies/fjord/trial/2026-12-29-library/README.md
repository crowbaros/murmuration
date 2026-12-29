# A saved picture and the flight around it · 29 December 2026 UTC

Open [Dark water](../2026-12-28-ridge/README.md#six-moments) at the low turn. Watch the left side of the flock come up first. From shore you can see how far the birds are above the water. In the moving view the water disappears.

With the [full review kit](../README.md#keep-the-films-and-studio-together), try these commands one at a time. The first opens that turn. The second takes you to the rock as the Witness lifts a wing. **C** switches cameras at the same instant. Press **Space** to fly on or **Q** to leave.

```sh
./Review --scene Studio/scenes/dark-water.json
./Review --scene Studio/guide/moving/last-bird.json
```

For a short visit from the checkout, try the [six quiet passages](../2026-12-29-dawn/README.md) or [three scheduled encounters](../2026-12-29-encounters/README.md). Both include moving and fixed cameras.

## What opens?

The [thirteen programmes](films.csv) contain 34 movies and 238,920 frames. All are offline 1920 × 1080 SDR recordings at 30 fps. This edition includes 124 PNG pictures and two illustrated times in The Last Bird. The full films stay outside the repository.

A saved time belongs to the original flight. For example, Dark water has a mark at `0:12:00`. The shot in Ridge starts six seconds into the flight and is third in the film. **Review** opens the movie at `0:30:00`, six seconds into that shot. **Ctrl+T** takes the original twelve seconds into [Studio](../../../../studio/README.md#watch-from-a-picture).

The [edit list](edits.csv) gives the start and length of each shot in film frames. `launch` gives the time of its first frame on the original flight clock. `picture` is the film frame of the illustration. A time belongs to a shot from its first frame through the frame just before its end. The [lookup](../review_scene.py) prefers a matching uncut flight, then the first suitable recording in programme order.

The [results](routes.csv) cover 104 files in Studio and 126 illustrated times saved as temporary scenes. Every route opened on the requested picture. The uncut flight took 26 of the Studio files and 19 of the illustrated times. For each check we compared the first picture with an independent decode of the expected movie and frame, switched cameras twice and compared again. A different edition, a mark between frames and a view beyond the recordings were refused. The last possible time in Long evening was `19:59:29`.

The two tables use `direction_sha256` to identify the same opening across filenames. It hashes UTF-8 JSON after removing only `mark`, with keys sorted and separators set to comma and colon. The launcher checks the actual scene and compares its settings directly. It needs no table.

## Where can a shot continue?

In Quiet, try **2**, **P**, then **U**. Long evening opens paused at `6:15:00`. The spruce tops are easy to follow from shore. Press **C** to look up through them. **Space** plays past the end of the short shot. There are 19 such links across Quiet, Ten flights and The Last Bird.

At the first, illustrated and last frames of each matching shot, [all 57 switches](../check_uncut.py) arrived at the expected frame. We checked both cameras with the spectacles on and off. The [first decoded pictures](first.csv) in a separate set of 40 direct entries matched the same movies opened alone. Four camera or spectacle changes after each entry kept the right time. We used mpv 0.42.0 with null video and audio outputs. The first-frame digests cover the PNGs written by mpv.

## How quiet is the evening?

The [quietest half-minutes](quiet/passages.csv) started at 3, 6, 9, 13 and 16 minutes. Press **R** in Long evening to visit them. The busiest started at 30 seconds. The [four films](quiet/changes.csv) kept the same five stops as the [previous edition](../2026-12-29-replay/README.md). Each four-minute section contributes the half-minute with the lowest mean absolute change in BT.709 luma. Each view has equal weight and each half-minute contains 899 steps at 320 × 180.

| View | Longest bright run in frames | Largest step in picture mean | Cells with repeated changes |
| --- | ---: | ---: | ---: |
| Shore, off | 5,322 | 0.109 | 0 |
| Moving, off | 729 | 0.510 | 739 |
| Shore, scheduled | 5,476 | 0.349 | 340 |
| Moving, scheduled | 1,123 | 1.199 | 755 |

For [sustained highlights](quiet/light.csv), a cell on that grid must stay above 204 on a 0–255 scale. The [faster changes](light/changes.csv) use limited-range luma at 160 × 90. After a change of at least 22 codes the next must reverse direction by at least 22. We counted cells with at least six changes in 30 steps. In both moving films the largest count came at `17:40:22`. Try **Shift+B** from the opening to see the bird come across. The largest whole-picture step in scheduled flight came at `13:37:03`. The [brief rises and dips](light/areas.csv) use four time scales. All these measurements include compression and motion. They help find frames to inspect and cannot establish physical brightness or certify comfort.

## Does the marked flight agree?

The [standalone](../../native/evidence/pair/2026-12-29-descent.json) and [unpacked Void](../../native/evidence/pair/2026-12-29-descent-void.json) builds used the same pack. Both ran on one x86-64 Linux host with an RTX 4090 and Vulkan driver 620.85.02. The uncut flight used seed 9801, world second 165900, Changing weather and 2,048 steering birds advanced from launch. The four recordings used four foreground samples and one pose per frame.

We kept [2,190 original frame digests](retained.csv.xz) from the four continuous recordings. In the two scheduled flights this includes all 900 frames per camera from `13:30:10` through `14:00:09`. The [uncompressed comparison](marked.csv.xz) matched at all 1,800 frames across five draws. The first column of hashes is a sampled reference. The others come from each player starting at the mark, the Void player sampling from launch and the uninterrupted standalone recording. The [eleven guide stops](guide.csv) also matched. These results leave the [earlier differences](../2026-12-29-replay/README.md#can-a-marked-flight-reproduce-the-picture) on record.

After encoding, each [decoded frame](decoded.csv.xz) in the short film was closer in luma to the intended frame than to either neighbour in the long film. Minimum and median PSNR were 46.26 and 47.62 dB from shore and 47.55 and 49.27 dB in flight.

## Which pictures changed?

We compared this edition with the [nine earlier programmes](../../native/evidence/pair/2026-12-29-return.md). All 78 shared illustrations were byte-identical. Of the [26 pairs of movies](copies.csv), 17 matched byte for byte. These include both Ridge films and Water in motion.

We decoded the other nine pairs in full. The [luma table](luma.csv.xz) counts differing frames and pixels per second, including seconds with no differences. Peaks and means below use 8-bit luma codes. The means include every pixel in every frame of that film.

| Uncut flight | Frames with any luma difference out of 36,000 | Mean absolute difference | Peak |
| --- | ---: | ---: | ---: |
| Shore, off | 33,976 | 0.446 | 47 |
| Moving, off | 32,161 | 0.538 | 58 |
| Shore, scheduled | 593 | 0.008 | 33 |
| Moving, scheduled | 3,445 | 0.055 | 43 |

The [original uncompressed pictures](inputs.csv.xz) show a different pattern. Changes larger than one channel level occurred at just three sampled times in each moving flight, at 135, 150 and 165 seconds. The largest was 51 levels at 150 seconds, as the high cloud cleared. The sample covers 99 frames per camera with spectacles off and 996 per camera with them scheduled. From shore, 92 of the 99 and two of the 996 differed. Across those 1,095 pairs, 805 pixels changed by at most one level. Count a pixel once per frame.

In the five shorter movies, the differing frames fell in six shots. The original encoder inputs for those shots were unavailable. We [rendered them again](redraw.csv) on both builds. All 3,480 pairs of full-size RGBA frames matched. All twelve new frames at the illustrated times also matched the RGB in their original PNGs. A difference between two compressed movies alone cannot tell us which input frames changed.

## Repeat

Run `python3 -BS verify.py` here with Python 3.11+ to check the [tables](SHA256SUMS), reconstruct the lookups and recalculate the summaries. The [verification](verify.py) needs no movies. For a fresh test, use the [saved scene and uncut checks](../README.md#find-a-saved-picture-in-the-films) and [record The Last Bird](../README.md#follow-the-last-bird-from-a-mark). The uncut encoder feed supplied the continuous reference. Compare it with the marked recording before encoding. Use [quiet_passages.py](../quiet_passages.py), [light_changes.py](../light_changes.py) and [compare_clip.py](../compare_clip.py) on the films.

To compare the editions again, point `BEFORE` and `AFTER` at trusted copies of the earlier and revised Fjord-Review directories. The [earlier player](../../native/evidence/pair/2026-12-28-shelf.json) and each matching pack must be present. Use an existing scratch directory `RUN` with room for 58 GB of raw pictures. The two output directories must be new. Install NumPy and Pillow in the Python environment and put FFmpeg and ffprobe on the search path.

```sh
python3 compare.py "$BEFORE" "$AFTER" "$RUN/comparison"
python3 redraw.py "$BEFORE" "$AFTER" "$RUN/raw"
```

[Compare](compare.py) checks the saved directions across editions, ignoring only the player-specific `flight` digest. It decodes movies whose file hashes differ. [Redraw](redraw.py) runs the player in each kit with its own matching scenes and retains both sets of raw frames.

These checks cover offline recording and navigation. Live presentation, display power, physical screen joins and a booted Void system need separate tests. Each recording folder has its own credits. See the [Fjord sources](../../FLIGHT.md#credits) and [asset policy](../../../../ASSETS.md).
