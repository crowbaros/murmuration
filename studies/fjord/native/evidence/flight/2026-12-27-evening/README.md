# Twenty minutes on the inlet · 27 December 2026 UTC

Stay [on the shore](open-shore.mp4). A band of birds rises past the Moon. Follow the trailing birds as they turn back into the darker clouds. Then watch [the same crossing with The Passage](evening-shore.mp4). Birds close to the water fly almost out of sight against the near cliff.

These are twelve seconds from each of four uncut twenty-minute recordings. Each excerpt starts 51 seconds into the film. The first scheduled spectacle peaks near the middle. The world chooses the event. There is no directed cue.

| Flight | From shore | Moving camera | Original Studio scenes |
| --- | --- | --- | --- |
| Spectacles off | [Across the ridge](open-shore.mp4) | [Under the Moon](open-moving.mp4) | [Fixed](open-shore.json) · [Moving](open-moving.json) |
| Scheduled | [From the trees](evening-shore.mp4) | [The Passage](evening-moving.mp4) | [Fixed](evening-shore.json) · [Moving](evening-moving.json) |

## Compare the views

From this directory run the [comparison player](../../../../trial/review_visit) with mpv and Lua.

```sh
../../../../trial/review_visit .
```

**Space** plays or pauses. **C** changes camera. **S** switches spectacles on or off. **I** identifies the view. Pause and step through a wingbeat with **,** and **.**. **Q** closes the player.

For a full viewing, [record all four takes](../../../../trial/README.md#watch-twenty-minutes-from-either-camera) and give the player the directory containing the finished films. Start with the camera on shore and spectacles off. Watch the mist move under the falls and the light come up on the water. The high flock is hard to see against the clouds. Try the moving camera in the last five minutes.

| Full film | Where to look |
| --- | --- |
| 00:57 | Compare the far birds with the ones flying past the lens in The Passage. |
| 04:03 | Find The Feather above the water. At 04:32 a visitor comes close. |
| 05:44 | Look along the coast. The Moon stays above the ridge. |
| 07:37 | Switch off The Stillness and follow the turn that continues through it. |
| 09:30 | Watch the distant bank and its reflection. |
| 11:22 | Compare the outline of The Great Crow with the open sky behind it. |
| 13:36 | Follow The Last Bird out of the inlet. Give the empty view another six seconds. |
| 15:44 | Switch cameras during the long glide. Look back at the distant flock. |
| 19:14 | Look for The Inversion in the rising light, then stay for the last turn. |

## Replay the opening

These [original scenes](../../../../../../studio/README.md#share-an-opening) belong to the [recording build](../../pair/2026-12-27-spectacles.json). Later players check their own flight digest. To repeat the launch on a different build, use Custom light at world second 165900, Changing weather, 2,048 steering birds, seed 9801 and full speed. Choose Occasional with all spectacles allowed, or None. Choose Fixed camera for the view from shore.

```sh
./fjord watch --moment 165900 --seed 9801 --weather changing --flock 2048
./fjord watch --moment 165900 --seed 9801 --weather changing --flock 2048 --natural --locked
```

Each launch starts a fresh steering flock. The [live 4K measurements](../../../../trial/2026-12-27-shore/README.md) started one minute earlier with persistent weather. The films show the same event schedule with different steering and weather histories. They cannot show the live stalls or measure energy use.

## Checks

Each full recording decoded to 36,000 frames of silent 1920 × 1080 H.264 at 30 fps with thirteen chapter marks. The [recording check](../../../../trial/long_visit.py) verified a picture every 1/30 s, the chapter names and times and limited-range BT.709. An adjacent-frame check found no repeated luma images after area reduction to 320 × 180. We inspected 72 frames per film and consecutive pictures around the largest changes. The dark, distant flock loses detail at the smaller size.

The [mpv check](../../../../trial/check_viewer.py) compared each switched picture with the same frame decoded from each file alone. All four views matched at ten points in the full films and five in the excerpts, including both ends. Chapter navigation and a change of view in motion also worked on the full recordings.

The [raw picture checksums](raw.csv) compare the recording build with the [screen selection build](../../pair/2026-12-27-screens.json) on the same RTX 4090 Vulkan adapter. All 64 full-size RGBA pictures matched byte for byte. To repeat, use the matching launch files for each build and [sample the flight](../../../../../../engine/README.md) with `record --size 1920x1080 --replay SCENE --sample-at 0,7,21,43,51,52,55,56.5,57,58.5,61,63,72,87,113,120`. Hash each block of 8,294,400 bytes separately.

The full films stay outside Git. These checksums identify the reviewed masters. A different encoder or driver can change them.

| Film | Bytes | SHA-256 |
| --- | ---: | --- |
| Open, fixed | 852,643,419 | `1a048a2d8744292bdd7ffae9aed861c74dd55c60e16fe8d610132b30bc16edd1` |
| Open, moving | 1,197,572,241 | `7e95aa263fa30c7b480bb10a6b3ec68a54201a9dd29b8fbffbf66960317fb4e3` |
| Scheduled, fixed | 1,041,148,162 | `790c2a35d08099d4e874013e9191bbaa0256897ad83fdff625209a350afb2c3c` |
| Scheduled, moving | 1,369,013,149 | `d522adf8f87f136ecb5186bf3923d7bbe547d2400770d43935a4dfbc87d5b29c` |

## Credits

*The Fjord — Twenty minutes on the inlet*, Murmuration contributors, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. See the [Fjord credits](../../../../../../engine/README.md#credits) and [landscape notices](../../../../FLIGHT.md#credits). OpenAI GPT-6.3-astra in Codex used the native player and [existing flights](../../../../trial/shots.py), chose the comparison and made the excerpts. FFmpeg 9.1 with libx264 encoded the original films. The [review copies](SHA256SUMS) use the following command for each master. Each decoded with 360 distinct frames and no audio or chapter track.

```sh
ffmpeg -nostdin -v error -n -ss 51 -i "$MASTER" -frames:v 360 -map 0:v:0 \
  -map_chapters -1 -an -map_metadata -1 -vf scale=960:540:flags=lanczos \
  -c:v libx264 -threads 4 -crf 23 -preset slow -movflags +faststart "$SAMPLE"
```
