# Murmuration

*Living art for your desktop.* A [CrowbarOS](https://github.com/crowbaros/crowbaros) project.

[![A flock of thousands folds over a mountain inlet in the last light of the day.](art/fjord/03-murmuration.webp)](art/README.md)

A dark ribbon lifts off the far shore. It folds in on itself, turns silver at the edges and scatters into thousands of birds. One flies close enough to show a single cyan feather.

Murmuration is a generative screensaver and standalone experience in development for Linux and Wayland. The first world is a northern fjord. It should be beautiful on a quiet evening when nothing impossible happens.

[Download the v1.0.0 standalone archive](https://github.com/crowbaros/murmuration/releases/tag/v1.0.0) or [run Studio from a standalone archive](studio/README.md#run-the-standalone-archive) or [build one with a tested Fjord player and pack](studio/README.md#build-a-standalone-archive). The folder includes 36 illustrated openings for offline playback.

**[One minute on the inlet](studies/fjord/trial/2026-12-29-inlet/Moving.mp4)** follows the light on the water, climbs over the cloud and comes down with the flock. [Watch from shore](studies/fjord/trial/2026-12-29-inlet/Shore.mp4) or [change cameras at any moment](studies/fjord/trial/2026-12-29-inlet/README.md#watch-either-side).

[A first viewing of The Fjord](studies/fjord/REVIEW.md) pairs ten more short films with views from shore. Watch the flock cross the valley [before dawn](studies/fjord/trial/2026-12-29-dawn/README.md), then settle in for twenty minutes with the spectacles off.

[Cross the high cloud](studies/fjord/trial/2026-12-28-ridge/Moving.mp4) and watch a low bank of birds lift out of the mist. [From shore](studies/fjord/trial/2026-12-28-ridge/Shore.mp4), look for a turn travelling through the flock in front of the waterfall. The lower picture shows the revision. [Open six moments](studies/fjord/trial/2026-12-28-ridge/README.md#six-moments) in either camera.

[Follow the light on the water](studies/fjord/trial/2026-12-28-water/Moving.mp4) as the camera descends or [watch from shore](studies/fjord/trial/2026-12-28-water/Shore.mp4). The earlier water is above, the new ripples below. [Return to five moments](studies/fjord/trial/2026-12-28-water/README.md#five-flights) in the native player.

[Watch the Witness leave the rock](studies/fjord/native/evidence/flight/2026-12-28-guide/Moving.mp4). Six seconds in, the wings open. [From shore](studies/fjord/native/evidence/flight/2026-12-28-guide/Shore.mp4), follow the same half minute across the Moon. Open [The Last Bird and eight other turns](studies/fjord/native/evidence/flight/2026-12-28-guide/README.md#nine-turns-in-ordinary-flight) in Studio to keep a particular wingbeat.

Return to the same light [before, during and after a storm](studies/fjord/native/evidence/flight/2026-12-28-rain/README.md). [Follow the flock](studies/fjord/native/evidence/flight/2026-12-28-rain/Moving.mp4) as it changes shore or [hold the camera still](studies/fjord/native/evidence/flight/2026-12-28-rain/Shore.mp4). In Studio, choose **Ctrl+E → Weather → After rain**. Open [Time away](studio/README.md#return-after-rain) to find the break in the clouds. Press **Ctrl+T** to [join the flight](studio/README.md#watch-from-a-picture) at the illustrated moment. Choose **Save scene…** to [share the time](studio/README.md#share-an-opening) or **Open paused** to see it live. Tap `,` to go back one frame or `.` to go forward. Press **Space** to fly on. Pause again when a bird turns and tap `,` to go back through the last second. Press **F12** to bring the picture back to Studio. Open the [time beside the picture](studio/README.md#use-the-time-of-a-picture) to save that wingbeat or start a clip there.

[Listen for the nearest wings](studies/fjord/native/evidence/sound/2026-12-28-passage/README.md) as the flock opens above the inlet. The [two-camera viewer](studies/fjord/trial/README.md#listen-to-the-passage) starts silent. Press **M** and **Space** to hear the water, wind and birds. Try **5** for wings alone.

Watch the [spiral cover the Moon](studies/fjord/native/evidence/flight/2026-12-28-softer/eclipse-soft-shore.mp4) or the [flock part above the water](studies/fjord/native/evidence/flight/2026-12-28-softer/passage-soft-moving.mp4). [Compare the two lighting choices](studies/fjord/native/evidence/flight/2026-12-28-softer/README.md) in either camera. In Studio, press **Ctrl+,** to [keep your comfort settings](studio/README.md#keep-comfort-settings).

**Phase I · Visual review (accepted).** Explore the [eight concept frames and the panoramic study](art/README.md). These are AI-assisted studies for the art direction.

**Phase II · Engine studies (complete).** Watch [the original Blender shot](studies/fjord/README.md) or let [the continuous flight](studies/fjord/FLIGHT.md) play from a self-contained WebGL 2 file. The [native player](studies/fjord/native/README.md), [Godot](studies/fjord/godot/README.md) and [Unreal Engine](studies/fjord/unreal/README.md) draw the same flight with Vulkan. Following visual review and the [Vulkan results](studies/fjord/trial/2026-12-15/README.md) and [follow-up studies](studies/fjord/trial/2026-12-16/README.md), Murmuration selected **native Rust with `wgpu`** for production and Blender with declarative packs for authoring; the Godot and Unreal hosts remain archived as Phase II evidence.

**Phase III · Create (visual baseline accepted, hardware validation open).** Open [Murmuration Studio](studio/README.md) to direct the offline Fjord, choose a [steering flock](studies/fjord/native/README.md#a-steering-flock) and watch the same weather continue between visits. [Join screens, mirror the view or leave a display dark](studio/README.md#choose-screens). Press **Ctrl+I** for a [silent 15-second idle preview](studio/README.md#preview-idle-playback). Sound starts off in ordinary flight. Press **Ctrl+K** to [choose which of nine spectacles can appear](studio/README.md#choose-the-spectacles). Call up The Great Crow at [half speed](studio/README.md#slow-the-flight). Press **F12** to [keep a picture](studio/README.md#keep-a-picture-while-watching). You can also [mix water, wind and wings for one clip](studio/README.md#add-sound-to-one-clip), [play it before saving](studio/README.md#play-a-clip-before-saving) or [share the opening](studio/README.md#share-an-opening) so someone else can fly it. The owner [accepted the visual review](studies/fjord/REVIEW.md#phase-iii-visual-review) on 29 December 2026. Hardware testing continues. See the [study archive](studies/fjord/ARCHIVE.md), [Architecture](ARCHITECTURE.md), [Performance](PERFORMANCE.md) and the [Roadmap](ROADMAP.md#iii--create).

**On CrowbarOS.** The [standard Base image](https://github.com/crowbaros/crowbaros/blob/main/base/README.md#murmuration-idle-art) includes the silent, offline Fjord. On a fresh install it starts after two idle minutes. Upgrades preserve existing preferences. Press **Super**, type **screensaver** and choose **Start Screensaver** to watch once, even with automatic starts off. Press any key to return.

In **Studio Settings → Power**, turn off **Wake on mouse** for keyboard-only dismissal. **Start Fjord when idle** controls automatic playback. Set **Screen lock** separately to require a password.

In the new [idle opening](studies/fjord/native/evidence/flight/2026-12-27-arrival/README.md), follow the birds [above the snow](studies/fjord/native/evidence/flight/2026-12-27-arrival/ridge-moving.mp4). Nine seconds in, a gap opens in the flock. [Watch from shore](studies/fjord/native/evidence/flight/2026-12-27-arrival/ridge-shore.mp4) for a fixed view across the water.

Watch the [first light](studies/fjord/native/evidence/flight/2026-12-27-light/README.md) rise on a live idle visit. Follow two flights [over the ridge](studies/fjord/native/evidence/flight/2026-12-27-light/sunset-moving.mp4) or [from shore](studies/fjord/native/evidence/flight/2026-12-27-light/sunset-shore.mp4).

Start [on the shore](studies/fjord/native/evidence/flight/2026-12-27-evening/open-shore.mp4). In Studio, choose **Long evening** with **Occasional** spectacles. Press **Ctrl+T**, then **Ctrl+G** to [find a spectacle](studio/README.md#find-a-spectacle). As the birds clear the Moon, watch [The Passage](studies/fjord/native/evidence/flight/2026-12-27-evening/evening-moving.mp4) from inside the flock. The [four-way comparison](studies/fjord/native/evidence/flight/2026-12-27-evening/README.md) pairs each camera with ordinary flight and shows how to record the full twenty minutes. At [17:40.3](studies/fjord/native/evidence/pair/2026-12-27-clock-void.md), use **Ctrl+F** in Save still to frame the same turn from shore.

Press **Ctrl+E** in Studio to [explore 36 openings](studio/README.md#explore-the-fjord). In [Quiet](studio/scenes/README.md#quiet), watch the inlet change from moonlight to dawn with the spectacles off. Press **C** in any collection to see [the same instant from the other camera](studio/scenes/README.md#both-cameras). Choose a picture, then press **Ctrl+T** to join the flight there. Choose [Seasons](studies/fjord/native/evidence/flight/2026-12-27-seasons/README.md) to follow a crow [between the snowy cliffs](studies/fjord/native/evidence/flight/2026-12-27-seasons/winter-narrows-moving.mp4) or watch [the Witness take flight](studies/fjord/native/evidence/flight/2026-12-27-seasons/june-dawn-moving.mp4). Hold a [season](studio/README.md#choose-a-season) or let it change with the date.

In [March Moon](studies/fjord/native/evidence/flight/2026-12-27-calendar/moon-moving.mp4), the first birds reach the Moon six seconds into the flight. [Watch from shore](studies/fjord/native/evidence/flight/2026-12-27-calendar/moon-shore.mp4) or fly [through the spruce](studies/fjord/native/evidence/flight/2026-12-27-calendar/spruce-moving.mp4) in low sunlight. The [calendar sky](studio/README.md#choose-a-sky) follows the Sun and Moon offline. Choose a date, follow the clock or supply a private position.

Watch the flock turn [low over the waterfall](studies/fjord/native/evidence/flight/2026-12-20-waterfall/waterfall.mp4), then watch again [from shore](studies/fjord/native/evidence/flight/2026-12-20-waterfall/waterfall-shore.mp4). Seven crows climb through the pass while the lower flock crosses the spray. On [the ledge](studies/fjord/native/evidence/flight/2026-12-20-waterfall/ledge.mp4) a single blue feather catches the last light. Ten minutes into [the same flight](studies/fjord/native/evidence/flight/2026-12-20-waterfall/README.md), [an arch of birds](studies/fjord/native/evidence/flight/2026-12-20-waterfall/gathering.mp4) spans the pass.

In [Squall](studies/fjord/native/evidence/flight/2026-12-20-squall/squall.mp4) a crow comes alongside in the rain. Follow the flock over [High pass](studies/fjord/native/evidence/flight/2026-12-20-squall/high.mp4) as the Moon breaks through. Both the evening and [the storm](studies/fjord/native/evidence/flight/2026-12-20-squall/README.md) have spectacles switched off.

Open [Flight over the fjord](studies/fjord/native/evidence/flight/index.html) from a local checkout to compare 30 short recordings. Choose **The low turn** and press **C** to see the same wingbeat from the other camera. Press **A** for the panorama. The page plays offline in a browser with H.264 support.

Watch [8,192 birds turn above the headland](studies/fjord/native/evidence/flight/2026-12-19-return/west.mp4) from shore. Follow the thin line above the flock as it folds back over the crest. In [a smaller flight](studies/fjord/native/evidence/flight/2026-12-19-return/turn.mp4), look for two streams meeting again above the ridge. Both flights have spectacles switched off. The [six offline clips](studies/fjord/native/evidence/flight/2026-12-19-return/README.md) pair each moving view with a fixed camera and show how the birds give way to The Great Crow.

On two screens, [measure the panorama](studio/README.md#measure-a-panorama) from the edges of the pictures. Watch the birds [cross the gap above the waterfall](studies/fjord/native/evidence/flight/2026-12-27-measured/README.md) and turn back across the snow.

On a wide screen, start with [The split](studies/fjord/native/evidence/flight/2026-12-20-span/README.md). Follow the low bird across the water while the rest climb over the inlet. Stay until [the turn before dawn](studies/fjord/native/evidence/flight/2026-12-20/dawn.mp4). At 00:18 a column of distant birds rises behind the nearer flock. [Watch from shore](studies/fjord/native/evidence/flight/2026-12-20/dawn-shore.mp4) or [follow the same evening by moonlight](studies/fjord/native/evidence/flight/2026-12-20/README.md).

Start with [The Long Return](studies/fjord/trial/screening/README.md#the-long-return). Watch the bird settle on the rock and turn to look across the inlet. After it leaves, look for the same low brow in the flock. [One and Many](studies/fjord/trial/screening/README.md#one-and-many) brings those two glances together. Press **S** in The Long Return to see the three minutes without the transformation.

Continue live from any frame or [explore twenty minutes from the landing](studies/fjord/trial/screening/README.md#twenty-minutes). At 18:42 the Witness banks through a flock of motionless birds. [The Stillness](studies/fjord/trial/screening/README.md#the-stillness) frames those 24 seconds for landscape and portrait screens. In [Full span](studies/fjord/trial/screening/README.md#full-span) watch the bird fly across both at once.

Come back at dusk for [The Awakening](studies/fjord/trial/screening/README.md#the-awakening). One eye catches the light. A moment later the whole flock looks straight at you. Open [Inside the gaze](studies/fjord/trial/screening/README.md#inside-the-gaze) and press **C** at 00:12 to see the wings that make the glint. Try the turn over the falls on two uneven screens.

To fly in at normal speed, press **9** in the [native launcher](studies/fjord/lookout/README.md#watch-the-flock-gather) and choose **Catchlight**. Watch the light pass from wing to wing. As the view opens out again, stay with the evening. The [live flight](studies/fjord/native/README.md#follow-the-light-in-the-eyes) keeps going.

[Lookout](studies/fjord/lookout/README.md) puts the same head turn side by side in Blender Cycles, Unreal 5.9 with Lumen, Godot 4.8 with Forward+ and the native flight. At the turn, follow the point of light under the brow.

[Compare the takes](studies/fjord/trial/screening/README.md), read the [Vulkan results](studies/fjord/trial/2026-12-15/README.md) and [follow-up studies](studies/fjord/trial/2026-12-16/README.md) or [repeat the measurements](studies/fjord/trial/README.md). The studies cover the cost of a second view, the timing of a wing crossing two virtual displays and graphics board power during sustained flight. Lower-power GPU, battery, physical multi-display and CrowbarOS integration checks carry into Phase III.

## Where to start

| If you want to… | Read |
| --- | --- |
| Understand what a person will experience | [Vision](VISION.md) |
| Direct the first minute or study the bird | [Art direction](ART_DIRECTION.md) |
| Explore six places and the clues they share | [Worlds](WORLDS.md) |
| Choreograph a flock into an impossible shape | [Spectacles](SPECTACLES.md) |
| See how CrowbarOS starts and stops playback | [Desktop idle session](ARCHITECTURE.md#desktop-idle-session-v1) |
| Evaluate high resolution, wide displays and power use | [Performance](PERFORMANCE.md) |
| Follow the milestones and review criteria | [Roadmap](ROADMAP.md) |

In Blue hour, watch the bill and the great wings at 18.8 seconds. As they dissolve, follow the Witness into the clear at 34.3 seconds. Stay a few minutes longer. Tell us where you would leave the camera and where the illusion breaks. A shot name, time and detail help us find the moment.

## Contributing and reuse

Read the [working agreement](AGENTS.md) before contributing. Code and documentation are [MIT licensed](LICENSE). Original art is offered under [CC BY 4.0](ASSETS.md) where rights exist. See the [production notes](art/PROVENANCE.md) for sources and credits.
