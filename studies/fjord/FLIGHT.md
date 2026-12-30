# The Fjord · A continuous study

Open **The Fjord.html** locally in a current browser with WebGL 2, WebP and gzip decompression streams. Give the still a moment to give way to the live inlet. The file contains the meshes, textures, shaders and flight data. It can play offline. There is no soundtrack.

This is an experiment in directing a shot that can continue for hours. Over the lower inlet several Cycles views overlap, each projected at its own distance. In the high country eight ranges from the same Blender scene are drawn as three-dimensional terrain. Mist covers the transition between them. Water, mist, cloud, the Moon and the flock are drawn at playback time. The near crows use articulated meshes. Small groups turn on rising air, climb out of a dive or glide across the inlet. Their silhouettes are projected below the waterline and sampled along the ripples. The outer ranks follow individually varied paths towards moving formations. The Great Crow takes its bill, head, tail and flight feathers from the same anatomical sections and vane surfaces as the Witness. The [Blender reference](README.md) uses a separate steering simulation. No pre-rendered film plays inside the scene.

## Watch

Enter at any point. The moving view opens on the current world clock. Returning after an absence takes you straight to the new weather and flight. Press **1** for a blue hour encounter. As the great wings come apart the flock descends towards the far water, leaving the Witness a patch of clear sky. The moving camera draws focus to the close bird for the turn. After the last passing bird, stay for the quieter flight. A cue changes what happens locally in time. Playback can continue indefinitely.

| Key | Action |
| --- | --- |
| H or ? | Show or dismiss the guide |
| F or double-click | Toggle fullscreen |
| Space | Hold or release time |
| C | Lock the camera or let it move |
| N | Keep only ordinary flight or allow spectacles |
| M | Slow the clock, fix the camera and suppress spectacles and close flybys |
| D | Lower the brightness |
| 0 | Rejoin the current world clock |
| 1 or 2 | Start at the blue hour encounter or The Gathering |
| 3 | Follow The Hanging River up to the lip or down to the rapids |
| 4 or 5 | Follow both eyes in the dusk flock or move in on the first glint |
| 6 | The Answer, from one crow on a rock to a face above the ridge |
| W or R | Meet the Witness on the wing or on the rock |
| Z or Q | Approach the lookout or start in profile |
| A | Fly alongside the Witness at sunset |
| B | Watch The Last Bird leave and wait for the first to return |
| K | Watch The Leviathan rise through a bank of cloud |
| O | Meet the gaze of The Awakening |
| J | Descend to the water and follow the Witness through The Cove |
| S | Follow a few crows above the treeline |
| X | Follow a small group into a low bank over the water |
| Y | Follow the flock over the headlands and into The Narrows |
| U | Climb through the clouds and cross The Divide |
| L | Follow a landing, a pause on wet stone and a departure |
| G, P or E | The Great Crow, The Passage or The Eclipse |
| V, T or I | The Feather, The Stillness or The Inversion |

When you see something you want to keep, press **H** and follow **Watch this moment again**. The link starts up to 30 seconds before you opened the guide. Bookmark the page to come back to that flight, weather and camera move. Time keeps advancing after the moment passes. For someone with the same build of the file, share just the part of the address beginning with `#`.

To join an undirected flight at a particular moment, append `#from=372` to the local file address. This example follows a gathering over the cape into the spruce crowns. Try `#from=11290` for a longer stretch as the light changes. The numbers are seconds on the inlet’s fictional clock. Press **0** to catch up with the world.

On the daily flight, watch for a few birds breaking away from a bank of mist. Look behind them. In *The Gathering*, a change of direction travels through 100,000 birds. The flock can divide, descend, wheel or climb. In a narrow view the leading birds turn towards the observer. Weather, nearby flights and the last opportunity to gather all affect when the next front can pass.

Use `#from=143` for an unprompted climb as rain clears. Press **2** or use `#gathering&seed=9801` to see a climb in blue light. Use `#gathering&seed=2` for a split around a pocket of clear sky. Add `&locked` to watch the same birds pass the shore. Gentle mode sends a smaller flock of 23,000 past a fixed camera and omits the near groups. Ordinary flight keeps the gathering.

In a gap between flights the camera can turn to one side of the inlet. Wind and weather help choose a view of the eastern sound, the western horn, the spruce on the cape, snow, reflected light or the Moon. One or two crows can cross the view, sometimes followed by a family and a late arrival. Some views pass without a single near bird. Try `#from=646` for the eastern shore, `#from=1652` for the western mountains or `#from=3118` for moonlight. Fixed and gentle views stay at the inlet.

For a longer watch, start at `#from=143` and leave the camera alone for half an hour. Follow the climb over the clouds, the descent to the water and the turn above the falls. Watch the same half hour with `#from=143&locked` from the main shore. Use `#from=143&natural` to keep the moving camera and leave out the transformations. The clock continues after each of these passages.

