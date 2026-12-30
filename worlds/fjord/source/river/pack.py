import base64
import gzip
import hashlib
import json
import re
from pathlib import Path

import cv2 as cv
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = ROOT / "drafts/river"
ART = ROOT / "frames"


def delta_columns(data):
    rows = np.diff(data, axis=0, prepend=np.zeros_like(data[:1]))
    return rows.T.tobytes()


def vertex_blob(raw, stride=24):
    count, indices = map(int, np.frombuffer(raw, dtype="<u4", count=2))
    limit = 8 + stride * count
    data = np.frombuffer(raw, dtype="u1", offset=8, count=count * stride).reshape(
        count, stride
    )
    faces = np.frombuffer(raw, dtype="<u4", offset=limit)
    difference = np.diff(faces, prepend=np.uint32(0)).astype("<u4")
    assert len(faces) == indices
    assert np.array_equal(np.cumsum(difference, dtype="<u4"), faces)
    return raw[:8] + delta_columns(data) + difference.tobytes()


def shader_body(name):
    return re.sub(
        r'^#include "([a-z_]+\.glsl)"$',
        lambda match: (HERE / match[1]).read_text().rstrip(),
        (HERE / name).read_text(),
        flags=re.MULTILINE,
    )


def assemble():
    shaders = {
        k.name: shader_body(k.name)
        for k in sorted(HERE.iterdir())
        if k.suffix in (".vert", ".frag")
    }
    shaders["header"] = (HERE / "common.glsl").read_text()
    modules = []
    for k in [
        "calendar",
        "weather",
        "framing",
        "inspection",
        "alongside",
        "kin",
        "treeline",
        "cove",
        "narrows",
        "divide",
        "crosswind",
        "gathering",
        "falls",
        "promontory",
        "last",
        "director",
        "currents",
        "flight",
        "lookout",
        "vigil",
        "transport",
        "unpack",
        "course",
        "inlet",
    ]:
        source = (HERE / (k + ".mjs")).read_text()
        source = re.sub(
            r"^import\s*\{[^}]*\}\s*from\s*['\"][^'\"]*['\"];?",
            "",
            source,
            flags=re.MULTILINE,
        )
        exports = re.search(r"^export\s*(\{[^}]*\});?", source, re.MULTILINE)
        if exports:
            fields = exports[1]
            modules.append(
                "const "
                + fields
                + "=(()=>{\n"
                + source[: exports.start()]
                + "\nreturn "
                + fields
                + "\n})();"
            )
        else:
            modules.append(
                source.replace(
                    "__SHADERS__", json.dumps(shaders, separators=(",", ":"))
                )
            )
    merged = "\n".join(modules)
    assert "__SHADERS__" not in merged and "</script" not in merged
    return merged


def encode(raw):
    return base64.b64encode(raw).decode("ascii")


def credits(checksums):
    sources = ROOT / "inputs"
    rights = (HERE.parent / "ReadMe.txt").read_text().split("\nCredits\n")[1]
    provenance = {
        "title": "The Fjord · A continuous study",
        "author": "Murmuration contributors, CrowbarOS",
        "treatment": "Layered views of the Blender coast with eight inland ranges from the same scene, procedural atmosphere, water, a two-stage waterfall, rock, wooded headlands, spruce canopy, bird animation, photography and choreography in WebGL 2.",
        "artwork": rights.strip().splitlines(),
        "landscape": json.loads((sources / "files.json").read_text()),
        "moon": json.loads((sources / "lunar.json").read_text()),
        "code": (ROOT / "LICENSE").read_text(),
        "sha256": checksums,
    }
    return json.dumps(provenance, indent=2).replace("<", "\\u003c")


def document(frames, template="inlet.html", code=None):
    checksums = {}

    def asset(k, raw):
        checksums[k] = hashlib.sha256(raw).hexdigest()
        return (
            '<script type="application/octet-stream" id="asset-'
            + k
            + '">'
            + encode(raw)
            + "</script>"
        )

    parts = []
    for key in [
        "stone",
        "soundings",
        "weather",
        "reflection",
        "wind",
        "rock",
        "moon",
        "cape",
        "spur",
        "fronds",
        "skerries",
        "relief",
    ]:
        parts.append(asset(key, (DATA / (key + ".webp")).read_bytes()))
    for stem in [
        "clouds",
        "tracks",
        "school",
        "scouts",
        "spruce",
        "narrows",
        "divide",
        "stands",
        "cliff",
        "groves",
        "tide",
        "witness",
        "outlier",
        "witness-ao",
        "outlier-ao",
        "roost",
        "ledge",
        "unfold",
        "roost-ao",
        "ledge-ao",
    ]:
        name = stem[:-3] + ".ao" if stem.endswith("-ao") else stem + ".bin"
        blob = (DATA / name).read_bytes()
        if stem in ("witness", "outlier", "roost", "ledge"):
            blob = vertex_blob(blob)
        elif stem in ("narrows", "divide", "cliff"):
            blob = vertex_blob(blob, 16)
        elif stem == "tide":
            blob = (
                np.diff(np.frombuffer(blob, "<u4"), prepend=np.uint32(0))
                .astype("<u4")
                .tobytes()
            )
        elif stem in ("unfold", "clouds"):
            stride = 10 if stem == "unfold" else 2
            blob = delta_columns(np.frombuffer(blob, dtype="u1").reshape(-1, stride))
        elif stem.endswith("-ao") or stem == "school":
            stride = 40 if stem == "school" else 2
            blob = np.frombuffer(blob, dtype="u1").reshape(-1, stride).T.tobytes()
        parts.append(asset(stem, gzip.compress(blob, compresslevel=8, mtime=0)))
    raw = cv.imread(str(frames))
    image = cv.resize(raw, (3840, 1080), interpolation=cv.INTER_AREA)
    thumbnail = cv.imencode(".webp", image, [cv.IMWRITE_WEBP_QUALITY, 89])[1]
    checksums["poster"] = hashlib.sha256(thumbnail).hexdigest()
    poster = encode(thumbnail)
    source = (HERE / template).read_text()
    return (
        source.replace("@POSTER@", poster)
        .replace("@CREDITS@", credits(checksums))
        .replace("@CODE@", code or assemble())
        .replace("@ASSETS@", "\n".join(parts))
    )


if __name__ == "__main__":
    text = document(ART / "first-turn.png")
    target = ROOT / "The Fjord.html"
    part = target.with_suffix(".part.html")
    part.write_text(text)
    part.replace(target)
    print(target.name, len(text.encode()) // 1024, "KiB")
