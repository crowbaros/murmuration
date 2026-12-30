# The Fjord · The Long Return

16–17 December 2026 UTC · Phase II · Linux x86-64 · SDR

Watch the Witness turn on the rock. Two minutes later, look at the line of the bill above the inlet. The same expression has to survive a change from feathers to thousands of separate birds. [Compare the two faces](../screening/README.md#one-and-many), then follow the [whole flight](../screening/README.md#the-long-return) with the transformation switched off.

**Both virtual 4K outputs held full detail for all four twenty-minute visits.** With spectacles enabled they averaged 59.99 and 59.98 fps at the 60 fps cap. Across the two skies and two caps the compositor reported 431,951 presentations and no discards. Each display met the 99% interval target in every visit.

The board used 28.47 Wh above idle for The Long Return at 60 fps and 13.30 Wh at 30 fps. The lower cap is worth a visual trial for quiet playback. The two-second window around the Great Crow met the interval target at both rates. At 60 fps the [bank through the suspended flock](#at-the-seven-marks) had a longer gap as the bird left the centre.

The [first comparison](../2026-12-15/README.md) put native Rust with wgpu, Godot and Unreal 5.9 on the same Vulkan drawing path. This supplement follows the bird through a longer visit, tests what happens at a display edge and compares live flight with separately lit scenes in Unreal Engine 5.9 and Godot 4.8.

The live measurements use one GeForce RTX 4090 class GPU and virtual Wayland outputs from a private Sway session. The desktop remained in use. The timed trials ran separately, with no other study rendering or encoding at the same time. A recorded film can combine many samples across a shutter. Live flight draws one instant at a time. The [measurement method](../README.md#measure) describes the timing, power readings and builds. A panel here is a compositor output. No camera measured physical scanout or light at a bezel.

[Twenty minutes](#twenty-minutes-from-the-landing) · [Wing timing](#posing-the-wings-in-flight) · [The two faces](#one-and-many) · [Across screens](#full-span) · [Live head turn](#the-turn-in-real-time) · [Godot](#the-same-turn-in-godot) · [The Awakening](#the-awakening) · [Inside the gaze](#inside-the-gaze) · [Follow the light](#follow-the-light) · [Mixed refresh](#timing-across-displays) · [Distant wings](#drawing-the-distant-flock) · [Limits](#what-remains-open)

## From a film to an ordinary day

In [The Return](../screening/README.md#the-return), the view opens over water at world second 267. The bird lands about seventeen seconds later. Look for the glance at 292.25. Under the Moon, find the end of the preening stroke at 25,432.65. Both performances come from the clock. The fixed camera is waiting by the rock before the bird gets there. The moving camera draws close only during selected longer rests.

[The Witness](../screening/README.md#the-witness) opens on the ledge. In A Sky in Its Image, stay through takeoff. No command calls up the huge silhouette at 110.43 seconds or the lone bird at 126.25 seconds. Last Gold uses a closer lens. The First Stroke stretches two and a half seconds of flight to fifteen. These three visits have a directed opening.

| Witness study | Cameras | Seconds each | Frames | PNG checks | Max MAE |
| --- | ---: | ---: | ---: | ---: | ---: |
| The Return | 2 | 50 | 6,000 | 156 | 0.823 |
| Under the Moon | 2 | 50 | 6,000 | 156 | 0.554 |
| A Sky in Its Image | 2 | 144 | 17,280 | 92 | 1.281 |
| Last Gold | 2 | 48 | 5,760 | 42 | 0.855 |
| The First Stroke | 3 | 15 | 2,700 | 111 | 0.627 |

All [eleven native recordings](witness-films.csv) are silent SDR at 3840 × 1600 and 60 fps. The two long directed visits use one sample per frame. The First Stroke takes 360 pictures per world second with 24 samples per moving picture, 32 from shore and 64 for the detail camera. Both clock visits use eight samples per picture. The multisample films integrate a 126° shutter in linear light.

Every frame was decoded. At 768 × 320 no two adjacent pictures matched. Each PNG check compared one decoded frame at that size to a separate full-size render reduced to the same dimensions. The last column gives the largest mean absolute RGB difference for any checked frame, on a scale of 0 to 255. Visual judgement still belongs to the viewer.

The [player and pack](witness.json) matched all 55 saved pictures exactly through the gallery’s PNG commands. A [rebuild of the seven directed views](witness-rebuild.csv) reproduced all 245 sampled PNG files byte for byte. The encoded files differed. Of 25,740 decoded frames, 18,852 matched exactly. The lowest full-size frame PSNR between the two encodes was 49.99 dB.

The [four WebGL links](witness-replay.csv) for the two gestures opened in headless Chromium with SwiftShader at 864 × 360. Against the matching native instant, mean absolute RGB differences ranged from 0.352 to 0.495. At most 0.617% of pixels differed by more than 12 levels on any channel. An individual channel differed by as much as 94. The live picture represents the middle of the exposure.

### A landing near a display edge

The [framing survey](witness-framing.csv) sampled 106 long visits at eight instants each in 25 virtual framings. Each of the 21,200 poses projected 3,239 points from the head, eye and bill. The closest point left 8.383% of the selected panel’s span clear on that axis. The lower edge of the ledge reached at least 7.207% of the canvas height below the picture. The survey includes an eight-panel row and an eight-panel column. It checks the composition at rest, without measuring live rendering cost on those arrangements.

### The two arrivals on Wayland

Each [live visit](return-panels.csv) runs a minute of the approach, then the same fifty seconds as the moving film with one live sample per draw. The cap and the virtual displays are 60 Hz. The 4K view uses fixed detail. The others allow the player to adapt. All views kept full detail. The daylight visit goes down the table and the moonlit visit runs in reverse order.

Each percentage is the share of presentation intervals within 20.83 ms per output in panel order. The last three columns give the highest panel p99, longest gap and total discards across **both** visits.

| Live arrival | Day, % | Moon, % | Worst p99 ms | Longest ms | Discards |
| --- | ---: | ---: | ---: | ---: | ---: |
| 5120 × 1440 | 99.97 | 100.00 | 17.33 | 23.20 | 0 |
| 4K | 99.97 | 99.97 | 17.43 | 22.91 | 0 |
| Two 4K | 99.97 / 99.97 | 99.93 / 99.97 | 17.35 | 23.08 | 0 |
| 4K and portrait | 99.93 / 99.90 | 99.90 / 99.93 | 17.72 | 37.04 | 0 |
| Stacked 4K | 99.87 / 99.93 | 99.93 / 99.93 | 17.65 | 23.13 | 0 |
| Three 4K | 99.97 / 99.97 / 99.97 | 99.97 / 99.97 / 99.97 | 17.68 | 23.02 | 0 |
| 8K | 99.93 | 99.93 | 17.31 | 26.18 | 0 |

Across 24 output readings, 24 reached 99% within tolerance. The slowest average was 59.94 fps. [The delay record](return-delays.csv) includes client gaps and 5 presentation intervals over two budgets. In the [six two-panel visits](return-gaps.csv), both panels showed exactly the same moment for 56.03–99.03% of measured time. The widest gap between the world times of the two views was 33.35 ms.

On three 4K panels, all three showed the same moment for 98.68% of the daylight visit and 98.76% of the moonlit one. The largest difference between the earliest and latest world times was 17.34 ms. These percentages weight each set of pictures by the elapsed time for which it remained visible on every output.

Each of the 14 [board and memory samples](return-sensors.csv) includes a separate 30-second baseline before launch. The 4K and portrait pair uses scales of 1.5 and 1.25. All other outputs have unit scale. These are single visits on a virtual compositor. Physical display latency remains unmeasured.

### Windward

At world second 292.25, look under the brow. A point of sky moves across the eye as the head turns. In a wide approach the open wing meets a band of light over the water. The [Windward build](windward.json) at `33f62af` combines the revised light and framing with the same 67,491,647-byte art pack. The [earlier films](witness-films.csv) and the live measurements above belong to the earlier editions.

One player drew all [fifteen films](windward-films.csv), including [the four two-panel panoramas](windward-pairs.csv). Every 60 fps film has a fixed or moving camera. Across 49,740 decoded pictures, no adjacent pair repeated at one fifth of the original width and height. At 869 instants, a separate full-resolution render was reduced to that size and compared with the decoded frame. The highest mean absolute RGB difference was 1.281 levels out of 255. Each half of a panorama was also checked separately.

The [replay check](windward-replay.csv) reproduced all 75 marked stills byte for byte with the viewer’s PNG commands. Among 40 separately drawn halves, 40 matched the corresponding crop exactly in RGB. The largest mean absolute difference between a half and the crop was 0.00000 levels. Chromium with software WebGL opened all 115 links at a held clock. Compared with a single-sample native render at the same size, the largest mean difference was 1.018 levels. These are checks on pictures, independent of playback speed.

The [layout study](windward-compositions.csv) includes four frames from each of two visits on seven desks in both editions. The framing panel holds the eye and bill. Each panel of a joined desk was rendered separately and compared with the corresponding crop of the complete view. The lower-density portrait view uses a comparison at one eighth of its output dimensions. The largest mean error across both editions was 0.305 levels. The 28 portrait crops retain the output pixels. Each box lists left, top, right and bottom with the last two edges excluded.

The [live visits](windward-panels.csv) repeated the same 60 Hz layouts, warmup and duration in Windward, starting in moonlight and reversing the order for daylight. All views kept full detail. Percentages give the share of presentation intervals within 20.83 ms, in panel order. The last three columns cover both visits.

| Windward layout | Day, % | Moon, % | Worst p99 ms | Longest ms | Discards |
| --- | ---: | ---: | ---: | ---: | ---: |
| 5120 × 1440 | 100.00 | 100.00 | 17.59 | 19.69 | 0 |
| 4K | 100.00 | 100.00 | 17.42 | 20.61 | 0 |
| Two 4K | 99.97 / 99.97 | 99.93 / 99.93 | 17.72 | 22.99 | 0 |
| 4K and portrait | 99.87 / 99.77 | 99.93 / 99.87 | 17.83 | 37.21 | 0 |
| Stacked 4K | 99.90 / 99.90 | 99.97 / 99.97 | 17.57 | 23.14 | 0 |
| Three 4K | 99.97 / 99.97 / 99.97 | 99.97 / 99.97 / 99.97 | 18.57 | 24.05 | 0 |
| 8K | 99.93 | 99.93 | 17.22 | 26.44 | 0 |

The compositor reported 71,990 presentations. Of 24 output readings, 24 met the 99% interval goal. [Long gaps](windward-delays.csv) include 8 presentation intervals over two budgets. The [eight visits on joined displays](windward-gaps.csv) had a maximum difference of 33.37 ms between visible world times. There was one [power and memory reading](windward-sensors.csv) per visit, with a 30-second idle baseline. These single visits cannot establish an efficiency advantage for either edition.

### Two skies over one inlet

[The Long Return](../screening/README.md#the-long-return) follows the landing and departure through the first three minutes of the visit below. The Great Crow emerges from ordinary play. Open Sky suppresses transformations. Switch between the two at frame 8,174. The moving camera follows the flock. The shore camera keeps its position.

The [four offline films](long-films.csv) used the Windward player and the [shot plan](long-cut.json) at `39ed333`. They cover two adjacent 1920 × 1080 panels. All 43,200 pictures were decoded to RGB at 768 × 216. No neighbours were identical at that size. At 896 instants a fresh 3840 × 1080 render was reduced to those dimensions. The greatest mean absolute difference on either half was 1.392 levels out of 255. Each main take shares 2,400 H.264 packets with its fifty-second counterpart in Into the light. Across the other 600 pictures the timestamps match and the shutter has more samples.

Fast wing tips left a stack of faint outlines at eight samples. The [exposure test](exposure-steps.csv) held the shutter at 126° and varied the number of equally spaced samples in linear light. These totals cover the same thirteen instants with each camera at 3840 × 1080. Each count is a pixel where at least one eight-bit RGB channel differed from a 256-sample render by more than the stated amount. A 3840 × 1600 takeoff is listed separately in the file and excluded here. The dense reference measures convergence within the renderer.

| Samples per picture | Over 3 | Over 6 | Over 12 | Largest difference |
| --- | ---: | ---: | ---: | ---: |
| 8 | 164,427 | 38,832 | 5,600 | 54 |
| 32 | 4,072 | 279 | 13 | 15 |
| 64 | 221 | 2 | 0 | 7 |
| 128 | 3 | 0 | 0 | 4 |

The finished study takes 64 samples from 14 to 20 seconds and 128 from 32 to 36 seconds, with the end of each interval excluded. It uses eight elsewhere. At the chosen sample counts, none of the 26 test pictures had a pixel more than six levels away from its reference. This changes only the recording. The live renderer draws one instant per frame.

The [twenty full-size PNG commands](long-marks.csv) reproduced the marked pictures byte for byte. Forty more commands drew the selected panel at 1920 × 1080. The greatest mean RGB difference from cropping the full picture was 0.00000 levels. The [browser build](long-cut.json) at `643de88` computes the flight variations when each group arrives. All sixty browser links were opened in Chromium with software WebGL at a held clock. Compared with single-sample native views at the same size, the highest mean difference was 0.602 levels. These checks compare pictures. The live trial measures how the two surfaces reach the compositor.

#### One 4K screen

The [four 3840 × 2160 recordings](uhd-films.csv) follow the same visit. The [camera and shutter settings](uhd-cut.json) use one view without a panel boundary. All 43,200 frames were decoded at 768 × 432. No successive reductions were identical. At 896 comparison points the largest mean absolute RGB difference from a fresh render reduced to that size was 1.639 levels out of 255.

The [wing study](uhd-exposure.csv) covers eight instants in each camera. Against 256 samples per picture, 198,810 pixels differed by more than six levels in at least one channel at eight samples. With 128 samples on arrival and 128 on departure, 0 pixels crossed that threshold. The greatest difference in the selected pictures was 5 levels.

All [twenty native commands](uhd-marks.csv) reproduced their 4K PNGs byte for byte. The browser links opened at 896 × 504 with the clock held. The largest mean difference from the corresponding native view was 0.459 levels. A separate check opened both formats in each direction from frame 1,026 in both skies and both cameras. The 44 single-screen layouts include phone, desktop and wide windows. These are offline playback and framing checks.

#### The wing fold

A wing can still be moving after the feet land. In the [shutter comparison](fold-and-perch.csv) each picture has a 256-sample reference at the same time and framing. Six instants between 18 and 20 seconds cover both cameras and both formats. In these 24 pictures, 7,104 pixels differed by more than six levels at eight samples. With the chosen exposures the count fell to 0. The largest difference was 5 levels. The 4K camera also moves over fine feather edges between 20 and 32 seconds. In 24 pictures of the bird on the ledge in both 4K views, 1,711 pixels exceeded six levels at eight samples. At 32 samples one pixel did, with a difference of 8 levels.

#### Beyond the film

Five moments after the three recorded minutes open in live flight. At 15:21, the birds part around the Sun. Near 18:43 the moving camera comes close enough to follow one outstretched wing. Try the same instant in Open Sky.

The [eighty links](later-flight.csv) cover both cameras, both skies and four views of each moment. The 4K composition was checked at 896 × 504, the panorama at 1024 × 288 and each half at 512 × 288. The test opened the gallery links offline in Chromium with software WebGL, held the clock twelve seconds before the marked time and advanced it to that time. Each of the 160 pictures was compared with a native single-sample render. The highest mean RGB difference was 1.011 levels. At most 1.537% of pixels in any pair differed by more than twelve levels on any channel. This checks the destinations and their framing. The timed visits measure continuous playback.

#### The Stillness

At 18:42.52 in the visit, the Witness turns its head over its outstretched wing. Press **S** to compare that turn with Open Sky. [The Stillness](../screening/README.md#the-stillness) follows this pass for twelve seconds on either side. The portrait camera gives the primaries room above and below. Look across the valley in the landscape view for the first wing to stir.

The [eight recordings](stillness-films.csv) cover two skies and both cameras at 3840 × 2160 and 2160 × 3840. The decoder read all 11,520 frames at one fifth of each dimension. The largest mean RGB difference across 336 fresh comparisons was 1.537 levels of 255. The 126° shutter took eight samples per frame, 64 from 8 to 10 and 14 to 16 seconds and 128 from 10 to 14 seconds. Four landscape pictures at frame 720 matched the four 4K PNGs at frame 67,351 of the full visit byte for byte. All [forty marked PNGs](stillness-marks.csv) matched the native commands in the gallery. In the software WebGL comparison at 896 × 504 and 504 × 896 the highest mean difference from a native single sample was 0.679 levels.

The [motion check](stillness-poses.csv) sampled frames 600 through 840 in eight layouts, with both cameras and both skies. In the two 4K orientations the Witness had 121 different positions and joint poses from frame 691 through 811. During that interval the camera, the sky and the other articulated birds held one state. The landscape composition included 21 such neighbours and the portrait 11. The counts describe scene data, including birds near the edges. They exclude the distant flock drawn by the flight shader. In Open Sky the sky kept moving.

Twelve live launches crossed the end of the film and continued beyond 25 seconds. The [virtual display check](stillness-live.csv) covered a 1080p screen, both 4K orientations, a 5120 × 1440 view and two and three 4K screens. At the turn, the test paused the native player, saved a bookmark, switched skies and saved the second view. Across 36 panel pictures the greatest mean difference between the live surface and the matching saved composition was 0.00871 levels. These checks establish the player’s clock and composition on virtual outputs. They do not measure physical panel timing.

### Twenty minutes from the landing

Start at world second 267 and let the Witness leave. The [undirected schedule](long-return-events.csv) places The Great Crow 136.23 seconds into the visit and The Passage at 921.58 seconds. Open Sky keeps the same clock with transformations suppressed. The data files call the ordinary flight `open` and the version without spectacles `natural`. Look for a change of scale over the water even when the shape never forms.

Four live Windward runs used two 4K60 outputs, adaptive detail, a minute at idle and a minute of warmup starting at world second 207. The [presentation record](long-return.csv) gives the rate and the share of intervals within 1.25 budgets, left then right. At 30 fps the test allows 41.67 ms per interval. At 60 fps it allows 20.83 ms. The last two columns measure [agreement](long-return-joins.csv) and the widest gap in visible world times.

| Long return | Cap | fps | Within, % | p99 ms | Same, % | Peak gap, ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| The Long Return | 60 | 59.987 / 59.983 | 99.857 / 99.854 | 18.30 / 18.29 | 96.13 | 19.57 |
| Open Sky | 30 | 30.000 / 30.000 | 99.994 / 99.997 | 35.43 / 35.68 | 97.37 | 39.89 |
| The Long Return | 30 | 30.000 / 30.000 | 99.994 / 99.992 | 34.73 / 34.90 | 97.41 | 36.73 |
| Open Sky | 60 | 59.996 / 59.995 | 99.887 / 99.897 | 17.88 / 17.88 | 95.53 | 18.75 |

Across 431,951 presentations, 0 used reduced detail. The compositor discarded 0 submissions. The [step record](long-return-steps.csv) measures how far the clock advanced between successive displayed poses. There were no submission or presentation gaps over two budgets.

The [ten-second trace](long-return-trace.csv) divides each visit into 120 intervals. A separate [set of 240 stills](visit-stills.csv) places the moving camera halfway through each interval for both skies. Each 7680 × 2160 picture joins two 4K views from a single native sample. The live trials ran separately. The timestamps match the planned world clock, within the limits of startup and presentation timing. The presentation clock starts when both panels have shown a picture. Agreement counts the time that both show the same world instant. Each frame gap belongs to the interval containing its later presentation, with the first and last intervals taking any extra edge samples. The trace reports the longest gap on either panel and the number over 1.25 budgets. Board power averages the readings in each interval from the end of warmup on a separate clock. The graph therefore gives an approximate time for power changes.

| Long visit | Cap | Idle / active, W | Above idle, Wh | Peak RSS, MiB | Peak board, °C |
| --- | ---: | ---: | ---: | ---: | ---: |
| The Long Return | 60 | 23.43 / 108.84 | 28.47 | 527.8 | 57 |
| Open Sky | 30 | 22.98 / 61.01 | 12.68 | 465.2 | 57 |
| The Long Return | 30 | 22.56 / 62.47 | 13.30 | 465.5 | 58 |
| Open Sky | 60 | 22.66 / 107.64 | 28.32 | 465.3 | 56 |

The 30 fps visits used less energy above idle in both pairs. The differences in [board energy](long-return-sensors.csv) above each run’s own baseline, 60 minus 30 fps, were +15.17 Wh for The Long Return and +15.65 Wh for Open Sky. Both caps advance the world at normal speed. The lower cap samples fewer instants in a wingbeat. These four visits give one observation per condition on a single system, with display power excluded.

Choose [a ten-second interval](../screening/README.md#twenty-minutes) to inspect the view, change the sky or compare board power, time spent on different poses and the longest presentation interval. The labels in the records use `open` for The Long Return with spectacles enabled and `natural` for Open Sky.

Two stretches of quiet water and sky deserve a second look. The [world-time comparison](six-windows.csv) weights each difference by how long it was visible in six ten-second intervals. From 11:20 to 11:30, at 60 fps, the two displays showed different world times for 78.09% of The Long Return and 76.73% of Open Sky. Neither view in either run missed its 20.83 ms interval target in that stretch. The midpoint shows distant ridges above mist. The mean difference was 8.24 ms and 9.06 ms respectively. Both peaks were under 17 ms. The percentage measures time spent apart, including small differences that might be invisible.

The largest ten-second mean board readings at 60 fps came from 17:00 to 17:10. The camera looked out between the rocks, with no great formation on screen. The board averaged 257.41 W with spectacles enabled and 256.69 W in Open Sky. The comparison includes other graphics work on the desktop. The readings alone cannot identify which part of a frame cost the most.

#### At the seven marks

Does the flight hesitate as the great head comes together? The graph spans ten seconds per step. A [closer reading](pace-at-the-turn.csv) covers the second before and the second after each named moment. Each number is the longest gap between actual presentations on either output, in milliseconds. Both live views used the moving camera.

An interval belongs to the window when the later picture’s world time falls within it, including the start and excluding the end. The measurement uses the presentation timestamps in the two tracks from [the trial](../README.md#measure). Each row of the record also gives the gap that straddles the marked instant and the visit times of its two pictures. A different flock or camera can occupy that time in Open Sky.

| Time | The Long Return | 60 fps | 30 fps | Open Sky | 60 fps | 30 fps |
| --- | --- | ---: | ---: | --- | ---: | ---: |
| 00:25.25 | The glance | 17.75 | 36.41 | The glance | 17.03 | 36.29 |
| 02:16.23 | The Great Crow | 17.79 | 34.17 | Over the ridge | 18.29 | 39.49 |
| 05:41.75 | Above the mist | 18.42 | 34.94 | Above the mist | 18.09 | 37.52 |
| 08:30.48 | The Feather | 17.14 | 33.93 | The eddy | 20.79 | 33.98 |
| 12:09.92 | High country | 17.32 | 34.68 | High country | 19.31 | 37.57 |
| 15:21.58 | The Passage | 20.15 | 36.64 | Sunset | 17.82 | 34.17 |
| 18:42.52 | The Stillness | 30.97 | 35.85 | The crossing | 17.92 | 33.75 |

At 60 fps, 10 of 3,350 intervals exceeded 20.83 ms. At 30 fps, 0 of 1,680 intervals exceeded 41.67 ms. The table covers two seconds around each mark in one run per setting. It cannot isolate the effect of the birds from scheduling or other desktop work.

All ten late intervals in these windows were in The Stillness at 60 fps. The gaps straddling the bank were 16.81 and 16.80 ms. The longer 30.97 ms gap on the left ended 0.95 seconds after the mark. In the ten seconds from 18:40 the two screens showed different world times for 24.34% of the interval with the spectacle and 1.96% without it.

#### Repeating the bank

Each of three pairs revisited the bank at 18:42.52 on two virtual 4K outputs at 60 Hz. Each run had one minute of idle readings, one of flight to settle and one measured. The player started 90 seconds before the mark. Adaptive quality remained on. The second pair ran in reverse order. The player and pack match the twenty-minute trials.

| Order | Flight | Late in 2 s | Peak over 2 s (ms) | Same pose | Late in 24 s | Peak over 24 s (ms) |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | Open Sky | 0 / 240 | 18.59 | 98.70% | 6 / 2880 | 24.92 |
| 2 | The Stillness | 0 / 240 | 17.78 | 98.84% | 9 / 2874 | 29.49 |
| 3 | The Stillness | 36 / 220 | 33.56 | 68.46% | 95 / 2826 | 33.56 |
| 4 | Open Sky | 0 / 240 | 19.97 | 98.48% | 6 / 2880 | 26.31 |
| 5 | Open Sky | 0 / 240 | 17.87 | 99.00% | 4 / 2880 | 23.94 |
| 6 | The Stillness | 0 / 240 | 17.79 | 98.85% | 14 / 2873 | 29.44 |

The [windows](bank-marks.csv) centre on the mark in world time. A late interval exceeds 20.83 ms at this cap. Counts combine the two panels and use the later frame of each interval. Same pose measures the share of the two seconds between the left panel’s boundary presentations for which both panels showed the same world time. The original longer flights have order zero.

Five of the six repeats met the interval target throughout the two-second window. In the third run, 36 of 220 intervals were late and the panels showed the same pose for 68.46% of the window. A 36.99 ms client interval and 33.56 ms presentation interval on the right refer to the same frame. Both panels missed the 99% target for the measured minute in this run. All twelve panel records kept full detail and reported zero discards.

Over 24 seconds The Stillness had more late intervals than its companion in every pair. The severe stutter varied between runs. Check this passage again when testing display timing. Three pairs on a shared desktop cannot separate rendering load from other activity or establish a failure rate.

[One-minute panel records](bank-panels.csv) · [Intervals longer than twice the budget](bank-delays.csv) · [Power and memory](bank-sensors.csv)

#### Posing the wings in flight

When the Witness banks through the suspended flock, the player spends much of each frame posing individual birds. A second native build avoids temporary arrays in the wing and joint calculations. It gave exactly the same values in 16,000 pose checks and for 37,793 individual birds across 14,330 scenes. All [72 pairs of stills](wings-stills.csv) matched byte for byte in eight framing configurations on six canvas layouts, including portrait, staggered displays and 8K. Some framings share the same picture.

The two builds drew the same frames on two adjoining 4K views at full detail with four samples. Each [uncapped run](wings-bench.csv) warmed for 120 frames, then drew 720 frames at steps of 1/60 s. Each flight has six pairs in alternating order. Times are medians of run medians, original → revised. Each percentage is the median of the six within-pair changes. The last column counts frames out of 4,320 for each build.

| Flight | Planning (ms) | Paired change | Frame work (ms) | Paired change in work | Frames over 16.67 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| The Stillness | 8.19 → 5.21 | −38.9% | 14.88 → 10.75 | −30.0% | 1,316 → 276 |
| Crossing | 8.44 → 5.16 | −37.4% | 15.43 → 11.13 | −25.7% | 1,395 → 519 |
| The Awakening | 0.85 → 0.89 | +0.3% | 5.63 → 5.67 | +1.2% | 0 → 0 |
| Ordinary dusk | 1.13 → 1.20 | +0.8% | 4.55 → 4.50 | −2.3% | 1 → 1 |

Planning includes choreography and the draw plan. Frame work also includes submission and waiting for GPU timing. The two busy flights took less time in every full pair. In the middle 2.4 seconds of the bank, one pair took longer overall. The 99th percentiles varied, as did GPU time. The two dusk controls showed little consistent change. These offscreen measurements leave display pacing and power to separate tests.

The [builds and run hashes](wings-builds.json) identify the original source, the replacement flight module and the exact centre time for each window. To repeat a run, use the native `bench` command with the listed panels, `--warmup 120 --frames 720 --fps 60 --uncapped` and `--moment` six seconds before the centre. Use `--natural` for ordinary dusk alone.

#### Wing timing on two screens

The player presented the same two flights on a pair of virtual 3840 × 2160 outputs at 60 Hz. Each flight had four paired runs with the starting order alternating. Each visit had a minute at idle, a minute of warmup and a measured minute centred on the turn. The two players used the same base and pack as the uncapped tests above. Both used adaptive detail with a 60 fps cap. 30 of 32 output traces held full detail for the entire minute. The player also used low and medium detail during run 7.

The twelve-second totals combine both outputs. An interval belongs to the window when its later frame falls within it. A late interval here exceeds 20.83 ms. Each output passes the minute if at least 99% of its presentation intervals fall within that limit. Extra watts are medians of the [mean board readings above idle](wings-sensors.csv).

| Flight | Build | Late in 12 s | Longest in 12 s | Outputs passing in 60 s | Extra W |
| --- | --- | ---: | ---: | ---: | ---: |
| The Stillness | Original | 142 / 5,666 (2.51%) | 32.89 ms | 7 / 8 | 62.91 |
| The Stillness | Revised | 628 / 5,096 (12.32%) | 154.00 ms | 6 / 8 | 62.40 |
| The wing crossing | Original | 249 / 5,601 (4.45%) | 37.05 ms | 5 / 8 | 72.56 |
| The wing crossing | Revised | 68 / 5,720 (1.19%) | 31.80 ms | 8 / 8 | 76.78 |

Run 7 accounted for 626 of the 628 late intervals in the revised bank’s first four pairs. One gap reached 154 ms. Over the whole minute, 448 presentation intervals exceeded 33.33 ms on the two outputs combined. The trace shows a slowdown and lower detail. It does not establish a cause.

The Stillness had fewer late intervals with the revised build in 3 of 4 pairs, more in 1 and the same number in 0. In the central two seconds there were 21 late intervals on the original build and 99 on the revision. The median paired change in the longest gap over twelve seconds was -9.04 ms. The median change in power above idle was -1.22 W.

The wing crossing had fewer late intervals with the revised build in 3 of 4 pairs, more in 1 and the same number in 0. In the central two seconds there were 39 late intervals on the original build and 31 on the revision. The median paired change in the longest gap over twelve seconds was -1.93 ms. The median change in power above idle was +3.67 W.

The original [full minutes](wings-panels.csv) cover 113,562 presentations and 0 discards. In the twelve seconds around each mark, the longest span with the two screens showing pictures more than 8 ms apart in world time was 807.25 ms. The [two, twelve and twenty-four second windows](wings-marks.csv) also give the gap in scene time. Over the longer window, the lowest share showing the same pose was 46.73%. These measurements use the compositor clock.

The [long intervals](wings-delays.csv) include submissions and presentations over twice the target. A single pause can appear in both. The [run hashes](wings-sources.csv) identify the four paired visits for each build and flight. To repeat them, use the native layout measurement with `--layouts pair --cap 60 --warmup 60 --seconds 60 --feedback --sensors --baseline 60` and a starting moment 90 seconds before the centre in the build record.

## One and Many

At 25.25 seconds the Witness has settled on the rock. At 2 minutes 16.23 seconds a flock holds its head at the same angle. Watch [One and Many](../screening/README.md#one-and-many) for the sliver of sky under the brow. It gives the second bird an eye.

The four [tracked views](portraits.csv) come from two instants in one visit, seen in motion and from shore. They share a single eight-second film at 60 fps. Each 1280 × 720 crop follows the head for 480 frames, even when the underlying camera is fixed. At the middle frame, the eye sits 38% across and 41% down. With the moving camera, the two bill tips sit at 67.31% and 67.38% across. From shore they sit at 61.27% and 61.36%. The crops deliberately match the eye position and scale the eye-to-tip distance. Judge the curve of the bill, the brow and the spaces between birds within that framing.

The [review and rebuild](portraits.json) had identical tracking coordinates at all 1,920 positions and identical middle posters. Their encoded film hashes differ. Both sets of [44 comparisons](portrait-checks.csv) include a fresh render of each crop and a check of the decoded recording. Each of the four views had three distinct raw RGB hashes across the review, rebuild and a third render.

A [pixel comparison](portrait-repeats.csv) of that third render with the retained review pixels found 231 differing pixels in 43 frames, out of 1,769,472,000 pixels. The largest channel difference was one level out of 255. That count applies to the third render against the review. The hashes alone cannot tell us how many pixels differed in the rebuild.

## Full span

In [Full span](../screening/README.md#full-span) watch the eye above the ridge. Switch to the view from shore during the bank and follow the long feathers below the blue one. A portrait screen beside a landscape screen can leave a corner of the panorama with no picture. A rectangle around both screens includes that empty corner.

The [eight short films](span-films.csv) compare Windward and a [second framing pass](span-edition.json) at the same instants. The paired layout uses a 1920 × 1080 landscape and an 864 × 1536 portrait. The framing pass favours one panel for the face and leaves room for the body over the combined lit area. An entire wing can cross a join.

| Subject | Earlier split or missing centres | New split or missing centres | Smallest new face margin |
| --- | ---: | ---: | ---: |
| Witness on the rock | 0 / 1,452 | 0 / 1,452 | 244.70 px |
| The Great Crow | 273 / 1,452 | 0 / 1,452 | 148.26 px |
| The Stillness | 207 / 1,452 | 0 / 1,452 | 42.06 px |

The [matched windows](span-compare.csv) use the [Windward measurements](sight-lines.csv) for the earlier views. They include 121 instants per camera in six virtual arrangements with multiple outputs. Two have the same geometry and different refresh rates. A failure means no single panel contained both centres. For the margin, every sampled point of the eye and bill had to fit. The [fifteen layouts](span-sight-lines.csv) also include single displays. On a lone portrait screen the bird can pass the outside edge near the end of the close view.

A [second check](span-summary.csv) sampled [4,000 views](span-layouts.csv) across 50 arrangements, five seeds and both cameras. All 91,647,600 formation centres and 23,595,000 sampled Witness vertices fell on the union of the lit screens. A negative margin to the selected panel is possible when a wing reaches a neighbour. These samples do not test the full outline of every distant crow or the width of a physical bezel.

All [102 panel pictures](join-bookmarks.csv) matched independent native renders of those panels at output resolution. The [17 scene comparisons](span-reference.csv) address reference and seam differences separately. The [player checks](span-screening.csv) cover all eight films at eighteen window sizes and four crops.

## Following one bird across renderers

Small differences in floating-point arithmetic could change which path a particular bird took in the browser. That could keep the outline of the flock while losing the bird someone had been following. The WebGL player computes three values for each bird when its group arrives, with the same rounding as Vulkan. The bird and its shadow use those values until the group leaves.

The [two browser builds and the camera plan](individual-builds.json) cover twelve shots at 960 × 270. For each edition and browser backend the check matched 553,535 [individual instances](individual-flight.csv) with Vulkan by group and index. It measured projected distance only for centres inside both views. One bird can count in several shots.

| Browser renderer | Earlier centres over 1 px / in both views | Revised centres over 1 px / in both views | Revised peak distance |
| --- | ---: | ---: | ---: |
| ANGLE SwiftShader | 8,835 / 457,404 | 0 / 457,411 | 0.0939072 px |
| ANGLE Vulkan | 338,347 / 455,978 | 0 / 457,411 | 0.0001144 px |

The three path values agreed for every instance in the revised check. The differences in projection show the limits of that agreement. Shading, antialiasing and video encoding have their own sources of variation.

A [separate Full span check](span-flight.csv) used 32 views at 1392 × 768 per backend. Both kept all 786,910 jointly visible centres within one pixel of Vulkan. With software rendering the same [boundary case](span-boundary.csv) appeared twice in Open Sky, once with the framing hint and once without. One centre landed either side of the top edge, 0.0111646 pixels apart. Centres visible in only one version are excluded from the distance column and counted separately.

## The turn of the head

At 1.65 seconds, look at the line of the bill. At 3.17 seconds, a thin membrane sweeps across the eye. Go to 5.65 seconds and follow the line back from the tip of the bill. The eye sits deep under the brow. Switch between the coast reflected in the eye and the whole bird on the ledge. The second blink comes a little past 8.5 seconds.

[Lookout](../../lookout/README.md#watch) gives Unreal a different test. The editor lights the bird and the inlet with software Lumen, virtual shadow maps and temporal antialiasing at full screen percentage. The Blender 5.3 reference uses GPU Cycles at 96 samples with denoising. The native version draws the living inlet with the flight shaders. They share the pose, gesture, lens and camera motion. The terrain, weather, lighting, focus and surface treatments differ. This is a visual comparison. Timings here cover different amounts of work.

The [three views](lookout.json) follow the approach, hold the whole bird and isolate the head. In 2,160 poses, projected positions for 638 selected vertices per frame agreed between the flight shader and the reference calculation within 0.0091 pixel at 3840 × 1600. This compares geometry. The light belongs to each renderer. The later native player matched the RGB pixels of all 15 marked native frames.

Nine [full-size films and nine paired files](lookout-films.csv) run for 720 frames each at 60 fps. Each pair places two 2400 × 1000 pictures in a single video frame. In the [decoded checks](lookout-sync.csv) at 960 × 400 per view, no consecutive pictures were identical. The largest frame mean absolute difference between one side and its own separate film was 0.742 on a 0–255 channel. Blink boundaries in each comparison agreed within 1 frame.

### The turn in real time

The [live test](../../lookout/README.md#test-live-presentation) follows the same twelve seconds on a private 60 Hz Wayland output. A minute of settling precedes each take. The native player runs through a lead-in at full detail. Unreal 5.9 runs the scene in the Development editor in game mode and holds the first pose. The viewport is 3840 × 1600 unless marked half, which means 1920 × 800. Unreal uses the threaded renderer except in the single-thread control. The [build record](lookout-builds.json) identifies the editor, assets, native player, scene pack and observer.

These [presentation results](lookout-live.csv) are in run order. Shown counts the compositor’s presentations of frames drawn during the shot. Dropped counts explicit discards. In time means the interval took at most 125% of the frame budget. Each blink column counts the presented poses with the membrane more than halfway across the eye.

| Live Lookout | Cap | Shown | Dropped | p99 ms | In time | Blinks | Board W | RSS MiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Native · Approach | 60 | 720 | 0 | 17.75 | 100.00% | 5 / 6 | 96.1 | 330 |
| Unreal · Approach | 60 | 720 | 0 | 17.41 | 100.00% | 6 / 5 | 281.5 | 2,647 |
| Unreal · Shore | 60 | 720 | 0 | 17.52 | 100.00% | 6 / 5 | 256.0 | 2,660 |
| Native · Shore | 60 | 720 | 0 | 17.64 | 100.00% | 6 / 5 | 86.2 | 332 |
| Native · Close | 60 | 719 | 0 | 18.89 | 99.86% | 6 / 5 | 96.4 | 330 |
| Unreal · Close | 60 | 720 | 0 | 17.46 | 100.00% | 5 / 6 | 337.7 | 2,601 |
| Unreal · Approach | 60 | 720 | 0 | 17.45 | 100.00% | 6 / 5 | 282.8 | 2,658 |
| Native · Approach | 60 | 720 | 0 | 17.63 | 100.00% | 5 / 6 | 91.8 | 331 |
| Native · Approach | 30 | 360 | 0 | 34.91 | 100.00% | 3 / 2 | 58.8 | 354 |
| Unreal · Approach | 30 | 360 | 0 | 36.31 | 100.00% | 3 / 3 | 121.6 | 2,650 |
| Unreal † · Approach · half | 60 | 720 | 0 | 17.47 | 99.86% | 5 / 6 | 98.3 | 2,611 |
| Native · Approach · half | 60 | 720 | 0 | 17.87 | 100.00% | 5 / 6 | 52.2 | 331 |
| Unreal single † · Approach | 60 | 720 | 0 | 19.22 | 99.72% | 6 / 5 | 281.6 | 2,628 |
| Native · Approach | 60 | 720 | 0 | 17.67 | 100.00% | 5 / 6 | 95.1 | 331 |
| Unreal † · Approach | 60 | 720 | 0 | 17.60 | 100.00% | 6 / 5 | 287.6 | 2,598 |
| Unreal † · Shore | 60 | 720 | 0 | 17.39 | 100.00% | 6 / 5 | 257.5 | 2,594 |
| Native · Shore | 60 | 720 | 0 | 17.69 | 100.00% | 6 / 5 | 93.5 | 332 |
| Native · Close | 60 | 720 | 0 | 17.60 | 99.86% | 5 / 6 | 103.4 | 330 |
| Unreal † · Close | 60 | 720 | 0 | 17.46 | 100.00% | 6 / 5 | 338.4 | 2,734 |
| Unreal † · Approach | 30 | 360 | 0 | 35.16 | 100.00% | 3 / 3 | 112.9 | 2,596 |
| Native · Approach | 30 | 360 | 0 | 36.00 | 100.00% | 2 / 3 | 61.1 | 355 |

† Lookout loaded the Cascade binary before starting the render thread. Unreal initialized the plugin in its usual phase. The two project modules share the same editor executable, map, assets and lighting settings. Unreal single uses the capture path with the render thread disabled.

Two additional 1920 × 800 launches of the original threaded module timed out after five minutes each, before producing any frame times. The final log entry named CascadeRuntime. A diagnostic launch found the loader waiting for the render command queue while the heartbeat thread was registering thread-local state inside the loader. Disabling Python or asynchronous loading still left a stalled launch. Changing the command pipe before graphics initialization caused two early exits. Disabling Cascade produced editor errors. Allowing the loading screen gave both complete and stalled launches. None of those diagnostic runs enters the table.

The project module with early loading completed five short checks on two sizes, including one single-thread control. All five runs presented both blinks. The [launch record](lookout-builds.json) includes those checks and the two full timeouts. The working project and the original remain separate. The evidence does not establish a general fix for other Unreal projects.

The process running a second native 30 fps approach ended on a termination signal partway through the gesture. The incomplete trace stays outside the table. The entire trial, including the baseline and warmup, ran again.

Both blinks reached the compositor in 21 of 21 takes. The timing test observes the intended pose and presentation feedback. The offline films check what the eye looks like. See the [individual presentation delays](lookout-delays.csv) for the single interval longer than two frame budgets.

The world can advance unevenly even when the compositor presents on time. In the first Unreal approach the longest step between sampled poses was 32.45 ms and the shortest was 1.14 ms. For the full-size threaded comparisons at 60 fps, a long step advances by more than 20.83 ms and a short one by less than 8.33 ms. Native had 2 long steps and 0 short ones in 5,032 intervals. Unreal had 2 long steps and 3 short ones in 5,033 intervals.

Across 3 full-size approaches per renderer at 60 fps, median board power during the action was 95.1 W for native and 282.8 W for threaded Unreal. Median increases above the corresponding baselines were 58.4 and 250.7 W. The [sensor readings](lookout-sensors.csv) use a 30-second baseline before launch and roughly one sample per second. RSS is peak resident process memory during the action. Board power includes other graphics clients. These short samples capture the cost of these two looks and their runtimes together. The separate twenty-minute trial compares a shared renderer.

### Three editable camera moves

The [Sequencer study](editor-shots.csv) used the original Unreal 5.9 portrait setup. Approach, Shore and Close each hold 720 frames at 60 fps. After saving and reloading the three assets, the editor evaluated 61 distinct frames per take and returned to five of them, including earlier frames. Both blinks fell inside the sampled ranges. The head turned 49.5792 degrees in each view. These checks used the editor with graphics disabled. The recorded Unreal pictures use the capture project. Editing, offline recording and desktop playback are separate tests.

The [graphical editor check](editor-launch.json) used the project at `de7d0eb`. With the earlier module, one editor launch reached the timeline and another stopped progressing during the Cascade load. The project loads the Cascade runtime binary before the render thread starts in both the graphical editor and game. The [startup check](../../lookout/check_startup.py) rejected the earlier logs and passed on five editor launches and one game launch with the rebuilt module. This is a small regression test.

The [five viewport checks](editor-start.csv) used private 1920 × 1080 Wayland sessions. Each opened one of the three shots on frame 339 with the grid hidden. A grayscale template search fitted the reference inside the window. The same 1380 × 575 rectangle was then compared with all five Unreal stills for that camera by normalised correlation. Frame 339 scored highest on each launch, from 0.9974 to 0.9989. The search used frame 339 to locate the view. This checks framing and the general pose. An independent test of frame identity would need a separate way of locating the view. The 47 project files covered by the digest list were unchanged after the checks.

A [second check](editor-views.csv) found each viewport from its black side bars and the 2.4∶1 picture shape before looking at the bird. It compared the grayscale crop with all fifteen Unreal stills across all three cameras. In each of the five launches the strongest correlation was for the chosen camera at frame 339. In a separate search through all 2,160 decoded film frames at 432 × 180, all five matches identified the camera. Four peaked at frame 339. Shore peaked at 340, with correlation 0.999023 against 0.999020 at 339. The moving pictures confirm the pose to within one frame in this sample. Correlation alone cannot identify the exact frame in a nearly stationary view.

### The same turn in Godot

Choose [Close at frame 339](../../lookout/README.md#compare-four-treatments). Watch the bright point move along the dark eye as the head turns under the low brow. Change to Shore for the outline of the bill and the single cyan secondary. Lookout has four treatments of the turn, each with its own light.

The [Godot 4.8 study](godot-lookout.json) imported the five Blender exports and eight maps for the ledge scene. It uses editable materials, lights, camera tracks and a six-bone rig in Forward+. The working project opens with the animation timeline and a cinematic preview. It needs neither a native extension nor an Unreal installation. Only the separate timing copy includes a Wayland observer.

Each camera played 721 samples including both endpoints, followed by five seeks out of order. The largest camera position error against the analytic path was under 0.00616 mm. The largest bone rotation error was under 0.00005° on the authored keys and 0.01744° including interpolated frames. A separate copy retained a 3.1° change to the head on Approach, a change in field of view, a moved rim light and a change to eye wetness after reopening. The camera and head keys at the turn in Shore and Close stayed the same. All three views share the light and eye material.

The [twelve recordings](godot-movies.csv) comprise three individual films at 3840 × 1600 and nine paired films at 2400 × 2000. Each has 720 frames at 60 fps. The bill shifted 29 pixels horizontally and 11 vertically in a 1200-pixel-wide Shore check. The [paired checks](godot-sync.csv) found no repeated adjacent images at the audit size. The largest frame mean absolute difference between a joined half and its source was below 0.549 of 255. The detected edges of the two blinks agreed within one frame across the two films in each pair.

The film project and the editable project returned the same pose samples. Of the fifteen [marked pictures](godot-stills.csv) redrawn after making the bone tracks editable, fourteen matched exactly. Close at frame 99 differed by 0.00139 levels on average, with a peak of 7 and one pixel above 5. The three separate Wayland player captures at frame 339 differed from the corresponding stills by less than 0.027 levels on average.

The [eye measurements](lookout-reflections.csv) follow the projected cornea in each of the twelve individual movies, including the three earlier renderers. They use the full-size decoded pictures. With the membrane clear, the table records the median difference between eye and brow, the median and highest local highlight, the largest change of mean eye brightness in one frame and the largest isolated upward spike. The spike is the smaller rise above either neighbour. These are weighted SDR code values after encoding. The raw WebGL exposure checks sample pixels before encoding.

### The Godot camera in real time

Each [live take](godot-live.csv) held the opening pose for one minute, then followed the animation clock for twelve seconds. The display was a private 60 Hz Wayland output at scale one. Godot ran the project with Vulkan Forward+, 8× multisampling, depth of field, full-resolution ambient occlusion, the safe render thread setting and VSync disabled. No capture ran during the trial. A separate [observer](godot-poses.csv) checked the keyed gesture at each draw and matched displayed frames to the interpolated eyelid. The action used a separate process from the editor.

Each row gives the 99th percentile of presentation intervals and the percentage within 1.25 times the target interval. The two counts show presentations with the Godot eyelid more than halfway across during the first and second blink. All rows are 3840 × 1600 except half at 1920 × 800. Board power includes other graphics clients. RSS is peak resident process memory during the gesture.

| Order | Camera | Cap | Shown | Dropped | p99 (ms) | Within | Blinks | W | RSS (MiB) |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | Approach | 60 | 720 | 0 | 17.17 | 100.00% | 5 / 5 | 232.6 | 1,346 |
| 2 | Shore | 60 | 720 | 0 | 17.23 | 100.00% | 5 / 5 | 220.9 | 1,343 |
| 3 | Close | 60 | 720 | 0 | 16.91 | 100.00% | 5 / 5 | 259.1 | 1,345 |
| 4 | Approach | 60 | 720 | 0 | 17.12 | 100.00% | 5 / 5 | 232.3 | 1,344 |
| 5 | Approach | 30 | 360 | 0 | 33.77 | 100.00% | 3 / 3 | 92.4 | 1,347 |
| 6 | Approach · half | 60 | 720 | 0 | 17.12 | 100.00% | 5 / 5 | 81.5 | 1,343 |
| 7 | Approach | 60 | 720 | 0 | 17.32 | 100.00% | 5 / 5 | 234.0 | 1,347 |
| 8 | Shore | 60 | 720 | 0 | 17.04 | 100.00% | 5 / 5 | 221.6 | 1,343 |
| 9 | Close | 60 | 720 | 0 | 17.15 | 100.00% | 5 / 5 | 258.2 | 1,345 |
| 10 | Approach | 30 | 360 | 0 | 33.82 | 100.00% | 3 / 3 | 93.8 | 1,346 |

All ten takes met the interval target. The compositor reported 6,480 presentations and 0 discards. Of 6,470 intervals, 0 exceeded 1.25 times the budget. No presentation interval exceeded two frame budgets. The maximum head rotation error against the analytic pose at draw time was 0.0288°. Both blinks reached the compositor on every take. The CSV of live takes uses the intended blink times for comparison with the other engines. The eyelid interpolated between keys crossed the threshold on a different number of frames in 8 takes. The films check the visible result.

An earlier run reported 7680 × 3200 from the viewport texture helper for a 3840 × 1600 window. It failed the size check and stays outside the results. The first attempt at the final 30 fps take ended on a termination signal. The last recorded pose was at 3.966 seconds. A full repeat with a fresh baseline supplies the final row. The measured observer reads the Vulkan texture dimensions through RenderingDevice and checks those and the window against the output. Godot warned that the test compositor lacked the FIFO and window icon protocols. Real presentation and pacing can differ on another compositor.

#### Three ways to render the approach

The table gives medians of three runs per renderer at 3840 × 1600 and 60 fps. It uses the [Godot sensor readings](godot-sensors.csv) and the [earlier two series](lookout-sensors.csv). For each run the increase is the action mean less the 30-second prelaunch mean. The sensor collected twelve samples per action in the Godot series. Neither thermal slowdown flag was active in those samples.

| Approach | Board (W) | Above idle (W) | Peak RSS (MiB) |
| --- | ---: | ---: | ---: |
| Native flight | 95.1 | 58.4 | 331 |
| Godot Forward+ | 232.6 | 204.8 | 1,346 |
| Unreal with Lumen | 282.8 | 250.7 | 2,647 |

The native view drew the running landscape. Godot and Unreal lit separate scenes for the same camera move. The Unreal numbers here come from the threaded editor path. The Godot series ran later on the same machine. The readings describe the cost of each treatment and runtime together. For a comparison with the same drawing work, use the [shared Vulkan trial](../2026-12-15/README.md#what-reaches-the-screen).

### Inlet light

Watch the [turn under the low brow](../../lookout/README.md#continue-the-visit). At frame 339 a break in the ridges crosses the eye, with a smaller reflection on the rim of the lid. Watch the edges of the feathers over the nostril as the bird moves. On the wider view the secondaries should stay dark apart from one cyan feather on the right wing.

This separate native lighting study follows the four-renderer comparison. The [recordings](inlet-films.csv) use the same three cameras, 720 frames at 60 fps and world second 387108. Each pair holds the new light beside either the earlier native film or Cycles. The comparison of live power and memory above uses the earlier native lighting. The live link in the new screening opens the same moment in the continuous WebGL 2 study with Inlet light.

The [eye samples](inlet-light.csv) include the original RGB values and the decoded H.264 frames. With the eyelid clear, the largest single-frame change in average eye brightness in the originals was 3.03 levels out of 255. All [six pairs](inlet-pairs.csv) kept the two blink boundaries within one frame across the individual films and the composite. The largest mean absolute RGB difference between a [marked still](inlet-frames.csv) and its decoded picture was 0.993 levels.

The [timing runs](inlet-cost.csv) compare the [two builds](inlet-builds.json) with the same 3840 × 1600 frame plan and full detail. The CSV calls the earlier version `trial` and the new light `feathered`. Each camera ran six pairs with alternating starts. Every process warmed for 120 frames and rendered the whole action at fixed world steps without a rate cap. Each GPU column gives the median of six run medians. Paired delta is the median of six differences, Inlet minus earlier. The last column gives the highest p99 work time in the new treatment. Work runs through serial completion. These timings exclude presentation.

| Camera | Earlier GPU (ms) | Inlet GPU (ms) | Paired delta (ms) | Work p99 (ms) |
| --- | ---: | ---: | ---: | ---: |
| Approach | 2.574 | 2.623 | +0.055 | 16.587 |
| Shore | 2.311 | 2.336 | +0.028 | 6.731 |
| Close | 2.584 | 2.648 | +0.062 | 6.089 |

Across 12,942 intervals per build, 16 in the earlier version and 9 in Inlet [exceeded 20.83 ms](inlet-delays.csv). The longest interval was 1,195.25 ms for Shore in the earlier build, pair 3, frame 478. The player spent 1.70 ms planning that picture and 1.75 ms encoding and submitting it. GPU timestamps measured 2.53 ms on that frame and at most 5.99 ms among the long intervals. These times can overlap. The traces cannot tell how long a thread waited to run.

Of that 1,195.25 ms interval, 1,188.76 ms fell between the end of the preceding frame and the start of this one. Writing the timing log occurs between frames. The native player reported 6.49 ms of work for the frame itself.

The [second set of 36 runs](inlet-memory.csv) kept the builds, frame plans, order and warmup. This time the timing logs went to a memory filesystem. For Approach, Shore and Close the paired GPU differences were +0.034, +0.024 and +0.063 ms respectively. The longest intervals were 11.40 ms in the earlier version and 10.02 ms in Inlet. The sets ran at different times on a shared desktop. They cannot isolate the effect of logging or show how long either picture would stay on a monitor.

Use **Continue live from here** to follow the camera out of the screening. In a separate [browser check](inlet-browser.csv), Chromium rendered the offline file at 1152 × 480 with SwiftShader. A controlled clock held the selected moment for comparison with a native Vulkan still. Eighteen checks covered four arrivals, the dim and fixed settings, ordinary flight and a later view. Three more pairs followed the film links on Approach, Shore and Close, then sampled the same flight 81 seconds later. Back returned to the selected frame for each lens. The largest mean absolute RGB difference in the 24 comparisons was 0.690 levels. Pixel differences can be visible around fine edges. This check covers framing and time, independently of drawing speed.

### Detail at a display join

Follow a feather across the join and look at the wet stone below it. On an uneven split, the lighting could agree between players while each player drew its own join differently from its uninterrupted view.

The [first builds](inlet-comparison-builds.json) at `b9d82bdd8` and [aligned builds](inlet-aligned-builds.json) at `506955445` used Inlet light, the same pack and a 1920 × 1080 canvas. The left view was 817 pixels wide and the right 1,103. Two landings on the ordinary clock used a 1,103 × 900 portrait on the right, 90 pixels down. The directed landing and those two visits have separate entries. The capture list passes the time and portrait to all three players.

Each record has eight rows per shot. Three compare each player’s complete view with its two parts. Four compare native Vulkan with Godot and Unreal, for the complete and split views. The eighth compares native with the whole EGL reference. The live artist scenes have separate lighting. This check uses the shared drawing path in the Godot and packaged Unreal players.

All 68 cross-player comparisons in the [aligned set](inlet-aligned.csv) passed the image test. The largest mean absolute RGB error was 0.2263 levels out of 255. Up to 7,225 pixels in one image differed by more than 12 in at least one channel. The largest single-channel difference was 102. Both the image average and the fraction over 12 matter. A small average can hide a conspicuous local difference.

For each player’s own join, take the largest absolute RGB difference at each pixel. Check the complete frame and the 16 columns from 809 through 824, numbering from zero. Fewer than 0.1% of each region’s pixels may exceed five levels. The average of those channel maxima at the join must stay below 0.25. The two peak columns give the worst single pixel and worst edge average across 17 shots. The last two columns total counts across the shots.

| Player · build | Failed shots | Edge peak | Peak edge mean | Edge above 5 | Frame above 5 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Native · First | 1 | 20 | 0.07575 | 34 | 1,784 |
| Native · Aligned | 0 | 4 | 0.00122 | 0 | 1 |
| Godot · First | 4 | 24 | 0.22060 | 123 | 13,593 |
| Godot · Aligned | 0 | 4 | 0.01308 | 0 | 0 |
| Unreal · First | 4 | 24 | 0.22060 | 123 | 13,593 |
| Unreal · Aligned | 0 | 4 | 0.01308 | 0 | 0 |

In the [first set](inlet-comparison.csv), the close view missed the edge limit in all three players. The waterfall missed it in Godot and Unreal. Both also exceeded the whole-frame count on the directed landing and the first ordinary landing, with 3,639 and 6,397 pixels above five respectively.

The GPU uses groups of two by two neighbouring pixels for derivatives. An odd origin can put the same feather in a different group. On a native-size panel the player can draw one extra column on the left or row at the bottom and fetch the visible pixels at integer positions. It skips that extension on an axis at the texture limit. Panels that change pixel density retain their own grid.

The 51 complete views matched their respective first builds pixel for pixel. All 17 native whole PNGs were byte-identical to the reference PNGs from the earlier Inlet build. The native close view’s edge peak fell from 20 to 1. All 51 joins passed. One pixel in the native landing exceeded five away from the join.

The [offset checks](inlet-offsets.csv) include a four-way join on a 1919 × 1079 canvas, reusing a target across four crop origins, an uneven triple at 5120 × 1440 and a 3841 + 3839 split across two 4K-sized views. Each player passed all 14 checks. The highest edge mean was 0.01464 and the highest edge peak was 11. Across all 42 checks, 21,590,640 pixels outside the panel rectangles stayed black. Returning to the first crop gave the same PNG digest in each player.

For a [separate native check](inlet-panels.csv), the player saved the time, camera and active portrait on seven virtual Wayland layouts. A private compositor held 30 panel pictures across both cameras. A capture client used the compositor’s image-copy protocol with row strides suitable for odd widths. Where the width was divisible by four, an independent grim capture matched it byte for byte. The comparison with the whole frame uses one eighth of the output dimensions for the two rescaled views. The largest mean absolute RGB error there was 0.282. Comparing every output pixel to a render at its own size gave a worst mean of 0.00783 and a peak of 12. The two rescaled panels matched those native-size references exactly.

These checks hold world time still. The [timing trials](#timing-across-displays) measure how long two outputs can show different poses in flight.

## A flight without a cue

### Two unprompted flights in Unreal

[Against the Current and Into the Pines](../screening/README.md#two-unprompted-flights) use the fitted bounds and the revised birds. These are separate recordings from the fictional world clock. The first begins at 387108. The Great Crow faces right, then the Witness banks against its course at 40.25 seconds. The second begins at 358914. The head turns toward the camera just over 22 seconds in. Two minutes into the shot, the moving camera reaches the trees.

The [shutter study](exposure-samples.csv) tests 3, 5, 7, 13 and 25 samples at 54, 84, 108 and 168 degrees in five frames. The game redraws the whole view at equally spaced instants centred on the picture, averages in linear light and writes one sRGB picture. A shorter exposure keeps the head legible through the fast pass. The films use seven samples, 54 degrees on the first flight and 84 on the second. The table compares the chosen settings with 25 samples at the same angle. It counts pixels by their largest absolute channel difference on a 0–255 scale, before encoding. All pictures here are 3840 × 1600.

| Moving camera | World second | Shutter | Pixels over 8 | Pixels over 16 | Peak |
| --- | ---: | ---: | ---: | ---: | ---: |
| The Great Crow | 387132.4333 | 54° | 4 | 0 | 13 |
| Wing stroke | 387147.7833 | 54° | 67 | 3 | 19 |
| The Witness | 387148.2500 | 54° | 149 | 4 | 23 |
| The Awakening | 358936.1800 | 84° | 1 | 0 | 11 |
| Over the trees | 359041.5500 | 84° | 32 | 0 | 15 |

At the same centre instants with exposure accumulation off, the [twenty comparisons](exposure-stills.csv) between Unreal and native had a worst mean RGB difference of 0.01402. Individual channels differed by up to 51. The separate exposure columns measure the effect of the shutter within Unreal. The live players use the centre instant alone.

For each camera and flight, the native player opened at the beginning, the main turn or close pass and the first instant beyond the film. All [twelve held pictures](uncued-resume.csv) matched the corresponding native still pixel for pixel in a private Wayland session. Releasing the pause advanced the clock in every case.

Each flight has a moving view and a fixed view from shore. The [four SDR recordings](uncued-films.csv) cover 33,120 frames at 60 fps. The audit checked every presentation timestamp and duration, decoded every frame at 480 × 200 and found no identical consecutive pictures there. At [twenty full-size stops](uncued-frames.csv), decoded H.264 differed from the matching exposed PNG by at most 1.645 on average over RGB. The largest channel difference was 64. The recordings measure image quality. Their frame rate is a playback instruction.

One recording process stopped with exit code 143 during Into the Pines. The cause is unknown. The unfinished file had no movie index. We kept the two finished films and recorded both views of Into the Pines in [twelve-second sections](uncued-sections.csv). Each section kept the original start time, seed, camera and shutter and advanced the offset by 720 pictures. The recorder checked the settings, build, pack and file hashes, then joined the sections without re-encoding.

At all 32 joins, both neighbouring frames in the assembled films decoded to exactly the same RGB values as their source sections. At full resolution those [64 frames](uncued-splices.csv) differed from independent Unreal PNGs by at most 1.486 on average across channels. The highest 99.9th percentile difference was 20.00 on the 0–255 scale.

The [build identities](exposure-builds.json) distinguish the original fitted shader check, the recording game and a clean project build against the existing engine. [All 26 single-instant PNGs](exposure-defaults.csv) were byte-identical in the three builds. One earlier cook stopped with signal 15 while using 29 local shader workers. Its cause is unknown. A retry with a warm cache and five workers completed. A fresh project with the six-core limit used 3 shader workers and completed too. The cook reported a deprecation warning for the local file cache.

### Five moments on ten layouts

The native player framed [five moments](uncued-layouts.csv) for portrait, 4K, ultrawide, 32∶9, 8K, dual, triple, a 64-pixel gap between two 4K views, an offset portrait beside 4K and a stacked pair. Each used both cameras. For the [fifty multi-panel frames](uncued-joins.csv) a second render used one continuous viewport of the same size. Over 2,987,520 pixels within eight pixels of an interior edge, the largest channel difference was 2 and 0 pixels exceeded five levels. Uncovered gaps stayed black in the tiled render.

The [cyan patch](uncued-feather.csv) was present in all twenty views of the Witness at 387148.25. The smallest count was 204 pixels. The screen-space check selected pixels with red below 100, green at least 25 above red, blue at least 43 above red and five times the green excess greater than three times the blue excess. Its centre is the mean position of these pixels. Colour identifies a region to inspect. It cannot establish the anatomical placement of a feather.

### A held picture at each panel’s own resolution

The native player opened fifteen times on a private Wayland compositor, once for each layout at each of three world times. The checks used The Great Crow at 387108 + 1466/60, the Witness at 387148.25 and The Awakening at 358914 + 1331/60. Each launch began paused, showed the moving and shore cameras, then resumed. The [layout and clock records](uncued-desks.csv) include signed logical positions, a gap above the 5K panel and both 90° and 270° transforms.

A continuous reference used the maximum scale across the desk. This gave 42 panels at the same pixel dimensions as the captured output. For the other 24, the test reduced both images to one eighth of the panel width and height. The largest mean RGB error in this check was 0.4231 on a 0–255 scale.

A second [reference](panel-pixels.csv) drew each panel at its own output dimensions, keeping the same camera and full canvas. The comparison covered 529,459,200 pixels. 44 of 66 pictures matched exactly. The worst difference was 1 level in one channel. Each row includes both cameras at all three moments.

| Virtual desk | Canvas | Panels checked | Exact | Worst mean | Peak |
| --- | ---: | ---: | ---: | ---: | ---: |
| 5K at 1.25× | 5120 × 2880 | 6 | 0 | 0.0001149 | 1 |
| Portraits at 1.25×, centre 5K at 2× | 9728 × 4096 | 18 | 12 | 0.0000129 | 1 |
| 3440 × 1440 above 5K, both at 1.25× | 5120 × 4400 | 12 | 8 | 0.0000094 | 1 |
| Two 5120 × 1440 displays at 1.25× | 10240 × 1440 | 12 | 6 | 0.0002424 | 1 |
| Ultrawide at 1.25×, 4K at 1.5×, QHD at 1× | 11808 × 2160 | 18 | 18 | 0.0000000 | 0 |

The [capture builds](panel-builds.json) reproduced the same full-canvas PNGs for a single view, a crop with a black margin and dual 4K. Each of [nine raw RGBA frames](panel-record.csv) matched the pixels in a separate PNG. The streams covered three consecutive 60 Hz instants for each of the left portrait, central 5K and right portrait outputs.

The [Across the desk](../screening/README.md#across-the-desk) guide supplied 210 commands for the [export checks](panel-exports.csv). The 100 whole views reproduced the gallery PNGs byte for byte. The 110 panel images matched the corresponding rectangles in those pictures over 866,304,000 pixels.

The [live pause test](panel-logging.csv) also paused playback by keyboard during eight directed shots. It recovered the time from the submission log and drew the panel again. At seven decimal places, 4 of 30 matched exactly, and 16 pixels differed by more than twelve levels in any channel. A separate run kept the full time in the log. It [replayed 30 new captures](panel-replay.csv) twice, once with the logged time and once after rounding it to seven places. The full time gave 28 exact pictures, a peak difference of 1 and 0 pixels over twelve levels. Rounding these same times gave 12 exact pictures, a peak of 33 and 8 pixels over twelve. These checks cover framing, reproduction and colour. They do not measure scanout or synchronization between physical displays.

### Keep the bird the same size across different screens

In [Sightlines](../screening/README.md#measure-a-flat-desk) the left screen has 3840 pixels across and the right one has 2560. Each has 600 mm of visible width. A crow spanning 100 mm covers 640 pixels on one side and about 427 on the other. The 10 mm between them hides 64 columns of the common view. The additional sky stays behind the bezel.

The [geometry](sightline-geometry.csv) describes 22 virtual panels in 9 flat arrangements with invented measurements. The [still commands](sightline-stills.csv) drew 176 full-resolution pictures. Both cameras visited The Great Crow, The Awakening and the passing Witness on every desk. Five presets also show the lift and the trees.

The [live check](sightline-views.csv) opened the native player paused in 54 private Wayland sessions. It compared two consecutive captures of each output, checked those pixels against the matching still and resumed playback before dismissal. Across 881,971,200 pixels, 122 of 132 panel images matched the still exactly. The peak difference was 1 level on a 0–255 channel.

| Flat arrangement | Canvas | Panel images | Exact | Peak |
| --- | ---: | ---: | ---: | ---: |
| 4K and QHD with a gap | 7744 × 2160 | 12 | 12 | 0 |
| 4K beside a raised portrait | 5336 × 2560 | 12 | 12 | 0 |
| 4K between 1080p panels | 11520 × 2160 | 18 | 18 | 0 |
| 4K over QHD | 3840 × 4320 | 12 | 12 | 0 |
| Two 4K panels | 7680 × 2160 | 12 | 12 | 0 |
| 5K between offset portraits | 10240 × 4494 | 18 | 14 | 1 |
| 4K, ultrawide and QHD | 11635 × 2797 | 18 | 18 | 0 |
| 5K above an ultrawide | 5998 × 5524 | 12 | 6 | 1 |
| Three staggered 4K panels | 11750 × 2359 | 18 | 18 | 0 |

This checks the projection and the commands for a flat wall. It does not verify a physical desk, angled screens, cross-display colour matching or the timing of a moving wing at the gap.

### Return to a passing moment

The [bookmark check](../README.md#replay-a-bookmark) follows a picture from a running native window into a file of scene settings and back. The [player](moment-build.json) accepts bookmarks for its scene pack, compiled flight and shader set. It only saves one when asked in an interactive session. A saved time is the last submission for the focused window. Pausing first makes it easier to choose one.

Seven visits saved 26 bookmarks of 403 to 424 bytes. Two used pairs of displays. They included a thirty-second jump in both directions, a change of camera, a dim portrait at gentle speed, two directed events and saves during motion. For each of [the 32 panel renders](moment-replay.csv), a replay from the file and a render from the individual settings produced identical PNGs. Of 27 panel captures taken while paused, 26 matched the replays pixel for pixel. The largest channel difference was 1. The first bookmark of each visit also [reopened in a new live window](moment-launch.csv). All 9 panel images matched the paused originals and the clock advanced again on release.

The [live compositor check](../README.md#hold-a-panorama) uses private virtual outputs. The bookmark build also passed a separate test of output changes, suspension of drawing when blanked, dismissal and removal of windows after forced exit. The comparison timings use the earlier builds identified with those measurements.

### The first fullscreen picture

The single-window runs of The Stillness above submitted one 1280 × 720 picture before switching to the output size. The two span layouts opened at their output sizes. The [native player](../../../../engine/README.md#compose) can use the output geometry at launch when there is one display or all displays agree on size and scale. With different outputs the compositor still chooses the destination of a fullscreen window. Use a separate view per output for a panorama.

The [opening check](opening-size.csv) compares [two builds](opening-size-builds.json) on eight virtual desks. Each launch uses one fullscreen window at world second 292.25 with a 60 fps cap, records at least sixty submissions and requests Wayland presentation feedback. The desks include rotated 4K at 125% scale, 6144 × 2560 at four thirds scale, 8K at double scale and a pair of identical 4K displays.

Full span submitted one picture at the window default on every launch. The fullscreen build matched the output from the first submission on all eight. Sway discarded frame one and presented frame two first in all sixteen launches. In these runs the fix avoids work at the wrong size. There was no reported presentation of the wrong composition in either build.

## The Awakening

Watch the bank above the waterfall. One eye picks up the light. The bill lowers, the second eye comes round and [the flock looks straight at the shore](../screening/README.md#the-awakening). Fourteen seconds into the film the whole face is visible. Stay for [the blink in the tall view](../screening/README.md#the-awakening). Press **S** for the same water and weather without the transformation.

This encounter came from the ordinary clock. Start at world second 386529.55 with the moving camera or stand on the rock. The clock reaches the centre of the turn at 386543.13337. The shot begins and ends inside a longer flight. The film holds on its last frame. Continue live from a pause to follow the birds beyond it.

### Eight pairs at the join

A 1920 × 1080 screen sits low on the left. A 1440 × 2560 portrait screen stands 64 columns to its right. On the first flight the bill appeared over the water. The eyes were looking out from empty space above the low screen. The revised flock finds a patch of sky on the tall side. Its loose edges are free to cross the gap.

The [eight pairs](awakening-courses.csv) use the same clock, camera setting, seed, pack and panels in two native builds. Black marks the space outside the panels. The full PNGs keep every pixel. The web views show the middle 3,840 columns of the super ultrawides and the top panel of the portrait stack. In the reversed desk view the dark bill can still be hard to see against the trees. Look for the eye and the bill in The Great Crow, and the cyan feather in The Stillness.

### Following the eyes

The first 4,800 directed views on 50 two-screen arrangements lost some eye birds outside both panels in 1,749 cases. In 63 the eyes disappeared entirely. In 17 of those the outer end of the bill vanished too. That last check covered 2,976 birds.

The expanded [projection study](awakening-layouts.csv) follows 10,440 birds in each view. Each eye contains 820, the brows 2,120 and both halves of the bill together 6,680. It uses 54 arrangements, eight instants, six seeds from each of two directed cameras and three views of the evening encounter. The [sample times and source hashes](awakening-projection.json) identify the two passes through the same views.

| Course | Views | Split or lost | Any lost | Eye loss | Both eyes gone | Whole face gone |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Earlier | 6,480 | 3,543 | 2,774 | 2,128 | 77 | 5 |
| Framed | 6,480 | 0 | 0 | 0 | 0 | 0 |

“Split or lost” counts a view if no single panel contains all the feature centres. “Any lost” requires a centre outside both panels. “Eye loss” applies that test to the eyes alone. The last two columns require all the indicated centres to be missing. A panel held the full group throughout each revised turn. The closest centre was 106.19 canvas pixels inside its nearest edge. That is a point test. It leaves room for an individual wingtip to cross a join.

The clearance columns report the worst margin around the central 95% of the eyes and bill tip on each axis, as fractions of the canvas dimensions. The sky check compares each eye’s median position with the ridge in world coordinates. The separate views of the full face also require positive depth. None of these measurements rates how convincing the expression looks.

### Where the next bird turns

A second pass starts with The Awakening already framed. The rock looks across the water at a different angle from a camera stopped in mid-flight. In that view a Great Crow travelling towards the far edge could lose its bill. On two super ultrawides the Witness could bank across the middle join. Follow each approach from both directions.

| Flight | Passes per build | Views per build | First failures | Framed failures |
| --- | ---: | ---: | ---: | ---: |
| The Great Crow | 528 | 2,640 | 32 | 0 |
| The Stillness | 528 | 1,584 | 28 | 0 |
| The Awakening | 264 | 2,112 | 0 | 0 |

The [arrival checks](awakening-arrivals.csv) cover the original 50 pairs plus 16 named arrangements. Some geometries recur. Each trial uses moving, stopped, rock and profile cameras. A pass fails if the features leave one panel or the eyes of a flock formation fall within 0.02 world units of the ridge. Follow the eye socket and outer bill for The Great Crow, the eye, bill and cyan feather vertices for The Stillness, and all 10,440 centres for The Awakening. The [two sets of flight paths](awakening-arrivals.json) list the camera settings, moments and sample offsets.

A [wider sweep](awakening-walls.csv) includes 352 arrangements of two, three or four screens. Two have a join one column to either side of the centre of a dual 4K desk. A low central view can have a taller screen at either side. The [sweep settings](awakening-walls.json) keep the first rectangle as the composition guide and test 33,792 instants in each build. Of 7,040 passes per build, 739 failed on 132 arrangements at first. All 7,040 revised passes held the features together above the ridge where a sky test applied.

### A week on the world clock

The ordinary flight visits The Awakening 25 times in the first seven simulated days. The shortest wait between gazes was 1 h 40 min 32 s. The longest was 13 h 17 min 8 s. The median was 5 h 13 min 36 s. These are intervals on this clock. A session can end without a single gaze.

The [week](awakening-week.csv) samples three kinds of encounter among 2,911 scheduled anchors. The same clock was read in both directions. All four sets of camera, flock and pass records matched on the return journey. Each set had 2,911 distinct records. Ordinary flight with the formations switched off and gentle motion had no formations at those instants.

| Flight | Visits | Camera passes | Sampled views |
| --- | ---: | ---: | ---: |
| The Great Crow | 178 | 1,424 | 7,120 |
| The Stillness | 329 | 2,632 | 7,896 |
| The Awakening | 25 | 1,600 | 12,800 |

Each Awakening uses all 16 arrangements. Each Great Crow and Stillness visit uses two arrangements from a rotating selection. Four cameras follow each visit. The [clock and offsets](awakening-week.json) identify the sample times. The features stayed on one panel through each sampled pass. This checks selected instants by seeking through the world. A continuous seven-day performance run remains untested.

### Sky above the raised wing

A pair of 5120 × 1440 displays gives the crow a long horizon and very little height. The [panoramic views](awakening-panoramas.csv) test pairs, triples, gaps and single pictures up to 16,384 × 1,440. Each of the 178 Great Crows and 25 Awakenings returns in nine arrangements from three cameras. The two builds each cover 5,481 passes. In the first, 4,956 passes lost centres above or below the frame. The revised course kept them inside. On the widest single view the smallest margin at the top was 14.1 pixels.

For The Great Crow the vertical test includes every bird centre. For The Awakening it covers the eyes, brows and bill. The [projection settings](awakening-panoramas.json) widen the view for measurement and map the points back to the canvas. This keeps a bird beyond the edge in the count. These are geometric checks, separate from rendering a full panel at speed.

The [motion check](awakening-motion.csv) samples four seeds on 26 arrangements every half second. It estimates velocity and acceleration from three positions 123 ms apart with camera travel removed. It keeps birds inside the full canvas at all three instants and requires at least 150 in that group. Across 6,500 usable samples the highest 95th percentile speed was 24.21 m/s. The fastest individual reached 35.92 m/s, peak acceleration reached 44.58 m/s² and the lowest point was 8.12 m above water. These are bounds on the choreography in scene units. They do not establish the physical limits of a crow.

### From one blink to the next wingbeat

For each of the [16 layouts](awakening-gaze.json) the native player follows 12 identified birds and counts the full set of eye, brow and bill centres for 367 consecutive instants at 60 Hz. The [96 passes](awakening-gaze.csv) cover frames 638 through 1004. This comparison uses one build throughout. The control sees the bounding rectangle of the whole desk. The second flight also knows which area to protect.

| Camera | Instants per course | Control split or lost | Control eye loss | Framed split or lost |
| --- | ---: | ---: | ---: | ---: |
| Moving | 5,872 | 2,953 | 954 | 0 |
| Stopped | 5,872 | 2,949 | 951 | 0 |
| From the rock | 5,872 | 3,413 | 1,114 | 0 |

All 17,616 framed instants kept every feature centre on the same panel for its entire pass. The moving camera follows the same path with the framing rule on or off. Both fixed cameras held one rectangle per pass. The rock can use a different fixed composition for a different desk.

The [held Wayland pictures](awakening-panels.csv) compare 56 output captures with separately drawn native stills, including 10 from a visit that moved the screens during a pause. The largest mean absolute RGB error at output resolution was 0.00026 on the 0–255 scale. The largest single channel difference was 8. The separate whole-canvas columns use smaller comparisons where the panel scales differ. Each saved moment reproduced the reference PNG byte for byte. The captures use a private compositor, including 125% and 150% scaling.

### The same dusk in three players

The [builds and shots](awakening-builds.json) put the moving and rock cameras at the gaze and the blink. Open Sky repeats the gaze times. Each player draws one instant per picture. The wide picture splits at column 1,729 of 3,840. The uneven desk leaves the area outside both panels black.

| Player | Whole peak | Edge peak | Highest edge mean | Edge pixels over 5 |
| --- | ---: | ---: | ---: | ---: |
| Native | 3 | 1 | 0.00078 | 0 |
| Godot | 4 | 4 | 0.00340 | 0 |
| Unreal | 4 | 4 | 0.00340 | 0 |

The [36 joins](awakening-joins.csv) compare each player’s two panel draws with its own whole draw on covered pixels. Each pixel takes the largest absolute difference across the three channels. Edges extend eight pixels into a panel at each internal boundary. The last column adds the counts over all twelve shots per player.

The [108 image comparisons](awakening-pictures.csv) measure Godot and Unreal against native on whole and tiled pictures and each tiled region separately. Another twelve compare full views in EGL with native. The worst mean absolute channel error across these comparisons was 0.09454. At most 0.0267% of a region differed by more than 12 on any channel. These are tests of the shared flight renderer. The separately lit artist scenes have different materials and lighting.

### Does the light survive the recording?

The [eight films](awakening-films.csv) pair two cameras with two skies at 3840 × 1600 and on a 3424 × 2560 canvas with the low and tall screens. Each film runs for 32 seconds at 60 fps. Eight instants span a 126° shutter, rising to sixteen from second 10 until second 20. Each of the 15,360 frames has an assigned presentation time and duration. The reduced decodes showed a change between every pair of neighbouring frames.

Across the [384 fresh renders](awakening-stills.csv) the largest mean absolute channel difference at one fifth size was 1.6871. Full resolution [decodes at five marks](awakening-close.csv) include the whole picture and the two individual screens when present. Their largest mean difference was 1.9465 and the largest difference on a single channel was 63.

For the moving wide camera, count pixels brighter than 179 in two small windows centred on the eyes. Left and right follow the image. PNG means the original shuttered render. Film means the same frame decoded from H.264.

| Moment | Frame | Seconds | PNG left | PNG right | Film left | Film right |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| First eye | 705 | 11.750 | 215 | 0 | 216 | 0 |
| The gaze | 840 | 14.000 | 35 | 43 | 34 | 43 |
| Blink | 922 | 15.367 | 0 | 0 | 5 | 0 |
| Release | 1194 | 19.900 | 0 | 0 | 0 | 0 |

The [eye samples](awakening-eyes.csv) centre each window on the median of 820 projected positions. Window size follows the distance between the eyes at the gaze. Brightness here is a weighted sum of encoded red, green and blue at 0.2126, 0.7152 and 0.0722. The window can also admit bright sky, especially as the face breaks up. These values describe the recording. They do not measure emitted light.

Offline Chromium opened both programmes at 76 combinations of view and window size. The [104 routes](awakening-routes.csv) carry time, sky, camera and panel choice into live flight. The [16 panel crops](awakening-crops.csv) compare the paused view with the corresponding resized PNG, excluding the outer six pixels. The largest mean difference was 2.0722.

Sixteen complete handoffs exercise the [live player](awakening-browser.csv) in Chromium with software WebGL. Each held the chosen frame and reproduced its bookmark. The native comparison scales the whole layout and its framing area with the browser pixels. Scaling only the final panel kept a larger flock texture and put 4.45% of pixels over 12 levels in the right view at the glance. Matching the canvas reduced that share to 0.013%. A second comparison jumps 82.413 seconds ahead. The largest mean channel error against the native renderer across the 32 comparisons was 0.49876, with at most 1.2490% of pixels over 12 on a channel. These are image and navigation checks. The [screening record](awakening-edition.json) identifies the browser document, stills and sources.

### Inside the gaze

Watch the glint under the brow at twelve seconds. [Catchlight](../screening/README.md#inside-the-gaze) follows the eye until you can pick out the tips of the wings. The heads stay dark. [From shore](../screening/README.md#inside-the-gaze) holds the camera still as the birds fly out of the cheek.

The [three films](iris-films.csv) use the same ten seconds of the evening beginning at 386539.55. All three are offline OpenGL renders in SDR. Each picture combines sixteen exposures in linear light across a 144° shutter. Each second of flight fills 180 frames. Playback at 60 fps stretches the turn to thirty seconds. The 38,170 birds in the formation use articulated geometry. Their reflections use the distant silhouettes.

The two moving cameras follow the smoothed median positions of 820 birds per eye. The table gives the closest framing relative to the wide view, the smallest count of bird centres in the picture before occlusion, and the highest mean absolute channel difference from a fresh still at each comparison size.

| Camera | Reach | In view | At one fifth | Full size |
| --- | ---: | ---: | ---: | ---: |
| Both eyes | 4.18× | 23,670 | 1.390 | 3.192 |
| Catchlight | 11.53× | 4,116 | 1.197 | 2.662 |
| From shore | 1.51× | 38,110 | 0.729 | 2.016 |

Across 5,400 camera positions the largest difference between predicted and rendered centre coordinates was 0.0037 pixels per axis. The shore view held a fixed lens. At one fifth size, each of 120 freshly drawn stills was closer to its own decoded picture than to any adjacent frame. The [21 full-size comparisons](iris-frames.csv) repeat the check on 3840 × 1600 pictures.

These counts cover pixels brighter than 179 in the [regions around the eyes](iris-eyes.csv), with the same brightness weights as the wide study. Left and right refer to their positions in the frame of **Both eyes**.

| Moment | Frame | PNG left | PNG right | Film left | Film right |
| --- | ---: | ---: | ---: | ---: | ---: |
| The gaze | 720 | 747 | 721 | 726 | 695 |
| Blink | 966 | 0 | 0 | 0 | 0 |
| Far eye | 1095 | 0 | 1,350 | 0 | 1,293 |

The close lens follows one eye at the gaze. In the 716 × 716 window around it, 7,269 pixels were brighter than 179 and none reached 254.5. Four repeat renders matched the original uncompressed window exactly. Elsewhere in the picture, at most 5 pixels differed by a single level. Compression can change individual pixels. Consult the PNG for the shape of a feather.

Offline Chromium displayed all 21 stills at original size without a changed pixel. The [edition record](iris-edition.json) identifies the 21 window sizes, bookmarks, scene inputs and film hashes. Nine [handoffs to the wide view](iris-handoff.csv) continued at ordinary speed. At the handoff and 82.413 seconds later, the largest mean channel difference between software WebGL and native Vulkan at 1152 × 480 was 0.3026. Both live views use the wide study’s distant flock. This test does not measure the cost of the close lens in live playback.

### Dusk in real time

The native player joined the clock one minute ahead of the film at a cap of 60 fps with adaptive quality. Each visit took an idle reading for one minute and warmed up for one minute. The two repeated layouts ran three times for five minutes and once for twenty. Four other layouts ran once for five minutes. The 90 measured minutes include the gaze and whatever else the clock brought over the inlet.

A passing output kept at least 99% of presentation intervals at or below 20.83 ms. The table gives the lowest average rate, highest p99 and longest single interval among the indicated outputs and visits. Power is the median of each visit’s mean board watts above its own idle reading. It excludes panel power.

| Layout | Minutes per visit | Outputs passing | Low fps | p99 ms | Longest ms | Extra W |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Low and tall | 5 | 2 / 6 | 57.92 | 28.89 | 390.38 | 28.8 |
| Two near 4K | 5 | 2 / 6 | 58.38 | 26.93 | 1079.44 | 85.6 |
| 5120 × 1440 | 5 | 1 / 1 | 59.74 | 18.14 | 367.28 | 33.5 |
| 5K at 125% | 5 | 1 / 1 | 59.89 | 18.34 | 37.61 | 65.2 |
| 4K and portrait | 5 | 2 / 2 | 59.34 | 20.68 | 433.39 | 43.6 |
| 8K | 5 | 1 / 1 | 59.79 | 18.41 | 79.57 | 191.8 |
| Low and tall | 20 | 2 / 2 | 59.96 | 18.65 | 48.53 | 26.5 |
| Two near 4K | 20 | 0 / 2 | 59.20 | 22.52 | 732.91 | 80.8 |

The [21 output runs](awakening-performance.csv) include 587,943 presentations and 0 discards. 11 output runs met the interval target. The uneven desk matches the film. The near-4K pair meets at column 3,841 of 7,680. The mixed pair uses 4K at 150% and 1440 × 2560 at 125%. All outputs are virtual.

The [long intervals](awakening-intervals.csv) list 985 presentation intervals and 1,010 client intervals over two frame budgets. A single stall can appear in both series. The longest presentation interval lasted 1,079.44 ms in visit 5, panel 1, at world second 386726.086.

The [short intervals](awakening-timing.csv) take ten seconds around the formation and two seconds around the gaze on each output. During the gaze, 4 of 21 output runs had at least one interval above 20.83 ms. The longest interval was 26.60 ms in the gaze and 66.40 ms across the longer window.

The [poses held on both screens](awakening-poses.csv) measure how far apart two views were in world time while both pictures were visible. During the gaze, the median share of time showing exactly the same pose was 98.99% across nine visits. The longest continuous spell more than 8 ms apart was 45.72 ms. This uses compositor presentation feedback. Only a physical test can show what happens at a bezel.

The [board and memory readings](awakening-power.csv) sampled once a second. The highest recorded board temperature was 71.5 °C and peak resident process memory was 759.3 MiB. [Source hashes](awakening-sources.csv) identify each run’s summary, submissions, presentations, board samples and idle readings.

#### The long pause on the ultrawide

The original 5120 × 1440 visit paused for 367.28 ms at 132.114 seconds. The head had already dispersed. Two more five-minute visits used the same build, world time, pack, adaptive detail and 60 Hz layout. Each had a minute of idle readings and a minute of warm-up. Other study work stopped throughout both repeats. The desktop stayed available for normal use.

| Visit | Average fps | Within target | Longest gap (ms) | At the first stall (ms) | Above idle (W) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original | 59.743 | 99.883% | 367.28 | 367.28 | 33.52 |
| Repeat 1 | 59.478 | 99.283% | 102.70 | 34.23 | 44.19 |
| Repeat 2 | 59.513 | 99.317% | 153.74 | 17.59 | 45.13 |

The fifth column shows the worst interval in a two-second window centred on the last picture of the original stall. Another gap longer than two frame budgets appeared in this window. At the second pause, 145.199 seconds in, the three peaks were 99.12, 30.99, 18.28 ms. The [matching windows](wide-windows.csv) also cover the gaze, the ten seconds of formation and the later cluster. The trial measures when the compositor presented a picture. It cannot establish the cause of a pause.

The [three visits](wide-outputs.csv) had 0 discards. The [long gaps](wide-delays.csv) include client and compositor timings. See the [board samples](wide-power.csv) and [run hashes](wide-hashes.csv). The repeats are separate from the twelve visits above.

#### The pause across two screens

Visit 5 missed the timing target on both sides of the near-4K join. The longest presentation interval started at world offset 196.520 seconds and ended at 196.536 seconds, well after the turn. The next picture advanced by 16.68 ms of flight. We repeated this five-minute visit twice without other study work. The four original visits remain in the table. All six used the same start time, build and layout.

Each time is the longest gap on either screen. The face column covers offsets 10–20 seconds. The other two short windows cover a cluster of late frames and the longest pause from visit 5. Passing uses the whole visit, including all twenty minutes of visit 11.

| Visit | Outputs passing | Face (ms) | At 83–123 s (ms) | At 195–200 s (ms) | Full visit (ms) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2 | 2 / 2 | 22.69 | 20.68 | 25.68 | 161.61 |
| 5 | 0 / 2 | 18.13 | 156.99 | 1079.44 | 1079.44 |
| 10 | 0 / 2 | 19.78 | 30.15 | 22.67 | 96.69 |
| 11 · 20 min | 0 / 2 | 18.08 | 21.08 | 18.46 | 732.91 |
| Repeat 1 | 2 / 2 | 18.76 | 20.49 | 18.60 | 49.98 |
| Repeat 2 | 2 / 2 | 20.12 | 42.73 | 19.06 | 42.73 |

Neither repeat showed a gap of two frame budgets at the same point. The longer of the two repeat peaks at 195–200 seconds was 19.06 ms. The [window measurements](repeat-windows.csv) include the world times and difference between pictures held across the join. An interval belongs to a window when the later frame lands there. The repeats can show whether a hitch followed the scene time. They cannot isolate another application, the compositor, the driver or a particular drawing pass as its cause.

See [all outputs](repeat-outputs.csv), [intervals over two budgets](repeat-delays.csv), [board and memory readings](repeat-power.csv) and the [run hashes](repeat-hashes.csv). The two additional visits are separate from the original series.

#### Landscape and portrait together

Visit 6 missed the target on the low screen and the tall one. Both held an image for more than 390 ms. Both next showed the same instant, 240.598 seconds into the visit. On the most affected output, 2.99% of intervals were above 20.83 ms. Two more visits repeated the layout, start and build with other study work stopped.

| Visit | Outputs passing | Face (ms) | At 97–115 s (ms) | At 239–242 s (ms) | Full visit (ms) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 2 / 2 | 32.01 | 21.79 | 18.62 | 32.01 |
| 6 | 0 / 2 | 24.00 | 245.25 | 390.38 | 390.38 |
| 9 | 0 / 2 | 66.40 | 21.57 | 18.27 | 165.81 |
| 12 · 20 min | 2 / 2 | 20.51 | 24.69 | 22.17 | 48.53 |
| Repeat 1 | 2 / 2 | 19.67 | 20.74 | 18.73 | 22.68 |
| Repeat 2 | 2 / 2 | 18.50 | 23.73 | 18.38 | 70.56 |

The face column again covers seconds 10–20. The next two columns isolate an earlier cluster and the pause shared by both panels. Both repeats stayed below two frame budgets in that window. The longer repeat peak around the shared pause was 18.73 ms. The [time windows](low-tall-windows.csv) include a per-panel count for each cluster. The [outputs](low-tall-outputs.csv), [long intervals](low-tall-delays.csv), [board readings](low-tall-power.csv) and [hashes](low-tall-hashes.csv) keep the two repeats distinct from the original visits.

#### Scale and fine detail

The 5K and 8K pictures and the scaled 4K and portrait pair each had two more visits. The first set used the paired screens, 8K and 5K in that order. The second reversed it. Each used the original build, start time and output settings, one minute of idle sampling, one minute of warm-up and five measured minutes. Other study work stopped during these repeats.

Three jobs ended early with status 143. The affected attempts were the first 8K visit, the second repeat at 8K and the second repeat on the scaled pair. The [partial logs](large-interruption.csv) have separate counts and digests. The tables include complete restarts from idle. No partial run contributes to the figures. The exit status alone cannot identify the source of the termination.

| View | Visit | Passing | In budget | Face (ms) | At original peak (ms) | Whole visit (ms) | Extra W |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 5K | Original | 1 / 1 | 99.872% | 20.49 | 37.61 | 37.61 | 65.2 |
| 5K | Repeat 1 | 1 / 1 | 99.334% | 18.25 | 19.40 | 76.28 | 66.1 |
| 5K | Repeat 2 | 1 / 1 | 99.922% | 18.93 | 27.63 | 99.16 | 67.2 |
| 4K and portrait | Original | 2 / 2 | 99.011% | 19.57 | 433.39 | 433.39 | 43.6 |
| 4K and portrait | Repeat 1 | 2 / 2 | 99.308% | 35.31 | 33.72 | 57.67 | 45.7 |
| 4K and portrait | Repeat 2 | 2 / 2 | 99.838% | 33.73 | 18.09 | 302.13 | 56.0 |
| 8K | Original | 1 / 1 | 99.705% | 29.13 | 79.57 | 79.57 | 191.8 |
| 8K | Repeat 1 | 0 / 1 | 98.854% | 18.53 | 18.62 | 75.35 | 189.3 |
| 8K | Repeat 2 | 1 / 1 | 99.978% | 19.65 | 17.71 | 32.56 | 204.6 |

In budget gives the lower share on a paired layout. Each interval column gives the larger gap. The face covers seconds 10–20. The next column covers the two seconds around the end of each original peak, at 132.683 seconds on 5K, 195.889 on the scaled pair and 23.315 on 8K. The [same windows](large-windows.csv) give the intervals and differences in pose on the paired screens. Repeats are separate observations. The original records above still include all reported delays.

See the [output measurements](large-outputs.csv), [intervals over two budgets](large-delays.csv), [power above idle](large-power.csv) and [source hashes](large-sources.csv). Across all four repeat studies four layouts each have three five-minute visits. The uneven desk and the near-4K pair each have five five-minute visits and a separate twenty-minute visit. These measurements concern a wide view of the flock.

### Power at 8K in the wide view

The wide view used the same native build as the first dusk measurements. In each of three pairs the player showed the same five minutes, once at each cap. The virtual output stayed at 7680 × 4320 and 60 Hz. Adaptive detail was available. Each visit began with a separate minute of idle sampling and a minute of warm-up. The world clock advanced at normal speed at both caps.

| Pair | Cap | Rate | Within budget × 1.25 | p99 (ms) | Longest (ms) | Turn (ms) | Idle W | Extra W | Extra Wh | Peak °C |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 60 | 59.79 | 99.710% | 18.15 | 85.33 | 18.54 | 29.2 | 195.2 | 16.27 | 72.1 |
| 1 | 30 | 30.00 | 99.733% | 35.40 | 51.07 | 34.94 | 38.7 | 66.9 | 5.58 | 50.5 |
| 2 | 30 | 30.00 | 99.733% | 35.95 | 48.10 | 37.56 | 28.0 | 77.2 | 6.43 | 51.9 |
| 2 | 60 | 60.00 | 99.972% | 17.66 | 34.63 | 17.83 | 29.2 | 192.7 | 16.06 | 71.7 |
| 3 | 60 | 59.55 | 99.239% | 19.66 | 74.11 | 17.82 | 31.7 | 189.4 | 15.79 | 72.1 |
| 3 | 30 | 30.00 | 99.756% | 35.47 | 44.97 | 35.03 | 30.8 | 74.0 | 6.17 | 53.4 |

The median board draw above idle was **192.7 W at 60 fps and 74.0 W at 30 fps**. The median of the three paired reductions was 115.5 W (60.9%), or 9.63 Wh over five minutes. Pair by pair the change in draw above idle was 128.3, 115.5, 115.4 W. The median difference before idle subtraction was 116.8 W. The board sensor includes other graphics activity and excludes the physical panel and the rest of the computer. These six visits do not establish a power limit or predict battery life.

3 of 3 visits at 60 fps and 3 of 3 at 30 fps met the 99% target. The interval limits were 20.83 and 41.67 ms respectively. The turn column gives the longest interval ending in seconds 10–20. The compositor reported 0 discards and 38 intervals longer than two budgets. 6 of 6 visits stayed at full detail throughout measurement. A lower rate gives the eye fewer samples of the blink even when it meets its own pacing target.

[Presentation intervals](energy-outputs.csv) · [turn, glance, blink and release](energy-windows.csv) · [board readings](energy-power.csv) · [paired differences](energy-pairs.csv) · [delays over two budgets](energy-delays.csv) · [builds and source hashes](energy-sources.csv)

## Follow the light

At twelve seconds [a row of wings catches the sun](../screening/README.md#follow-the-light). Press **C** once to open the view to both eyes. Press it again to see the whole face. In the [portrait view](../screening/README.md#follow-the-light) watch the other eye open, then choose **Continue live**. The flock thins. The camera settles back on the mountains and the sky keeps changing.

These are optional cameras for The Awakening. [Catchlight](../../../../engine/README.md#follow-the-light-in-the-eyes) follows the first glint and draws back for the blink. The **Both eyes** lens keeps the brow in view. A fixed camera, gentle motion or ordinary flight without spectacles suppresses the move. The lens follows the turn on the world clock, so arriving late does not restart the encounter.

### Keeping the eyes in view

The [camera survey](flight-survey.json) covers 89 layout cases, including repeated screen shapes in different output orders. They represent 79 distinct sets of panel rectangles. Each lens went through 24 instants in each of 25 turns from the same week, then a separate pass at 60 samples a second from 13 seconds before to 13 seconds after the centre of the dusk turn. The two sets give 106,800 and 277,858 [camera positions](flight-sightlines.csv).

The checks use the centres of the two eye sockets projected by the camera model. Between −0.90 and +2.52 seconds Both eyes must keep both on one panel. Catchlight follows the first until +1.56, holds the pair through the blink and follows the far eye from +2.20. The least clearance in the week sample was 18.3% with Both eyes and 12.8% with Catchlight. Over the dense pass it was 19.0% and 13.5%. Each margin is the distance from the required centres to their nearest panel edge, divided by the panel width or height on that axis. Every sampled frame also stayed inside the landscape.

The fastest sampled pan was 1.20 view heights per second with Catchlight and 0.48 with Both eyes. Watch the first approach on a wide desk for comfort. Fixed stays on shore.

### Following the same birds

At 51,086 instants across layouts and lenses the horizontal centre and aspect for the flock matched the wide view at single precision. The [native paths](flight-paths.csv) test a different part of the flight. On [28 layouts](flight-layouts.json) at 12 samples a second, they follow twelve identities through 337 instants per lens. The largest displacement across 226,464 pairs of sampled positions was 0.000000000 world units.

| Canvas | Both eyes | Eye centres | Catchlight | Target centres |
| --- | ---: | ---: | ---: | ---: |
| Film | 4.19× | 99.39% | 9.31× | 99.27% |
| 4K | 3.13× | 99.63% | 7.17× | 99.51% |
| Portrait | 1.77× | 100.00% | 4.05× | 99.76% |
| Uneven pair | 2.23× | 100.00% | 5.11× | 100.00% |
| Near-4K pair | 3.13× | 99.45% | 7.17× | 99.27% |
| Triple | 3.13× | 99.63% | 7.17× | 99.51% |
| 8K | 3.13× | 99.63% | 7.17× | 99.51% |

Magnification compares the closest view with the ordinary moving camera at the same time. Percentages give the smallest share of the targeted birds on a single panel, before occlusion, across 41 samples from 12.75 to 16.08 seconds. The count uses 820 birds per eye. Catchlight targets both between 15.15 and 15.78 seconds and one eye on either side of that window. The projection above checks a point. This test counts individual centres, including birds that have begun to leave the formation.

The [return check](flight-returns.csv) compares rendered frames at ten settings. The wide view matched the earlier wide build byte for byte across 4,412 frames. On the 60 fps film canvas the first changed picture was frame 96 and the last was frame 1534. Outside that span both lenses matched wide playback. The quiet, gentle, ordinary and shore clips and a later flight also matched their controls exactly. The comparison used uncompressed RGBA at the smaller resolutions listed in the file.

### Watching at normal speed

The [eight films](flight-films.csv) show the 32 seconds from world second 386529.55 at 60 fps. Both layouts have four views. Each picture samples a single instant, including the fixed camera. The native player recorded these films offline. NVENC used a 400 Mbit/s maximum rate and a 600 Mbit buffer to retain detail in the densest wings. The screening check used area reduction on both the film and the fresh stills, to 768 × 320 or 684 × 512. The largest of 448 mean absolute channel differences across these reduced frames and panel regions was 1.510 out of 255. The limit at that size was three. The [edition](flight-edition.json) identifies the sources, pack, three live builds, launcher and WebGL file.

All 15,360 pictures decoded with the expected presentation times and no repeated adjacent frames at the comparison resolution. At each of [224 selected instants](flight-stills.csv) the original PNG is retained. Seven pictures in each film were compared at their original dimensions. The table gives the largest mean absolute difference per channel on an eight-bit scale for each canvas and for each of the two parts of the desk.

| Lens | Single | Desk | Left | Right |
| --- | ---: | ---: | ---: | ---: |
| Catchlight | 3.177 | 1.939 | 2.675 | 3.105 |
| Both eyes | 3.198 | 1.254 | 1.680 | 2.164 |
| Wide | 1.675 | 0.997 | 1.689 | 1.437 |
| From shore | 1.675 | 1.000 | 1.663 | 1.443 |

At original size, 5 of 112 whole-frame and panel comparisons exceeded three levels. These were the two close views on the single canvas at frames 922 and 966, and Catchlight on the tall panel at frame 720. Fine wing edges make the losses easier to see at full size. Use the PNGs to judge those edges.

Each of the [56 full-canvas checks](flight-full.csv) was closer to its own picture than to either available neighbour. In all 28 [eye regions](flight-encoded.csv) the decoded film agreed with the uncompressed picture on whether any light exceeded 179. At the blink there were no such pixels.

Offline Chromium checked 136 film links and [64 cropped views](flight-shown.csv) of the pictures. At 44 bookmarks the [WebGL handoffs](flight-handoff.csv) compare hardware-accelerated WebGL 2 through ANGLE with native Vulkan on the same clock, once at the selected instant and again 82.413 seconds later. The highest mean absolute channel difference was 0.7384. The browser pauses at a bookmark and resumes at ordinary speed. The WebGL test measures agreement on selected frames. It cannot establish real-time decoding or playback on another device. A separate software rendering attempt with SwiftShader was stopped after three minutes without a first screenshot. The recordings are available for viewing without WebGL.

The native menu opened in 9 window sizes. Its 36 recorded states agreed before and after installation. In 18 single-screen launches a replay of the saved moment matched the paused screen pixel for pixel. Another 5 launches opened both halves of a 3072 × 640 panorama on the same world time.

#### What survives the recording

The first single-screen Catchlight recording failed the [comparison with a fresh still](flight-resize.csv) at frame 577. The mean difference was 3.526 on an eight-bit scale. The movie used area reduction and the still used Lanczos. At the blink the two filters differed by 3.041 even on the same uncompressed picture. With both reduced by area to 768 × 320, the first movie’s mean difference at the blink was 2.659. The final encode brought it to 1.397. The limit stayed at three.

To check how well feather edges survive compression, the native player rendered frames 510 through 1049 of Both eyes at 3840 × 2160. The same pictures fed three H.264 encodes with NVENC, constant quality 16 in variable bitrate mode and a 600 Mbit buffer. The table gives the mean stream rate over the nine-second file including container overhead, and the worst values at [eight instants](flight-rate.csv). Full and quarter refer to the mean absolute channel difference at the original size and at a quarter of each dimension. The final column counts reduced pixels with a difference over 12 in any channel.

| Limit Mbit/s | File Mbit/s | Full | Quarter | Over 12 |
| --- | ---: | ---: | ---: | ---: |
| 300 | 309.0 | 3.808 | 1.915 | 1.136% |
| 400 | 382.7 | 3.352 | 1.696 | 0.646% |
| 500 | 392.3 | 3.352 | 1.698 | 0.644% |

The 400 Mbit/s setting gave more room under both thresholds than 300. At 500 the worst sampled errors barely changed. All eight marks in each 32-second native 4K close recording passed at 400. The greatest reduced mean was 1.543 against a limit of two and the largest affected share was 0.533% against a 2% limit. Encoding at a high rate can make playback demanding. The live players draw the scene directly.

#### While the eyes close

Starting at 12 seconds, the two lenses follow the same gesture over 286 consecutive frames per film. For each of [1,144 decoded pictures](flight-blink.csv) the check follows the median projected position of a group of at least 800 eye birds. There are 1,955 measurements because the closer view sometimes has only one eye in frame. At the 28 regions also measured by decoding from the start of the recording, the peak and the bright pixel count agreed exactly.

The table gives the uninterrupted stretch around frame 922 where neither eye region has a pixel above 179. The frame numbers include both ends. The last two columns count pixels in the receding and approaching eyes at frame 966. This measures the time without a bright reflection. The birds are still moving through that interval.

| View | First | Last | Frames | ms | Receding | Approaching |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Film · Catchlight | 907 | 941 | 35 | 583 | 0 | 1323 |
| Film · Both eyes | 907 | 941 | 35 | 583 | 0 | 1313 |
| Uneven pair · Catchlight | 907 | 941 | 35 | 583 | 1 | 108 |
| Uneven pair · Both eyes | 907 | 941 | 35 | 583 | 2 | 121 |

At the bright end of the decoded movies, 5,708 pixel samples across the moving windows reached 254.5 on the same brightness scale. They occupied at most 0.043% of any one window. The PNG measurements cover selected frames only. Inspect the uncompressed stills when judging highlight detail.

### The edge of a feather

In the landing at 4K a thin bright edge followed the rock and the feathers. A pixel on a triangle boundary can have its centre outside the triangle. The lighting and feather coordinates then describe a point past the surface. The shaders request a sample inside the covered part of the triangle. Naga 31.0.1 could lose that request when inferring perspective interpolation. The native loader at `8707f94` restores the centroid setting for the affected locations before wgpu validates the program. The build checks the vertex outputs and fragment inputs together.

The [22 views](centroid-frames.csv) include eight held 1920 × 1080 pictures and fourteen 3840 × 2160 stills. Each [comparison](centroid-differences.csv) measures the absolute difference between stored RGB values on a scale of 0 to 255. A pixel counts once if any channel differs by more than 12. The two native renders use the same pack. The [build record](centroid-builds.json) identifies the players. The separate compile of the corrected renderer reproduced all 22 native PNGs byte for byte.

| Native against Unreal | Pixels over 12 before | After | Peak before | After |
| --- | ---: | ---: | ---: | ---: |
| Landing | 14,382 | 0 | 112 | 1 |
| Return | 2,697 | 0 | 96 | 1 |
| Moonlight | 337 | 0 | 38 | 1 |
| All 22 views | 26,171 | 0 | 112 | 3 |

Against Godot the count also fell from 26,171 to zero, with a peak of 3. These numbers measure agreement between the players. They cannot establish which lighting a viewer prefers. The [ten tiled comparisons](centroid-panels.csv) cover 153,267,516 pixels. Of 623,760 within eight pixels of an interior edge, one differed by more than five levels. It measured six at the offset join.

One [pause check](centroid-hold.json) failed. A second screen capture of the Unreal shore view differed from the first while paused. The check retained only the first capture, so the size and cause of the change are unknown. All three isolated repeats and the complete sixteen-launch repeat held the picture through the 520 ms wait and resumed flight. All five first captures have the same digest.

### Controls, bookmarks and gentle clocks

With the close lenses and fullscreen fixes in place, all three players repeated the [paused control check](flight-options.csv) during The Awakening on a private 1080p Wayland output. Across all fifteen views (`moving`, `dim`, `shore`, `ordinary` and `gentle`), clock drift while paused was zero. Against the corresponding native still, Native and Unreal agreed exactly (mean RGB error 0, peak channel difference 0). Godot stayed within 0.001276 mean RGB levels and a peak channel difference of 1 out of 255.

In the [bookmark check](flight-rejoin.csv), all three players opened paused at eight marks covering moonlight, eye contact, both dusk lenses, a negative cue offset, ordinary flight in dim light, a gentle bank and the shore return. Every first reported timestamp matched the requested world time with zero error and zero pixels differed from the native still by more than 12 levels in any channel. Peak channel error was 0 in Native, 1 in Unreal (worst mean 0.000002) and 2 in Godot (worst mean 0.001348). After resuming from pause, the largest initial step was 2.290 ms in Unreal, 0.912 ms in Native and 0.124 ms in Godot.

The [clock record](flight-clocks.json) confirms two further live paths. In gentle flight without a bookmark, all three players prepared 29 pipelines, visited Blue hour and returned to the 48% clock within 0.097 s (Native), 0.109 s (Godot) and 0.102 s (Unreal). Starting `catchlight` and `gaze` 60 seconds before the cue ran cleanly across all three players after three seconds of warmup, covering `-56.98` to `-52.98` seconds (3.96–3.99 s measured).

### First light and Escape

Each [opening](flight-opening.csv) started Blue hour on a virtual 1920 × 1080 output with empty player and driver cache directories, then reused those directories. The first two columns give median times to the end of the first capture showing the landscape, three visits per state. Other system caches could remain warm. In a partial series the first Godot process reached the opening picture and exceeded the ten-second wait to exit. The table uses the complete repeat. All times in this table are milliseconds.

| Player | Fresh | Reuse | Hide before | Hide after | Slowest hide | Slowest black capture | Slowest exit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Native | 2,332 | 1,247 | 239 | 234 | 251 | 330 | 391 |
| Godot | 7,438 | 2,668 | 321 | 360 | 411 | 513 | 807 |
| Unreal | 4,378 | 3,227 | 7,790 | 284 | 294 | 352 | 958 |

The [dismissal check](flight-exit.csv) used Catchlight at 16.1 seconds, paused, then resumed. Before and after each cover six trials per player, three from shore and three moving. The hide columns give medians to the first compositor query with no visible client. The final three columns give the largest time to that query, to a black capture and to observing process exit after the change. All dismissal times here include a deliberate 200 ms wait before sending Escape. The queries and captures add overhead.

During a shortcut check the Unreal player took longer than 12 seconds to exit. Follow-up tests showed the window remained on screen while the engine shut down. In six trials it cleared in 5.59–12.58 seconds. In a separate check of the original build the default took 5.97–40.14 seconds over three launches. Skipping just the global shader pipeline prefetch gave 873 and 971 ms. The live launch skips that prefetch. Escape ends the scene, lets Unreal process its deferred window hide, then requests engine shutdown. The viewport still prepared all 29 pipelines. The first fix cleared the window in 259–358 ms. The final fullscreen player cleared it in 275–294 ms across six repeats.

In [eight additional Unreal launches](flight-after-key.csv) the timer began when the input tool reported sending the Escape press. The first empty window query came 63–744 ms later. A bright 96 × 96 sample of the landscape was black after 89–844 ms. Process exit took 715–1906 ms. These visits covered paused and moving pictures, windowed and fullscreen launches, 30 to 144 fps caps and virtual outputs up to 8K. Two ran with Vulkan synchronization validation. Each reported a hidden window before the engine exit request. These observations do not measure a physical key, panel, unlock prompt or host response.

The slowest window query came 744 ms after Escape at 8K with a 60 fps cap. [Six more 8K trials](flight-key-8k.csv) traced Wayland requests during motion, three at 30 and three at 60 fps. The client logged the key after 6–19 ms. SDL sent the empty buffer after 76–119 ms. The compositor query found no visible window after 79–123 ms. Tracing changes the workload. These repeats cannot tell us what delayed the earlier launch.

The [build record](flight-exit-builds.json) identifies all three builds of the Unreal player and their source revisions. The middle build has separate [opening](flight-opening-early.csv) and [Escape measurements](flight-key-early.csv) from before the fullscreen change. A preliminary high-resolution check took a full screenshot on each poll. This included the cost of copying the image. The smaller sample above separates the black capture from the window query. Six Unreal films and fourteen source pictures rendered again with the new executable matched their earlier files byte for byte. The fixed-step recording command kept Unreal’s original pipeline settings.

### The eye on a scaled display

At 14 seconds in Both eyes, Unreal filled the virtual 5120 × 2880 output at 125% scale with a 4096 × 2304 picture. Against a native still at output resolution, 6.54% of pixels differed by more than twelve levels in at least one channel. With SDL scaling to display pixels and a deferred fullscreen request, the largest difference was 1 level out of 255. Mean absolute channel error fell from 2.437844 to 0.000238.

An earlier test with the scaling setting alone left the focused 4K screen black beside a portrait output. With the original shortcut on a different pair, the window opened on the 5K display and missed Escape on the focused HD display. That trial timed out. In [protocol traces](flight-positions.csv), requesting fullscreen before the compositor placed the window gave SDL an explicit output. Asking the engine to switch modes during startup could also leave the picture at 1280 × 720. The live player starts windowed and asks SDL for fullscreen when its reported position changes, with a fallback after twelve game ticks. In all eight paired traces of this build the surface entered the display before the request and SDL left the choice of output to the compositor.

The [picture checks](flight-pixels.csv) cover 23 fullscreen launches with the revised player. Each used the viewing shortcut, waited for placement and held the shot. The focused window filled the requested output in all 23 cases. The other outputs stayed black. The first render target could be 1280 × 720. The settled target matched the mode. In 18 cases the whole captured picture matched exactly. The largest channel error across all cases was 2 levels out of 255. These tests include 125%, 150% and 200% scales, portrait, two ultrawide modes, 8K, stacked screens and each position on a three-screen desktop. The test checked a single fullscreen window on each chosen output. The native player handles a panorama.

Two attempts to send Escape during the initial connection of the virtual keyboard timed out. Neither client trace showed a key event. The repeat started the input tool after the surface entered an output. In [six startup checks](flight-early.csv) with verified Wayland key delivery, Escape arrived before the fullscreen request 2 times. No fullscreen request followed the end of the scene and no window returned after dismissal. These are virtual Sway results. Other compositor policies, unusual scale rounding and physical display transitions remain open.

### At the joins

Native, Godot 4.8 and Unreal 5.9 each drew the approach, glint, gaze, blink, far eye, release and return through both lenses. On the 3840 × 1600 film canvas and the uneven desk, each player drew 28 whole pictures and 28 tiled ones. The highest mean absolute channel difference against native was 0.000564 for Godot and 0.000000543 for Unreal on an eight-bit scale. The [engine comparisons](flight-compare.csv) include the individual panel regions, the wide dusk study and the 1080p controls.

The [EGL reference](flight-egl.csv) covers the 28 whole views plus four native 8K frames. The largest mean absolute channel difference was 0.2610. On [88 whole and tiled pairs](flight-edges.csv) the highest mean error in the eight pixels along each inside edge was 0.00063, using the largest channel difference per pixel. The 8K cut falls at column 3,841. All four 8K views matched exactly at that cut.

A separate check for byte equality failed when redrawing the first glint in EGL. In a [repeat of all 32 references](flight-redraws.csv), 74 pixels in the 8K glint differed. The other 31 pictures matched exactly. The greatest difference was one level in a channel on an eight-bit scale. All comparisons against the players kept the first reference.

On a private Wayland desktop the native player also held pictures on 9 arrangements, including a scaled pair, a stack with a gap, three wide screens and a four-panel wall. The [screen captures](flight-held.csv) compare 93 views with stills at each panel’s resolution. The largest mean difference was 0.0003. On the staggered pair the test raised the low panel, moved it down in two steps, restored the camera and opened the saved moments. Each full replay matched its reference PNG byte for byte.

### The light on the wings

The first and last columns of counts use Catchlight. The middle two use Both eyes. Each value counts pixels with weighted brightness above 179 in the native uncompressed [eye regions](flight-light.csv). At the gaze the left eye is listed first. The two eye regions are summed at the blink. The regions follow each eye at the given scale, so absolute counts vary with magnification and output size.

| Canvas | Glint at 720 | Gaze at 840 | Blink at 922 | Far eye at 966 |
| --- | ---: | ---: | ---: | ---: |
| Film | 4893 | 776 / 764 | 0 | 1389 |
| Uneven pair | 831 | 86 / 51 | 0 | 130 |
| 8K | 20882 | 2950 / 3032 | 0 | 5779 |

Each of 217 regions contained a projected group with at least 813 of the 820 eye birds on the canvas. Weighting red, green and blue by 0.2126, 0.7152 and 0.0722 respectively, no pixel in the measured PNG regions reached 254.5. At frame 922 both regions were dark in all the sampled views. These checks use SDR values on an eight-bit scale.

The first check expected the receding eye to have no bright pixels at frame 966. That failed on the uneven pair. In Both eyes the three players and EGL all showed two bright pixels there. In Catchlight all three players showed one and EGL showed none. The approaching eye held 133 and 130 respectively in the native player. Where both regions were available in a single picture, the approaching eye had over ten times as many bright pixels at frame 966.

The [shape check](flight-aspect.csv) follows the middle 90% of each eye group on each axis in Both eyes. It divides height by width at the blink and compares that ratio with the open eye. The exploratory target was below 70%. Five of six groups met it. The first eye on the film canvas reached 70.08%. The ratio includes the tilt of the brow and the turn of the head. This test and the light counts describe different parts of the gesture.

## Timing across displays

On a 60 fps flight the interval budget is 16.67 ms. The initial target puts at least 99% of presentation intervals within 1.25 times the budget, or 20.83 ms at this cap. The [five-minute controls](../2026-12-15/README.md#five-minutes-at-mixed-rates) showed why an average close to 60 fps can still conceal a stutter. The scheduling experiments below use separate builds. They do not set the timing policy of the live player.

### Portrait at half the refresh rate

At a 60 fps cap on a 120 Hz portrait output, 6,226 of 6,559 late intervals in the five-minute trial came between consecutive submissions that each drew both panels. The portrait window queued 99.922% of its intervals within tolerance, while the compositor reported 63.557% within tolerance.

For a [second control](portrait-control.csv), the portrait output ran both alone and with a 4K60 landscape neighbour. Each arrangement showed the moving scene or repeated the first texture while the clock and presentation requests continued. Each had three one-minute runs in varied order, ten seconds of warmup, a 60 fps cap and fixed full detail. The ranges are for the portrait view.

| Portrait 120 Hz | Content | fps | Client within tolerance, % | Presented within tolerance, % |
| --- | ---: | ---: | ---: | ---: |
| Alone | Full scene | 60.000–60.003 | 100.000–100.000 | 99.972–100.000 |
| Alone | Held texture | 60.000–60.000 | 100.000–100.000 | 100.000–100.000 |
| With 4K60 | Full scene | 59.991–59.999 | 100.000–100.000 | 50.042–62.267 |
| With 4K60 | Held texture | 59.989–60.000 | 100.000–100.000 | 72.215–72.576 |

Alone, the portrait view met the interval target with either picture. Next to the landscape display it missed even when both windows repeated a held texture. The landscape side of that control averaged 57.13–57.21 fps. Removing the work of animating and shading the flock did not remove the uneven pacing. This test cannot separate the costs of the client, driver and virtual compositor.

### What the panels show at once

A late frame can leave the two halves of a bird at different points in a turn. [World time across the desk](visible-time.csv) tracks the most recently presented picture on each output until a new one replaces it. A discard leaves the old picture in place. The measurement includes frames drawn in separate submissions. It starts when every output has presented a measured frame and ends at the earliest final presentation.

These two additional arrangements each ran for one minute. The [earlier pairs](../2026-12-15/README.md#what-the-two-panels-show-at-once) are preserved in the original record.

| Visible outputs | Cap | Same time, % | Mean gap, ms | p95, ms | p99, ms | Worst, ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Three 4K side by side, 60 Hz | 60 | 98.64 | 0.23 | 0.00 | 16.64 | 17.84 |
| Two stacked 4K, 60 Hz | 60 | 98.11 | 0.32 | 0.00 | 16.66 | 17.10 |

The gap runs from the earliest to the latest **world time** visible anywhere on the desk. A three-panel match requires all three pictures to show the same instant. Each gap is weighted by how long the compositor showed that combination. Each percentile gives the smallest gap covering at least that share of elapsed time. Equal world times can be rare on a pair that updates at different rates, even with smooth motion on both panels. These readings cannot predict how a physical join will look.

### A shared clock with staggered deadlines

A further [scheduling trial](phase-build.json) asked whether the pair can show the same instant while drawing at different times. The [experimental patch](phase.patch) applies to the source commit in that record. It can snap the flight to a common 60 fps clock while giving one panel a head start. If the chosen time would fall behind the last frame, the trial uses elapsed time. This code is separate from the review player.

The [complete scan](phase.csv) pairs a 4K 60 Hz landscape with a 1440 × 2560 portrait at either 120 or 144 Hz, using scales of 1.5 and 1.25. Both windows request 60 fps. Each short run warms for twelve seconds and measures the next 36. **Usual** leaves the deadlines alone. **Reverse** also presents the fast window first when both windows are ready together. Signed offsets are sixteenths of a frame. A positive number delays the portrait deadline, a negative number delays the landscape deadline and zero snaps the clock alone. Repeat with PULSE_STAGGER set to the signed integer for each offset. Leave it unset for both controls and set PULSE_FIRST to 1 only for Reverse.

For this scan an acceptable run needs at least 59.4 fps and 99% of presentation intervals within 20.83 ms on each panel, with no discards. The short runs met that screen at 4 of 9 settings at 120 Hz and 8 of 9 settings at 144 Hz. The table shows the controls, zero and the passing setting with the smallest mean gap at each rate. Where none passed, it shows the strongest interval result on the weaker panel. Each longer follow-up has its own row.

| Portrait Hz | Offset | Time, s | Lower fps | Within 125%, % | Same time | Mean, ms | p99, ms | Uneven steps |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 120 | Usual | 36 | 59.99 | 99.954 / 50.440 | 77.16% | 3.67 | 16.74 | 0 |
| 120 | Reverse | 36 | 60.00 | 100.000 / 100.000 | 0.00% | 12.73 | 14.02 | 0 |
| 120 | 0 | 36 | 59.99 | 99.954 / 50.764 | 78.16% | 3.64 | 16.67 | 0 |
| 120 | +8 | 36 | 59.99 | 100.000 / 99.305 | 89.50% | 1.75 | 16.67 | 1 |
| 144 | Usual | 36 | 59.98 | 99.907 / 99.166 | 68.81% | 4.91 | 16.87 | 0 |
| 144 | Reverse | 36 | 59.20 | 98.685 / 99.815 | 7.58% | 11.07 | 28.18 | 23 |
| 144 | 0 | 36 | 59.98 | 99.954 / 99.861 | 45.65% | 9.19 | 16.67 | 1 |
| 144 | +6 | 36 | 60.00 | 100.000 / 100.000 | 95.43% | 0.76 | 16.67 | 0 |
| 120 | Usual | 300 | 59.96 | 99.905 / 58.919 | 64.84% | 4.93 | 16.76 | 8 |
| 120 | +6 | 300 | 59.94 | 99.844 / 99.122 | 73.37% | 4.42 | 16.67 | 49 |
| 120 | +8 | 300 | 59.89 | 99.833 / 99.650 | 79.36% | 3.39 | 16.67 | 107 |
| 144 | +8 | 300 | 59.47 | 99.434 / 98.802 | 89.73% | 1.66 | 16.67 | 474 |
| 144 | +6 | 300 | 59.96 | 99.905 / 99.867 | 88.14% | 1.97 | 16.67 | 21 |
| 144 | Usual | 300 | 59.83 | 99.710 / 98.804 | 64.38% | 5.42 | 16.81 | 50 |
| 144 | +6 | 300 | 59.72 | 99.486 / 99.343 | 86.11% | 2.18 | 16.67 | 241 |
| 144 | Usual | 300 | 59.40 | 99.517 / 98.537 | 61.90% | 5.66 | 16.81 | 87 |
| 144 | +8 | 300 | 59.44 | 99.198 / 99.074 | 84.99% | 2.27 | 16.67 | 595 |
| 120 | +8 | 300 | 55.66 | 94.310 / 93.611 | 81.52% | 3.58 | 33.33 | 1953 |
| 120 | Usual | 300 | 59.29 | 99.418 / 56.831 | 64.77% | 4.67 | 17.31 | 193 |
| 120 | +6 | 300 | 59.61 | 99.491 / 98.300 | 73.65% | 4.34 | 16.67 | 231 |
| 120 | +6 | 300 | 59.97 | 99.906 / 99.617 | 81.23% | 3.12 | 16.67 | 8 |
| 120 | +8 | 300 | 59.56 | 99.603 / 99.508 | 80.49% | 3.22 | 16.67 | 237 |
| 120 | Usual | 300 | 59.99 | 99.944 / 58.942 | 64.75% | 5.02 | 16.76 | 0 |
| 144 | Usual | 300 | 59.94 | 99.816 / 98.605 | 63.47% | 5.38 | 16.80 | 16 |
| 144 | +8 | 300 | 59.96 | 99.956 / 99.950 | 86.38% | 2.27 | 16.67 | 25 |
| 144 | +6 | 300 | 58.86 | 99.711 / 99.575 | 87.69% | 2.13 | 16.67 | 151 |

Within 125% lists the landscape then portrait panel. Same time, mean and p99 measure the two pictures held on screen at each instant. Uneven steps count consecutive presented poses advancing by less than half a frame or more than one and a half frames across both views. See [individual delays](phase-delays.csv) for any recorded submission or presentation interval longer than two budgets.

Adaptive detail changed in `verifyphase2-144-8`, `verifyphase2-120-8`, `verifyphase3-120-8`. Across the runs, 8,213 of 737,600 presented pictures used reduced detail. The timing threshold does not account for this change. The adaptive target also reached 30 fps in `verifyphase2-120-8`. The timing comparison keeps the requested 60 fps budget throughout.

### Waiting for the other panel

If one screen is ready a moment before its neighbour, is there time to draw them together? The first build is the fullscreen player at `bab2ece49`. The [trial patch](redraw-test.patch) lets a ready view wait up to a quarter of a frame from the common deadline, at most 4.167 ms. The wait ends as soon as both views are ready. Each visible panel needs the same deadline and native refresh interval, a recent presentation call and either a pending or a ready redraw. The player skips the wait on the first frame, during pause, on mixed refresh rates and when drawing below the native rate.

The [pilot](redraw-pilot.patch) tried 0, 12, 25 and 40 percent of an interval, set through `FJORD_GRACE`. It followed the bank at 18:42.52 and a stretch of mist at 11:25. Three more pairs per shot compared zero with 25 percent in that pilot. The [builds](redraw-builds.json) identify the pack, executables and source. Each patch applies independently to the first build. The two runs in each subsequent pair used separate executables. The trial has a fixed delay limit and stricter checks on the other panels.

Three pairs per shot ran the ordinary clock with adaptive detail on two 4K 60 Hz outputs. Each visit warmed for 30 seconds and measured one minute centred on the mark. The middle pair for each shot reversed order. The columns for same pose, time more than 8 ms apart and mean pose difference each average the three runs. The fps and pacing columns give the lowest result on any panel. The last two columns count intervals and steps across both panels and all three visits.

| View | Build | Same pose | Over 8 ms | Mean gap (ms) | Lower fps | Within 125% | Late / intervals | Uneven steps |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Bank | First build | 95.66% | 2.90% | 0.438 | 59.72 | 98.995% | 128 / 21,534 | 30 |
| Bank | Trial | 98.14% | 1.77% | 0.266 | 59.75 | 99.051% | 124 / 21,545 | 24 |
| Mist | First build | 79.92% | 12.74% | 1.928 | 59.98 | 99.972% | 2 / 21,591 | 2 |
| Mist | Trial | 91.69% | 6.00% | 0.997 | 59.88 | 99.861% | 12 / 21,573 | 13 |

The trial kept the views on the same pose for longer in 6 of 6 pairs. It reduced the time spent more than 8 ms apart in 6 of 6 pairs. It had more late intervals in 3 of 6 pairs. An uneven step advances the world by less than half or more than one and a half frame budgets. A late interval exceeds 1.25 times the budget. The [full records](redraw-overlap.csv) also give the proportion submitted together. A single submission can still lead to different presentation times.

The [holds](redraw-holds.csv) count continuous spans over 8 ms apart. The longest unchanged set of pictures in each window has its own times for replay. The [closer checks](redraw-marks.csv) cover two, ten and twenty-four seconds around each selected mark. Use [the timing tool](../README.md#measure) with `--window` to set world-time boundaries on the first panel and `--gap-ms 8` to recover the holds. A separate calculation at every change of picture checked the percentages, durations and pose differences.

#### Different desks

Both builds passed the private Wayland checks for dismissal, blanking, removal, return, rotation and compositor failure. Short runs beginning at world second 924 used twelve seconds of warmup and 36 seconds of measurements. The table gives the percentage of presentation intervals within 1.25 budgets in panel order. The 30 fps cap applies to two 60 Hz views.

| Layout | First build (%) | Trial (%) |
| --- | ---: | ---: |
| Two 4K at 30 fps | 100.000 / 100.000 | 100.000 / 100.000 |
| Stacked 4K | 100.000 / 100.000 | 100.000 / 100.000 |
| Three 4K | 100.000 / 100.000 / 100.000 | 100.000 / 100.000 / 100.000 |
| 4K and portrait | 100.000 / 100.000 | 99.674 / 98.491 |
| 60 and 75 Hz | 100.000 / 99.041 | 99.954 / 99.312 |
| 60 and 120 Hz | 100.000 / 98.511 | 100.000 / 99.602 |
| 60 and 144 Hz | 99.954 / 90.272 | 100.000 / 90.907 |

The smaller 1440 × 2560 panel missed the target on the first portrait trial. Four more pairs repeated the identical shot, with each build going first twice. A visit counts toward a target only if both views reach it. The rate threshold of 59.4 fps is 99% of the cap. The fps range covers the slower view in each visit. The two percentages average the four visits.

| Portrait repeats | Interval target | At least 59.4 fps | Late / intervals | Lower fps | Same pose | Over 8 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| First build | 4 / 4 | 4 / 4 | 3 / 17,256 | 59.921–59.963 | 41.08% | 56.59% |
| Trial | 4 / 4 | 1 / 4 | 83 / 17,139 | 59.188–59.681 | 91.10% | 3.81% |

On the desk with two refresh rates, the 144 Hz output missed the interval target in both builds. The wait does not apply there.

#### Holding the flight

Three five-minute pairs followed the cove at 17:05, the mist at 11:25 and the Great Crow at 02:16.23. A final pair followed The Long Return for twenty minutes from world second 267. The trial ran first in the mist and on the long visit. Each measurement followed a minute of idle readings and one minute of warmup. These eight runs used the same dual 4K layout and 60 fps cap as the shorter pairs.

| View | Build | Same pose | Over 8 ms | Mean gap (ms) | Lower fps | Within 125% | Late / intervals | Uneven steps |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Cove | First build | 96.48% | 2.57% | 0.384 | 59.76 | 99.208% | 283 / 35,861 | 62 |
| Cove | Trial | 93.52% | 5.89% | 1.069 | 57.78 | 96.008% | 1,354 / 34,698 | 1,104 |
| Mist | First build | 97.97% | 1.78% | 0.323 | 59.75 | 99.816% | 61 / 35,846 | 18 |
| Mist | Trial | 98.08% | 1.69% | 0.295 | 59.81 | 99.833% | 59 / 35,879 | 24 |
| Great Crow | First build | 93.68% | 4.08% | 0.730 | 59.45 | 99.383% | 203 / 35,676 | 106 |
| Great Crow | Trial | 98.49% | 1.50% | 0.251 | 60.00 | 99.928% | 25 / 35,996 | 1 |
| Whole visit | First build | 95.27% | 3.64% | 0.595 | 59.30 | 98.731% | 1,739 / 142,361 | 1,037 |
| Whole visit | Trial | 96.35% | 3.15% | 0.543 | 59.47 | 99.166% | 1,129 / 142,786 | 633 |

| View | Build | Board W | Above idle W | Above idle Wh | Peak °C | Peak RSS (MiB) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Cove | First build | 124.2 | 90.2 | 7.52 | 57.6 | 469 |
| Cove | Trial | 120.7 | 96.9 | 8.07 | 57.9 | 468 |
| Mist | First build | 111.0 | 80.0 | 6.66 | 54.0 | 465 |
| Mist | Trial | 108.7 | 71.0 | 5.92 | 54.9 | 489 |
| Great Crow | First build | 107.2 | 66.9 | 5.57 | 58.1 | 464 |
| Great Crow | Trial | 108.5 | 70.6 | 5.88 | 53.2 | 465 |
| Whole visit | First build | 111.0 | 79.0 | 26.34 | 58.6 | 469 |
| Whole visit | Trial | 110.2 | 73.4 | 24.46 | 58.5 | 469 |

The [board readings](redraw-sensors.csv) include other graphics work and exclude panel power. Peak resident memory is for the player. Each long run supplies one observation on a shared desktop. The numbers cannot distinguish a scheduling effect from an intermittent change in load.

#### When the wing crosses

In Blue hour the Witness moves from one 4K view to another. Each [crossing](redraw-join.csv) warms for five seconds and measures two. The sampler follows the centre of the bird from 33.25 to 34.25 seconds. Six crossings per camera and build ran on two 60 Hz outputs. The two counts give the number of passes in which the centre was briefly present on both sides or briefly absent from both. Portions of the wings can remain visible throughout.

| Camera | Build | Both / Neither | Median (ms) | Longest (ms) | Largest split (px) | Mean (px) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Follow | First build | 2 / 4 | 0.1842 | 0.2006 | 36.3 | 0.40 |
| Follow | Trial | 0 / 6 | 0.1850 | 0.1955 | 36.3 | 0.42 |
| From shore | First build | 3 / 3 | 0.0012 | 3.8368 | 34.7 | 3.48 |
| From shore | Trial | 2 / 4 | 0.0974 | 0.2188 | 34.9 | 0.29 |

The two durations give the median and longest disagreement in each set of six. Largest split is the greatest distance between the two projected centres during a disagreement. Mean gives the average distance over the whole observed crossing window, weighted by time on screen, then averaged across the six passes.

The [longest disagreement](../README.md#a-moving-join-in-real-time) lasted 3.8368 ms on pass 2 of the first build with the From shore camera. At the largest split in that handoff the two flight times differed by 4.191 ms and the centres by 8.6 pixels. The flight time difference describes the poses. The handoff duration describes how long those views disagreed about the crossing.

For each crossing the player redrew both instants at 7680 × 2160 and as a pair of 3840 × 2160 views. The [strip checks](redraw-strips.csv) compare the central 128 columns. At equal times the worst difference within the central sixteen columns was 5 levels out of 255. For the longest handoff the mean difference between adjacent columns across the join was 7.61 with the reported poses and 1.75 with both halves at the left time. The calculation takes the largest absolute difference across RGB at each pixel and averages that value over 1,152 rows beginning 348 pixels down. The PNG digests cover a 2304 × 1152 crop centred on the join. A held image can exaggerate the impression of a brief disagreement.

[Panel intervals and world steps](redraw-panels.csv) · [Intervals over two budgets](redraw-delays.csv) · [Crossing intervals](redraw-join-panels.csv)

#### Which timing to keep

Keep the current player. The two screens held the same pose longer in all six short pairs with the wait, and it helped at the bank in the twenty-minute take. In the two seconds around The Stillness the trial showed the same pose for 93.65% of the time, with 5 late intervals out of 237. The first build managed 20.38%, with 90 late intervals out of 187.

The [detail changes](redraw-detail.csv) show why that result needs another look. In the long take the first build stepped down to medium near world second 1388.63, reached low detail near 1391.22 and returned to full near 1417.85. The trial stayed at full detail. In the shorter cove take the trial fell to low detail at the same bank and had 1,354 late intervals across the visit. The first build had 283. Neither the cause of those drops nor the effect on physical displays is settled.

On the portrait repeats the wait helped the two panels agree on the pose. Only one of four repeats with the wait reached 59.4 fps on both screens. A change to the default needs to keep the movement smooth as well as the poses together.

## The cost of individual birds

A patch of sky around each distant bird must fit the bill, body and wings at every point in a stroke. The [first measurements](../2026-12-15/README.md#drawing-the-distant-flock) compared each of two ways of fitting a rectangle with a square that covered the full reach of the wings.

### Drawing the distant flock

In a [direct comparison](quad-choice.csv) of the two fits each pair used the revised birds. A [second comparison](quad-flight.csv) paired the original birds and square with the revised birds and four fitted edges. The first group of three columns gives the direct comparison and the second group includes the art change. All values are GPU scene milliseconds. Each change is the median within pairs.

| 4K view in paired runs | Centred | Four edges | Change | Original birds | Revised with fit | Change |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Moonlight | 2.575 | 2.495 | -0.079 | 2.403 | 2.490 | +0.077 |
| From shore | 2.677 | 2.595 | -0.081 | 2.438 | 2.591 | +0.155 |
| Dense bank | 1.896 | 1.834 | -0.063 | 2.012 | 1.851 | -0.163 |

Four fitted edges were faster in all eighteen direct pairs, so the shared shader uses those bounds. Against the original birds this retained the dense bank’s advantage, with a small cost in the closer shots. The [coverage check](../../FLIGHT.md#check-the-shot) uses the full square as a reference.

The [three builds with fitted edges](fitted-builds.json) repeated the picture checks. For each of thirteen scenes at 1920 × 1080, Godot and Unreal drew a single view and two unequal views split at column 817. The [52 comparisons with native](fitted-pictures.csv) had a worst mean error of 0.2167 on the 0–255 scale. Against the [thirteen EGL references](fitted-egl.csv) the largest mean error in the native views was 0.2209.

The [nine layouts](fitted-panels.csv) kept every channel within 1 level at 589,056 edge samples. Through [300 frames at the join](fitted-crossing.csv) the projected centres were unchanged. Again two samples on the moving camera differed by more than five levels. The largest difference was 11. The [thirty held captures](fitted-hold.csv) on private Wayland outputs measured a worst mean error of 0.0122 in 24 full-size views and 0.480 in six views compared at one eighth the width and height. The player also passed removal, reconnection, rotation, blanking, dismissal and recovery in that session.

## What remains open

Take native Rust with wgpu into the next desktop trial. Its Wayland player already spans outputs at different scales. In [twenty minutes on one virtual 4K60 output](../2026-12-15/README.md#the-same-flight-on-wayland), peak process memory was 414 MiB for native, 1,311 MiB for Godot and 1,399 MiB for Unreal. All three met the interval target at full detail. Godot had the lowest measured board power above idle, 41.79 W against 44.55 W for native and 46.54 W for Unreal. A few watts in a single visit need a repeat. The [initial build and distribution notes](../2026-12-15/README.md#build-and-distribution) and [validation limits](../2026-12-15/README.md#capture-and-validation) still apply.

Unreal and Godot both offer editable camera, lighting and animation studies. The lighting studies put different work on the GPU. The tests cover opening, directing, saving and checking a short scene. They leave the choice of an artist workflow to a hands-on review. Neither an editor frame rate nor an offline film establishes screensaver performance.

The next decision needs a visual review of the still camera, the long quiet stretches and the two scales of the crow. Test the joins on physical displays, measure an integrated GPU and battery power, and check HDR and SDR together. Dismissal, blanking, suspend, failure and lock still need a CrowbarOS integration trial. The production engine, power limits and fallback quality remain open.