The distant flocks follow paths through a volume. The wind bends the formation and a change of wingbeat passes along its length. The renderer projects individual bodies and wings, with separate meshes for the nearby groups. The number of birds sent to the renderer is a count of paths. Terrain, overlap and the edges of the view can hide some of them. The study does not resolve collisions between every pair.

The browser computes three values per bird when its group arrives. They vary the bird’s path and timing. Computing them once with the same floating-point rounding as the [Vulkan player](../../engine/README.md) keeps tiny differences in shader arithmetic from sending a crow down a different path. The browser reuses the values for the flight and its shadow, then releases them when the group leaves. Lighting, antialiasing and the final pixels can still vary across devices.

In *The Passage*, a few unmarked crows leave the bank. Watch the heads as the birds turn. A narrow strip of sky catches the brow and the bill tips down. Each bird starts the turn at its own time. Try `#passage&seed=9801&moment=691&from=697&locked` from shore or `#from=92265` for a crossing under the Moon. The cyan feather belongs to the Witness alone.

On some visits the camera draws level with the Witness. Watch the head settle as the body banks, the fingers separate and the tail fans. A row of feathers covers the bases of the long flight feathers on each face of the wing. Narrow shafts catch the light in the turn. The bank follows the changing heading and vertical load along a path through the inlet. The camera coasts to a halt and lets the bird go. A stationary observer sees the same trajectory from the shore. Use `#alongside&seed=9801` or add `&locked` to compare.

The view sometimes drops among the spruce crowns. The trees share the branching pattern of the Blender coast. Each has tapered limbs and pairs of intersecting sprays that bend in the wind. A few birds climb through the gap before the camera rises clear of the trees. Use `#treeline&seed=9801` to start the descent or add `&locked` to stay in the clearing. Automatic playback keeps the stationary observer at the shore. A directed gentle visit to the trees omits the nearby climb.

On another visit the bird curves towards the stone and fans its tail to brake. Its toes reach out before the wings close. Each foot has three forward toes and a long rear toe. The pads and claws follow the uneven surface of the ledge and shade the stone as the bird touches down. The feet stay planted while the bird settles and draws its bill along the wing. A directed landing starts at sunset with `#landing&seed=9801`. For the continuous watch from shore add `&locked`. Once the bird has left, the same stone stays in the foreground and the Witness can return. In gentle mode a directed visit keeps the crow perched.

In *The Last Bird*, a flock slips behind the near headland. The Witness turns one eye towards the observer and leaves. Stay with the empty water. The return begins with a single speck over the cape. Use `#last&seed=9801` to follow the gaze, or add `&locked` to keep the stone in view. This can happen during ordinary flight on the moving route when there is enough daylight and a break in the weather. The length of the wait, the wind, the glance and the size and timing of the returning groups vary.

In *The Leviathan*, the flock turns broadside and a humpback takes shape under the clouds. The flukes rise as the belly comes apart in long curtains of birds. Use `#leviathan&seed=9801` for the moving view and add `&locked` for the shore. An unprompted breach needs light and cloud or mist. Hours can pass between sightings. Ordinary flight and gentle mode omit the whale.

For *The Great Crow*, start with `#great&seed=9801&moment=691&from=681`. Watch the forward edge of the flock. The bill closes and tips down. A sliver of sky opens beneath the brow and a few birds catch the light inside the dark eye. The head holds steady while the far wing rises above the ridge and the near wing sweeps low over the water. Follow the outer feathers as they unravel into separate streams.

Add `&locked` to watch from shore. A replay saved during the approach includes the lead into the turn. Use `#from=378` for an unprompted visit from the other side. Watch the mist darken at the headland before the first birds clear the trees. Try `#from=8199` to see the bill pass below the Moon. The small reflection in the eye follows the available moonlight and fades under cloud. Tall views place the flock farther out over the water for the whole crossing. A pair of equal panels shares the distance of the full view. On an uneven desk, the flock can turn over the wider panel. If that panel begins below the flight, look up the tall side. The birds take a higher line there. The distance and spacing change together so the sliver of sky under the brow stays open. The flock holds its course through the approach, turn and departure.

The wind at the crossing shapes the stroke. In light air or a following wind the near wing reaches forward and the downstroke comes later. Watch the outer birds start their turn early on a fast glide. In a gust the wing draws in, the tail opens and the bill dips a little lower. The eye stays on course. All panels follow the same wind.

Try `#from=5781` for a long glide over a high valley or `#from=36721` for a gust above the peaks. Add `&locked` to see the same flock from the inlet. On a tall screen, try `#from=181889` for a turn in golden light. To keep that framing on a wide screen, use `#from=181889&wall=0,0,2160,3840,2160,3840`.

