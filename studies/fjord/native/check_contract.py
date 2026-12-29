"""Exercise the native player, packer and Studio bundler without a display or GPU."""

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import assets
import stage


def check_guide(guide, info, manifest):
    marker = "## Player option index"
    if marker not in guide:
        raise ValueError("Add the Player option index to native/README.md")
    section = guide.split(marker, 1)[1].split("\n## ", 1)[0]
    option_row = re.search(r"^\| *Player CLI *\|([^|]+)\|", section, re.MULTILINE)
    if not option_row:
        raise ValueError("Add the Player CLI row to the Player option index")
    documented_options = set(re.findall(r"`(--[\w-]+)`", option_row.group(1)))
    expected_options = set(info["options"])
    if documented_options != expected_options:
        raise ValueError(
            "Update the Player option index: "
            f"undocumented {sorted(expected_options - documented_options)}, "
            f"obsolete {sorted(documented_options - expected_options)}"
        )

    rows = dict(re.findall(r"^\| *`([^`\n]+)` *\|([^|\n]+)\| *$", guide, re.MULTILINE))

    def check_fields(label, obj):
        documented = set(re.findall(r"`(\w+)`", rows.get(label, "")))
        if documented != obj.keys():
            raise ValueError(
                f"Update {label} in native/README.md: "
                f"undocumented {sorted(obj.keys() - documented)}, "
                f"obsolete {sorted(documented - obj.keys())}"
            )

    check_fields("fjord --studio-info", info)
    check_fields("fjord inspect", manifest)
    for entry in manifest["files"]:
        check_fields("files[]", entry)


def fixture_record(player, pack):
    def output(*args):
        return subprocess.check_output(args, cwd=stage.HERE, text=True).strip()

    compiler = output("rustc", "-vV").splitlines()
    target = next(
        line.removeprefix("host: ") for line in compiler if line.startswith("host: ")
    )
    graph = json.loads(
        output(
            "cargo",
            "metadata",
            "--offline",
            "--locked",
            "--format-version",
            "1",
            "--filter-platform",
            target,
        )
    )
    return {
        "revision": output("git", "rev-parse", "HEAD"),
        "target": target,
        "compiler": compiler[0],
        "registry_packages": len(graph["packages"]) - 1,
        "Cargo.lock": stage.digest(stage.HERE / "Cargo.lock"),
        "fjord": stage.digest(player),
        "Fjord.pack": stage.digest(pack),
    }


def check_bundle(player, tracks, root):
    # Only the tracks are read by scene generation. Stand-ins for graphics
    # make this temporary pack unsuitable for rendering or distribution.
    for name in assets.ASSETS:
        if name == "tracks.bin":
            shutil.copyfile(tracks, root / name)
        else:
            (root / name).write_bytes(name.encode())
    pack = root / "Fjord.pack"
    assets.build(root, pack)
    record = fixture_record(player, pack)
    record_path = root / "record.json"
    record_path.write_text(json.dumps(record))

    bundle = root / "bundle"
    bundler = stage.HERE.parents[2] / "studio/bundle.py"
    subprocess.run(
        [sys.executable, "-BS", bundler, record_path, player, pack, bundle], check=True
    )
    staged = bundle / "player"
    for folder, pins in ((staged, "pair.sha256"), (bundle, "SHA256SUMS")):
        subprocess.run(
            ["sha256sum", "--check", "--strict", "--quiet", pins],
            cwd=folder,
            check=True,
        )
    for name in ("LICENSE", "THIRD-PARTY.txt", "COPYRIGHT-library.html"):
        if not (staged / name).stat().st_size:
            raise ValueError(f"Empty staged notice: {name}")
    info = json.loads(
        subprocess.check_output([staged / "fjord", "--studio-info"], timeout=5)
    )
    manifest = json.loads((staged / "Fjord.json").read_text())
    check_guide((stage.HERE / "README.md").read_text(), info, manifest)
    print(
        f"Checked {len(info['options'])} player options, {len(manifest['files'])} "
        f"manifest entries and notices for {record['registry_packages']} crates."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("player", type=Path)
    parser.add_argument("tracks", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        check_bundle(args.player, args.tracks, Path(folder))
