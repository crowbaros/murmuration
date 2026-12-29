# Murmuration

Murmuration is a generative screensaver and standalone player for Linux desktops running Wayland. It works offline and starts silent.

In **The Fjord**, thousands of birds turn above a northern inlet. Sometimes they gather into a single crow as wide as the valley. Open [Studio](studio/README.md) to choose the weather, follow one bird or keep a picture.

[![A flock curls above the mist between two ridges, with a half Moon overhead. Watch One minute on the inlet.](studio/scenes/dark-water.jpg)](studies/fjord/trial/2026-12-29-inlet/Moving.mp4)

**[Watch One minute on the inlet](studies/fjord/trial/2026-12-29-inlet/Moving.mp4)** · [Fixed camera from shore](studies/fjord/trial/2026-12-29-inlet/Shore.mp4) · [Shot list and credits](studies/fjord/trial/2026-12-29-inlet/README.md#watch-either-side)

At 00:22, follow the lowest birds as they turn back up. This silent preview joins six offline Vulkan renders.

## Run The Fjord

**On [CrowbarOS](https://github.com/crowbaros/crowbaros)**, the standard [Base image](https://github.com/crowbaros/crowbaros/blob/main/base/README.md#murmuration-idle-art) includes The Fjord. Choose **Start Screensaver** in the launcher. Any key dismisses it. The desktop handles [idle time and locking](ARCHITECTURE.md#desktop-idle-session-v1).

**For standalone playback**, the verified archives will be published on [GitHub Releases](https://github.com/crowbaros/murmuration/releases). Until then, run both The Fjord and Studio from a checkout with a Vulkan driver. [Build the player and install the pack](studies/fjord/native/README.md#build), then start **Dark water** from the repository root.

```sh
./studies/fjord/native/target/release/fjord watch \
  --moment 10776 --weather changing --flock 2048 --natural --adaptive
```

Press **N** to enable spectacles, then **G** for The Great Crow. Press **C** to watch from shore, **Space** to pause or resume and **Esc** to leave. [More flight controls](studies/fjord/native/README.md#watch)

## Open Studio

[Install Studio’s Python and GTK dependencies](studio/README.md#run-from-source), then use the same player and pack. From the repository root, run

```sh
python3 -B studio/murmuration-studio --player "$PWD/studies/fjord/native/target/release/fjord"
```

Press **Ctrl+E** and choose **Ridge → Dark water**.

- **Ctrl+Enter** starts the flight. **Esc** returns to Studio.
- **Ctrl+T → Open paused** takes you to the turn pictured above, twelve seconds into this flight. Press **Space** to fly on or **F12** to [bring a picture back to Studio](studio/README.md#keep-a-picture-while-watching).
- **Ctrl+I** starts a [15-second idle preview](studio/README.md#preview-idle-playback). Any key ends it.

## Where to start

The Fjord is in [Phase III](ROADMAP.md#iii--create). Visual review and hardware testing are still open.

- [A first viewing of The Fjord](studies/fjord/REVIEW.md) pairs short films with a twenty-minute visit. Browse the [dated studies](studies/fjord/ARCHIVE.md) or [repeat the engine trials](studies/fjord/trial/README.md).
- Explore the [concept gallery](art/README.md), [art direction](ART_DIRECTION.md), [worlds](WORLDS.md) and [spectacles](SPECTACLES.md).
- Read the [vision](VISION.md), [architecture](ARCHITECTURE.md), [performance results and limits](PERFORMANCE.md) and [roadmap](ROADMAP.md).

## Contributing and reuse

Read the [working agreement](AGENTS.md). For visual feedback, include the flight, camera, time and what caught your eye.

Code and documentation use the [MIT licence](LICENSE). Original artwork is available under [CC BY 4.0 where rights exist](ASSETS.md). See [sources and third-party credits](ASSETS.md#the-fjord).