In *The Awakening*, 38,170 paths turn through the volume of a crow’s head. Look along the bill to the first glint. As the head turns, the opposite eye catches the light. The flock looks straight at the shore for a beat. Both eyes blink and the birds peel away in streams. The head and bill share the Witness’s anatomical sections. The birds at the brow, around the eyes and along the ridges of the bill keep moving through the turn.

Use `#awakening&seed=9801` for the whole approach or add `&locked` for the same flight from shore. The turn comes about 22 seconds in. Try `#from=39017` and `#from=68679` to see it arrive from opposite sides in different weather. The automatic flight needs sunlight, a clear enough view and at least 87½ minutes since the last opportunity in suitable light. Ordinary flight and gentle mode leave out both crow formations.

Open `#from=386529.55` for a turn in the last amber light. In fourteen seconds both eyes meet yours. Look for the blink just after that, then follow a stream of birds out of the cheek. Try `#lookout&locked&moment=0&seed=9801&from=386529.55` from the rock or `#from=386529.55&natural` for ordinary flight in the same light. This visit comes from the world clock. Leave it running to see what follows.

Press **4** or open `#gaze` to follow **Both eyes**. The brow drops into place as the flock turns. Press **5** or open `#catchlight` to see the individual wingbeats in the first patch of silver. The lens pulls back for the blink. At about 26 seconds you are looking out over the same water as in the wide view.

Both keys start that same evening at normal speed. The lens follows the next turn too, whenever it happens. It leaves the weather, timing and course of the flock alone. During the approach, articulated wings gradually take the place of distant silhouettes. A bird keeps its place in the formation and casts one shadow throughout the change. **C** holds the camera at the inlet. **N** keeps the ordinary flights. **M** also slows the world. None of these three settings allows a close approach. **0** lets the camera leave the study and follow the current world again.

