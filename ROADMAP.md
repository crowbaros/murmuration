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

**Exit (accepted 17 December 2026)** — The owner accepted the Fjord Phase II visual baseline across the [screening studies](studies/fjord/trial/screening/README.md) and [Lookout comparison](studies/fjord/lookout/README.md), selected **native Rust with `wgpu` on Vulkan/Wayland** for the production runtime, and kept **Blender with versioned declarative packs** for authoring (archiving the Godot 4.8 and Unreal Engine 5.9 trial hosts under `studies/fjord/` as Phase II evidence). Trade-offs, the RTX 4090-class virtual-Wayland baseline, and provisional cadence/fallback defaults (`60 fps` Balanced on AC, `30 fps` Eco on battery, stepping down distant buffer/detail before cadence) are recorded in [architecture](ARCHITECTURE.md) and [performance](PERFORMANCE.md). Integrated/lower-power GPU, battery, quiet-desktop, physical multi-display scanout and mixed HDR/SDR checks are deferred to Phase III exit on the production simulation.

## III · Create

**Question** — Would someone leave this running for twenty minutes?

Deliver one complete offline world first. The Fjord has moving air, cloud and fog, rippling reflections, a persistent weather cycle, an articulated Witness, a naturally steering flock and a patient camera. Demonstrate The Great Crow, The Eclipse and The Passage on demand and in ordinary play. Include optional environmental audio, a fixed camera, motion and brightness controls and adaptive quality.

Show the same world in standalone Studio and through the CrowbarOS adapter. Verify native composition across wide and mixed displays. Demonstrate dismissal, lock, crash, display sleep and return from an absence. Run a twenty-minute viewing with ordinary event pacing and another with all spectacles disabled. Review quiet stretches as closely as the reveals.

**Visual review accepted · 29 December 2026.** The owner accepted The Fjord for Phase III after [the twenty-minute viewings](studies/fjord/REVIEW.md#phase-iii-visual-review). The reference includes both the moving camera and the fixed view from shore, with the ordinary spectacle schedule and with all spectacles off. No further visual corrections or accepted limitations were reported.

**Release checks** — Publish observed limits and review playback on real hardware, including integrated/lower-power GPUs, battery vs. AC power ceilings, quiet-desktop baselines, physical multi-display joins and mixed HDR/SDR where supported. Coordinate shipping the tested pair with CrowbarOS in its own pull request.

## After The Fjord

Expand to the other five worlds, the remaining spectacles and the rare discoveries. Grow Studio’s scene direction, replay, capture and pack authoring tools. Verify consent and privacy before enabling Agent awareness. Complete the optional score and the eight-minute Exhibition once the six worlds can carry a continuous performance.
