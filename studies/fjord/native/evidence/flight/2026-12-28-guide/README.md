# The Last Bird · 28 December 2026 UTC

[Watch the rock](Moving.mp4) for thirty seconds. The Witness leans forward. Six seconds in, the wings open. Look for the cyan feather on the downstroke. Stay with the empty ledge until the first birds return.

[Watch from shore](Shore.mp4) for the same half minute. The camera stays still. The flock curls across the Moon above the far ridge.

Both films are silent 960 × 540 viewing copies of offline Vulkan recordings at 30 fps. They start at `13:30:10` in **Long evening**. The last pair of digits gives frames within the second, starting at zero.

## Try the takeoff

Open the [moving](Moving.json) or [shore](Shore.json) scene in [Studio](../../../../../../studio/README.md#watch-from-a-picture) and choose **Open paused**. A late opening can take several minutes while the birds fly the approach. Press **Space** to continue. The scene carries the light, weather, flock and time. It needs the matching player and pack.

For a twelve-second clip, open [the raised wing](moments/evening-moving-last.json). In **Record clip**, choose [Place → Middle](../../../../../../studio/README.md#place-a-moment-in-a-clip). At full speed **Preview first frame** shows the perched bird at `13:30:10`. The raised wing falls on picture 181 of 360.

## Nine turns in ordinary flight

Each link opens a small scene description. Save it locally and open it in Studio. These birds have been steering since launch. **Long evening** has six scheduled figures with the moving camera. The fixed view stays over the water during The Last Bird. The other three rows use separate openings with the same seed, changing weather and 2,048 steering birds.

| Spectacle | Opening | Time | Moving camera | Fixed camera |
| --- | --- | ---: | --- | --- |
| The Passage | Long evening | 0:56:29 | [Moving](moments/evening-moving-passage.json) | [Shore](moments/evening-shore-passage.json) |
| The Feather | Long evening | 4:03:14 | [Moving](moments/evening-moving-plume.json) | [Shore](moments/evening-shore-plume.json) |
| The Stillness | Long evening | 7:36:27 | [Moving](moments/evening-moving-still.json) | [Shore](moments/evening-shore-still.json) |
| The Great Crow | Long evening | 11:22:12 | [Moving](moments/evening-moving-great.json) | [Shore](moments/evening-shore-great.json) |
| The Last Bird | Long evening | 13:36:10 | [Moving](moments/evening-moving-last.json) | [Inlet film](Shore.mp4) at 0:06 |
| The Inversion | Long evening | 19:14:14 | [Moving](moments/evening-moving-inversion.json) | [Shore](moments/evening-shore-inversion.json) |
| The Eclipse | 170264 | 0:13:17 | [Moving](moments/eclipse-moving-eclipse.json) | [Shore](moments/eclipse-shore-eclipse.json) |
| The Leviathan | 11430 | 0:20:25 | [Moving](moments/leviathan-moving-leviathan.json) | [Shore](moments/leviathan-shore-leviathan.json) |
| The Awakening | 39020 | 0:19:13 | [Moving](moments/awakening-moving-awakening.json) | [Shore](moments/awakening-shore-awakening.json) |

For the three short openings, the number is the **Custom** light in seconds. Long evening starts at 165900. The seed is 9801 throughout. Use [Find a spectacle](../../../../../../studio/README.md#find-a-spectacle) on these flights to try other turns. A different opening, chosen filter or comfort setting can change the list.

## What matched

We tested two x86-64 Linux builds from `4c1d56f50bc2e4b7c831901812deff579a793894` on a GeForce RTX 4090 with Vulkan driver 620.85.02. SHA-256 identifies each file.

| File | SHA-256 |
| --- | --- |
| Standalone player | `cb827aa52145cff0410739dc43e917d34431ff196c811f188b469ea745867815` |
| Void player | `43127d6e13184291ec6689c5840cf232f25798249ae8d6a81e31eda65d41dc47` |
| Fjord pack | `7599397113be1b607d7bc65ad6c6a8a8d1b264339f8786ba1550249b9cecde9a` |

**Every frame in the two films.** The standalone player drew each view from launch for 34,635 frames. A separate recording began at the saved mark. Every 1920 × 1080 RGBA picture in the marked recording matched its counterpart at flight frames 24,310 through 25,209 before encoding. The [moving](Moving.csv.xz) and [shore](Shore.csv.xz) tables each have 900 pairs. The Void player integrated the same flight, drawing only the opening, the selected interval and the guide stops. Its comparison tables and both sizes of each film were byte-identical to the standalone copies.

**All seventeen scene files.** The [picture table](figures.csv) compares each still and the first frame of a marked replay with a flight steered from the opening. Both builds produced the same 34 matching rows. Long evening used selected frames as its reference here. The standalone player drew every frame of the three shorter approaches. The Void player drew selected frames.

**One difference outside the films.** Across the [eleven stops in Long evening](guide.csv), ten raw picture digests agreed between the continuous flight and the sampled reference. The Stillness from shore differed at frame 13,707. The original continuous picture was discarded after hashing, so the size of that difference is unknown.

A fresh pair of standalone recordings matched at 13,707. We kept [151 consecutive comparisons](stillness.csv) centred there. In 54 pictures, a total of [398 pixels](stillness-pixels.csv) differed by one level in a single colour channel out of 255. Alpha always agreed. The largest difference affected 18 pixels at frame 13,758. Left is continuous, right is sampled. Coordinates start at zero in the top left.

A diagnostic build compared the clock, steering ticks, bird instances, draw plans and uniforms at 155 sample times. They agreed. A further check that read back intermediate images at nine frames including 13,707 and 13,758 did not reproduce the difference. The cause remains open. Exact agreement on these two clips does not guarantee identical pixels on another run or driver.

## Picture checks

The four [video readings](video.csv) cover the 1920 × 1080 masters and the two viewing copies. Each file had a single video stream with 900 distinct luma planes, one picture per 30 fps interval, in limited-range BT.709 SDR. Mean luma uses `(mean(Y) − 16) × 255 / 219`. The largest step is the greatest absolute change between successive means. The minimum luma PSNR compares each decoded viewing frame with the decoded master scaled to 960 × 540 using Lanczos, with a peak of 255. These measurements describe the pictures. Live cadence and physical screen brightness require separate tests.

## Repeat

Check [SHA256SUMS](SHA256SUMS) with `sha256sum --strict -c SHA256SUMS` here. Follow [the guide comparison](../../../../trial/README.md#check-the-spectacle-times) and [the two-camera recording](../../../../trial/README.md#follow-the-last-bird-from-a-mark). Use `--continuous` on the standalone films and on the three shorter standalone guide checks. The [recorder](../../../../trial/render_approach.py) now retains the raw picture at each stop as well as the digest.

For the closer check near The Stillness, run this from the trial directory with about 3 GB free in private storage. The [comparison](repeat.py) draws 13,860 pictures from launch, then 155 selected frames from the same opening. It writes both tables to a new directory and returns a nonzero status on any difference. The exact locations and counts may vary.

```sh
PYTHONPATH=. python3 -BS ../native/evidence/flight/2026-12-28-guide/repeat.py \
  "$PLAYER" "$PACK" "$RUN/stillness"
```

## Credits

*The Fjord — The Last Bird*, Murmuration contributors, [CrowbarOS / Murmuration](https://github.com/crowbaros/murmuration). Original art and animation under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. See the [production credits](../../../../../../engine/README.md#credits), [scene and lunar sources](../../../../FLIGHT.md#credits) and third-party terms. OpenAI GPT-6.3-astra in Codex selected the two views and the surrounding thirty seconds of the existing Fjord flight, prepared the marked scenes and compared the recordings. FFmpeg 9.1 and libx264 encoded the full-size masters at CRF 16 and the Lanczos viewing copies at CRF 21. No audio, private checkpoint or location was included.