To start on the second glint, use `#catchlight&from=386545.65`. Compare the same instant at `#gaze&from=386545.65` and `#from=386545.65&locked`. The separate [slow-motion films](trial/screening/README.md#inside-the-gaze) give you more time to follow a single bird.

Press **6** or open `#answer` for *The Answer*. A crow lands, looks down its bill at you and leaves the rock. Let the water settle. Just over two minutes in, the flock turns and gives you the same look. The camera moves close enough to hold the crown and the point of the bill in one frame. Watch the light go out under both brows as the birds blink.

This visit starts at world second 1810528. Both gestures belong to that evening. The lens changes the view for 24 seconds around a turn and follows later turns as they arrive. Try `#answer&from=1810546.4` for the single crow or `#answer&from=1810661.15` for the flock. For a still camera with the rock in view, start at `#lookout&locked&moment=0&seed=9801&from=1810528`. Add `&natural` for the same landing without the answering face. **0** returns to the present.

In *The Cove*, low rocks come into view as the camera slips down to the water. The Witness banks through a channel, coasts on spread wings and climbs away from its reflection. Each visit has its own approach, wind and tide. A clearing after rain makes a visit more likely. Try `#cove&seed=9801` for the descent or add `&locked` for a fixed view from the rocks. A directed gentle visit keeps the low view and leaves out the close pass.

In *Crosswind*, the camera picks out a few birds against the peaks and follows them down the valley. Some stay high enough to cross the sky. Others peel off just above the water. On a calm stretch a flight feather can brush the surface. A few beads of water hang in the light and the ripples stay behind.

Try `#from=17060` to watch the Witness lead a crossing in ordinary flight. Other birds can lead too. Try `#from=3512` for a high bank at night. Use `#crosswind&seed=9801` to follow a low approach at sunset. Add `&locked` for a long lens from shore. That view stays at the water’s edge after the birds leave. Gentle mode and undirected fixed views stay at the main inlet.

In *The Narrows*, follow the first few birds upwards. As the ridge falls away beneath them, the view opens onto a wooded channel. The camera drops down between two walls of wet slate. As the Witness leans into the turn, the light, mist and wingbeats slow together. Follow the departing group back out to open water. The crossing needs a long stretch of free air between encounters. The wind, weather, height of the climb and line through the trees vary.

Try `#from=22004` to see a crossing arrive on its own, or `#narrows&seed=9801` to start one in the last light. Add `&locked` to stay on the near side of the channel and watch the birds pass. The shore remains in view indefinitely. A directed gentle visit keeps the shore and leaves out the near birds. A fixed camera in ordinary playback stays by the main inlet.

In *The Divide*, a small group climbs into cloud. Through the gaps, look for the first bit of mountain above the mist. The route can follow several flocks over the next few minutes. Some visits bring a rising column of birds or a close bank by the Witness. Others leave the cloud shadows to carry the shot. The return takes a different line through the valley. The weather and the ordinary flight continue across both changes of altitude.

Use `#from=824` for a crossing in ordinary flight, or `#from=5640` for a climb that shares the sky with The Great Crow. Use `#divide&seed=9801` to begin a climb towards the last sunlight. Add `&locked` to watch the same light from a lookout above the clouds. A group of birds can wheel up in front of the lookout and the Witness can sweep past it. The lookout stays in place after they leave. A directed gentle visit leaves out the close birds. Undirected fixed and gentle views stay at the inlet.

In *The Hanging River*, the white thread across the inlet comes into focus as two falls joined by a run of rapids. A small group can find a lift beside the cliff and circle up past the spruce crowns. On some visits the Witness banks across the spray. Watch how the fall, the wind and the wingbeats slow together, then pick up again. Lower down, birds can follow the water out of the valley.

Use `#from=1414` to see the approach in ordinary flight. Another visit may come from the other side or take the lower route. Clearing skies and rain higher in the catchment favour a visit. Try `#falls&seed=9801` for the climb and a close bank about 117 seconds in. Add `&locked` to watch from across the water. That lookout stays in place after the birds leave. A directed gentle visit omits the near birds. Undirected fixed and gentle views stay at the main inlet.

The browser’s reduced motion preference starts the gentle mode. Explicitly choosing a spectacle with a key leaves ordinary flight mode. Gentle mode takes precedence. A hidden page stops requesting frames. A still covers reconnection after a graphics context loss.

## From the ledge

Press **Z** for the opening of [Lookout](lookout/README.md). Watch the eye turn towards the inlet and the shoulder rise. The first twelve seconds follow the filmed gesture. A breath and a turn of the head carry the crow into its ordinary watch. The camera draws back, the bird pushes off at 34.6 seconds and the world keeps going. Press **Q** for the close view. A fixed camera holds its place as focus passes to the opposite shore. Gentle motion keeps the bird on the ledge.

Try `#lookout&seed=9801&moment=387022` and stay for two and a half minutes. Watch for a second silhouette in the sky and a lone bird crossing the light. Add `&natural` for the same weather without transformations. For a closer look at the brow in evening light, open `#profile&seed=9801&moment=45694`. Other starting points include sea mist at 871 and moonlight at 8308. These are directed visits. Neither key changes the daily flight.

### A return on the clock

A long rest can bring the camera closer during ordinary playback. Across a 32∶9 screen or a pair of 16∶9 screens the camera pans early, putting the outstretched wings against the break between the headlands. If the bird flies in, the feet settle before the camera draws closer. The watch determines how long the camera stays, how near it comes and whether the crow looks out or tends the folded wing. The camera gives the bird space before departure. Short stops and The Last Bird keep their own framing.

Try `#from=267` and look for the landing after seventeen seconds. Around world second 292 the brow turns towards the light. Open `#from=25409` for a different visit in moonlight. Watch the bill pass through the feathers around second 25433. Neither address requests an event. Try the same visit across two windows with `#left&from=267` and `#right&from=267`, using a [shared starting time](#a-shared-horizon).

For a fixed view from the rock use `#lookout&locked&moment=0&seed=9801&from=267` or change the last number to `25409`. This sets up the ledge before the bird arrives. The camera stays there as the world goes on. The same head turn, blink and shoulder movement are visible from both views. Without a directed ledge, locked and gentle views stay at the inlet.

## A shared horizon

A single wide window frames the whole inlet. Several windows can share one world. Add a fragment to each local file URL and use a separate visible window per panel.

- Use `#left` and `#right` for two equal 16∶9 panels. Use `#third=1`, `#third=2` and `#third=3` for three.
- For a custom layout, `#wall=x,y,w,h,W,H` gives the upper-left corner and size of a panel in a common rectangle of width W and height H. Count a bezel as a gap. For example, `#wall=0,200,3840,2160,5344,2560` and `#wall=3904,0,1440,2560,5344,2560` leave a gap of 64 units.
- To keep a close view on one panel, append `&portrait=x,y,w,h` to **every** window, using the same area in canvas units. For the two rectangles above use `&portrait=0,200,3840,2160` on both. This frames the close portrait on the landscape panel. It also gives the flock a line above the ridge in The Great Crow and the Witness space to bank in The Stillness. In The Awakening the flock turns to keep the eyes, low brow and bill together. If the wide panel starts too low, look for the face in the sky on the tall side. Each window draws its own crop. A replay link remembers both rectangles. The camera uses the whole panorama when the portrait area is missing or falls outside the canvas.
- Append `&locked`, `&natural`, `&gentle` or `&dim` to each view for matching preferences. Use `&from=372&sync=T` for ordinary playback from a shared starting point or `&encounter&seed=9801&sync=T` for a directed review. Replace T with the same Unix time in seconds for each panel. Without a shared start, a cue or replay starts when the file opens. Keyboard controls affect one window.
- `#native` disables adaptive downscaling. The graphics device limits and a drawing buffer ceiling of 26.6 million pixels still apply. The renderer does not control window placement, panel calibration or presentation timing.

For a matched view of the [native player’s paired desk](../../engine/README.md#frame-the-witness-across-displays), use `#left&from=267&portrait=0,0,3840,2160` and `#right&from=267&portrait=0,0,3840,2160` with the same `sync` time. To inspect both halves together in one window, use `#wall=0,0,7680,2160,7680,2160&portrait=0,0,3840,2160&from=267`.

The clock is fictional. Light, weather, gusts, stars and lunar phase evolve on different timescales. The sky includes a cloud layer sampled through its depth towards the Sun or Moon. As the banks open, slanting light can reach the mist below. A flock beyond the frame can cast a shadow across the inlet before a bird appears.

Rain upstream affects runoff and low fog after the sky clears. Watch for spray lifting away from the waterfall and a second stream forming beside it. Waves travelling at different angles break the light into short strokes. The movement becomes harder to pick out towards the far shore. The same moment determines all panels, even if they open separately. This study cannot lock or dismiss a desktop. It has no connection to the CrowbarOS session.

## Build

First [prepare the Blender scene](README.md#rebuild-the-scene) in a working copy with its `drafts` directory intact. Copy the repository’s [LICENSE](../../LICENSE) to the root of that copy. Keep the two additional [lunar inputs](../../worlds/fjord/inputs/lunar.json) under `inputs/` with their original names. With the virtual environment active, run the following steps from the working copy.

```sh
uv pip install -r source/river/requirements.txt
bash source/river/make.sh
```

The script renders the poster and five coast and sky views, grows the spruce crowns, builds the rocks, the four headlands of the channel, the wooded cliff beside the falls, the eight inland ranges and their shelter from the sky, processes the geometry and textures, checks the lunar inputs and writes the standalone file. Use `--cpu` for Cycles on the CPU. Baking ambient occlusion and running the optional graphics checks need EGL and OpenGL 4.3. Playback requires only the generated file and browser. To iterate on the shaders or direction after a build, run `python source/river/pack.py`. For a change to the body or wings, rerun `feathers.py`, `roost.py`, `visibility.py` and `schools.py` in `source/river` before packing. The close groups use a mesh built from the Witness’s body and bill sections, with nine outer primaries on each wing. For changes to these groups in `scouts.py`, the whale or the flock’s face alone, run `python source/river/schools.py`. For changes to the cove terrain run `python source/river/skerries.py` before packing. It uses the same rock displacement map as the Blender coast. Run `python source/river/narrows.py` for changes to the headlands or the trees on them. The planting uses the branching pattern of the Blender spruces. Run `python source/river/divide.py` for changes to the inland ranges or the elevation map used to cast mountain shadows. Run `python source/river/falls.py` for the cliff and its trees. The two curtains of falling water, the rapids and the spray are drawn at playback.

## Check the shot

The Node.js motion tests read the flight tracks, flock shapes and spruce crowns. To run them without Blender, start at the repository root with Python 3.12, Node.js and a C++20 compiler with OpenMP. The [test data script](../../worlds/fjord/source/river/test-data.sh) creates `worlds/fjord/drafts` and stops if that directory already exists.

```sh
uv venv --python 3.12 worlds/fjord/.venv
source worlds/fjord/.venv/bin/activate
uv pip install -r worlds/fjord/source/requirements.txt
bash worlds/fjord/source/river/test-data.sh
node --test worlds/fjord/source/river/*.test.mjs
```

If you already baked the study in `output/take`, run `node --test output/take/source/river/*.test.mjs` from the repository root. For the graphics checks below, return to the baked working copy. The EGL reference viewer uses Node.js for the same JavaScript clock and poses and compiles the shader bodies for desktop OpenGL.

```sh
python source/river/air_check.py
python source/river/landing_check.py
python lookout/check_river.py
python source/river/last_check.py
python source/river/cove_check.py
python source/river/narrows_check.py
python source/river/divide_check.py
python source/river/falls_check.py
python source/river/crosswind_check.py
python source/river/weather_check.py
python source/river/formation_check.py
python source/river/crossing_check.py
python source/river/great_check.py
python source/river/awakening_check.py
python source/river/gathering_check.py
python source/river/glide_check.py
python source/river/join_check.py
python source/river/wing_check.py
python source/river/scout_check.py
python source/river/extent_check.py
python source/river/panel_check.py
python source/river/test_record.py
python source/river/test_close.py
python source/river/scope.py review/moving --view encounter --moment 691 --at 0 18.8 34.3 120 600
python source/river/scope.py review/still --view encounter --moment 691 --at 0 18.8 34.3 120 600 --locked
```

The [crossing check](../../worlds/fjord/source/river/crossing_check.py) watches an ordinary bank from each of the six flight patterns pull up over the water. In both cameras it counts the birds projected into each pair of adjacent rows across a second, checks how many remain low and measures their vertical speed and acceleration. A dark line can form even when every bird stays above the water.

It also follows individual birds through The Passage and The Eclipse in landscape, portrait and triple-wide views. It samples world positions 142 ms apart, checks the fastest and 95th-percentile speeds in each visible group and measures how the density changes inside the opening and across the Moon. The near birds in The Passage must arrive and depart outside the picture.

[Follow the lower arc of The Passage](trial/2026-12-29-passage/README.md) for four seconds around the opening. In ten strips across the centre of the image, the crossing check measures the 95th and 99th percentiles of the birds’ projected rows. It checks the space between them and how far the lower contour departs from a fitted line. The same flight must keep at least 1,200 visible centres below 12 metres without a sudden change of vertical speed. The test covers both directions of rotation from shore and in flight. It measures positions before terrain occlusion.

The Divide check also [follows the high cloud](../../worlds/fjord/source/river/stratus_check.py) on the way up, from a fixed lookout and looking back at a distant bank. It takes sixteen pictures at 60 fps in each view. Look for short horizontal ripples and grain in the light below the rock. The check measures both, along with changes between frames, contrast and the drift of the larger shapes.

On the way down, watch the first trees emerge from the cloud. A stripe used to cross both banks just above the water. The [descent check](../../worlds/fjord/source/river/divide_check.py) measures how abruptly the cloud thins over five rows and how much of the inlet clears at once. It also checks that dense cloud remains overhead. The native test repeats the measurement on the light in the final sunset pictures.

The [moving-water check](../../worlds/fjord/source/river/water_check.py) runs as part of the weather check. It follows daylight, sunset, moonlight, the descent between the rocks and a low bank. Each half second has 61 poses, including the two ends. The same clock runs from shore. The test measures the brightness of 24-pixel strips along the ripples, one row at a time. At both 60 and 30 fps it compares the actual picture halfway between two frames with the average of the pair. It also checks how much detail survives and how far the light changes over half a second.

The weather check samples the wrap points of the moving textures in five skies. It measures the brightness change across the far waterline, the rate of change of ripples at two distances and the response of the waterfall to upstream rain. In both camera views it finds the first visible birds in a crossing and samples the shadow five times before they appear. It checks that the mist darkens during the approach, that the shadow clears when the flock leaves and that bird positions shift with distance on a sideways camera move.

The panel check compares independent views with crops from a single drawing of the same scene. Add `--full-size` to sample a smaller set of moments at 7680 × 2160, 11520 × 2160, 3840 × 4320 and 5344 × 2560. These include a portrait view alongside a landscape one with a gap between them. The report shows peak channel error, peak error within eight pixels of an internal edge and the largest frame mean, in eight-bit code values.

The coastal flight tests check the space between visits to a landmark, the path and speed of each small group and the position of the Moon during a long look across two or three panels. The weather check measures the light across a rain front as the camera passes a headland.

The formation check measures the space around the flock during each reveal. It follows individual birds through the breach, checks separation between the pectoral fins and tests the whale’s head against the joins on two and three panels.

The Great Crow check follows the birds through the approach, bank and dispersal in portrait, landscape and panoramic views. It measures speed, acceleration, height, the separation of the two wings in depth and the motion of the head through the downstroke. In both camera views it checks the angle of the bill, the slope of the eye, the light beneath the brow and the glint in the eye. It compares that glint on clear and overcast nights. In both directions of flight it compares the reach and drop of the near wing, the spread of the tail and the position of the eye in three wind conditions. Two fast glides on the world clock exercise the approach in a following wind.

The Awakening check follows both eyes in depth, measures the slope of the brows and checks that the nearer eye narrows and opens again. It samples light in both eyes before, during and after the blink. It measures speed, acceleration and height as the flock turns. In both crow formations it checks the position of the eyes and the bill against the edges and joins of the sample layouts.

The gathering check counts the bird centres projected inside the frame before terrain and other birds can obscure them. It compares the fixed and moving views, samples speed and acceleration in all four turns and follows six smaller formations through ordinary flight.

The wing check inspects the tapered wrists and follows both wings through the climb, the bank and The Stillness. It measures the apparent width of the outer primaries as their leading edges lift over the channel. It measures spacing along the trailing edge through the first primary and changes in shaft length across all 46 flight feathers. The outer primaries are free to separate.

The scout check compares the baked mesh with the generated geometry and inspects both eyes on the closer, more detailed bird. It follows every vertex of a scout through 2,886 poses, testing head movement, shoulder attachment, wing reach, folding and tail trim. The motion tests follow two approaches in both cameras. They also check the projected distance from the eye to the tip of the lowered bill in two 4K pictures.

Each distant bird draws inside a rectangle. For each edge the vertex shader takes the furthest projected reach of the head, tail and wings in that direction. It allows for the thickness of each stroke, the spread of the primaries above eight pixels and a little over half a pixel for the soft edge. Fitting the four sides independently saves shading empty sky when the bird banks.

The extent check draws the silhouette in the full reference square. It counts every sample that survives the fragment shader’s coverage test and fails if any lies beyond the fitted edges. It varies heading, bank, pitch, wingbeat, subpixel position, viewing angle and size, including both sides of the changes in feather detail. Run `python source/river/extent_check.py --stress` for 61,440 poses with a wider range of angles. Repeat this check when changing any stroke or wing joint. Inspect moving and still views of the dense bank and its reflection as well.

The Crosswind check follows the moving wing vertices in both directions of flight. It measures how far the feather enters the water and how closely the spray follows it. It measures changes over the water during the descent, compares frames with and without the wake and checks the position of the eye and cyan feather at panel joins in both camera views.

The Divide check follows the camera and near birds over the elevation map, measures space around the wings and bezel clearance at the bank and compares the moving and stationary views. It samples the cloud drift across texture wraps, the climb through the mist and the return to the coast after a change of terrain.

The Hanging River check follows the camera and the nearby birds past rock and trees, including the part of each approach that passes outside the frame. It checks the eye and marked feather at panel joins in both camera views. It compares the bank with an unmarked bird and samples four views of the spray at 60 frames per second, checking the motion through texture wraps and measuring high-frequency changes in brightness.

The Narrows check measures clearance from the channel banks, the crowns of the trees and the water. It checks the space around the Witness and the marked feather at the height of the turn. It samples both sides of the focus change and measures the change in detail on the distant slopes.

The cove check follows the tips of the wings and tail above the waves and rocks. It tests the eye and marked feather at panel joins during the low bank, clearance around the bird and the position of the shore as it enters and leaves the frame. It checks for jumps at the wrap points of the rain and waves.

The Last Bird check follows the profile under the jaw and measures how far the roots of throat feathers move relative to the skin as the head turns. It compares three exposures of the same eye to check that the inner eyelid sweeps back from the bill. It checks that the ledge enters outside the frame, that the eye and marked feather stay clear of panel edges and that the first returning bird appears alone. It also compares images with and without a group of birds as it enters or leaves behind the cape across three 16∶9 panels.

The [join check](../../worlds/fjord/source/river/join_check.py) follows the eye and bill on mixed and stacked pairs. It checks the centres of the birds against the visible rectangles and the profile against the baked mountain silhouette. In The Awakening it checks that one panel holds both eyes, the brow and the bill at eight points through the turn, and that both median eye positions clear the ridge.

On the world clock, the check follows The Great Crow in both directions and the Witness through the bank in The Stillness. Look for the cyan feather on the same screen as the eye and bill, even in the middle of four square panels. On two and three 32∶9 screens the check also measures clearance for the raised wing, including a panorama rendered as a single picture. The tests cover the reveal. A bird can enter or leave the view and pass through a gap at other times. Test a desk with its own positions, scales and physical bezels before drawing conclusions about that setup.

The landing check measures the distance from each claw and toe pad to the triangles of the ledge. It checks shadows under both feet, measures wing and tail clearance and follows the tip of the bill near the wing coverts. The glide check projects sampled mesh vertices in eleven layouts. It checks the clearance around the bird and the positions of the eye and marked feather at joins between equal panels. Check the full composition, both ends of the bank, foreground focus, the feather in motion and the still view. Compare the same flight at wide and tall aspect ratios. The offline checks do not measure browser speed, thermal behaviour or physical display synchronisation.

## Record a take

With FFmpeg and ffprobe on PATH and libx264 available, choose a new filename. The recorder samples the same world clock in the EGL viewer and writes a silent SDR movie. Without a view it follows the undirected schedule from the chosen moment. The number of seconds multiplied by the frame rate must give a whole number of frames.

```sh
python source/river/record.py review/bank.mp4 --view alongside --moment 1150 --seconds 24 --samples 7
python source/river/record.py review/shore.mp4 --view alongside --moment 1150 --seconds 24 --samples 7 --locked
python source/river/record.py review/landing.mp4 --view landing --moment 1275 --seconds 38 --samples 7
python source/river/record.py review/last.mp4 --view last --moment 1091 --seconds 102 --samples 7
python source/river/record.py review/great.mp4 --view great --moment 691 --seed 9801 --at -10 --seconds 40 --samples 7
python source/river/record.py review/great-shore.mp4 --view great --moment 691 --seed 9801 --at -10 --seconds 40 --samples 7 --locked
python source/river/record.py review/crossing.mp4 --width 7680 --height 2160 --moment 387 --seconds 52 --samples 7
python source/river/record.py review/crossing-shore.mp4 --width 7680 --height 2160 --moment 387 --seconds 52 --samples 7 --locked
python source/river/record.py review/moonlight.mp4 --moment 8199 --seconds 42 --samples 7
python source/river/record.py review/moonlight-shore.mp4 --moment 8199 --seconds 42 --samples 7 --locked
python source/river/record.py review/pass.mp4 --width 3840 --height 2160 --moment 5781 --seconds 48 --samples 7
python source/river/record.py review/pass-shore.mp4 --width 3840 --height 2160 --moment 5781 --seconds 48 --samples 7 --locked
python source/river/record.py review/portrait.mp4 --width 2160 --height 3840 --moment 181889 --seconds 46 --samples 7
python source/river/record.py review/portrait-shore.mp4 --width 2160 --height 3840 --moment 181889 --seconds 46 --samples 7 --locked
python source/river/record.py review/awakening.mp4 --view awakening --moment 1083 --seed 9801 --seconds 46 --samples 7
python source/river/record.py review/awakening-shore.mp4 --view awakening --moment 1083 --seed 9801 --seconds 46 --samples 7 --locked
python source/river/record.py review/answer.mp4 --view answer --moment 1810528 --seconds 160
python source/river/record.py review/answer-shore.mp4 --view lookout --moment 0 --at 1810528 --locked --seconds 160
python source/river/record.py review/eyes.mp4 --view gaze --moment 386529.55 --seed 9801 --seconds 32
python source/river/record.py review/glint.mp4 --view catchlight --moment 386529.55 --seed 9801 --seconds 32
python source/river/record.py review/dusk-shore.mp4 --moment 386529.55 --seconds 32 --locked
python source/river/record.py review/breach.mp4 --view leviathan --moment 1096 --seconds 56 --samples 7
python source/river/record.py review/cove.mp4 --view cove --moment 28940 --seconds 88 --samples 7
python source/river/record.py review/channel.mp4 --view narrows --moment 1040 --seconds 184 --samples 7
python source/river/record.py review/headlands.mp4 --view narrows --moment 1040 --seconds 184 --samples 7 --locked
python source/river/record.py review/divide.mp4 --view divide --moment 990 --seconds 342 --samples 7
python source/river/record.py review/lookout.mp4 --view divide --moment 990 --seconds 342 --samples 7 --locked
python source/river/record.py review/falls.mp4 --view falls --moment 1080 --seed 9801 --seconds 238 --samples 7
python source/river/record.py review/falls-shore.mp4 --view falls --moment 1080 --seed 9801 --seconds 238 --samples 7 --locked
python source/river/record.py review/gathering.mp4 --view gathering --moment 590 --seconds 96 --samples 7
python source/river/record.py review/gathering-shore.mp4 --view gathering --moment 590 --seconds 96 --samples 7 --locked
python source/river/record.py review/crosswind.mp4 --view crosswind --moment 1200 --seconds 122 --samples 7
python source/river/record.py review/waterline.mp4 --view crosswind --moment 1200 --seconds 122 --samples 7 --locked
python source/river/record.py review/treetops.mp4 --view treeline --moment 1186 --seconds 56 --samples 7
python source/river/record.py review/watch.mp4 --moment 143 --seconds 1800 --samples 7
python source/river/record.py review/shoreline.mp4 --moment 143 --seconds 1800 --samples 7 --locked
python source/river/record.py review/inlet.mp4 --moment 143 --seconds 1200 --samples 7 --natural
```

The default is one sample per frame at 1920 × 1080 and 60 fps. Use `--width` and `--height` to choose an even-sized frame. Extra samples integrate light over the shutter interval, centred on each frame. The default shutter angle is 168 degrees. This is an offline option. The browser displays a single instant per frame. A rendered movie cannot demonstrate the performance of the live view.

## Credits

*The Fjord · A continuous study*, Murmuration contributors, CrowbarOS. Original work under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. Code and documentation under [MIT](../../LICENSE). Geometry and landscape views adapted from [One Beat](README.md#credits), with original terrain, forest planting, crow modelling and articulation, animation, shader development and scene direction assisted by OpenAI GPT-6.3-astra in Codex. See the [concept references](../../art/PROVENANCE.md) and the [Poly Haven files](../../worlds/fjord/inputs/files.json).

*The Answer* uses the same crow, landscape and flight. Murmuration contributors shaped the second glance on the rock, the reflection in the far eye and the camera that follows the head of the flock. The credits, tools and terms above apply to the sunset study.

The Moon uses the [CGI Moon Kit](https://svs.gsfc.nasa.gov/4720/) by Ernie Wright at NASA’s Scientific Visualization Studio. The LROC WAC Color Mosaic is from Arizona State University. Lunar Orbiter Laser Altimeter elevation data are from NASA Goddard Space Flight Center. The visible hemisphere was reprojected and graded for this study. See the [data manifest](../../worlds/fjord/inputs/lunar.json) and [NASA media guidelines](https://www.nasa.gov/nasa-brand-center/images-and-media/). No endorsement is implied. The offline file includes credit, licence and asset digest information in the `credits` JSON element.
