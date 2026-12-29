# Four evenings and one held picture · 29 December 2026 UTC

[Follow the birds from moonlight to dawn](../2026-12-29-dawn/README.md) or [watch twenty minutes without a cut](../README.md#watch-twenty-minutes-from-either-camera). In the uncut flight from shore, press **R** three times, then **Space** to play. Fifteen seconds later, pause on the flock above the spruce and change camera with **C**. The birds pass almost entirely below the frame.

We recorded the same twenty minutes with each camera, first with scheduled spectacles and then with spectacles off. All four [films](films.csv) use the revised [water](../2026-12-28-water/README.md), [clouds and low turns](../2026-12-28-ridge/README.md). The two shorter entries in the table start from a mark. We rendered all six offline at 1920 × 1080 SDR and 30 fps. Playback speed and frame delivery on a desktop need a separate test.

## What stays quiet?

The [four-view comparison](quiet/passages.csv) selected the same five half-minutes as the [earlier flight](../2026-12-27-quiet/README.md). **R** visits their starts. In the [short films](../2026-12-29-dawn/README.md) **P** visits their midpoints, with one more stop for daybreak.

| Start | Mean change | What to look for |
| --- | ---: | --- |
| 03:00 | 0.1255 | A few close wings in front of the mountains |
| 06:00 | 0.1112 | The flock beyond the last spruce in the fixed view |
| 09:00 | 0.1653 | A narrow bank lifting from the left headland |
| 13:00 | 0.1809 | Mist moving across the waterfall |
| 16:00 | 0.2629 | The grey bank crossing the pass under thicker cloud |

We [compared](../quiet_passages.py) 144,000 decoded pictures. Each [half-minute](quiet/changes.csv) scores the mean absolute change in BT.709 luma over the 899 steps inside it, using a 320 × 180 RGB reduction on a 0–255 scale. We gave each film equal weight, then chose the quietest half-minute in each four-minute interval. The busiest half-minute overall started at 00:30, with The Passage in the scheduled flight. A low score can hide small fast birds.

## Where does the light change fastest?

The most [repeated local changes](light/changes.csv) in both moving views came at 17:40. A crow glides in profile as several thousand birds cross the sky behind it. From the first frame of the uncut films use **Shift+B** and **C** to see it. The same second from shore has a much smaller flock in the picture.

| View | Largest step in picture mean | Most cells with repeated changes in one second |
| --- | ---: | ---: |
| Shore, off | 0.110 | 0 |
| Moving, off | 0.565 | 745 |
| Shore, scheduled | 0.349 | 340 |
| Moving, scheduled | 1.199 | 748 |

The [light check](../light_changes.py) works on 160 × 90 limited-range luma, tracking a rise or fall of at least 22 codes, then counting the next reversal of that size. A cell qualifies at six changes in the last 30 steps. The step column is the largest absolute change between consecutive whole-picture means in luma codes. We also recorded [short rises and dips](light/areas.csv) and [sustained highlights](quiet/light.csv). The latter counts uninterrupted frames above 204 on the larger 320 × 180 grid. In the ordinary view from shore one cell stayed above that level for 6,102 frames, just over three minutes. Try the [SDR highlight limit](../../../../studio/README.md#limit-highlights) in the live player. These are cues for inspection. They include compression and motion and cannot establish display brightness or certify comfort.

## Can a marked flight reproduce the picture?

We took [The Last Bird](../README.md#follow-the-last-bird-from-a-mark) from `13:30:10` to `14:00:09` inclusive. The Witness raises a wing at `13:36:10` in the moving view. The shore camera stays over the water. Each of the 900 pictures per camera is a 1920 × 1080 array of raw RGBA bytes, before video compression.

The first two `render_approach.py --continuous` comparisons **failed** the byte comparison. We kept the original results and separately checked the recordings. The [frame table](last.csv.xz) gives the original draw from launch, the standalone and Void draws from the mark, the Void draw at selected times and the later uncut draw from launch. Both marked draws, the selected draw and the uncut draw agree at **all 1,800 frames**.

| Earlier continuous draw against the mark | Changed frames | Changed pixels, summed | Most in one frame | Peak RGB | Alpha changes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Shore | 891 | 4,579 | 27 | 1 | 0 |
| Moving | 14 | 72 | 10 | 1 | 0 |

Count a changed pixel once per picture even if more than one channel changes. The [guide](guide.csv) covers five stops from shore and six in flight, including one inside this clip at `13:36:10`. The earlier shore draw differed from the uncut one at The Feather, The Great Crow and The Inversion by 2, 8 and 30 pixels. The sampled guide agreed with the uncut draw throughout.

We checked [decoded timing](decoded.csv.xz) separately. For each frame in the marked film, the intended frame of the uncut film was closer in luma than either neighbour. The minimum and median PSNR were 46.26 and 47.62 dB from shore and 47.55 and 49.27 dB in flight. Agreement in time does not imply lossless encoding.

## Does the clock have to move?

No. We asked for the first picture of the ordinary evening 4,096 times in one recording. The first 2,330 draws agreed. Then six pixels changed by one level. The picture switched between two byte patterns. The second appeared 1,705 times. The [six changed channels](pixels.csv) are the rows labelled `held_0_2330`. In a separate diagnostic build the clock, steering ticks and hashes of the bird data, draw plans and shader inputs on the CPU stayed constant across all 4,096 requests.

For [six more runs](held.csv) we used the [held-picture check](../README.md#draw-one-picture-repeatedly) with the unmodified players. Before each recording a separate native survey confirmed that the clock, counts and sampled trajectories stayed fixed. Each table entry below counts draws different from the first of that run. Every difference affected six pixels, with a peak of one RGB level and unchanged alpha. Each run starts a new player.

| Camera and foreground samples | Standalone | Void build |
| --- | ---: | ---: |
| Shore, four | 0 | 1,456 |
| Shore, one | 18 | 79 |
| Moving, four | 0 | 0 |

The first standalone run, labelled `initial`, used a saved ordinary opening and followed the held picture with five [later samples](after.csv). All five matched the uncut flight. The `changed_pixels` column compares those pictures with a separate run without the hold, which differed by 4, 10, 5, 4 and 9 pixels. The small differences can occur at a fixed simulation time. This does not identify which operation causes them or set a tolerance for other hardware.

## How much did we compare?

For the ordinary flight we kept [82 shared times per view](ordinary.csv) from two passes. One drew 110 selected pictures and the other drew all 36,000. We compared hashes every 15 seconds plus frame 31,809 and the very last picture. The moving camera differed only at frame 31,809. From shore 76 hashes differed, starting at frame 2,250. We retained both raw pictures at seven times per view. There the largest difference was one RGB level. Blank counts mean only the hashes survived. They give no bound on the size of a difference.

The [pixel examples](pixels.csv) cover the held pair, the retained ordinary pairs, the guide comparisons and the first different pair of The Last Bird in each camera. Frames count from zero. Pixel (0, 0) is at the top left. `left` and `right` follow the order in `pair`. The compressed CSV files use XZ. [Checksums](SHA256SUMS) cover all tables.

## Repeat

The [standalone](../../native/evidence/pair/2026-12-28-shelf.json) and [unpacked Void build](../../native/evidence/pair/2026-12-28-shelf-void.json) used the same pack, seed 9801, world second 165900, Changing weather and 2,048 steering birds. Both ran on the same x86-64 Linux host with a GeForce RTX 4090 and Vulkan driver 620.85.02. We used four foreground samples except where specified. Each exposure is a single instant. We measured no physical displays here.

Run `python3 -BS verify.py` here with Python 3.11+ to [recalculate the summaries](verify.py) and check all thirteen table digests. This uses the saved measurements and needs no films.

For a fresh run, make [the four uncut films](../README.md#watch-twenty-minutes-from-either-camera) in `$RUN/films`. With NumPy, FFmpeg and ffprobe, run the following separately from the trial directory. Use a new destination for each. Both raw checks exit with status 1 on any byte difference. Check coverage and the actual error before using their rows.

```sh
python3 -BS render_approach.py "$PLAYER" "$PACK" "$RUN/mark-shore" Shore --continuous
python3 -BS render_approach.py "$PLAYER" "$PACK" "$RUN/mark-moving" Moving --continuous
python3 -BS held_picture.py "$PACK" "$PLAYER" > "$RUN/held.csv"
python3 quiet_passages.py "$RUN/films" "$RUN/quiet"
python3 light_changes.py "$RUN/films" "$RUN/light"
python3 compare_clip.py "$RUN/films/evening-shore.mp4" "$RUN/mark-shore/original.mp4" --first 24310 > "$RUN/decoded-shore.csv"
```

For the sampled pass use [flight_frames](../check_guide.py) with `continuous=False` and a stride of 8,294,400 bytes. Take the union of the 15-second marks, the last frame, the [crossings](../check_viewer.py) and offsets of 6, 10, 15, 20 and 24 seconds after 180, 360, 540, 780, 960 and 1,170 seconds. For the uncut pass use `continuous=True` from zero through frame 35,999. Keep the required RGBA pictures before encoding and compare them with [differences](../replay_pixels.py). The [decoded comparison](../compare_clip.py) uses frame 24,310 as the start of each marked film.
