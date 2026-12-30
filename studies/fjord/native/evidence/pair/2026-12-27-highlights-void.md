# The Fjord on Void · 27 December 2026 UTC

The [Void player](2026-12-27-highlights-void.json) and [standalone player](2026-12-27-highlights.json) produced matching raw RGBA frames on one host. They use the same pack, sources at `6a97d27e1d52b77e9c437cdf818454679e670892` and 172 locked registry packages. The Void binary needs glibc 2.39. The reference CrowbarOS Base root supplied 2.41, the requested loader and every directly linked library.

This was a local build and unpacking check. The installation, desktop integration, physical lock and display sleep paths still need verification on CrowbarOS. No Base pin changed.

## Repeat the build

Use [the Void build instructions](../../../../../engine/README.md#build) from that revision with its x86_64 Base root and Rust 1.99.1. Work from a fresh source archive with the offline registry cache. Set `BUILD` to a new absolute directory under your home directory. Use the path mappings from the project’s [reproducibility check](../../../../../engine/README.md#waterfall-review-builds) and give C++ the same mappings as C.

```bash
: "${BUILD:?Set BUILD to a fresh directory}"
export CARGO_TARGET_DIR="$BUILD/target" CARGO_BUILD_BUILD_DIR="$BUILD/build"
export RUSTFLAGS="--remap-path-prefix=$HOME=home"
export CFLAGS="-ffile-prefix-map=$HOME=home -ffile-prefix-map=$CARGO_BUILD_BUILD_DIR=build"
export CXXFLAGS="$CFLAGS"
./build-void.sh --offline --bin fjord
```

[Stage and package](../../../../../engine/README.md#package-a-void-build) with this build’s own trusted record. Staging validated both copied files, read the manifest, checked the desktop greeting, cancelled before drawing and produced the dependency notices. GNU tar 1.35 and XZ Utils 5.8.5 produced identical archives in two runs from the same staged directory. Rebuilding on a different toolchain or root can change the executable.

| Contents | Bytes | SHA-256 |
| --- | ---: | --- |
| Local review archive | 59,143,480 | `609d33ac1056b053839d5de2ee398f8c16751620607ab44f6fd0f8a0b028e581` |
| [Nine unpacked files](2026-12-27-highlights-void.sha256) | 91,390,510 | `c8c2e4506da6cc4b6adfb16897c0f48d3a63f91de73c2a997a87d89e12fdac22` for the checksum list |

After unpacking, validate all nine files against the checksum list and verify `pair.sha256` inside the directory. The manifest from `./fjord inspect` matched `Fjord.json` exactly.

## Playback checks

Run [the highlight comparison](../../../trial/check_highlights.py) with the unpacked player, the [inlet reference](2026-12-27-inlet.json) and the common pack. On the [same Vulkan host](../flight/2026-12-27-highlights/README.md#how-much-changes) all 32 rows matched the [standalone table](../flight/2026-12-27-highlights/samples.csv), including the digests of the 224 unrestricted and 224 limited 960 × 540 pictures. This tests rendering and leaves performance unmeasured.

[The private Wayland test](../../../../../engine/tests/wayland.py) exercised the unpacked player on two headless Sway outputs. The desktop v1 greeting, cancellation during startup, dismissal, stop while blanked, output movement, scaling, rotation, removal and return, and the first portrait picture passed. It ran on the build host using the host’s Vulkan driver.
