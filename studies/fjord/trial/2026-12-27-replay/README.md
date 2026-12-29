# Did the flight change during loading? · 27 December 2026 UTC

The [new desktop loading path](../2026-12-27-startup/README.md) decodes two images at a time and uploads the landscape in strips. We compared uncompressed pictures over four short openings and four full flights. At each of 11,760 instants the largest difference between players was **one level in an 8-bit colour channel** against the reference. Alpha matched throughout. Even a second copy of the reference executable did not reproduce every byte.

These are offline Vulkan renders on one GeForce RTX 4090, before the addition of seasons. The trial measures neither physical presentation nor the power cost of a visit.

## How often did a pixel differ?

The cells give pictures with a difference, then the total number of affected pixels. A change in two channels of the same pixel counts once. A change in two pictures counts twice. Each comparison uses player 1 as its reference.

| Take | Pictures | 2 · Same build again | 3 · Earlier loader | 4 · Void build |
| --- | ---: | ---: | ---: | ---: |
| Ridge, moving | 540 | 0 | 0 | 0 |
| Ridge, shore | 540 | 10 / 129 | 22 / 232 | 22 / 232 |
| Sound, moving | 540 | 0 | 0 | 0 |
| Sound, shore | 540 | 11 / 88 | 21 / 175 | 21 / 175 |
| Evening, moving | 2,400 | 2 / 4 | 6 / 23 | 4 / 7 |
| Evening, shore | 2,400 | 0 | 0 | 0 |
| Open, moving | 2,400 | 0 | 0 | 0 |
| Open, shore | 2,400 | 34 / 182 | 10 / 62 | 20 / 93 |
| **Total** | **11,760** | **57 / 403** | **59 / 492** | **67 / 507** |

The [232 groups of pictures](blocks.csv) disagreed in 10, 14 and 13 groups respectively. The differences on the repeated build rule out attributing every mismatch to a change of executable. This trial does not identify their cause or establish a tolerance on other drivers.

## Repeat

Use three trusted release players and one matching pack. The second command runs just one camera from launch in case a comparison is interrupted. Each command writes a header. The [comparison](../replay_pixels.py) exits with an error on any byte difference after writing all rows. A short frame, extra output, an incompatible opening or a failed player interrupts the comparison. Check the exit message and coverage before using a table.

```sh
python3 -BS ../replay_pixels.py "$PACK" "$NEW" "$NEW" "$EARLIER" "$VOID" > all.csv
python3 -BS ../replay_pixels.py "$PACK" "$NEW" "$NEW" "$EARLIER" "$VOID" --take open --camera shore > shore.csv
```

The [idle openings](../../native/evidence/flight/2026-12-27-arrival/README.md) use world seconds 209076 at 1280 × 720 and 250453 at 720 × 1280, both at 30 fps for 18 seconds. The [evening and open flights](../README.md#watch-twenty-minutes-from-either-camera) use world second 165900 with Changing weather, with and without scheduled spectacles. Each runs for twenty minutes at 1920 × 1080, sampling two pictures per second and integrating every steering tick. All launches use seed 9801 and 2,048 steering birds. The two cameras start separately. No saved weather is involved.

Player 1 and each comparison player render the same flight concurrently. Each CSV row covers one second of an idle opening or 30 seconds of a longer flight, starting at the zero-based frame index. The two SHA-256 values cover successive top-first RGBA pictures. The first seven views streamed through pipes. After interruptions the last view was rendered afresh from the opening to four temporary raw files. We checked their lengths, compared all frames and reproduced the same 120 rows with the standard library implementation. No partial flight contributes to the table.

| Input | Revision | SHA-256 |
| --- | --- | --- |
| 1 and 2 · New standalone | `ba21401` | `acd2fcaa3522c2d252da650cd676f958f128f08182ab9c94c6581142ad801d45` |
| 3 · Earlier standalone | `7f7d939` | `f626c52e576aa6e6eac940d40e52596a5598a165d1f74fe24bad38585bef33eb` |
| 4 · Unpacked Void player | `ba21401` | `59f7f8cc0f7909a4a3c559acabdf38a5567321b480b8f09db0b9b1237d3644b4` |
| Fjord.pack | All | `7599397113be1b607d7bc65ad6c6a8a8d1b264339f8786ba1550249b9cecde9a` |
