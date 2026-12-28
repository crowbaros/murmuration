# From the film to live flight · 28 December 2026 UTC

In [Water and Ridge](../../../trial/README.md#watch-water-and-ridge), start with `./Review ridge`. Press **3**, **P** and **L**. The flock hangs above the water six seconds into the chapter, twelve seconds into the Dark water flight. Press **C** for the moving view or stay on shore. **Ctrl+T → Open paused** draws the picture again in the live player. After **Esc**, close Studio. The film should still be paused at the turn. Press **Space** to watch that chapter repeat.

## Which picture came back?

The two [recordings in each collection](2026-12-28-harbour-films.csv) contain six twelve-second chapters at 1920 × 1080 and 30 fps. For each of the 24 illustrations we kept the uncompressed RGB picture that went to the encoder. Each matched its [original Studio reference](2026-12-28-ridge-scenes.csv). The [picture table](2026-12-28-harbour-pictures.csv) gives the two zero-based frame numbers. For example, in White ribbon the viewer shows frame 1,260 of the film. The live view starts at frame 9,360 of the flight, five minutes and twelve seconds after launch.

We tried two ways to return to the illustration with both the [standalone](2026-12-28-harbour.json) and [Void](2026-12-28-harbour-void.json) players.

- We moved each [review kit](../../../trial/README.md#keep-the-films-and-studio-together) to a new directory. Starting from its `Review` launcher, we repeated the chapter, sent the selected illustration to the included Studio with **Ctrl+T** and opened it paused. We read back the live screen, returned to the film and checked the decoded picture, time and chapter repeat. The film itself is compressed. The comparison with the encoder input uses the live screen.
- We passed each scene and flight frame directly to the player on two mirrored outputs at 60 and 120 Hz. We compared both screens and the PNG from **F12** with the encoder input.

Each digest in the four result columns is the SHA-256 of row-major RGB bytes, without an alpha channel or file header. Each mirror column represents a single picture checked against both surfaces and the PNG. All 48 [Studio handoffs](../../../trial/check_handoff.py) and 48 [mirror checks](../../../trial/check_marks.py) matched exactly. The handoffs used a private compositor and mpv’s null video and audio outputs. The standalone run used a separate harness with the same keys and RGB comparison. It checked the start of the loop on return, as did the first Void run at Sunset in the moving camera. The other 23 Void runs checked both loop boundaries before and after the visit to Studio. In each build a supervising process stopped early. The isolated test finished in both cases. We verified the complete rows and digests before including them.

## Repeating the checks

Follow the [Water and Ridge instructions](../../../trial/README.md#watch-water-and-ridge) with both players, the same pack and the same full recordings. The frame at **P** is six seconds into each chapter except Sunset, where it is one and a half seconds in. The folder names in the example assume the two complete outputs from `render_selections.py` and a review kit made with both.

```sh
python3 -BS check_handoff.py "$RUN/Fjord" --water
python3 -BS check_handoff.py "$RUN/Fjord" --ridge
python3 -BS check_marks.py "$PLAYER" "$PACK" "$RUN/Water" --water
python3 -BS check_marks.py "$PLAYER" "$PACK" "$RUN/Ridge" --ridge
```

The two players used revision `6c0676848134e0e3b95ddd40601da03a7cf2fd4e`. The viewer matches `e92de752dd21a62027bd57cdf5bb53ab6f70163e` apart from the wording of an error for a missing recording folder. Both Studio copies verified all 156 installed file digests. Both players reopened all 74 installed scenes and reproduced their JSON exactly. The [Void file list](2026-12-28-harbour-void.sha256) identifies its staged files. Both executables ran on the same x86-64 Linux host with a GeForce RTX 4090, Vulkan driver 620.85.02 and headless Sway at scale one. This checks pictures and controls. Physical display timing, audio output and a booted CrowbarOS system remain outside this comparison.
