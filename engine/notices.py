"""Collect the notices from the offline, locked build."""

import hashlib
import io
import json
import re
import shutil
import subprocess
import tarfile
import tomllib
from pathlib import Path

NOTICE = re.compile(
    "licen[cs]e|copying|copyright|unlicense|notice|authors|patents|legal", re.IGNORECASE
)
LICENCE = re.compile(
    r"(?:licen[cs]e|copying|unlicense)(?:[-.](?:MIT|APACHE|ZLIB|ISC|0BSD|BSD|UNICODE))?(?:\.(?:txt|md))?",
    re.IGNORECASE,
)
APACHE = {
    "profiling-1.0.18": "MIT OR Apache-2.0",
    "spirv-0.4.0+sdk-1.4.341.0": "Apache-2.0",
}
REGISTRY = "registry+https://github.com/rust-lang/crates.io-index"
# The reviewed crate embeds Cantarell 0.05 but ships only its own MIT licence.
CANTARELL_CRATE = "b6277f0217056f77f1d8f49f2950ac6c278c0d607c45f5ee99328d792ede24ec"


def read_crate(path, expected):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"wrong registry digest for {path.name}")
    texts = {}
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        for member in archive:
            name = Path(member.name)
            if not member.isfile():
                continue
            body = archive.extractfile(member).read()
            legal_directory = "/LICENSES/" in member.name
            protocol_source = name.suffix == ".xml" and b"<copyright" in body
            if NOTICE.search(name.name) or legal_directory or protocol_source:
                texts[member.name] = body
    return texts


def webp_notice(authors, rust):
    template = (rust / "licenses/MIT.txt").read_bytes()
    line = b"Copyright (c) <year> <copyright holders>"
    if template.count(line) != 1:
        raise ValueError("review the Rust MIT template for libwebp-sys")
    credits = ", ".join(authors)
    return template.replace(
        line, f"Copyright (c) {credits} and the libwebp-sys contributors".encode()
    )


def inventory(packages, locked, rust):
    """Keep nested notices too, including QuickJS, WebP and Wayland protocols."""
    texts = {}
    for pkg in sorted(packages, key=lambda p: (p["name"], p["version"])):
        name, version = pkg["name"], pkg["version"]
        if pkg["source"] != REGISTRY or not pkg["license"]:
            raise ValueError(f"review source and licence for {name}")
        package = f"{name}-{version}"
        source = Path(pkg["manifest_path"]).parent
        cache = source.parents[2] / "cache" / source.parent.name
        checksum = locked[name, version]
        copies = read_crate(cache / f"{package}.crate", checksum)
        if not any(
            Path(key).parent == Path(package)
            and LICENCE.fullmatch(Path(key).name)
            and body.strip()
            for key, body in copies.items()
        ):
            if APACHE.get(package) == pkg["license"]:
                copies[f"{package}/Apache-2.0"] = (
                    rust / "licenses/Apache-2.0.txt"
                ).read_bytes()
            elif (
                package in ("rquickjs-core-0.15.0", "rquickjs-sys-0.15.0")
                and pkg["license"] == "MIT"
            ):
                licence = texts.get(f"rquickjs-{version}/LICENSE")
                if not licence or not licence.strip():
                    raise ValueError(f"missing matching rquickjs notice for {package}")
                copies[f"{package}/MIT"] = licence
            elif (
                package == "libwebp-sys-0.9.6"
                and pkg["license"] == "MIT"
                and pkg["authors"]
            ):
                copies[f"{package}/wrapper"] = webp_notice(pkg["authors"], rust)
            else:
                raise ValueError(f"review missing notice for {package}")
        if name == "sctk-adwaita":
            terms = Path(__file__).with_name("Cantarell-OFL.txt").read_bytes()
            if checksum != CANTARELL_CRATE or not terms.strip():
                raise ValueError(f"review the embedded Cantarell font in {package}")
            copies[f"{package}/src/title/Cantarell-Regular.ttf (OFL-1.1)"] = terms
        texts[package] = (
            f"https://crates.io/crates/{name}/{version}\n"
            f"SHA-256 {checksum}\n{pkg['license']}\n"
        ).encode()
        texts.update(copies)
    return texts


def collect(here, record, folder):
    def output(*args):
        return subprocess.check_output(args, cwd=here, text=True).strip()

    compiler = output("rustc", "-vV").splitlines()
    if compiler[0] != record["compiler"] or f"host: {record['target']}" not in compiler:
        raise ValueError("use the compiler and standard library from the build")
    rust = Path(output("rustc", "--print", "sysroot")) / "share/doc/rust"
    graph = json.loads(
        output(
            "cargo",
            "metadata",
            "--offline",
            "--locked",
            "--format-version",
            "1",
            "--filter-platform",
            record["target"],
        )
    )
    packages = [p for p in graph["packages"] if p["id"] != graph["resolve"]["root"]]
    locked = {
        (p["name"], p["version"]): p["checksum"]
        for p in tomllib.loads((here / "Cargo.lock").read_text())["package"]
        if p.get("source") == REGISTRY
    }
    if not packages or len(packages) != record["registry_packages"]:
        raise ValueError("unexpected registry package count")
    texts = inventory(packages, locked, rust)
    with (folder / "THIRD-PARTY.txt").open("wb") as out:
        for label, body in texts.items():
            out.write(f"\n===== {label} =====\n\n".encode() + body + b"\n")
    shutil.copyfile(rust / "COPYRIGHT-library.html", folder / "COPYRIGHT-library.html")
