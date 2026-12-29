# Murmuration Studio

## Run the standalone archive

The [Linux archive](#build-a-standalone-archive) includes Studio, the native player, its matching Fjord pack and all [36 illustrated openings](#explore-the-fjord). You can move the folder and play offline without a checkout, a compiler or a separate player installation.

Choose a build for your CPU and C library. Check the release’s minimum glibc version for a GNU/Linux build. You need a **Wayland** session, a **Vulkan** driver with [the player’s graphics support](../studies/fjord/native/README.md#build), **Python 3.10+**, PyGObject, **GTK 4.16+**, **libadwaita 1.6+**, the GioUnix and GdkPixbuf 2.0 introspection bindings, PNG and JPEG loaders, GNU coreutils, `awk` and `sed`. Some GdkPixbuf builds use Glycin and need `bwrap` on PATH to open a picture.

Live sound uses PipeWire and `pw-cat`. Recording an MP4 uses FFmpeg with libx264 and optionally AAC for stereo. To play the clip inside Studio, install GTK media support with an H.264 decoder and an AAC decoder for sound. Watch, stills and scene sharing work without these extras.

Put the archive and its `.sha256` file in a fresh directory. Use the actual filename in place of the example below. Compare the archive digest with a trusted release record before extracting. A checksum downloaded alongside an archive can detect damage but cannot establish who supplied it.

```sh
archive=murmuration-studio-1.0.0-x86_64-unknown-linux-gnu.tar.xz
sha256sum --check --strict "$archive.sha256" &&
  tar -xf "$archive" &&
  cd "${archive%.tar.xz}" &&
  ./check &&
  ./murmuration-studio
```

Use tar with xz support. `./check` works offline without a display. It exits silently on success. Every launch repeats the file and execute permission checks. If a check fails, extract a verified copy into an empty directory. Keep your own scenes and exports separately.

Press **Ctrl+Enter** to watch and **Esc** to return. Try `./murmuration-studio moments/after-rain.json` for [Watch from](#watch-from-a-picture). See `Read me.txt` for the offline guide. The version is in `VERSION`. The build record, native checksums, MIT licence, library notices and art manifest are in `player/`. The picture credits are in `studio/scenes/README.md`.

For an optional applications menu entry, put the folder in its permanent location first. If your graphical session includes `~/.local/bin` on PATH, run these commands from the unpacked folder. They create two links and leave existing entries alone.

```sh
apps="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$HOME/.local/bin" "$apps" &&
  ln -sT "$PWD/murmuration-studio" "$HOME/.local/bin/murmuration-studio" &&
  ln -sT "$PWD/org.crowbaros.Murmuration.Studio.desktop" "$apps/org.crowbaros.Murmuration.Studio.desktop"
```

Remove those links before moving or deleting the folder. Studio installs no desktop services and leaves idle and lock settings to the desktop.

## Run from source

In this directory, `./murmuration-studio` looks for [the native player](../studies/fjord/native/README.md) as `fjord` on PATH and uses the matching pack beside it. Use the player and [offline pack](../studies/fjord/native/README.md#offline-fjord-packs) built from this revision. Set `PLAYER` and `PACK` to their respective paths to choose them explicitly.

```sh
./murmuration-studio --player "$PLAYER" --pack "$PACK"
```

## First flight

- **Ctrl+Enter** starts the flight. Choose **Cancel** or press **Esc** in the opening dialog to stop startup. Studio hides when the player submits its first frame. **Esc** in the player returns to Studio. **F12** [brings back a picture](#keep-a-picture-while-watching). **F1** in Studio opens the [keyboard guide](#find-a-key). Sound starts off.
- Automatic light follows the inlet clock. A route or directed spectacle can supply its own light. Occasional spectacles follow the world schedule. Choose None for ordinary flight. Gentle slows time, fixes the camera and excludes spectacles. Use [Speed](#slow-the-flight) to slow down independently.
- Live flock adds 1,024, 2,048, 4,096 or 8,192 [steering birds](../studies/fjord/native/README.md#a-steering-flock) to the authored flights. Studio starts at 2,048. Try 8,192 with seed 1, Clearing weather and spectacles set to None for a dense westbound turn. The bank starts fresh on each visit. Choose **Off** to keep only the authored flights.
- **Persistent** weather continues between visits using [private checkpoints](../studies/fjord/native/README.md#persistent-weather-and-clock) in `$XDG_STATE_HOME/murmuration` (normally `~/.local/state/murmuration`). [**Cycle**](#return-after-rain) lets you choose how long you’ve been away. **Changing** follows the inlet clock. **Fair**, **Mist**, **Rain** and **Clearing** each hold a steady front. Only Persistent uses your saved weather.
- Automatic quality [follows power changes](../studies/fjord/native/README.md#follow-power) during Watch and idle previews. Unplug a laptop and the cap drops from 60 to 30 fps when a system battery starts discharging. Plug it back in and the cap returns to 60 when discharge stops. Choose **Eco** to keep a 30 fps cap or **Balanced** for 60. Each setting adapts detail to the load and keeps the flock you chose. If flight is uneven, try a smaller flock. The [4K playback trials](../studies/fjord/trial/2026-12-27-profiles/README.md) compare both caps with 1,024 and 2,048 birds on a virtual display.

## Watch from a picture

Press **Ctrl+E**, choose **Last light**, then press **Ctrl+T** or open the arrow beside **Watch** and choose **Watch from…**. The time starts at the illustration. Choose **Open paused** to find the birds at the turn. Press **C** to see the same wingbeat from shore. Tap `,` to step back one frame or `.` to move forward. Press **Space** to fly on and again to settle on a later frame. **F12** returns with a [picture](#keep-a-picture-while-watching). If you paused first, [open the time](#use-the-time-of-a-picture) beside it to start a clip when available. **Esc** returns empty-handed.

To keep a moment without starting playback, open the camera menu in **Watch from**. Choose **Render still…** (**Ctrl+S**) or **Record clip…** (**Ctrl+R**). The editor starts with the time and weather you see here. Use [Place → Middle](#place-a-moment-in-a-clip) to include the approach to a wingbeat. Close the editor to return to the same visit.

Use `<` and `>` to see the pictures between frames. On a US keyboard, hold **Shift** with comma or period. Each press moves by 1/60 of a world second. Try going back half a frame, changing cameras with **C**, then pressing **F12** to keep that instant.

Press **Backspace** to go back up to one second, as far as the start of the flight. **End** returns to the latest frame you reached. For an earlier view, return to **Watch from** and choose another time.

For a later turn, choose **Long evening** with **Spectacles → None**. Press **Ctrl+T** and enter `17:40:09`. The last two digits count frames from 00 to 29 in each world second. **↑** and **↓** change the time by one frame. You can also enter seconds or minutes and seconds, just as for a [still or clip](#save-a-still-or-a-clip). Slowing the flight changes how fast it plays after you press Space.

To [keep the turn](#share-an-opening), choose **Save scene…** here. Studio saves the selected weather and time together. You can still change either one before you choose **Open paused**.

Choose any start through **20:00**. The [live flock](../studies/fjord/native/README.md#continue-from-a-picture) steers from the opening to that point. A late start can take several minutes. You can cancel while it flies. The [timer](#set-a-timer) starts with the first picture and runs while you’re paused.

**Watch from** uses your screens, sound and comfort settings. If the scene has **Persistent** weather, this visit offers **Clearing**. Choose a different front or try [Cycle](#return-after-rain) to set the time away. The next **Watch** keeps its own weather and pause settings. Choose a named light, a date, a route or a directed spectacle to come back to the same sky.

## Find a spectacle

Choose **Ctrl+E → Long evening** with **Spectacles → Occasional**. Press **Ctrl+T**, then **Ctrl+G** or choose **Find a spectacle…**. Turn on **Include approach** and choose **The Passage**. At full speed the time changes to `0:50:29`. Choose **Open paused** and press **Space**. Watch the birds part over the water.

Use **↑** and **↓** to browse the list and **Enter** to choose. **Esc** keeps the time you were editing. The pictures are illustrations. The [player](../studies/fjord/native/README.md#find-a-spectacle) checks the first twenty world minutes of your opening without starting a flight. Your [filter](#choose-the-spectacles) applies. Try **The Great Crow** at `11:22:12` from either camera. Only the moving camera visits **The Last Bird** at `13:36:10`.

**Ctrl+G** also works inside [Save still and Record clip](#save-a-still-or-a-clip). Switch cameras there and open the list again for the new view. Choose a row to set the exact frame. **Include approach** allows up to six seconds of playback before the chosen moment, or half the clip if it’s shorter than twelve seconds. **Watch from** rounds the lead to a whole world frame. For a clip, Studio finds the earliest [start that keeps the moment on a video frame](#place-a-moment-in-a-clip) within that limit. Neither can start before the opening.

Choose a named light, a **Custom** time or a [calendar date](#choose-a-sky) at **The Fjord**. Calendar light leaves out The Eclipse. The list stays hidden for the current clock, private places, Gentle, **None**, a chosen route, directed spectacles and a filter that skips everything. If no turns fit the opening, you can still enter a time.

## Preview idle playback

Press **Ctrl+I** or open the arrow beside **Watch** and choose **Play for 15 seconds**. The first picture brightens over 1.2 seconds. Try [Long evening](#explore-the-fjord), then turn on **Fixed camera** and watch again from shore. The preview uses your current scene, screens and comfort settings. With **Persistent** weather, the visit advances the same weather as **Watch**.

Any key returns to Studio, including **F12**, which leaves no picture. To keep watching when the mouse moves, uncheck **Stop on mouse movement** in the same menu. A click, scroll or touch still ends the preview. This choice lasts for this Studio session.

The preview plays silently and returns after 15 seconds from the first picture. **Sound**, **Start paused** and the [Watch timer](#set-a-timer) keep their settings for your next flight. The preview installs nothing and leaves your desktop’s idle and lock settings alone.

## Set a timer

Open the arrow beside **Watch**, choose **Set a timer** and pick when to return to Studio. Try **20 minutes** with [Long evening](#explore-the-fjord). The button shows the length of the next visit. Choose **No timer** to keep watching until you press **Esc**.

The [timer](../studies/fjord/native/README.md#watch) counts real time from the first picture. It continues while you pause or slow the birds. **Esc** and **F12** still work. The choice stays in this Studio session and has no effect on recorded clips, shared scenes or the desktop’s lock and sleep settings.

## Find a key

Press **F1** in Studio. Use **←** and **→** to switch between **Studio**, **Flight** and **Cues**. Scroll with **↑**, **↓**, **Page Up** or **Page Down**. **Home** and **End** go to the ends of the list. **Esc** closes the guide without changing the opening.

The pictures on **Cues** show all nine spectacles. A skipped figure and its related shots stay marked until you [change the filter](#choose-the-spectacles). The letters and numbers work in the player. For example, press **W** to meet the Witness, **A** to fly alongside and **0** to return to the current world clock. **M** toggles Gentle and **N** switches between ordinary and scheduled flight. Gentle and None hide the spectacles. The sound keys require sound to be enabled at launch.

## Explore The Fjord

Press **Ctrl+E** or click the grid on the picture to [browse 36 openings](scenes/README.md). Switch between **Flights**, **Seasons**, **Weather**, **Water**, **Ridge** and **Quiet** with **Ctrl+Page Down** or **Ctrl+Page Up**. In a narrow window, the menu at the top lists the six collections. Use the arrows and **Enter** to choose a picture. **Esc** cancels. A check mark shows the current opening when you return. Press **Watch** to start at the beginning.

On **Flights**, choose **Squall** to follow the Witness through rain or **June morning** for a fixed view from the trees. On **Seasons**, start with **Winter narrows**. Follow the crow between the cliffs, then try **August crossing** over the same water. **October turn** holds the camera still as the flock pours over the headland. On **Weather**, choose [After rain](#return-after-rain) for a turn in the other direction.

Every opening has [two views of the same instant](scenes/README.md#both-cameras). Highlight a picture and press **C** to switch between **Moving** and **Shore**. The other pictures follow that camera. In Flights, Seasons and Weather, **Original** restores each picture’s own camera. Try **Seasons → Above the snow**. Follow the bend in the flock over the peaks, then look for the same birds from the water.

Try **[Water](scenes/README.md#water-and-ridge) → Crosswind** for the wingtip above its reflection. In **Ridge**, choose **The Divide** for the high cloud or **Dark water** for the low turn. Press **Enter**, then **Ctrl+T** and choose **Open paused**. Change the camera with **C** during playback. Gentle keeps the view from shore.

For six moments without spectacles, choose **[Quiet](scenes/README.md#quiet)**. Try **Treetops** at `6:15:00`. Press **C** to look across the inlet for birds you can’t see from among the spruce. **Daybreak** brings you to the last twenty seconds of the film. A late start can take a few minutes while the player retraces the flock’s flight.

In **Long evening**, leave Spectacles on **Occasional** for The Passage about a minute in and The Great Crow after eleven minutes. Choose **None** to watch the same twenty minutes without the reveals. The flight keeps going. You can also [compare all four recorded views](../studies/fjord/trial/README.md#watch-twenty-minutes-from-either-camera) or visit [the quieter stretches](../studies/fjord/trial/2026-12-27-quiet/README.md).

For [The Eclipse](../studies/fjord/native/evidence/flight/2026-12-27-inlet/README.md), choose **Custom** light, **170264** world seconds, **Changing** weather and **Occasional** spectacles. The birds close over the Moon about fifteen seconds in. Compare the same view in **June morning**, when the Moon is barely visible in daylight.

The illustration shows the original direction at the time printed below its title. Your own comfort choices still apply when you browse. With **Fixed camera** on, the gallery opens on **Shore**. Choosing another camera changes the view for this visit. In **Original**, switching from June morning to Squall leaves the camera free to follow the bird. Sound, display, quality and Start paused stay as you set them.

**Watch from**, **Save still** and **Frame** start at the illustrated time. **Record clip** starts up to six seconds earlier in the default twelve-second clip, allowing for the speed you chose. Edit the timing before saving. The pictures are illustrations of the original settings. Changes to the camera, pace, light or spectacles can change the view.

## Keep comfort settings

Set the motion, camera, spectacles and light the way you like them. Open **Scene → Comfort defaults** or press **Ctrl+,**. Check the summary and choose **Save**. The next time you open Studio, these settings apply before you open a scene. Try **Fixed camera**, **50%** speed and [softer light changes](#limit-highlights).

Studio remembers the motion and speed limits, fixed camera switch, spectacle filter, whether spectacles are off, Dim light, highlight limit and softer light choice. A directed spectacle starts as **Occasional** next time. Gentle keeps your Standard speed, camera and spectacle choices underneath its own limits. A [shared scene](#share-an-opening) can impose stricter limits for this window.

Only **Save** in this dialog updates the defaults. Change the controls and save again to replace them. **Forget saved defaults** removes the file and leaves the current window alone. If Studio can’t read the file, choose **Review** in the warning before watching. You can forget a damaged file or save fresh defaults to replace it.

The private file is `$XDG_CONFIG_HOME/murmuration/studio-comfort.json`, usually `~/.config/murmuration/studio-comfort.json`. It leaves out the scene, date, location, weather, camera framing, screens, sound and desktop settings. Sound still starts off. These defaults belong to Studio alone.

## Slow the flight

Choose **Speed…** beside **Motion**. Watch [the Witness leave the ledge at 25%](../studies/fjord/native/evidence/flight/2026-12-27-speed/README.md) or try **50%** with **Last light**. Watch individual birds on the leading edge of the turn. Use the arrow keys on the slider for a change of one percentage point. **Enter** applies the choice. **Esc** leaves it unchanged.

**Standard** keeps the camera and spectacles you chose. **Gentle** also fixes the camera, thins the flock and omits spectacles. It uses the lower of your setting and 48%. The Motion row shows the speed you’ll see. Earlier versions called these choices **Pace → Normal** and **Pace → Gentle**.

While watching, **↓** and **↑** step through 25%, 50%, 75% and your chosen limit, skipping any faster speeds. **Space** holds the picture while you change speed. These keys affect only this visit. Return to Studio and choose **100%** for full speed with Standard motion.

Illustration times and capture starts are in world seconds. At half speed the Last light turn at 19.5 seconds arrives after 39 seconds on screen. Choose **Record clip** from the gallery to put the turn six seconds into the film. Sound keeps its pitch. The [native player](../studies/fjord/native/README.md#slow-the-flight) keeps the same frame cap.

## Choose a route

Under **Inlet → Route**, try **Hanging River** to follow the Witness up the waterfall or **The Divide** to cross the pass. Choose **Profile** for a close look at the bird. **Automatic** uses the route’s light. Choose another light or **Custom** to fly at a different time. **Calendar** uses free flight.

A route can run with **Occasional** spectacles or **None**. Calling a particular spectacle replaces the route. Choosing a route in turn clears a directed spectacle. **Free flight** gives the camera back to the ordinary sequence. To find scheduled turns with **Ctrl+G**, use **Free flight**, **Occasional** and a [repeatable light](#find-a-spectacle).

## Choose the spectacles

Press **Ctrl+K** or choose **Filter…** beside **Spectacles**. Uncheck [the figures](scenes/README.md#nine-spectacles) you want to skip. You can use the arrow keys and Space. **Apply** keeps the selection. **Esc** leaves it as it was.

Try **Long evening** with **Occasional** and uncheck **The Passage**. Watch the birds turn under the Moon about a minute in. The Great Crow still arrives in its own time. The [player](../studies/fjord/native/README.md#an-ordinary-evening) also skips unchecked figures when you press a shortcut. **All** in the filter restores the full list. **None** in the Spectacles row starts an ordinary flight with your filter still in place. Press **N** while watching to switch between ordinary and scheduled flight. Gentle keeps every spectacle off.

To direct a spectacle, choose its name in the **Spectacles** row. Try **The Leviathan** at Blue hour with Fair weather. The picture shows an example. **Save still** and **Frame** start at the illustrated instant. **Record clip** offers 24 seconds for a short approach or 30 seconds around a later reveal. Calendar light follows the sky and offers only **Occasional** and **None**.

The filter stays with you when browsing. Saved scenes include it. Opening someone else's scene combines both lists of skipped spectacles. If that rules out the directed figure, Studio keeps the scene's starting light and returns to **Occasional** unless you chose **None** or Gentle.

## Choose a sky

Choose **March Moon** in the gallery or [watch both cameras](../studies/fjord/native/evidence/flight/2026-12-27-calendar/README.md). At six seconds, follow the thin line of birds climbing into the light.

Choose **Light → Calendar**, then **Date and place**. Leave the date blank or select **Now** to start at the current time. Enter a UTC date from 2000 through 2099 as `YYYY-MM-DD HH:MM`. Seconds are optional. Try **March Moon** with **Fair** weather, **Spectacles → None** and **Fixed camera**. Look above the falls. Turn off **Fixed camera** to bring the Moon closer.

**The Fjord** places the observer at a fictional inlet at 62° N, 6° W. **Private** accepts decimal degrees for another sky. North and east are positive. Studio sends the pair directly to the player, without an online lookup. Leaving Calendar clears the position. The place sets the sky and the hemisphere for **Follow date**. Weather and geography stay in The Fjord. A clear sky can show a faint Moon even by day. Read [how the sky is calculated](../studies/fjord/native/README.md#how-the-sky-is-calculated) for the limits.

Gentle starts at the same date and slows the passage of time. **Space** pauses. In the player, press **E** for the flock Eclipse under its directed light. Press **0** to return to the current sky. A shared calendar opening requires **The Fjord** and a date you type or choose explicitly. A private sky can be recorded without embedding coordinates in the file.

## Choose a season

Under **Inlet → Season**, choose **Winter**, **Spring**, **Summer** or **Autumn** with any light. Look for frost on the spruce, a stronger waterfall in spring, green on the sheltered slopes in summer and copper on the ledges in autumn. **Original** is the earlier landscape and remains the default.

For a slow change through the year, choose **Light → Calendar** and **Season → Follow date**. Leave **Date and place** on **Now** to return to the current season each visit. A southern latitude moves the seasonal cycle by half a year. Leaving Calendar resets **Follow date** to **Original**. A season you chose by name stays in place.

Choose **Winter narrows** in [Seasons](scenes/README.md#seasons). It opens on **3 February 2026 at 16:00:50 UTC** at **The Fjord**, with **Clearing** weather and **Spectacles → None**. Keep the light and switch to **Summer** to compare the same slopes and their reflection. [Compare four seasons at once](../studies/fjord/native/evidence/flight/2026-12-27-seasons/README.md#the-same-light-in-four-seasons). The [player](../studies/fjord/native/README.md#seasons-on-the-inlet) changes the snowline and runoff without rewriting your saved weather.

## Return after rain

Press **Ctrl+E**, open **Weather** and choose **After rain**. Look for the flock against the bright gap in the mountains. Open **Time away**, choose **Rain**, then **Apply**. Watch from the same spot as the cloud closes over the waterfall. Choose **Start** for the dry crossing. All three [illustrations](scenes/README.md#weather) use Last light, seed 9801 and 2,048 steering birds with spectacles off.

For your own flight, set **Weather → Cycle**. **Time away** shows twelve hours of weather for the current seed. Drag on the graph or slider. The solid line shows the strength of the rain. The dashed line follows the water left on the rocks. The numbers show the conditions at the selected minute. Some seeds stay dry enough for the guide to show cloud cover instead. Try seed **32** and compare **Clearest** and **Cloudiest**.

On the slider, use **←** or **→** for one minute and **Page Up** or **Page Down** for half an hour. **Home** goes to the start and **End** to twelve hours. **Enter** applies the choice. **Esc** leaves it unchanged. You can still pick a time if the player can’t draw up the guide.

For seed 9801, **Rain** lands at 2 h 30 min and **After rain** at 4 h. Only the weather advances before launch. Light, date and the flight itself keep their own starting points. Once the flight starts, the [weather cycle](../studies/fjord/native/README.md#return-after-rain) moves with it. The flock chooses a shore once per flight.

**Cycle** starts fresh on every visit. **Persistent** follows the weather between visits, including time away. Only Persistent uses the private checkpoint. **Save scene**, **Save still** and **Record clip** each have their own weather choice. Changing **Time away** there leaves **Watch** alone. Use **F12** while watching to keep the actual picture from a Persistent visit.

## Choose screens

Under **Playback → Display**, choose **Panorama** to extend the view across the desk or **Mirror** to repeat one complete picture. Open **Screens…** to see your display arrangement illustrated with Last light. Click a screen in the map or use the numbered checkboxes below. **Apply** keeps the selection. **Esc** cancels the edit.

- **Panorama** starts with the positions, gaps and scale set by the compositor. You can also [measure the screens](#measure-a-panorama). Only checked screens contribute to the frame.
- **Mirror** fits the whole film on every checked screen, adding black bars where needed. The [player](../studies/fjord/native/README.md#compose) takes the film size from the checked screen with the most pixels. The wider screen wins a tie.
- Uncheck a screen to leave it black. New screens stay black with a selection in effect. **Use all** includes newly connected displays. At least one connected screen must be selected.
- **Window** and **Fullscreen** ignore this selection. Returning to Panorama or Mirror restores it. The screen names stay local to this Studio session, including when you open or save a scene. The **Save still** and **Record clip** commands use the [picture size](#save-a-still-or-a-clip) you choose.

The map updates when you move, rotate or reconnect a screen. It uses the desktop layout and asks the player for each screen’s pixel size. If the sizes are unavailable the diagram is approximate. Individual choices require distinct Wayland connector names. While watching, press **Esc** from any screen to return. A black window does not lock the screen or turn off a display.

### Measure a panorama

For flat screens in one plane, choose **Panorama → Screens… → Measure…**. The map starts with estimates. Choose a screen by number or click it in the picture. Measure the width of the illuminated picture in whole millimetres. The height follows the screen’s pixel proportions. Give the position of each picture’s top left corner from the same starting point. Count the space the bird flies through behind the bezels.

For example, put a 480 mm wide landscape screen 40 mm below the top of a 200 mm wide portrait screen, with 20 mm between their lit edges.

| Screen | Width | Left | Top |
| --- | ---: | ---: | ---: |
| Landscape | 480 | 0 | 40 |
| Portrait | 200 | 500 | 0 |

Watch [the crossing from shore](../studies/fjord/native/evidence/flight/2026-12-27-measured/shore.mp4) or [follow the turn](../studies/fjord/native/evidence/flight/2026-12-27-measured/moving.mp4). The [two offline films](../studies/fjord/native/evidence/flight/2026-12-27-measured/README.md) show this layout with the gap left black.

Check the outline and the calculated height for each screen. Overlapping pictures need another measurement. Choose **Done** to see the result on the map, then **Apply**. To go back to desktop positions, use the arrow beside **Measure…** and choose **Apply**. These settings stay in this Studio session. Moving an image on the map leaves the desktop itself alone.

Measure requires two to eight named screens with reported sizes. If a checked screen is new or has changed shape, the [player](../studies/fjord/native/README.md#measure-a-flat-panorama) uses the desktop layout for the whole view. It returns to your measurements when the checked screens fit again. An unmeasured screen left black can still be selected in the list. Check the fit again after moving a screen. Curved and angled arrangements are approximate.

## Frame a fixed view

Choose **Frame…** beside **Fixed camera** or press **Ctrl+F**. Set **Picture size** for the shape you want to keep. Try Portrait with Last light. Click a detail in the picture to start at 150%. Drag the white frame to place it. For a precise adjustment, use the arrow keys on **Zoom**, **Across** and **Down**. Zoom goes up to 200%. **Reset** shows the whole inlet again. **Apply** fixes the camera and keeps that view for watching, captures and saved scenes. **Cancel** leaves the camera as it was.

To frame a single picture or film without changing Watch, press **Ctrl+F** inside [Save still or Record clip](#save-a-still-or-a-clip).

The player renders a small, silent preview at the chosen proportions, at the opening or the peak of a directed spectacle. Switching shapes draws the wider or taller coast with the same zoom and position. Cancelling that render keeps your previous preview. With Persistent weather it uses Clearing for the preview and leaves your checkpoint alone. The caption shows the weather and the time into the flight. The preview file stays in a temporary folder in your runtime directory until Studio loads the picture. The guides stay in Studio.

The frame applies once across a panorama. A wider or taller display reveals a different part of the coast, so use the preview as a guide. While watching, **C** switches between the moving camera and your fixed view. Gentle keeps the camera still. Back in Studio, turn off **Fixed camera** to follow the birds. Turn it on again to recover the frame. Opening another scene replaces it.

## Limit highlights

Choose **Limit…** beside **Dim light**. Move the slider and watch the sky between the spruce trees in the Low sun example. Try **61%** to soften the sunlight while keeping the darkest trees unchanged. [Compare three stills](../studies/fjord/native/evidence/flight/2026-12-27-highlights/README.md). The arrow resets the limit to **100%**. Choose **Apply** to use it for playback, the viewfinder, stills, clips and saved scenes. The gallery keeps its original illustrations.

Choose **The Eclipse** or **The Passage** from the menu under the picture. Switch on **Soften light changes**. The shadow falls more slowly as the birds cover the Moon. Less sunlight breaks through the corridor in The Passage. By night the glints of moonlight stay the same. Turning on this switch while looking at Low sun brings up The Passage so you can see the difference. Changing the example leaves your flight as you set it. [Compare the films from both cameras](../studies/fjord/native/evidence/flight/2026-12-28-softer/README.md).

This [lighting choice](../studies/fjord/native/README.md#soften-light-changes) also applies when the two spectacles arrive on their own. To skip them entirely, use the [spectacle filter](#choose-the-spectacles). Wings can still cross bright patches of sky.

**Dim light** lowers the whole picture. You can use all three settings independently. The [highlight limit](../studies/fjord/native/README.md#limit-highlights) applies to the colours in an SDR picture before video compression. Your monitor and the desktop still control the brightness you see.

## Mix the sound

Choose **Mix** beside **Sound**. Try **Shore** to bring the water forward or **Flight** to hear the nearest wingbeats. [Compare the two mixes](../studies/fjord/native/evidence/sound/2026-12-27-mix/README.md) as the bird glides. Change any level from 0 to 100% or choose **Original** to restore all three. **Apply** keeps the mix for this Studio session. Turn on **Sound** when you want to hear it.

While watching, **F2** mutes or resumes the mix. Press **−** to lower the volume or **+** to bring it back up. **Space** pauses both picture and sound. The next flight starts at the levels you set in Studio. Opening a scene leaves those levels and your Sound switch alone. If the [player](../studies/fjord/native/README.md#listen-from-shore) cannot play sound, the picture continues and Studio lets you know when you return.

## Keep a picture while watching

Press **F12** when you see something you want to keep. The flight ends and Studio shows the picture and its pixel size. Choose **Save As…** and a local filename ending in `.png`. If you cancel the file chooser or the write fails, you can still choose another name. **Discard** or **Esc** in the preview lets the picture go.

Click a bird to inspect the original detail there, or press **1** to start in the middle. Drag the picture or use the arrow keys to move. Hold **Shift** for larger steps. Click again or press **0** to fit the whole picture. **1:1** puts one image pixel at each pixel of the window surface. Fractional desktop scaling can soften the view. Saving always keeps the full picture.

For a precise choice, pause with **Space** first. The [player](../studies/fjord/native/README.md#keep-the-picture-on-screen) returns the last picture it submitted, which can be ahead of the screen. You can do this any time, including after a change of camera or a long visit with Persistent weather. The flight saves its usual weather checkpoint.

To frame a detail, press **Space**. Use **Page Up** to zoom in, **Page Down** to pull back and **Shift** with the arrow keys to move around. The closest view doubles the bird’s size. Tap `.` to follow the leader through a turn. Tap `,` to go back up to 30 frames. In a [replayable visit](#use-the-time-of-a-picture) these can include the second before you paused. Each step covers 1/30 of a world second at any speed, keeping your zoom and position. For the pictures in between, use `<` and `>` (**Shift** with comma and period on a US keyboard). **Home** clears the zoom without changing the time. **F12** keeps the new picture. Resuming with **Space** leaves the original camera in place.

In **Panorama**, focus the screen you want to keep. **Mirror** saves the latest shared picture without black bars. An unchecked screen ignores F12. The PNG keeps the detail and highlight limit you saw. It contains only the artwork. Studio holds the preview in a private temporary file until you save or discard it.

### Use the time of a picture

Try **After rain** and press **Watch**. When a bird starts to turn, press **Space**. The player stops on the next whole frame, up to 1/30 of a world second later. Press **Backspace** to go back up to one second. Use `,` and `.` to find the wingbeat you want. Wait for it to appear, then press **F12**. Open the time beside **1:1** to save a scene, a clip or a still.

**End** takes you back to the newest frame you reached during this pause. Try **C** to change cameras, then **Backspace** and **End** to see both ends of the turn from shore. If you step past the newest frame, the last second moves forward with you. The rewind stops at the start of the flight or the point where you last pressed **Space** to resume. [Follow a late crossing in slow motion](../studies/fjord/trial/2026-12-28-rewind/README.md) to see how much fits in one second.

For a specific frame, choose **After rain**, press **Ctrl+T**, enter `0:09:01` and choose **Open paused**. Tap `.` once, let the bird move and press **F12**. The time beside **1:1** now reads `0:09:02`. Open the time menu to use that wingbeat.

- **Save scene…** (**Ctrl+Shift+S**) keeps the opening, weather, camera, pace and [time mark](#share-an-opening) in a small JSON file.
- **Record clip…** (**Ctrl+R**) starts the clip there. Use [**Place**](#place-a-moment-in-a-clip) to include the lead-up to the turn.
- **Render still…** (**Ctrl+S**) lets you choose a different picture size or camera.

On [GTK 4.16 with libadwaita 1.6](evidence/2026-12-29-archive.md#runtime-compatibility), use the time menu if a shortcut leaves the picture unchanged.

These choices leave the original picture open. **Save As…** at the top keeps the exact PNG. A scene describes the whole flight, even if you took the picture from one panel of a panorama. Your main Studio controls stay as you left them.

In **Watch** and **Watch from**, Studio can [keep the flock](../studies/fjord/native/README.md#keep-a-shot-for-another-camera) in memory after F12. Try **Record clip…** and **First frame**. If the birds are still at the submitted instant, they can [continue from there](../studies/fjord/native/evidence/pair/2026-12-28-frames-void.md#one-approach). You can try earlier and later frames, cancel the file chooser or save a scene without losing the flock.

Choose **Play clip** and then **Save As…** to keep a recording and return to the F12 picture. The same flight is still available for another view. Recording straight to a file or closing the F12 picture releases the flock. Different weather or a step that reached the player ahead of the picture can require another flight from launch.

The time menu appears for a [replayable start](../studies/fjord/native/README.md#return-the-time-with-a-picture) through 20:00. Choose the weather and set a light, a route or a directed spectacle. Pause before taking the picture. For a zoom, use **C** to switch to a fixed, unframed view first. **Home** clears a temporary zoom. You can change cameras, dim the light, adjust speed and step in either direction while paused. Stepping from a fractional time keeps that fraction.

After an interruption the whole scene catches up by up to one world second. A longer wait acts like a pause for the rest of the gap. If you press **Space** during recovery, Studio uses the flight you see. The Watch timer keeps running. If the flock loses any steering steps, F12 keeps the picture alone.

You also get just the picture while the birds are playing, after a seek, after calling a different spectacle or after changing Gentle or Natural. The same applies to Persistent weather, the live clock and private sky positions.

## Save a still or a clip

Choose **Save still** (**Ctrl+S**) for a PNG. Choose **Record clip** (**Ctrl+R**) for 1 to 30 seconds of video. Each recording starts silent. You can [include the sound of the Fjord](#add-sound-to-one-clip). MP4 export needs FFmpeg with the libx264 encoder on PATH. The player renders only the artwork, even if another window covers the desktop.

For a close look at moving reflections, change **30 fps** to **60 fps** beside **Picture size**. Studio draws twice as many pictures in the same playback time. Recording can take longer. Each new clip editor opens at **30 fps**. The choice leaves live playback, saved scenes and the speed of the flight alone.

Choose **Picture size** in either dialog. Landscape starts at 1920 × 1080. To watch the same flock clear the trees in a taller frame, switch to Portrait (1080 × 1920). Other choices include Square (1080 × 1080), Wide (2560 × 1080), Double wide (3840 × 1080) and 4K (3840 × 2160). Each size renders its own composition. The wider views include more of the shore. A larger picture can take longer to record.

Studio keeps the last size you saved or applied in [Frame](#frame-a-fixed-view) for this session. The choice leaves live playback, F12 and shared scenes alone. A zoomed view uses the same relative position in each shape.

Pick [Cycle](#return-after-rain), Changing or a steady front. A Persistent visit offers Clearing for export. Choose a starting instant anywhere from **0:00** through **20:00**. Try **Long evening** in [Explore The Fjord](#explore-the-fjord) with **Spectacles → None**. Enter `17:40.3` to see a [bank of birds cross behind the gliding crow](../studies/fjord/trial/2026-12-27-crossings/README.md). Open **Moving** at the top of the dialog and choose **Fixed camera** to see the same instant from shore.

Press **Ctrl+F** inside the dialog, or choose **Frame fixed view…** in the camera menu. The viewfinder shows the first instant you chose, with the selected weather and picture shape. Try **Zoom 160%**, **Across 60%** and **Down 70%** at `17:40.3` to frame the birds between the spruce and the waterfall. **Apply** keeps the frame for this export. Switch to **Moving camera** and back to compare. Gentle keeps the camera fixed. Closing the dialog leaves Watch and existing scene files as they were.

Enter seconds (`1060.3`), minutes and seconds (`17:40.3`) or a timecode (`17:40:09`). All three reach the same picture. Use **↑** and **↓** or the **+** and **−** buttons to move by a tenth of a second. In a timecode they move one frame. Frames run from 00 through 29 in each **world** second, even when you slow the flight.

Hold **Shift** with **↑** or **↓** to move by half a frame. Try `0:12:00.50` for the first picture after `0:12:00` in a [60 fps film](../studies/fjord/trial/2026-12-29-inlet/README.md#watch-either-side). The first two digits after the frame count hundredths of a frame. At 37% speed the next picture after `0:12:00` is `0:12:00.37` at 30 fps, or `0:12:00.185` at 60 fps. Studio adds the final `5` when a picture falls halfway between hundredths.

The clip length measures time on screen. Ten seconds of film at 25% speed cover 2.5 world seconds.

For a repeatable opening, choose a named light, enter a date or direct a spectacle. A late start or a dense flock can take time. The birds steer from the opening to the selected instant before rendering begins.

Keep the dialog open to try another camera, picture size or time. After a preview at `17:40:09`, choose **Back**, press **↓** in the time field and preview at `17:40:08`. Try `16:40:09` to go back a minute, then return to the turn. Studio [holds the flock](../studies/fjord/native/README.md#keep-a-shot-for-another-camera) in memory at intervals during the approach. The birds can pick up from there in either direction. Changing the weather starts a fresh flight. Closing the dialog releases the flock. A private sky position always uses a fresh flight for each render.

Choose **Preview still** or **First frame** (**Ctrl+P**) to check the actual composition. Click a detail or press **1** to [inspect the original pixels](#keep-a-picture-while-watching). **Back** returns to your settings. The first viewfinder or preview holds the opening light for this dialog, even when you use the clock. Close the dialog to start over with the current light.

To keep a camera angle and come back to the turn, choose **Save scene…** (**Ctrl+Shift+S**) beside **1:1**. The [scene](#share-an-opening) holds this preview’s weather, camera and time, including a fixed crop. Open the file to see **Watch from** at that mark. Choose the same picture size to match the composition. The size and clip length stay local. Saving a scene leaves the preview open.

This option appears when the picture has a repeatable opening. Choose a named light, an explicit time or date, or a route or spectacle with its own light. With **Now**, a light taken from the computer’s clock or private coordinates, the preview keeps only the picture or clip.

**Save As…** in a picture preview saves the full PNG you just saw or records the entire clip from the chosen start. Video compression can change fine detail. You can go straight to **Save As…** from the editor.

### Add sound to one clip

In **Record a clip**, turn on **Clip sound** to use the current [Studio mix](#mix-the-sound). Or press **Ctrl+M** to choose levels just for this recording. Try **Flight** for the closest wingbeats, then choose **Use mix**. With the three sliders at zero, raise a level or choose a preset first. A wings-only recording can be quiet until a bird comes near.

Try [The Passage with Rain](../studies/fjord/native/evidence/sound/2026-12-28-passage/README.md). Start at `0:05`, set the length to eight seconds and choose **Play clip**. Press **M** to listen as the birds pass the camera. Choose **Back**, try **Shore** in **Mix…** and play it again. You can switch cameras while keeping the same flight.

To compare without recording, [open the two films](../studies/fjord/trial/README.md#listen-to-the-passage). Press **M** and **Space**. Try **5** for the wings alone, then **1** to hear them above the water and wind.

The player [generates the sound](../studies/fjord/native/README.md#record-the-sound-of-the-fjord) from the water, weather and nearby birds at the chosen speed. It never records the microphone or computer audio. A stereo clip needs FFmpeg’s AAC encoder. This choice lasts until you close the clip editor. Watch, idle playback, stills and shared scenes keep their own settings.

### Play a clip before saving

Choose **Play clip** (**Ctrl+Shift+R**) in **Record a clip**. Studio renders the full MP4 at the size you chose. The film plays once and starts muted. For a stereo recording, **M** toggles sound in the preview. Muting it leaves the saved track intact. Use the playback controls to revisit a turn. With the picture focused, press **Space** to pause or resume.

Try [placing the raised wing in the middle](#place-a-moment-in-a-clip) to see the approach and departure together. When the decoder supports seeking, choose the **181** bookmark or press **P** to pause at the chosen moment. Use the eye in the editor to inspect the original picture before compression.

While paused, use the two step buttons, **comma** or **period** to inspect the wingbeat in either direction. The counter above the picture follows the frame you’re viewing. The bookmark stays at 181. After the film ends, **comma** shows the last frame. Each step shows one recorded picture at the chosen 30 or 60 fps, including when the flock flies at a different pace.

While paused, choose the **camera** or press **Ctrl+P** to render that frame as a full-size still. In **The Last Bird**, press **P**, then **period**. The counter shows **182 / 360** and the flight time is `13:36:11`. Look at the tips of the wings at **1:1**. **Save As…** above the picture keeps a PNG. Choose **Back** to leave the picture unsaved. Both return to the same paused frame with the recording still available.

To see the same instant from the other camera, open the arrow beside the camera and choose **Still from the fixed camera** or **Still from the moving camera** (**Ctrl+Shift+P**). A fixed crop stays with the original view. **Save scene…** in the still preview uses the camera you are looking at. The film keeps its original view and paused position. Gentle offers only the fixed view.

Both stills use the film’s light, speed and picture size. For a late start with a live flock, [the player](../studies/fjord/native/README.md#keep-a-shot-for-another-camera) can keep the birds at the first frame while you inspect the film. Each new picture can start there or at a closer pose. Private sky positions still need a fresh flight from launch. You can render a still through **20:00** of flight, even when the video continues beyond it. The **At** caption gives the frame’s world time. **Save scene…** in the still preview keeps that exact time, including fractional frames in slow motion. The usual privacy rules for the light and sky still apply.

With the film focused, press **Enter** for **Save As…**. You keep exactly the MP4 you watched, even after a cancelled file chooser or a failed save. **Back** discards this copy and keeps your settings. Choosing **Play clip** again starts a new recording. **Back** leaves the flock available while you adjust the camera or the start. Closing the editor releases it unless a picture from F12 is still open.

Playback in the dialog needs GTK media support with an H.264 decoder. To hear a stereo recording, you also need an AAC decoder. If playback is unavailable, you can still save the MP4. Studio keeps the recording in private temporary storage until you save or go back.

Choose a local file ending in `.png` or `.mp4`. Follow the progress of the flight and the recording, or choose **Cancel** to keep the previous file. Studio uses a hidden temporary folder beside the destination and replaces the chosen file only after success. A crash can leave a `.fjord-still-*`, `.fjord-clip-*` or `.fjord-scene-*` folder there. Export leaves persistent weather alone.

### Place a moment in a clip

Open **Record clip…** from a [paused picture](#use-the-time-of-a-picture), a [saved time](#share-an-opening) or a film in the [review viewer](../studies/fjord/trial/README.md#watch-ten-flights). You can also press **Ctrl+G** inside **Record clip** and [choose a spectacle](#find-a-spectacle). The **Moment** row shows where that instant falls in the video. Counting starts at frame 1.

Try **Long evening** with a moving camera, **Occasional** spectacles and full speed. Press **Ctrl+R**, then **Ctrl+G** and choose **The Last Bird**. Leave the length at 12 seconds and the rate at 30 fps. Choose **Place → Middle**. The clip now starts at `13:30:10`. Six seconds in, on frame 181 of 360, the Witness raises its wings at `13:36:10`. **First frame** shows the bird at rest. A scene saved from this preview keeps the new start.

Click the eye beside **Place** or press **Ctrl+Shift+P** to see the chosen wingbeat. Check the caption for **Frame 181 of 360**. **Save scene…** keeps the time you see, `13:36:10`. **Save As…** records all twelve seconds, including the approach. **Back** returns to the clip settings.

Now choose **60 fps** beside **Picture size**. The same raised wing falls on **frame 361 of 720**. Choose **Play clip**, press **P** to return to the wing and step forward once. The next picture is at `13:36:10.50`.

The eye is available when the moment lands on an exact frame after the first. If you see **Between frames** or **Outside this clip**, choose a position from **Place**. For frame 1, use **Ctrl+P**.

For a shorter turn, take a paused picture at `0:19:15`. Set **Clip length** to 1 second and choose **Place → At end**. At full speed, the clip starts at `0:18:16` at 30 fps or `0:18:15.50` at 60 fps and ends on the picture you kept. Choose **At start** to return to the original time.

The placement follows changes to clip length and frame rate. Typing or stepping the start keeps your own time instead. If the moment falls between frames or outside the clip, use **Place** to bring it back. If the requested lead would take you before launch, **Latest** shows the last position that can include the exact moment. Choose a new spectacle to follow that moment instead.

## Share an opening

Try **Last light** in the gallery or [watch both films](../studies/fjord/native/evidence/flight/2026-12-27-last-light/README.md). Choose **Last light**, **Clearing**, **2,048 birds**, seed **9801** and **Spectacles → None**. At 19.5 seconds the flock curls through the bright gap above the water. Turn on **Fixed camera** to see the waterfall alongside it. **Custom** lets you enter a starting time in world seconds.

Choose **Scene → Save scene** (**Ctrl+Shift+S**) to keep the opening as a small JSON file. Pick [Cycle](#return-after-rain), Changing or a steady front. Cycle includes the seed and the chosen number of minutes away. For replay, choose a starting light or let a route or directed spectacle supply it. The file contains the flight settings, including any season you chose, and the [native player's content identifiers](../studies/fjord/native/README.md#share-a-flight). It leaves out your weather history, sound, quality and display settings. Share the matching player and pack version with the person opening the file.

Choose **Scene → Open scene** (**Ctrl+O**), drop one local JSON file onto Studio or start `murmuration-studio "March Moon.json"` to check the file and load the controls. When the settings match a gallery scene, its picture and timing return even if you renamed the file. Opening the file leaves playback stopped.

To share a particular wingbeat, choose **After rain**, press **Ctrl+T** and enter `0:09:01`. Choose **Save scene…** or press **Ctrl+Shift+S** inside **Watch from**. The [time mark](../studies/fjord/native/README.md#share-a-time-in-the-flight) travels with the weather and time away in this dialog. With Automatic light, Studio asks for a light if the flight would use your clock. A calendar scene needs a chosen date and **The Fjord** as its place. Private coordinates stay local.

A marked file opens **Watch from** at the saved time. Try **Open paused**, **Ctrl+S** for a still or **Ctrl+R** for a clip. If you change the time or weather here, the editor uses your new choices. **Esc** returns to the main window. **Ctrl+T** brings the original mark back until you change the opening or time away. Ordinary **Watch** and the idle preview start at launch. To save just the opening, choose **Scene → Save scene** in the main window.

If you have the [matching films](../studies/fjord/trial/README.md#find-a-saved-picture-in-the-films), run `./Review --scene "My turn.json"` from the kit to see the recorded frame. With After rain included, try `./Review --scene Studio/moments/after-rain.json`. Press **Ctrl+T** to bring the frame back to Studio.

To work from a frame in a recording, give the launcher the matching scene and the time since that scene began. In a [review copy](#make-a-local-review-copy), try the turn above the water in Last light.

```sh
./Studio scenes/last-light.json --still-at 0:19:15
./Studio scenes/last-light.json --clip-at 0:15
./Studio scenes/last-light.json --watch-at 0:19:15
```

The first command opens **Save a still** at 19.5 seconds. The second opens **Record a clip** for twelve seconds starting at 15 seconds. The third opens [Watch from](#watch-from-a-picture) at the turn and waits for **Open paused**. All three accept [the same times](#save-a-still-or-a-clip) through 20:00. An explicit time takes precedence over a saved mark for that editor. Use the original world time when working from a slowed or edited film. No picture is rendered until you ask. Close the dialog to return to the scene’s usual timing.

Your current Gentle, Fixed camera, Dim light, Soften light changes and spectacle exclusions stay in effect if they are more restrictive. Studio keeps the lower speed and highlight limits. Adjust these settings before watching if you want the original direction. Live playback can drop steering steps under load. Use a recording to share the rendered motion exactly.

## Build a standalone archive

From this directory, use Python 3.11+ with lzma support and the [native staging prerequisites](../studies/fjord/native/README.md#stage-a-tested-pair), including the matching Rust toolchain, its documentation and the offline Cargo cache. Set `RECORD` to an independently trusted native build record, `PLAYER` and `PACK` to the tested files, and `RUN` to a private working directory outside Git. Choose the release version. Both output directories below must be new.

```sh
version=1.0.0
python3 -B bundle.py --release "$version" "$RECORD" "$PLAYER" "$PACK" "$RUN/first" &&
  python3 -B bundle.py --release "$version" "$RECORD" "$PLAYER" "$PACK" "$RUN/second" &&
  cmp "$RUN/first/"*.tar.xz "$RUN/second/"*.tar.xz &&
  (cd "$RUN/first" && sha256sum --check --strict *.tar.xz.sha256)
```

[The builder](bundle.py) runs the same pair, capability, illustration and scene replay checks as a [review copy](#make-a-local-review-copy). It packages the checked files under one versioned directory with `murmuration-studio`, `check`, the [desktop entry](org.crowbaros.Murmuration.Studio.desktop) and an offline guide. It names the archive for the version and the staged player’s Rust target. Ustar entries are sorted with fixed modes, zero timestamps and numeric owner and group zero. Compression uses xz preset 6. For byte comparisons, keep the source, version, build record, player, pack, notices, Python and liblzma versions the same.

Before distribution, [check asset and dependency rights](../ASSETS.md). Review the record and binary for private build paths. Record the Studio revision, target, minimum C library version and archive SHA-256 with the release. Keep the archive and sidecar outside Git. Flatpak, distribution packages and CrowbarOS Base installation decisions belong to the **2. Foundation & Polish** milestone.

### Check an unpacked archive

Run `python3 -B -m unittest test_bundle` here for headless tests with a substitute player. They cover the release layout, reproducibility, relocation, a linked launcher, damaged files, an incompatible pair and failed builds. To repeat the [private Wayland check](evidence/2026-12-29-archive.md), [verify and extract the archive](#run-the-standalone-archive) somewhere without the source tree. Use a disposable desktop with fresh user data.

1. Launch with no scene. Press **Ctrl+E** to browse the pictures, **Esc** to return and **Ctrl+Enter** to watch. Pause with **Space**, press **F12** and save the PNG.
2. Open `moments/after-rain.json` in Studio. Press **Ctrl+Shift+S** in **Watch from** to save a copy. Reopen it and choose **Open paused** at `0:09:01`.
3. Tap **.**, then **F12**. Use the `0:09:02` menu beside **1:1** to save this scene, render a still and record a clip. Choose **Preview still** or **First frame**, then **Save As…** in each preview. Decode the saved MP4 with FFmpeg and check the picture size, rate and duration.
4. Run `./check` again. For a second check on the saved time, use `./player/fjord still --replay "$SCENE" --at-mark --size 1920x1080 --output "$PNG"` with the new scene and a fresh destination. Compare with the Studio still at the same size.

## Make a local review copy

Build the player and Studio together for the [weather](#return-after-rain) and [spectacle](#find-a-spectacle) guides. The earlier [standalone build](../studies/fjord/native/evidence/pair/2026-12-28-light.json) supports holding a flock and softening changes in light. See the [comparison with the Void build](../studies/fjord/native/evidence/pair/2026-12-28-light-void.md) for the gallery, playback and camera checks. The [earlier capture study](../studies/fjord/native/evidence/pair/2026-12-27-clock-void.md) gives the launch and timing for the turn at 17:40.3.

Use [bundle.py](bundle.py) on a Linux build host with Python 3.11+ and the [native staging tools](../studies/fjord/native/README.md#stage-a-tested-pair). Choose a new, private directory outside Git. Set `RECORD` to the trusted build record for this player and pack. Use a record from a source you trust independently of the two files. The bundler checks the [player’s options](../studies/fjord/native/README.md#stage-a-tested-pair) for [idle preview](#preview-idle-playback), power changes, captures through 20:00, stills and clips with `--hold-shot`, `--soft-light`, `--forecast`, `--weather-minute`, `--spectacle-times`, paused starts with `--from-launch`, steps of 1/30 and 1/60 of a world second, a second of history, **Backspace** and **End** during a pause, 30 and 60 fps clips, scene marks to 1/200 of a frame and keeping a paused flight after F12. It then asks the player to replay each included scene.

```sh
python3 -B bundle.py "$RECORD" "$PLAYER" "$PACK" "$RUN/The Fjord"
cd "$RUN/The Fjord"
./Studio scenes/march-moon.json
```

Try `./Studio scenes/divide.json` to open the cloud crossing at `1:37:00`. Use `./Studio scenes/divide-shore.json` to watch from shore. All twelve [Water and Ridge](scenes/README.md#water-and-ridge) flights have both files. Opening a marked file offers **Watch from** immediately. For a clip that starts before the mark, use [Place → Middle](#place-a-moment-in-a-clip).

Try `./Studio moments/after-rain.json` to open the clearing at `0:09:01`. The other marked files in `moments/` are `last-light.json` at `0:19:15`, `still.json` at `0:08:03` during The Stillness and `long-evening.json` at `17:40:09` with spectacles off. The unmarked originals are in `scenes/`.

For [nine spectacles in ordinary flight](../studies/fjord/native/evidence/flight/2026-12-28-guide/README.md#nine-turns-in-ordinary-flight), try `./Studio guide/moving/last-bird.json`. Choose **Open paused** at `13:36:10` and step through the takeoff. Try `./Studio guide/shore/eclipse.json` for a short approach from shore. The builder asks the included player for the times. There are nine files in `guide/moving` and eight in `guide/shore`. Only the moving camera visits the rock.

The folder holds Studio, the checked native pair with notices, 83 replayable scenes with their pictures and credits, four extra marked scenes and seventeen guide files. The 83 scenes cover 36 openings in both cameras, nine spectacles and two softer lighting examples. Move the whole folder to keep them together. The launcher checks every included file with GNU `sha256sum` before starting Studio. This detects accidental changes. Keep personal exports in a separate folder.

The [live comparison](../studies/fjord/native/evidence/pair/2026-12-29-return.md) follows 78 illustrated moments from seven programmes into Studio and back. Try `./Studio scenes/snowline-shore.json` to find the birds above the trees at `9:15:00`.

Playback still needs the host libraries and driver listed above. The folder is for local review. A [CrowbarOS release](../ARCHITECTURE.md#desktop-idle-session-v1) has separate build and distribution checks.

## Checks

Run `python3 -B -m unittest` here for scene, picture, argument and quality tests. Run `python3 -B check_wayland.py` with Sway, swaymsg, wtype and working GLES for a private GTK check with a silent substitute player. This checks screen choices through rotation and hotplug, each illustrated opening, arrow keys and filters, camera movement, cancelled and failed previews, retries after a failed F12 save, sound presets, missing audio service, window return and file handling. With grim available it also checks that a one-pixel checkerboard survives the 1:1 view at 200% scale.

To include the native Vulkan player, set `PLAYER` and `PACK` as above and run the following command with grim, FFmpeg, libx264, AAC and ffprobe available.

- **Playback.** Mirror the flight on a private Wayland desktop with one screen black and dismiss it from that screen. Compare an F12 picture with the focused panel at fractional scale. Check panoramic playback with a private sound sink, Escape and a weather checkpoint. In the idle preview F12 must return silently without a picture or a change to the next Watch.
- **Picture menu.** Step back once after changing the weather, framing, light and speed. Save the scene, open it at its mark and compare the returned PNG with both export previews. Save the scene again from each preview. Check that the time and camera agree and that cancelling keeps the held flight. Save a one-second clip and the still, then inspect the original at 1:1. Start a moving visit and pause. Compare the returned picture with the first frame of a clip, with 2,048 steering birds and with Live flock off.
- **Find a spectacle.** Try Long evening at 37% speed in a 320 × 360 window. Check the list from both cameras, choose an approach, cancel a second choice and try an empty or interrupted report. Keep the opening intact.
- **Place a moment.** Try a three-second clip at 37% speed. The Passage lands on frame 45 at a start of `0:56.424`. Change the length, type a new start and place the moment again. Try right-to-left controls at 320 pixels. Preview frame 15 of a one-second clip at 25% speed and check that a scene keeps that frame while the clip starts earlier.
- **Watch from.** Change the time and front for one flight. Check the cursor and selection at 320 × 360. Cancel the approach to 20:00. Open After rain from shore at `0:09:01` and 37% speed. Compare the first picture and F12 with a full-size still. With `--require-clip-playback`, play a quarter-speed clip from a reframed F12 picture. Check a half-frame mark from both cameras, compare the picture with a fresh render and return to the original wingbeat. Keep the MP4 and try another export from the same flock.
- **Weather.** Switch from Cloudburst to After rain in a clip preview. Check that the first player exits, the second records the new weather and Watch keeps its original minute. Compare all 30 frames with a separate replay. Reopen the six gallery visits while keeping a private checkpoint untouched.
- **Stills.** Use **Ctrl+S** and type `0` and `19.5` for **Last light**. Compare each saved 1080p PNG with continuous flight from both cameras, with 2,048 steering birds and with Live flock off. Only the file chooser is replaced in this comparison. Check an Eclipse still against a direct render.
- **Play clip.** Record one second from a held flight. Resize during playback, cancel a save and go Back. Check that the decoder releases its last picture. Play a stereo recording on the same held flight and pause at the chosen moment. Check that preview starts muted and saving keeps the sound. Step both ways, press the keys faster than the decoder can seek, check the first and last frames and return to the bookmark. Render two adjacent stills, check their scene times and save a PNG without closing the film. Try a cancelled save, an invalid extension and a directory, then replace an existing file. Compare all bytes with the private MP4. The substitute player also tests large text at 320 pixels, an unreadable stream, a cancelled recording and a failed encoder. Closing the dialog must release both handles. Add `--require-clip-playback` with a real player to require decoding and seeking through GTK. It also plays a two-second test film at 30 and 60 fps, with and without a stereo track and a number encoded in each picture. The test reads the paused pixels and compares them with the counter after a scrub, a step, a return to the chosen moment and the end of playback.
- **Preview and export.** Frame a clip at `7:40:16`, change its shape and switch cameras. Check that cancelling a second framing keeps the first and leaves Watch alone. Use one player through a change of shape, earlier and later frames, full preview and still export. Go back to launch and forward again. Check that cancelling the file chooser releases it. Cancel a preview on the way to 20:00. Check a portrait preview, stop a blocked encoder and decode a one-second clip. Reopen a scene and check that incompatible files leave the controls unchanged.

```sh
python3 -B check_wayland.py --player "$PLAYER" --pack "$PACK"
```

With FFmpeg on PATH, run `python3 -B check_capture.py --player "$PLAYER" --pack "$PACK"` to compare the decoded stills at launch and 19.5 seconds with the raw frames of a continuous recording, with moving and fixed cameras. It also compares frame 243 of The Stillness as the flock comes to a stop. A held flight then opens at frame 244, steps back to 241 and returns to 243. Both cameras must match every sampled frame. The same check renders the turn at all six sizes and reads back a second of video at both rates from each one. It places a held picture later in a clip, then compares all 30 or 60 frames before encoding with a fresh approach at the same times. From each finished recording, return to the first and last frames, the chosen moment and one frame earlier. Check each new PNG against the original exposure, including instants between scene marks. Open a clip directly during The Stillness, then try a different camera on the same flight. The cases include Gentle, a mark near launch and a 37% approach. It checks that the same wingbeats match at quarter and full speed with one and three exposures. It compares a framed view with the corresponding area of the full picture, checks an uneven two-panel split and follows the same birds into the frame. It also replays the turn from saved scenes, checks how the player handles failed encodes and existing files and verifies that synthetic private coordinates change the image without entering PNG or MP4 metadata or player diagnostics. This check needs Vulkan and runs without a display.

The same check records The Passage at 37% speed. It compares the three sound layers, a repeated take and a silent recording from one approach. Each stereo track must occupy the full second at 48 kHz. The pictures entering FFmpeg and the H.264 stream must match across all five takes.

Run `python3 -B check_capture.py --many-previews --player "$PLAYER" --pack "$PACK"` to change cameras through 40 consecutive previews. It checks every picture against an independent render of the same view and verifies that the held flight approaches the turn only once.

Use `python3 -B check_capture.py --from-playback --player "$PLAYER" --pack "$PACK"` for a moving **Watch** and a resumed **Watch from**. Pause, step back one second and compare both mirrors, F12, the preview and all 30 frames entering FFmpeg with an independent recording from launch. This check needs private Sway, wtype and grim.

For a longer check, run `python3 -B check_capture.py --long-evening --player "$PLAYER" --pack "$PACK"`. Two 640 × 360 flights steer through 20:00. The check compares stills at 17:40.3 and 20:00 and all 30 raw frames of two one-second clips, one at full speed and one at quarter speed starting at `7:40:16`. It skips the usual shorter checks.

Use `--from-picture` to check those two late clips after F12. The test opens each flight paused on two private 640 × 360 Sway outputs at 60 and 120 Hz. It compares both mirrors, the returned PNG, a second preview and the 30 frames entering FFmpeg with the uninterrupted flight. It also verifies that both windows close before the first export and the player steers the approach only once. Use the Wayland tools above and `tee`. Add `--step-back` to open the pictures one world second later and return by 30 presses of the comma key. Add `--rewind` to preview a frame earlier and a minute earlier, then return to the mark for the clip. Add `--long-evening` to check the direct exports against the same references.

```sh
python3 -Bu check_capture.py --from-picture --player "$PLAYER" --pack "$PACK"
```

## Artwork

See [pictures and credits](scenes/README.md#artwork-and-sources) for the title and 83 illustrations. The [latest player](../studies/fjord/native/evidence/pair/2026-12-28-shelf.json) supplied both views of Quiet and the second camera for Flights, Seasons and Weather. The [Ridge player](../studies/fjord/native/evidence/pair/2026-12-28-ridge.json) rendered the earlier set. The corresponding [Void build](../studies/fjord/native/evidence/pair/2026-12-28-ridge-void.json) reproduced those 53 scene descriptions. Both builds [matched the paired pictures](../studies/fjord/native/evidence/pair/2026-12-28-ridge-void.md#what-reached-the-screen) when opened in that edition of Studio. The [first build](../studies/fjord/native/evidence/pair/2026-12-27-spectacles.json) supplied Flights and the spectacles. The [seasonal build](../studies/fjord/native/evidence/pair/2026-12-27-seasons.json) added six openings through the year. Use the matching build for these scenes. The flight identifier can change with the shaders.

To make new pictures and matching JSON scenes, use [render_openings.py](render_openings.py) with ImageMagick 7, a matching native pair and a new folder outside Git. The script checks each scene by replaying it. Keep the full-size PNGs outside Git. Review the new pictures and their checksums together. Different drivers can produce slightly different pixels.

```sh
python3 -B render_openings.py "$PLAYER" "$PACK" "$RUN/openings"
(cd scenes && sha256sum --check --strict SHA256SUMS)
```
