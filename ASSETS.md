# Asset rights

The [MIT licence](LICENSE) covers the code and project documentation. Original Murmuration art, models, animation, textures, music and sound are offered under [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/) to the extent the contributors hold rights in them. See the [legal text](https://creativecommons.org/licenses/by/4.0/legalcode).

You may copy, adapt and redistribute those assets, including commercially. Credit the named creator, link the source and licence, preserve supplied notices and indicate changes. Do not imply endorsement. The licence grants no trademark rights.

For the first concept series, a credit can read as follows.

> *The Fjord*, Murmuration contributors, [CrowbarOS / Murmuration](https://github.com/crowbaros/murmuration), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). AI-assisted concept art. Cropped for this edition.

Use the actual title and describe only changes you made. The [gallery](art/README.md) identifies the works and links to production notes. AI-generated elements may have different copyright status across jurisdictions. The licence only applies where rights exist.

## Bringing in an asset

Record the title, creator, source URL or project identifier, licence version, required notices, modifications and any references used. Include the relevant release or permission where needed. For generated material also record the tool, model, direction and input rights. Keep a digest for distributed files.

Third-party work retains its own terms. Verify permission to use, adapt and redistribute every included part, including fonts, samples, textures and model components. Resolve incompatible or unclear rights before inclusion. Project-wide terms cannot relicense someone else’s work.

Keep full production sources and heavyweight exports in versioned asset storage. Small review copies belong with their credits. Every downloadable pack should carry its own manifest, rights notices and verification data so that it can be checked offline.

## Storage decision for the engine trial

Measure the editable Blender sources, runtime packs and optional higher-resolution textures separately. Evaluate Cloudflare R2 as a possible host once the sizes and download patterns are known. Compare the cost of storage and delivery, version recovery, availability of old releases and the work needed to move to another host.

Keep source archives separate from published packs. Use stable content identifiers and hashes in scene files so a mirror or an offline copy can satisfy the same request. A release should pin a trusted manifest. The installed Fjord must keep playing if the host disappears.
