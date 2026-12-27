# The Fjord in Studio

## Six openings on the inlet

These are stills from the offline Vulkan player. Choose the grid on the picture in Studio or press **Ctrl+E**. **Watch** starts at the beginning. **Save still** starts at the time of the illustration. Each flight can continue past the picture.

| Opening | Light | Weather | Picture in world seconds | Look for |
| --- | --- | --- | ---: | --- |
| [Last light](last-light.jpg) | 383600 | Clearing | 19.5 | Two banks meet above a gap in the mountains |
| [March Moon](march-moon.jpg) | 4 March 2026, 05:35 UTC | Fair | 6.2 | The leading birds cross the Moon |
| [Low sun](low-sun.jpg) | 2 March 2026, 16:50 UTC | Fair | 2 | A wing opens above the spruce |
| [June morning](june-morning.jpg) | 8 June 2026, 10:05 UTC | Fair | 0 | The pale Moon hangs over a high bank of birds |
| [Squall](squall.jpg) | 91280 | Changing | 50 | A single cyan feather in the rain |
| [Long evening](long-evening.jpg) | 165900 | Changing | 60 | A corridor of birds opens beneath the Moon |

The calendar scenes use the fictional Fjord sky. The numbers in the Light column are starting times on the authored inlet clock. Each scene adds 2,048 steering birds. Squall uses seed 11322 and the other five use 9801. June morning has a fixed camera at 160% zoom, 16% across and 4% down the available travel. The other cameras move. Only Long evening includes scheduled spectacles. All six pictures use Normal pace, full light and no cue.

## Nine spectacles

Press **Ctrl+K** to choose which of these figures can appear. To call one up, select its name in **Spectacles**. For the view in its picture, use the light and weather below, 2,048 steering birds, seed 9801, a moving camera, Normal pace and full light. **Save still** and **Frame** open at the indicated time.

| Spectacle | Light | Weather | Picture in world seconds | Look for |
| --- | --- | --- | ---: | --- |
| [The Great Crow](great.jpg) | Last light | Clearing | 9.6 | A wing against the mountain |
| [The Eclipse](eclipse.jpg) | Moonlight | Fair | 12.6 | Moonlight between birds |
| [The Passage](passage.jpg) | Blue hour | Clearing | 10.4 | A corridor through the flock |
| [The Feather](plume.jpg) | Sunset | Clearing | 7.8 | Birds tracing the barbs of a feather |
| [The Stillness](still.jpg) | Blue hour | Fair | 9.6 | One crow moving through a suspended flock |
| [The Inversion](inversion.jpg) | Last light | Clearing | 7.8 | A reflection lifting off the water |
| [The Leviathan](leviathan.jpg) | Blue hour | Fair | 23.8 | A whale rising through mist |
| [The Awakening](awakening.jpg) | Sunset | Clearing | 22.4 | The flock looking back at you |
| [The Last Bird](last.jpg) | Blue hour | Clearing | 30.8 | The Witness on the ledge |

## Artwork and sources

*The Fjord — Six openings on the inlet*, *The Fjord — Nine spectacles* and [The Fjord title picture](../fjord.jpg) by Murmuration contributors, [CrowbarOS / Murmuration](https://github.com/crowbaros/murmuration). Original art under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) where rights exist. The [production credits](https://github.com/crowbaros/murmuration/blob/main/studies/fjord/native/README.md#credits), [scene and Moon notices](https://github.com/crowbaros/murmuration/blob/main/studies/fjord/FLIGHT.md#credits) and third-party terms apply. The staged player's `Fjord.json` includes the landscape and lunar source records.

OpenAI GPT-6.3-astra in Codex directed the existing Fjord assets with the native player at revision `acf35f973fcb7a105724493c35be84d798619555`. The Moon lights the corridor in Long evening. The directed Passage uses the low sun. ImageMagick 7.1.2-39 reduced each full 1920 × 1080 frame to a 960 × 540 JPEG with a Lanczos filter, 4∶4∶4 sampling and quality 91, removing metadata. [Checksums](SHA256SUMS) identify all fifteen review pictures.

The title picture is the fair-weather frame from the [native Vulkan comparison](https://github.com/crowbaros/murmuration/blob/main/studies/fjord/native/evidence/weather/fronts.webp), cropped to its top-left 800 × 450 view and converted to JPEG with ImageMagick. SHA-256 `c2dd4bc6c530e991de5f7858abe687c4082cf3211138ff41a4c2eb1261402903`.
