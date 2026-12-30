# The Fjord’s sources

Everything the engine and its pack need to know about the Fjord starts here.

| Path | What it holds |
| --- | --- |
| [source](source) | The Blender scene, bird anatomy, flock paths and procedural terrain. [Its notes](source/ReadMe.txt) hold the credits embedded in every pack. |
| [source/river](source/river) | The choreography modules, shaders and exporters for continuous flight, with their Node and graphics checks |
| [inputs](inputs) | Checksums, creators and licences for the landscape and Moon images. Download the images yourself. Git ignores them. |
| [fjord.assets](fjord.assets) | The files a pack must contain |

The [engine](../../engine/README.md) compiles the shaders and the choreography in `source/river` into the player. A change to either gives saved scenes a new flight identity. See [the script boundary](../../ARCHITECTURE.md#the-script-boundary) before editing them.

To rebuild the artwork, [prepare the Blender scene](../../studies/fjord/README.md#rebuild-the-scene) in a working copy, then [build the flight](../../studies/fjord/FLIGHT.md#build). Every script looks for `drafts` and `inputs` beside `source`, so a copy of this folder works anywhere. [The motion tests](../../studies/fjord/FLIGHT.md#check-the-shot) need only Python, Node.js and a C++ compiler.
