# Roadmap

Each phase ends with a visual review by the project owner. Keep the approved reference and the reasons for the choice. A milestone is complete when the experience can be seen and judged.

## I · Imagine

**Question** — Is this a world we want to return to?

- Establish the [vision](VISION.md), [art direction](ART_DIRECTION.md), [worlds](WORLDS.md) and [spectacles](SPECTACLES.md).
- Define the [desktop boundary](ARCHITECTURE.md), [display targets and measurement plan](PERFORMANCE.md) and asset rights.
- Review [eight concept compositions](art/README.md). Read them from across the room and at full resolution. Look for a recognizable place, believable anatomy, a single cyan feather, depth in the flock and an unmistakable change of scale.
- Choose the establishing frame, the bird reference and the silhouette that will be hardest to realize. Record any corrections before building the reference scene.

**Exit** — The owner accepts a visual direction for The Fjord. The images are studies. No one should mistake them for captures of a running engine.

## II · Prove

**Question** — Can a real-time flock preserve the feeling of the reference on Linux?

Build the agreed Fjord shot in Blender and render a Cycles reference, a short moving take and a wider framing. Keep the scene scale, camera path, lighting, colour transform and asset records together. Include a near pass, a distant bank and a dissolve into a formation.

Compare native Rust with wgpu, Godot and Unreal Engine 5 against the same scene. Check licence, source availability, asset redistribution, build requirements and Wayland feasibility first. Document any disqualifier. For each viable candidate, use matching camera paths, content, quality goals and hardware. Measure the cost of a second view and the highest sustainable flock density.

| Decision | Evidence |
| --- | --- |
| Can the shot hold up? | Matched stills and moving clips beside the Cycles reference, including SDR |
| Can individual flight survive scale? | Track birds through a bank and a formation, inspect the 100,000-bird trial and a smaller flock |
| Can it share a desktop? | Idle, dismissal, sleep, mixed-scale outputs, hotplug and renderer failure exercised under Wayland |
| Can it sustain a session? | Frame intervals, memory, energy, thermals and adaptive quality under the [test plan](PERFORMANCE.md) |
| Can others build on it? | Clean build, packaging size, redistributable assets, maintainability, licence review and artist workflow |

**Exit (accepted 17 December 2026)** — The owner accepted the Fjord Phase II visual baseline across the [screening studies](studies/fjord/trial/screening/README.md) and [Lookout comparison](studies/fjord/lookout/README.md), selected **native Rust with `wgpu` on Vulkan/Wayland** for the production runtime, and kept **Blender with versioned declarative packs** for authoring (archiving the Godot 4.8 and Unreal Engine 5.9 trial hosts under `studies/fjord/` as Phase II evidence). Trade-offs, the RTX 4090-class virtual-Wayland baseline, and provisional cadence/fallback defaults (`60 fps` Balanced on AC, `30 fps` Eco on battery, stepping down distant buffer/detail before cadence) are recorded in [architecture](ARCHITECTURE.md) and [performance](PERFORMANCE.md). At that review, integrated and lower-power GPUs, battery use, quiet-desktop power, physical multi-display scanout and mixed HDR/SDR remained untested.

## III · Create

**Question** — Would someone leave this running for twenty minutes?

Deliver one complete offline world first. The Fjord has moving air, cloud and fog, rippling reflections, a persistent weather cycle, an articulated Witness, a naturally steering flock and a patient camera. Demonstrate The Great Crow, The Eclipse and The Passage on demand and in ordinary play. Include optional environmental audio, a fixed camera, motion and brightness controls and adaptive quality.

Show the same world in standalone Studio and through the CrowbarOS adapter. Verify native composition across wide and mixed displays. Demonstrate dismissal, lock, crash, display sleep and return from an absence. Run a twenty-minute viewing with ordinary event pacing and another with all spectacles disabled. Review quiet stretches as closely as the reveals.

**Exit (accepted 29 December 2026)** — The owner accepted The Fjord as the Phase III visual baseline. The [review](studies/fjord/REVIEW.md#phase-iii-visual-review) covered twenty minutes with ordinary spectacle pacing and twenty minutes with all spectacles off, the moving camera and the fixed view from shore, Gentle motion, Dim and the highlight limit. The owner reported no further visual corrections or exceptions.

The [hardware record](PERFORMANCE.md#phase-iii-hardware-record) now includes RTX 4090, Mesa RX 9060 XT and integrated-GPU visits, AC power and virtual blanking, physical single-output captures, mixed-refresh evidence and a disposable CrowbarOS VM. The integrated GPU missed the pacing target, and physical joins, battery ceilings, v1 lifecycle and other hardware limits remain open under [#29](https://github.com/crowbaros/murmuration/issues/29).

The [v1.0.0 release checklist](RELEASING.md) covers the Void screensaver and standalone Studio archives, checksums and notices. CrowbarOS updates and tests its Base pin in a separate pull request.

**Deferred beyond v1**

- [HDR, mixed HDR/SDR presentation and the `Cinematic` and `Ultra` profiles](https://github.com/crowbaros/murmuration/issues/39). The [v1 defaults](PERFORMANCE.md#fjord-v1-defaults) cover SDR with Eco and Balanced.
- [Architecture promotion](https://github.com/crowbaros/murmuration/issues/38) moves the production engine and authoring sources out of `studies/fjord/` and splits the largest modules.
- [Multi-world playback and a general pack format](https://github.com/crowbaros/murmuration/issues/44) precede the [five additional worlds](https://github.com/crowbaros/murmuration/issues/46). The Fjord is the only v1 world.

## After The Fjord

Expand to the other five worlds, the remaining spectacles and the rare discoveries. Grow Studio’s scene direction, replay, capture and pack authoring tools. Verify consent and privacy before enabling Agent awareness. Complete the optional score and the eight-minute Exhibition once the six worlds can carry a continuous performance.
