# Working on Murmuration

Read [the vision](VISION.md) and [the roadmap](ROADMAP.md) first. The current phase and review status are in the [README](README.md). A phase ends with the owner’s visual review. Keep plans, concept art, offline renders and measured real-time results clearly distinguished.

## Where decisions live

- Use [art direction](ART_DIRECTION.md) for camera, materials, sound and the Witness. Check the [worlds](WORLDS.md) and [spectacles](SPECTACLES.md) before choreographing a shot.
- Use [architecture](ARCHITECTURE.md) for responsibility boundaries and [performance](PERFORMANCE.md) for test conditions. Update the relevant guide in the same change as a lasting decision. Put the reasoning and alternatives in the pull request.
- Keep operating system policy in [CrowbarOS](https://github.com/crowbaros/crowbaros). A separate change there follows that repository’s instructions. Never give the renderer authority to authenticate a person or to prevent locking.

## Working agreement

Use a short-lived branch. Check the issue and any open pull requests before claiming work. Coordinate with the maintainer if someone else holds it. Make focused local commits. Push, open a pull request or merge only when the person directing the work asks. Keep main behind pull requests. Use a conventional title suitable for a squash commit.

Write for someone who has never seen the discussion. Keep personal details, credentials, private network data, machine identifiers, local paths and embedded location metadata out of public files and test output. Review the staged diff and author address. Never run outside contributions on someone’s personal hardware through CI.

Use the smallest check that can catch the error. A bug fix needs a failing regression test. For a documentation change check links, anchors and factual claims. For artwork check the full frame, fine detail and rights record. For motion include a clip and a static-camera alternative. For performance report measured conditions and what could not be tested. Preserve dated evidence and add a new record for a new result.

## Art and distribution

Follow [the rights policy](ASSETS.md). Keep editable production assets and large masters outside ordinary Git history. Do not leave raw frames on disk once the check that needs them is done, including from a one-off script. [Record the take](studies/fjord/trial/README.md#record-without-keeping-raw-frames) with its recipe and checksums instead. Check every dependency before redistribution. Record the creator, source, licence and modifications, including generation tools and input references where applicable. Review images should contain only the artwork.

## Pull requests

Explain the outcome, what someone can inspect, how it was checked and any limitations. Link the relevant comparison or evidence. Identify the model and harness for agent work. Never claim owner acceptance, a hardware result or a completed phase without that evidence.
