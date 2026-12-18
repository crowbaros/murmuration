#!/usr/bin/env python3
"""Check that a native player only asks for libraries supplied by Void."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path


VERSION = re.compile(rb"GNU C Library \(GNU libc\).*?version (\d+\.\d+)")
GLIBC = re.compile(r"GLIBC_(\d+\.\d+)")
INTERPRETER = re.compile(r"Requesting program interpreter: ([^\]]+)")
NEEDED = re.compile(r"Shared library: \[(.+?)\]")


def version(value: str) -> tuple[int, int]:
    major, minor = value.split(".", 1)
    return int(major), int(minor)


def required_glibc(version_info: str) -> tuple[int, int] | None:
    found = [version(match) for match in GLIBC.findall(version_info)]
    return max(found, default=None)


def supplied_glibc(libc: Path) -> tuple[int, int]:
    match = VERSION.search(libc.read_bytes())
    if not match:
        raise ValueError(f"could not read the Void glibc version from {libc}")
    return version(match.group(1).decode())


def check_glibc(required: tuple[int, int] | None, supplied: tuple[int, int]) -> None:
    if required is not None and required > supplied:
        raise ValueError(
            f"player needs glibc {required[0]}.{required[1]}, "
            f"but Void supplies {supplied[0]}.{supplied[1]}"
        )


def readelf(binary: Path, *args: str) -> str:
    return subprocess.run(
        ["readelf", *args, str(binary)],
        check=True,
        capture_output=True,
        text=True,
    ).stdout


def library_paths(root: Path) -> list[Path]:
    return [
        root / "lib",
        root / "lib64",
        root / "usr/lib",
        root / "usr/lib64",
    ]


def check(binary: Path, root: Path) -> None:
    headers = readelf(binary, "--version-info")
    needed = readelf(binary, "--dynamic")
    program = readelf(binary, "--program-headers")

    libc = next(
        (
            candidate
            for candidate in (
                root / "lib/libc.so.6",
                root / "lib64/libc.so.6",
                root / "usr/lib/libc.so.6",
            )
            if candidate.is_file()
        ),
        None,
    )
    if libc is None:
        raise ValueError(f"Void sysroot has no glibc: {root}")

    check_glibc(required_glibc(headers), supplied_glibc(libc))

    match = INTERPRETER.search(program)
    if not match:
        raise ValueError("player has no dynamic loader")
    loader = root / match.group(1).lstrip("/")
    if not loader.is_file():
        raise ValueError(f"Void sysroot is missing the dynamic loader {match.group(1)}")

    paths = library_paths(root)
    for name in NEEDED.findall(needed):
        if name == "linux-vdso.so.1":
            continue
        if not any((directory / name).is_file() for directory in paths):
            raise ValueError(f"Void sysroot is missing {name}")


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit(f"usage: {sys.argv[0]} PLAYER VOID_SYSROOT")
    check(Path(sys.argv[1]), Path(sys.argv[2]))


if __name__ == "__main__":
    main()
