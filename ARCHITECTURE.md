# Architecture

This is the design contract for Murmuration’s production engine. Following the [Phase II engine trial](ROADMAP.md#ii--prove), Murmuration’s runtime is **native Rust with `wgpu` on Vulkan and Wayland**, paired with **Blender and versioned declarative scene packs** for authoring. The Godot 4.8 and Unreal Engine 5.9 trial hosts remain under `studies/fjord/` as archived Phase II evidence.

## Engine choice and trade-offs

The [15 December comparison](studies/fjord/trial/2026-12-15/README.md) and [16–17 December supplement](studies/fjord/trial/2026-12-16/README.md) drove the selection:

- **Native Rust + `wgpu`:** single ~20 MB binary with clean permissive licensing, fastest cold start (`1.77–2.33 s` fresh, `1.07–1.25 s` reused) and Escape dismissal (`~234 ms`), lowest sustained 4K60 memory (`414 MiB` peak RSS over 20 minutes, `59.92 fps`, `0` discards), and direct Wayland multi-output spanning across mixed scales, rotations and adaptive quality tiers.
- **Trade-offs accepted:** no integrated 3D scene editor at runtime. Look development and lighting studies stay in Blender and offline reference renders, compiled into validated declarative packs rather than maintaining a Godot or Unreal runtime host (`1,311–1,399 MiB` RSS, slower startup, single-window trial hosts, and — for Unreal — a ~648 MB stage plus third-party licence terms).
- **Desktop transport and file encoding:** The [offline Fjord pack](studies/fjord/native/README.md#offline-fjord-packs) uses a versioned manifest in the native container. CrowbarOS supplies a private Wayland connection for each [desktop visit](#desktop-idle-session-v1).

## Ownership

| Owner | Responsibility |
| --- | --- |
| Murmuration engine | World time, weather, flight, choreography, sound, cameras, rendering and quality adaptation |
| Murmuration Studio | Standalone playback, direction, scene sharing, clean capture and Exhibition |
| CrowbarOS | Installation, idle policy, accessibility settings, power, Agent consent, authentication and the return to the desktop |
| Other Wayland desktops | Their own activation, idle and lock policy. Standalone playback works independently of a desktop adapter. |

[Studio](studio/README.md) is a separate Python 3 launcher using PyGObject, GTK 4.16+ and libadwaita 1.6+. It directs one native player through the command-line options for `watch`, `still`, `record` and `scene`. Studio keeps Cancel available until `--ready` signals the first frame submission. One short line on standard error serves all panels. The launcher needs no periodic timing reports during playback. Rendering belongs to the player. Authentication, locking and idle policy stay with the desktop.

Studio can [remember comfort settings](studio/README.md#keep-comfort-settings) on explicit request. A [small local file](studio/comfort.py) holds motion, camera, light and spectacle limits. Read it before applying any shared scene. Opening a file, browsing the gallery and closing Studio never change the defaults. Keep sound, display selection, sky position, scene data and desktop policy out of the file.

For **Automatic** quality, Studio requests [power tracking](studies/fjord/native/README.md#follow-power) on standalone visits. The player reads system battery status off the window thread. Only a visible, playing view can request another reading. A slow read cannot delay rendering or dismissal. One limit applies across panels before refresh and adaptive limits. It changes no scene data or saved settings. The [desktop session](#desktop-idle-session-v1) keeps the host’s choice of profile.

A [paused start](studies/fjord/native/README.md#continue-from-a-picture) in standalone playback reconstructs the flock on its original air clock, including holds during The Stillness. Feed the live bank intervals of at most eight ticks. Keep the bank hidden during this approach to skip building the vertex stream. Show the chosen frame before starting the playback timer. A launcher can read progress before `ready` and cancel throughout. Never advance a persistent weather checkpoint for an edited start. For a paused step, count frames from one origin at 30 per world second. Steer on each press, even if several arrive before the next redraw. A step keeps the crop and leaves a paused checkpoint still.

A [Studio idle preview](studio/README.md#preview-idle-playback) runs `watch --idle --ready --stop-after 15` on the ordinary Wayland connection. It shares the chosen screen layout and weather checkpoint. The player starts the timer on the first picture and receives input only through its own windows. Studio requests neither sound nor a snapshot. Its mouse movement preference applies only to these previews. The [desktop session](#desktop-idle-session-v1) has its own input and lifetime rules.

Murmuration runs as an ordinary client. The simulation must have a useful standalone entry point and a repeatable benchmark without a running CrowbarOS session. Keep desktop policy outside the engine. Keep graphics libraries out of Fulcrum.

## When a person walks away

1. The desktop honours idle inhibitors, power policy and the person's settings. If eligible, it starts local playback. A short fade can reveal the inlet through a passing bird. Reduced motion uses a direct cut or a gentle dissolve.
2. A small, versioned interface supplies display geometry and changes, preferences, playback state and, only with consent, a coarse activity bit. Agree on capabilities. Unknown optional features stay off. An incompatible session falls back to normal desktop behaviour.
3. While uncovered and awake, render only for visible outputs. Stop work when none remain. Never inhibit the desktop’s own idle timer. Lock, blank and suspend deadlines take priority over a shot, download or fade.
4. Yield immediately when the desktop ends playback. The desktop chooses which input wakes the session and handles the lock state. A renderer must never receive unlock input, capture the desktop or have authority to unlock it.

[Further reading on Fulcrum](https://github.com/crowbaros/crowbaros/blob/main/compositor/README.md) describes a lock where only the shell's lock surface is visible. The initial integration stops playback at lock. A lock background would need a separate design reviewed in CrowbarOS. A hung or missing renderer, a disconnected monitor and a failed startup must all leave the ordinary lock and display sleep paths intact.

### Desktop idle session v1

The native renderer accepts [one idle launch](studies/fjord/native/README.md#desktop-idle-session-v1) per process with `watch --desktop-v1`. The host creates private pipes, verifies the renderer’s version greeting and rechecks eligibility before sending a bounded start line. The host chooses Eco or Balanced and four comfort settings. The renderer uses Wayland for layout and hotplug. V1 carries no identity, location, activity, audio or authentication data.

The host keeps the sole writer open while playback is eligible. Close it on dismissal, lock, blank or suspend, including during startup. Any further byte also stops playback. The host owns input routing and must proceed with locking or sleeping independently of renderer progress, terminating and reaping a stalled child separately. A later visit needs a fresh process and pipes.

On the first idle picture, the [display pass](studies/fjord/native/src/blit.rs) starts at three eighths of the selected SDR level. It eases into full light over 1.2 seconds from the first presentation request. Each submission uses one gain table for all lit panels. New or returning panels join at the current level. The player then releases the temporary table and returns to its usual display pass. The transition adds no drawing requests, timers or delay on exit. It never samples the desktop.

The player leaves the stop signal unread. Startup workers can test it independently as the pack expands and graphics load. The [plate decoder](studies/fjord/native/src/image.rs) gives libwebp successive 16 KiB prefixes of the same checked image, converts translucent edges with the original rounding and uploads at most 512 rows per transfer. Both the decoder and the pack reader can stop partway through one large asset. Driver calls still run to completion. The idle weather writer opens only after graphics preparation and another check of the pipe.

On [CrowbarOS](https://github.com/crowbaros/crowbaros/blob/main/docs/architecture.md#art-on-the-idle-desktop), Fulcrum offers the launcher a private display after eligible idle time or one **Start Screensaver** command. The launcher checks the installed files and the person's settings. Its [invitation channel](https://github.com/crowbaros/crowbaros/blob/main/compositor/tests/fixtures/idle-art/README.md) carries the wake choice back to Fulcrum. The player receives no keyboard or pointer. In keyboard-only mode, Fulcrum consumes mouse and touchpad input while the picture is visible. Ignored input leaves the lock deadline alone.

[Base](https://github.com/crowbaros/crowbaros/blob/main/base/README.md#murmuration-idle-art) pins the [Void player, Fjord pack and notices](https://github.com/crowbaros/murmuration/releases/tag/fjord-void-2026.12.21) by version and digest. The builder downloads the archive. Playback works offline. [Offline staging](studies/fjord/native/README.md#stage-a-tested-pair) checks a private copy against a trusted build record, tests cancellation before playback and writes the two pins last. Keep a working pair available for rollback. A compatible renderer upgrade should require only a pin change.

A CrowbarOS release uses the [Void build path](studies/fjord/native/README.md#build) with the same Void sysroot that supplies Base's libraries. The build uses that root's linker, headers and pkg-config files, then checks the dynamic loader, directly linked libraries and glibc symbol ceiling before it produces a release artifact. A normal host build remains useful for standalone playback, but it is not a CrowbarOS release until it passes the Void check.

## One world, several views

Use a fixed simulation step with a monotonic clock. At each step, sample weather and wind, update the spatial index, steer the flock and advance the current formation. Publish a consistent pair of time samples. Each display interpolates for its own presentation time. Moving a view or changing its refresh rate must leave the world’s speed unchanged.

For a panorama, map each panel onto the same view of the world. Treat logical layout, buffer pixels and physical dimensions separately. Use a calibrated viewing position, panel size, orientation, curve, angle and bezel gaps where available. Use layout-based estimates when those data are missing. Exact physical continuity then depends on calibration. Separate off-axis views or tiles avoid a single enormous render target and extreme edge distortion.

The standalone player can also fit a [flat panorama](studies/fjord/native/README.md#measure-a-flat-panorama) to the illuminated rectangles in millimetres. Use one origin and one density for the whole film. Project each edge once before rounding. Adjacent panels then meet on the same film column or row, while space between panels hides part of a continuous flight. Each surface keeps its own buffer resolution. Recompute the fit when the active set changes. If any participating screen lacks a unique measurement or its shape has changed, use the desktop layout for all of them. Keep the measurements local to this visit. The current projection assumes coplanar screens and square pixels. It has no viewing distance, angle or curvature correction.

For a [fixed view](studies/fjord/native/README.md#frame-a-fixed-view), compose the camera on the full film before dividing the picture across displays. Store zoom and the proportion of unused film on the left and top. Recompute the rectangle when the canvas changes. The flock and its reflections share the whole view. Each panel inherits the camera offset before applying its own pixel density. Surveys project the same birds into the chosen rectangle. Studio draws guides only on a temporary still.

Render independent worlds with separate state and a shared resource budget. A hotplug changes the view set without resetting the flock. Keep the subject off a gap. For [mirrored playback](studies/fjord/native/README.md#compose), render the whole film once per submission. Fit it to each ready surface without cropping or stretching. Use black for the unused area. While paused, retain the final pixels for each panorama view or for the one mirrored film. Copy them onto returning surfaces. Invalidate a panorama when its crops or output sizes change, a mirror when its film dimensions change and either when playback controls alter the scene. A fixed film size survives layout changes. Without one, choose the screen with the largest pixel count, then the wider screen in a tie. Keep an intentionally dark display idle. The standalone player matches selected Wayland output names locally. It clears unselected surfaces to black on initial display and reconfiguration. Keep those surfaces out of the film layout, deadlines, adaptive budget and audio listener. The desktop retains control of sleep and locking. Screen selection is absent from scene files and the v1 desktop protocol.

## Birds and air

The [Fjord steering model](studies/fjord/native/src/flock.rs) advances in local metres at 60 Hz. Each bird has a stable index in two consecutive samples. The birds follow moving lift along the shore. Loose feeding lanes bring the bank back together after a gust. The feeding route shortens to fit a wider bank. Each observer searches up to 48 neighbours per grid bucket and rotates through crowded buckets. Beyond 8,192 birds it staggers neighbour updates over three ticks. See the [CPU trial](studies/fjord/native/evidence/steering/2026-12-18/README.md) for the cost and sampling limits.

The [native player](studies/fjord/native/README.md#a-steering-flock) starts a loose ribbon of up to 8,192 birds in `Flock::rising`. Four passes through the neighbour grid ease crowded birds apart before the first sample. Every bird then steers at every tick. The [row scan](studies/fjord/native/evidence/steering/2026-12-19/README.md) reads adjacent cells together while preserving neighbour order and the sampling limit. The front curls into the turn first. The tail trails through the bend and stretches out on the crossing.

Each bird has its own cruising pace and wing rhythm. Faster birds aim a few metres higher and farther out over the water at launch. These offsets turn with the lanes, leaving a loose edge on the crest. In smaller flocks the lanes draw closer together through the bend and open again on the crossing. A few slower birds range farther from their lanes.

A [desktop idle session](#desktop-idle-session-v1) uses the calendar at launch to vary the steering flock. Add the number of whole minutes since 1 January 2026 UTC to the world seed, wrapping at 32 bits. Do this once, before applying gentle speed. A new visit can open on the other shore. Every panel follows the same birds for the rest of the visit. The weather still belongs to the original world seed. Other visits start with the chosen seed.

A [return after rain](studies/fjord/native/src/cycle.rs) can change the departure shore. At launch, sample the resumed or directed weather before creating the steering bank. When rain has eased to 18% or less and wetness exceeds rain by at least 24 percentage points, choose a route with the opposite heading. Keep the original seed for weather, light, choreography and the saved file. A front passing during flight never replaces the flock. Steady presets and the original inlet clock keep their previous routes.

On some idle launches the camera is already panning past the outer headlands, far from the steering flock. The [opening](studies/fjord/native/arrival.js) samples the course once, looking eight or nine seconds ahead. It can send a small ordinary bank across that line of sight. Check for another flight at the start and near the crossing first. The estimate uses the projected centre and reach of a large bank before wind, individual motion and occlusion.

Choose the course in a common landscape view. Hold it in world space as the camera moves and displays change. These birds use the same wing, wind, shadow and reflection passes as other authored flights. They leave on their own course. They do not change the live birds, camera or spectacle schedule. A fixed view, Gentle, Calendar, a directed shot and a shared scene keep their existing openings.

The seed picks an opening direction and the pace of later visits. After the first crossing, two slow changes in pace vary the intervals between turns. Starting 48 seconds into the flight, the feeding ground ranges farther across the inlet. The bank can swing behind the cape or come low across the eastern reach. The same seed chooses whether the first long crossing starts with a climb or a dive. Lane velocities include the change of course as the turns shorten.

On a low crossing the outer birds can catch rising air above the sheltered stream. A bird's position in the slope of the updraft determines how long it stays aloft. The low stream flattens above the water, with more room to pull up in a downdraft. Both streams follow the same flight limits throughout.

Where the air rises, position in the moving air determines whether a bird climbs or takes the lower route. On the sheltered side of the bend, the high birds sweep down and out over deeper water. As the lift subsides the lanes draw both groups together. Wind, neighbours and the same speed and acceleration limits apply throughout.

At each steering tick the player samples the [inlet wind](studies/fjord/source/river/weather.mjs) on the birds’ clock. With a steady preset or a persistent front, the prevailing wind keeps the front’s heading and varies by up to a quarter of its mean speed. [Changing weather](studies/fjord/native/README.md#persistent-weather-and-clock) uses the original inlet’s varying wind with the gust as a crosswind. Rain and delayed runoff follow the flight’s time. Replay uses the same opening without any checkpoint data.

A band of rising air travels across the inlet. Each bird meets the lift and the weaker downdraft behind it at its own position and height. The [water](studies/fjord/source/river/lake.glsl) samples the same front in inlet metres. Ripples break the reflection in exposed stretches while the lee of the headland stays calmer. The front fades between gusts and as the wind changes direction.

The [spruce on the cape](studies/fjord/source/river/common.glsl) bend as the front reaches each tree. The fixed bases and flexible heights of 28 exposed crowns come from the Blender headland plate. Recheck those points if the planting changes. The coast, the reflection and the mask that hides birds behind the trees all sample the same bend. Gentle motion halves it.

The [mist](studies/fjord/source/river/mist.glsl) rises up the valley walls over several minutes. Near and far layers thin at different heights.

Low mist can drift out over the inlet. The camera samples it at three distances between 357 and 821 metres. Rock and water limit how much of each layer lies in view. Each sample takes its light from the cloud above it. A shadow on a distant wave can pass behind a lit patch of mist.

The distant [Hanging River](studies/fjord/source/river/coast.frag) follows the [channel](studies/fjord/source/river/falls.py) in the close view. A narrow opening in the Rain coast reveals the second drop. Both falls sample runoff at the time each parcel left the top. A surge takes 4.02 seconds to reach the first ledge, 2.4 seconds to run down the rapids and 2.24 seconds to reach the lower spray. Wind bends the upper jet and carries its spray down the rapids. The channel gathers the water before the final drop fans out at the shore. The lake reflects the lower drop by tracing each wave's reflected ray to a plane 1,760 metres away.

The [lower clouds](studies/fjord/source/river/clouds.glsl) shear as the air beneath them moves past. The sky and coast share a broad cloud layer 750 metres above the inlet. To shade the rock, mist and water, the coast traces the light back to that layer in the direction of the sun or Moon. The nearest headland sees little of this change. It stays still enough to judge the motion beyond it.

The rising birds keep at least 6 m/s of horizontal speed through a climb or dive. A bird nearing the edge of the inlet steers towards the nearer tangent while it still has room to turn. To spot an approaching stream, the grid indexes where each bird is heading in 0.2 seconds. Birds steer apart based on their closest predicted pass over 0.4 seconds. Alignment and attraction depend on the present distance, with a four-metre limit.

The rising bank keeps those projected positions beside the bird IDs in cell order. On a continuous row the search can skip distant points before reading a bird’s full state. A small margin allows for rounding the two positions separately. The final four-metre test uses relative position and velocity. Wrapped rows and crowded grids keep the individual bucket search.

One simulation supplies all panels. The [player](studies/fjord/native/src/live.rs) computes roll from each bird’s lateral and vertical acceleration at every tick, even out of sight. It eases into a bank at up to three radians per second. Each submission interpolates the same positions, velocities, roll angles and wing phases for all views. The same stream feeds the Vulkan silhouettes, shadows and trajectory survey. Live playback drops any backlog beyond eight ticks. Offline capture advances the full interval.

In a climb the birds beat faster. In a descent the [wing shader](studies/fjord/source/river/birds.vert) lifts the breast and blends short correction strokes into a glide. Each wing bends at the wrist. As the bird draws its wrist forward the outer feathers trail behind. The projected area of the arms gives the wings their breadth in profile. The tail fans into the turn. These changes affect the silhouette while the bird follows the same flight path.

The nearer [ridge flight](studies/fjord/source/river/divide.mjs) has its own rhythm. Each crow takes a few strokes as it rises relative to its neighbours. Its path and pace set the interval between bursts, with the same slower change of air reaching successive birds. The return leaves more time to glide. On a moonlit climb the camera opens its lens to keep the Moon and the ridge together before looking down into the high valley.

During a rainy night climb, [the cloud layer](studies/fjord/source/river/stratus.frag) scatters a little skylight into the shadow of the ridge. The light varies with gaps in the cloud as the camera passes through it. This keeps the near wings visible against the mist without thinning the cloud or lighting the birds from below. When a group circles in rising air, the lens opens with the clearing sky so the far flock has room to cross the Moon.

The outer feathers can catch the sun or Moon as a steering bird banks. Each shoulder presents a different angle to the light. The reflection follows the bird’s roll and fades under the same cloud cover that shades the water. The breast stays dark.

On the [water](studies/fjord/source/river/lake.glsl), seven samples of the wave slope break up the flock’s reflection. Each reflected ray samples the shared silhouette before the water combines the sky and the bright path of the sun or Moon. The silhouette stores coverage without depth, so the water estimates the range from 545 metres for a low bank to 695 metres higher in the sky. Birds outside that view can be missing from the reflection.

`Flock::new` keeps the original low arch and feeding route for density comparisons. Use the [measured revision](https://github.com/crowbaros/murmuration/tree/2aadbaa1c17feb48d0ddbf114968e69fab6514a3/studies/fjord/native) to reproduce the CPU trial.

The Witness and the spectacle banks follow authored paths. As most figures gather, launch order sets a separate 1.12-second dissolve for each steering bird and its shadow within a 14-second transition.

On the rock the [perched Witness](studies/fjord/source/river/roost.vert) draws its lower belly up about 15 millimetres. The lift tapers away towards the breast and tail. The tips of the flank feathers hang over the legs. The shader adjusts the resting shape and surface normals before the bird breathes or shifts its weight. Its feet stay planted and it still unfolds into the same flying pose.

During an unprompted close look at the Witness, the camera leaves a strip of rock beyond the waterfall when the frame is wide enough. The adjustment fades on narrow screens. Directed portraits and views with a designated portrait panel keep their own framing.

On the approach to [The Great Crow](studies/fjord/source/river/great.glsl), some of the leading birds bend towards the steering flock. They keep their own depth. All panels use the same centre of the flock, including birds already fading from sight. The sideways pull is weaker than the vertical one so the leaders keep flying forward. They regain their original paths before the four-second hold.

The steering birds wait until the incoming wing reaches the inlet, ten seconds before the peak. Over the next six seconds a diagonal sweep clears the lower birds and those nearest the incoming wing first. The fade takes about three quarters of a second per bird, varying with its movement through the sweep. The sweep combines launch order with height and position across the inlet. Every panel sees the same edge.

The bank keeps flying out of sight for four seconds on either side of the peak. On the way out of each formation the leaders return first over 14 seconds. The flight path stays the same throughout. The Stillness suspends the bank with the other birds and The Last Bird uses the shared retreat of the entire inlet.

When a [line of nearby crows](studies/fjord/source/river/kin.mjs) climbs across the inlet, the camera waits for the trailing birds before it pans. The delay depends on the number of birds and the interval between them. The lens opens to keep the far shore in view through the turn. During a steep descent of the distant flock, it also leaves sky for birds passing above. Both adjustments fade out as the panorama widens and leave the fixed camera alone.

During a high pass the [camera](studies/fjord/source/river/director.mjs) leaves sky above the Moon as it fades at dawn. It turns towards the disc only in brighter moonlight. The lens widens from the lower edge to keep low birds in sight, then the camera tilts up as it reaches the widest angle.

The lens can open over the eighteen seconds before a [moonlit coastal view](studies/fjord/source/river/promontory.mjs). With spectacles off or the preceding formation excluded, the camera can follow low birds sooner, so this movement starts 24 seconds earlier. The pan eases sideways when the rim would touch the side of the picture. The birds keep their original timing and the Moon can leave the frame as the flock returns. The same framing applies across the panorama. A fixed camera stays in place.

The longer-term direction for the full flock is below.

- Give each bird position, velocity, orientation, wing phase and a persistent identity. The Witness keeps its model, feather and behaviour across distances.
- Search local cells for neighbours. Combine separation, alignment, cohesion, wind, terrain clearance and bounded steering. Measure dense cells during a spectacle. A naive all-pairs pass at 100,000 birds is impractical.
- Bank into a turn and blend stroke, glide and tail poses from the motion. Use articulated geometry near the camera, simpler animated meshes farther out and filtered small silhouettes at the limit of visibility. Crossfade representations without moving the bird.
- A spectacle supplies a changing volume and a field of desired motion. Test sampled geometry and signed distance fields. Spread destinations across the volume and keep neighbour avoidance active. A low-density version should reduce detail in the figure before sacrificing its gesture.

Start the renderer with a scene-linear lighting model. Render terrain, atmosphere, cloud, fog, water and flock with a common sun and sky. Make reflection, exposure and temporal filtering agree across seams. Map the result separately to each output. See [display and power tests](PERFORMANCE.md).

## Time, sound and replay

Distinguish simulation time from calendar time. Save compact checkpoints of seed, world and content versions, weather state, recent events and clock anchors. Integrate long absences in bounded work. Treat a wall-clock jump as a change to the sky, never a giant physics step. Let the clock pause in Studio. A suspended machine does no rendering.

For one window, the [player](studies/fjord/native/src/timing.rs) schedules the next frame from the previous deadline. A late compositor callback can shorten the wait by up to a quarter of a frame. An early redraw or a full frame of delay starts a fresh interval. Multiple windows keep a shared time origin so equal refresh rates can come back into step. The [playback trials](studies/fjord/trial/README.md#how-much-the-flock-moves-between-pictures) measure both the time between displayed pictures and how far the world advances.

The [Fjord weather checkpoint](studies/fjord/native/README.md#persistent-weather-and-clock) belongs to one pack digest and seed. One writer saves weather and clock anchors at startup and clean exit. The event schedule remains a function of the inlet clock, so playback can sample a later instant directly without replaying intervening events. Directed weather, study bookmarks and private state are separate inputs.

A [directed weather cycle](studies/fjord/native/README.md#return-after-rain) starts from a new seed history. Studio can ask for the first 721 whole-minute samples without opening a pack, a display or a checkpoint. Keep the chosen absence separate from elapsed flight time. Sample the same fixed-step weather function on the air clock for scenery and each steering tick, including The Stillness. Seeking follows the flight. When changing the cue, camera, Gentle or spectacle setting, measure the jump on the air clock on both sides of the key press. This keeps the front in place even when switching into or out of The Stillness. Only the chosen minute and seed travel with the scene.

The standalone player uses one [speed limit](studies/fjord/native/README.md#slow-the-flight) for all views. Scale elapsed time and shutter exposures once. Keep the opening, sampled world offsets, steering step and presentation cadence independent of that choice. Anchor the current instant when the speed changes. A saved scene and Gentle can each lower the limit. The active weather clock uses the same rate, while a return from absence uses elapsed calendar time.

The opt-in [calendar sky](studies/fjord/native/README.md#the-calendar-sky) samples the Sun and Moon once per scene at the chosen UTC opening plus elapsed world time. Every panel sees the same bearings and phases. The camera can follow the Moon without moving it into frame. Pausing stops the sky. Gentle slows the elapsed time. Changes of air speed inside The Stillness leave the sky clock alone.

The [observer](studies/fjord/native/src/sky.rs) belongs to the running world. Studio can pass a private latitude and longitude once through standard input. The desktop protocol, command line, bookmarks, checkpoints and capture metadata carry no coordinates. A shared scene can select the fictional inlet and an explicit date. The date is visible in the scene as world seconds. Directed cues use the artist’s light.

For an optional [season](studies/fjord/native/README.md#seasons-on-the-inlet), the [flight](studies/fjord/native/src/flight.rs) supplies one set of four weights for the land and its reflection. A held season is independent of the sky. **Follow date** uses the calendar clock and hemisphere. Apply winter storage and spring melt to the scene’s runoff before drawing and sampling sound. Keep the saved weather and the wind for steering unchanged. Select materials once when loading a flight. Only scenes with a season include the extra shader modules and landscape code in their identity.

Drive environmental layers and musical cues from time, distance and selected flock events. Use one listener for a panorama. Avoid multiplying sound when displays are added. Stop audio on dismissal, lock and sleep.

The [native Fjord player](studies/fjord/native/README.md#listen-from-shore) offers environmental sound only during interactive playback. The player publishes one set of controls per submitted scene. A separate worker synthesizes stereo audio and owns the optional PipeWire playback process. Rendering never waits for an audio write. On Linux the helper exits with the player even if no device connects.

[Studio’s mix](studio/README.md#mix-the-sound) stays in memory for the session. The listener attenuates water, wind and wings before smoothing the gains, with the same adjustment for both ears. Muting fades the stream and waits for a visible, unpaused picture after the person unmutes. Idle, exports and shared scenes omit audio and mix settings.

A [Studio scene](studies/fjord/native/README.md#share-a-flight) records the world and content versions, seed, weather choice, opening time, flock size, camera, comfort choices and any directed cue. The player checks the file and returns canonical settings to Studio before any controls change. An optional [time mark](studies/fjord/native/README.md#share-a-time-in-the-flight) preserves a frame or decimal time since launch. Reading a file never requests steering to that time. Keep the original opening for ordinary playback. The recipient chooses the display and sound locally. Replay the composition and beats within documented tolerances. Exact pixels across GPU families are a separate question. Offer a still or video when exact appearance matters. Capture only Murmuration's own render targets in Studio. Omit private coordinates, machine identifiers, personal paths, desktop imagery and Agent state.

The [flight director](studies/fjord/source/river/currents.mjs) applies individual spectacle exclusions to a copy of each scheduled event. Keep the shared schedule, timing and seeds unchanged. A skipped formation becomes ordinary flight, including its lighting and steering clock. The Last Bird can share an event with a formation, so its departure and empty inlet are a separate choice. Replay takes the union of local and saved exclusions.

The standalone player can [soften the light](studies/fjord/native/README.md#soften-light-changes) in The Eclipse and The Passage. Adjust the light on the water, mist and wings together in the shared scene before drawing the panels. Keep the flight, the Moon and the clock in place. Either the saved scene or the viewer can ask for this change. Only scenes that ask for it include the extra lighting code in their flight digest.

The standalone player applies the [SDR highlight limit](studies/fjord/native/README.md#limit-highlights) to the final picture before surface conversion or encoding. A scene can lower the local limit. It cannot raise it. The desktop owns monitor settings and colour management.

During a [Studio flight](studio/README.md#keep-a-picture-while-watching), the player retains a handle to the last picture submitted for each view. A paused crop magnifies the chosen view across the whole canvas before splitting it across panels. The crop leaves world time, steering and the camera settings alone. Resuming clears it. On **F12** the player ends playback before reading back the selected texture and applying the same highlight limit. The private output descriptor carries one PNG to Studio. Studio owns the preview and the choice of destination. Dismissal with Escape leaves the descriptor empty. Idle playback has no capture channel.

For an explicitly timed, paused visit, the launcher can ask for a [time report](studies/fjord/native/README.md#return-the-time-with-a-picture). Pair the submitted texture with its time since launch, camera, fixed framing, dimming and pace. A mirror uses one shared pair. The player writes the report separately from the PNG and only while the opening and steps can reproduce that instant. Studio combines it with the choices made for that visit. A missing or invalid report leaves the picture available. The mark describes the whole flight. Display layout and the pixels of a particular panel stay local.

For a [Studio capture](studio/README.md#save-a-still-or-a-clip), the offset is measured in world seconds from the opening. The [player](studies/fjord/native/src/flight.rs) samples the opening on the birds’ clock, including the first shutter exposure and any suspension during The Stillness. It then integrates the same wind, steering, roll and wingbeats as a continuous recording. Offline captures can begin up to twenty world minutes into the flight. The same bound applies to the last sample in a series of requested offsets. Ordinary playback still starts with a fresh bank.

A single export dialog can [hold the flight](studies/fjord/native/README.md#keep-a-shot-for-another-camera) between previews. The player keeps the world and steering in memory and releases the renderer and pack after each preview. Studio can ask for another camera, framing or size over a private pipe. A later preview or export can advance the same flock from the previous picture. Measure each requested time from launch and integrate every intervening tick on the air clock. The player verifies the pack again before drawing to a new file. A clip advances the flock and ends the session. Closing the pipe also ends it. A different opening or an earlier offset needs a fresh launch. Desktop sessions, idle playback and private sky positions have no access to this pipe. The flight never enters a checkpoint or shared scene.

For a [clip](studies/fjord/native/src/movie.rs), the player pipes its own RGBA frames to a local FFmpeg process at a fixed rate. It waits for the encoder to finish the silent MP4. Studio follows progress on standard error and replaces the destination only after a successful export. Cancel stops the player and its encoder. Playback, PNG capture and scene sharing work without FFmpeg.

The [offline film viewer](studies/fjord/trial/README.md#watch-ten-flights) maps each cut to a scene and a first frame since launch. The recorder and viewer use the same edit list. Only a launcher explicitly supplied by the viewer’s operator can receive an edit request. Pass it the scene path, the requested action (save a still, record a clip or open paused) and the 30 fps timecode. Studio validates the scene and applies local comfort settings as usual. The films and scenes supply no executable code.

## Artist contributions

Design a versioned, declarative pack for environments, species, formations, weather, music and exhibition sequences. Each pack needs an identifier, version, required capabilities, dependencies, licence and attribution records, file sizes and digests. Validate compatibility, path containment, decoded sizes and memory bounds before activation. Reject executable extensions, external references, path escapes and unbounded expansions. Keep the last usable scene when validation fails.

Bundle the complete first world for offline play. Larger texture sets and other worlds are optional downloads. Keep source scenes, recordings and large binaries in versioned asset storage. Keep the manifests, rights records and small review images with the project. A public release needs a reproducible path from the approved assets to the shipped pack.
