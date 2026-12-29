# Asset rights

The [MIT licence](LICENSE) covers the code and project documentation. Original Murmuration art, models, animation, textures, music and sound are offered under [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/) to the extent the contributors hold rights in them. See the [legal text](https://creativecommons.org/licenses/by/4.0/legalcode).

You may copy, adapt and redistribute those original assets, including commercially. Credit the named creator, link the source and licence, preserve supplied notices and indicate changes. Do not imply endorsement. The licence grants no trademark rights. Third-party material retains its own terms.

For the first concept series, a credit can read as follows.

> *The Fjord*, Murmuration contributors, [CrowbarOS / Murmuration](https://github.com/crowbaros/murmuration), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). AI-assisted concept art. Cropped for this edition.

Use the actual title and describe only changes you made. The [gallery](art/README.md) identifies the works and links to production notes. AI-generated elements may have different copyright status across jurisdictions. The licence only applies where rights exist.

## The Fjord

The [Dark water cover](studio/scenes/dark-water.jpg) and [One minute on the inlet](studies/fjord/trial/2026-12-29-inlet/README.md#credits) are by Murmuration contributors. The cover is a Studio illustration. The film joins six offline Vulkan recordings. See the [Studio title and illustration credits](studio/scenes/README.md#artwork-and-sources), [illustration checksums](studio/scenes/SHA256SUMS) and [film checksums](studies/fjord/trial/2026-12-29-inlet/SHA256SUMS).

- **Concepts and animation.** The [production notes](art/PROVENANCE.md) document the GPT Image 2 concepts, references and finishing. A private portrait informed the posture. No reference pixels are included. The [gallery checksums](art/SHA256SUMS) identify the review copies. [One Beat](studies/fjord/README.md#credits) describes the Blender models and motion. The [native credits](studies/fjord/native/README.md#credits) cover the Vulkan adaptation and the original synthesizer, made with assistance from OpenAI GPT-6.3-astra in Codex. The synthesizer uses no third-party samples.
- **Landscape.** Seven files from Poly Haven are [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). Greg Zaal and Jarod Guest made *Kloppenheim 06 (Pure Sky)*, Amal Kumar made *Marble Cliff 04* and Dimitrios Savva made *Rock Face 04*. The [scene notes](studies/fjord/source/ReadMe.txt) describe the grading and texture changes. The [input manifest](studies/fjord/inputs/files.json) gives sources and digests.
- **Moon.** For the [continuous flight](studies/fjord/FLIGHT.md#credits), contributors reprojected and graded the visible hemisphere using Ernie Wright’s [CGI Moon Kit](https://science.nasa.gov/svs/cgi-moon-kit/) at NASA’s Scientific Visualization Studio. The LROC WAC Color Mosaic comes from Arizona State University and Lunar Orbiter Laser Altimeter elevation data from NASA Goddard. See the [NASA media guidelines](https://www.nasa.gov/nasa-brand-center/images-and-media/). NASA does not endorse this project.

### Lunar source files

For a rebuild, download [lroc_color_2k.jpg](https://assets.science.nasa.gov/content/dam/science/cds/svs/a000000/a004700/a004720/lroc_color_2k.jpg) and [ldem_4_uint.tif](https://assets.science.nasa.gov/content/dam/science/cds/svs/a000000/a004700/a004720/ldem_4_uint.tif) from NASA. Both originals match the sizes and SHA-256 digests in the [lunar manifest](studies/fjord/inputs/lunar.json). The older URLs in that manifest now redirect to JPEG previews, even for the elevation map. The player checks the manifest as part of the pack.

### Other studies and software

For other films, follow the [dated study](studies/fjord/ARCHIVE.md) to its credits. The [Godot](studies/fjord/godot/README.md#credits), [Unreal](studies/fjord/unreal/README.md#credits-and-use) and [Lookout](studies/fjord/lookout/README.md#rights) studies document their own inputs and terms.

Before distributing a [staged native player](studies/fjord/native/README.md#stage-a-tested-pair), check its `Fjord.json` art manifest, `LICENSE`, `THIRD-PARTY.txt` and Rust `COPYRIGHT-library.html`. Keep the notices with the matching build. Studio’s [host dependencies](studio/README.md#run-the-standalone-archive) have their own licences.

## Bringing in an asset

Record the title, creator, source URL or project identifier, licence version, required notices, modifications and any references used. Include the relevant release or permission where needed. For generated material also record the tool, model, direction and input rights. Keep a digest for distributed files.

Third-party work retains its own terms. Verify permission to use, adapt and redistribute every included part, including fonts, samples, textures and model components. Resolve incompatible or unclear rights before inclusion. Project-wide terms cannot relicense someone else’s work.

Keep full production sources and heavyweight exports in versioned asset storage. Small review copies belong with their credits. Every downloadable pack should carry its own manifest, rights notices and verification data so that it can be checked offline.

## Storage decision for the engine trial

Measure the editable Blender sources, runtime packs and optional higher-resolution textures separately. Evaluate Cloudflare R2 as a possible host once the sizes and download patterns are known. Compare the cost of storage and delivery, version recovery, availability of old releases and the work needed to move to another host.

Keep source archives separate from published packs. Use stable content identifiers and hashes in scene files so a mirror or an offline copy can satisfy the same request. A release should pin a trusted manifest. The installed Fjord must keep playing if the host disappears.
