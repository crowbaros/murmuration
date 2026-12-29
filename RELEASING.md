# Preparing a Murmuration release · The Fjord

This is a checklist for [the first release](https://github.com/crowbaros/murmuration/issues/37). The [owner’s decision](ROADMAP.md#iii--create) covers the visual baseline. Keep the [measured limits](PERFORMANCE.md#phase-iii-hardware-record) in the release notes, including any untested configurations.

## Published v1.0.0 record

The v1.0.0 GitHub release is already published at [crowbaros/murmuration/releases/tag/v1.0.0](https://github.com/crowbaros/murmuration/releases/tag/v1.0.0). It contains the verified Void archive and the standalone Studio archive with their sidecar checksums. The lightweight Void tag points to `59f69e5`, while its pair record identifies the reviewed player build from `1772bfb`. These are distinct source and artifact references and the tag is unchanged. The Studio archive was verified separately after packaging. This checklist remains the procedure for a future release and does not move or recreate the published tag.

## Choose the build

After [the Void packaging work](https://github.com/crowbaros/murmuration/issues/25) and [the standalone Studio bundle](https://github.com/crowbaros/murmuration/issues/26) have merged, fetch `origin/main` and select a reviewed commit on it with passing checks. Record its full ID as `REV`. Use a clean checkout of that commit. Keep the archives and working files outside Git.

| Download | What to verify before tagging |
| --- | --- |
| Void screensaver for CrowbarOS Base | [Build against the Base sysroot](studies/fjord/native/README.md#build). Check the loader, libraries and glibc ceiling. [Stage the tested pair](studies/fjord/native/README.md#stage-a-tested-pair), repeat the [archive build](studies/fjord/native/README.md#package-a-void-build) and compare the bytes. Retain the approved nine-file SHA-256 inventory. |
| Standalone Linux/Wayland Studio | Set `VERSION` to the bare release number and use [the release bundler](studio/bundle.py) with `--release "$VERSION"` and a trusted player and pack record. Compare two builds. From a clean unpacked copy, check launch, Watch, Watch from, F12, scene sharing, still and clip export. Record the target, minimum glibc and [host requirements](studio/README.md). |

For each archive, compare the staged `edition.json`, player, pack and lockfile with the independently reviewed build record. Identify the exact source revision of each binary and any differences from `REV`. Inspect the file lists for unexpected files and private build paths. Never substitute checksums from earlier review builds.

## Check the downloads

In a fresh private directory `DIST`, put the two approved archives and the Studio sidecar. Set `VOID` and `STUDIO` to the two archive filenames, including `.tar.xz`. Set `VOID_SHA256` and `STUDIO_SHA256` to the expected hashes from the approved records. Copy the trusted Void inventory as `Fjord-files.sha256` in [this file order](studies/fjord/native/evidence/pair/2026-12-29-v1-void.sha256). That earlier inventory illustrates the format only. From the repository root, run this local check in Bash with GNU coreutils and tar.

```bash
set -euo pipefail
test "$(git rev-parse HEAD)" = "$REV"
test -z "$(git status --porcelain)"
git merge-base --is-ancestor "$REV" origin/main
python3 -BS -m unittest discover -s studies/fjord/trial -p test_phase_iii.py
(cd studio/scenes && sha256sum --check --strict --quiet SHA256SUMS)
(
  cd "$DIST"
  test "$VOID" != "$STUDIO"
  printf '%s  %s\n' "$VOID_SHA256" "$VOID" "$STUDIO_SHA256" "$STUDIO" |
    sha256sum --check --strict -
  printf '%s  %s\n' "$STUDIO_SHA256" "$STUDIO" | cmp - "$STUDIO.sha256"
  mkdir verify verify/void verify/studio
  tar -xJf "$VOID" -C verify/void
  tar -xJf "$STUDIO" -C verify/studio
  (
    cd verify/void
    sha256sum COPYRIGHT-library.html Cargo.lock Fjord.json Fjord.pack LICENSE \
      THIRD-PARTY.txt edition.json fjord pair.sha256 | cmp - ../../Fjord-files.sha256
    sha256sum --strict -c pair.sha256
  )
  app="verify/studio/${STUDIO%.tar.xz}"
  test "$(cat "$app/VERSION")" = "$VERSION"
  "$app/check"
  (cd "$app/player" && sha256sum --strict -c pair.sha256)
  cp verify/void/THIRD-PARTY.txt Fjord-THIRD-PARTY.txt
  cp "$app/player/THIRD-PARTY.txt" Studio-THIRD-PARTY.txt
  sha256sum "$VOID" "$STUDIO" "$STUDIO.sha256" Fjord-files.sha256 \
    Fjord-THIRD-PARTY.txt Studio-THIRD-PARTY.txt > SHA256SUMS
  sha256sum --check --strict SHA256SUMS
)
```

Stop on any discrepancy. Review [asset rights](ASSETS.md), the [MIT licence](LICENSE), [player and sound credits](studies/fjord/native/README.md#credits), [landscape and Moon sources](studies/fjord/FLIGHT.md#credits), [Studio credits](studio/scenes/README.md#artwork-and-sources) and [image digests](studio/scenes/SHA256SUMS). Keep `Fjord.json`, `LICENSE`, `COPYRIGHT-library.html` and the [dependency notices](studies/fjord/native/notices.py) in each player directory. Resolve any missing or incompatible terms before redistribution.

## Tag and publish future releases

The v1.0.0 release is already published. Do not rerun these tagging steps for it. For a future version, set `VERSION` to the bare new release number and `TAG=v${VERSION}`, then continue only after approval to tag and publish.

1. Fetch `origin/main` again and recheck the selected commit. Confirm `$TAG` is unused locally and on the remote. Create the annotated tag with `git tag -a "$TAG" "$REV" -m "Murmuration $TAG · The Fjord"`. Check `git rev-parse "$TAG^{commit}"` against `REV`, then push just `refs/tags/$TAG` to `origin`. Never move an existing release tag.
2. On [GitHub Releases](https://github.com/crowbaros/murmuration/releases), select that tag and title the draft **Murmuration $TAG · The Fjord**. List the targets, host requirements, source revisions and both archive SHA-256 values. Link to the tagged copies of the rights, credits, [v1 defaults](PERFORMANCE.md#fjord-v1-defaults) and [hardware record](PERFORMANCE.md#phase-iii-hardware-record).
3. Attach `SHA256SUMS` and every file it lists. Download the draft assets into an empty directory, compare the manifest with the approved copy and run `sha256sum --check --strict SHA256SUMS` there. Publish only after verification. Repeat the check on the published downloads.
4. Hand the versioned Void download URL, archive SHA-256 and verified file inventory to [CrowbarOS Base](ARCHITECTURE.md#desktop-idle-session-v1). Update its pins and test the installed image in a separate CrowbarOS pull request.
