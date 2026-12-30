import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import void_runtime


class VoidBuild(unittest.TestCase):
    def test_sysroot_applies_to_native_headers_as_well_as_linking(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            tools = root / "usr/bin"
            tools.mkdir(parents=True)
            (root / "usr/lib/pkgconfig").mkdir(parents=True)
            for name in (
                "x86_64-unknown-linux-gnu-gcc",
                "x86_64-unknown-linux-gnu-g++",
            ):
                (tools / name).touch(mode=0o755)
            # Stop at Cargo and inspect what the C and C++ build scripts inherit.
            cargo = tools / "cargo"
            cargo.write_text("#!/bin/sh\nenv\nexit 42\n")
            cargo.chmod(0o755)
            result = subprocess.run(
                [Path(__file__).with_name("build-void.sh")],
                cwd=root,
                check=False,
                env={
                    "PATH": f"{tools}:{os.defpath}",
                    "VOID_SYSROOT": str(root),
                    "CFLAGS_x86_64_unknown_linux_gnu": "-Os",
                    "CXXFLAGS_x86_64_unknown_linux_gnu": "-O2",
                    "PKG_CONFIG_PATH": "/host",
                    "PKG_CONFIG_PATH_x86_64_unknown_linux_gnu": "/host-target",
                    "PKG_CONFIG_PATH_X86_64_UNKNOWN_LINUX_GNU": "/host-target-upper",
                    "TARGET_PKG_CONFIG_PATH": "/host-target-generic",
                    "HOST_PKG_CONFIG_PATH": "/host-host",
                    "PKG_CONFIG_LIBDIR_x86_64_unknown_linux_gnu": "/host-libdir",
                    "TARGET_PKG_CONFIG_LIBDIR": "/host-libdir-generic",
                    "HOST_PKG_CONFIG_LIBDIR": "/host-libdir-host",
                    "PKG_CONFIG_SYSROOT_DIR_x86_64_unknown_linux_gnu": "/host-sysroot",
                    "TARGET_PKG_CONFIG_SYSROOT_DIR": "/host-sysroot-generic",
                    "HOST_PKG_CONFIG_SYSROOT_DIR": "/host-sysroot-host",
                    "PKG_CONFIG_PATH_x86_64-unknown-linux-gnu": "/host-hyphen",
                    "PKG_CONFIG_LIBDIR_x86_64-unknown-linux-gnu": "/host-hyphen-libdir",
                    "PKG_CONFIG_SYSROOT_DIR_x86_64-unknown-linux-gnu": "/host-hyphen-sysroot",
                    "CC_x86_64-unknown-linux-gnu": "/host-cc",
                    "CXX_x86_64-unknown-linux-gnu": "/host-cxx",
                    "CFLAGS_x86_64-unknown-linux-gnu": "--sysroot=/host-cflags",
                    "CXXFLAGS_x86_64-unknown-linux-gnu": "--sysroot=/host-cxxflags",
                    "CARGO_ENCODED_RUSTFLAGS": "-Clink-arg=--sysroot=/host-rustflags",
                },
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 42, result.stderr)
            env = dict(line.split("=", 1) for line in result.stdout.splitlines())
            flag = f"--sysroot={root}"
            self.assertIn(f"link-arg={flag}", env["RUSTFLAGS"])
            self.assertEqual(env["CFLAGS_x86_64_unknown_linux_gnu"], f"-Os {flag}")
            self.assertEqual(env["CXXFLAGS_x86_64_unknown_linux_gnu"], f"-O2 {flag}")
            self.assertFalse(env.get("PKG_CONFIG_PATH"))
            for name in (
                "PKG_CONFIG_PATH_x86_64_unknown_linux_gnu",
                "PKG_CONFIG_PATH_X86_64_UNKNOWN_LINUX_GNU",
                "TARGET_PKG_CONFIG_PATH",
                "HOST_PKG_CONFIG_PATH",
                "PKG_CONFIG_LIBDIR_x86_64_unknown_linux_gnu",
                "TARGET_PKG_CONFIG_LIBDIR",
                "HOST_PKG_CONFIG_LIBDIR",
                "PKG_CONFIG_SYSROOT_DIR_x86_64_unknown_linux_gnu",
                "TARGET_PKG_CONFIG_SYSROOT_DIR",
                "HOST_PKG_CONFIG_SYSROOT_DIR",
                "PKG_CONFIG_PATH_x86_64-unknown-linux-gnu",
                "PKG_CONFIG_LIBDIR_x86_64-unknown-linux-gnu",
                "PKG_CONFIG_SYSROOT_DIR_x86_64-unknown-linux-gnu",
                "CC_x86_64-unknown-linux-gnu",
                "CXX_x86_64-unknown-linux-gnu",
                "CFLAGS_x86_64-unknown-linux-gnu",
                "CXXFLAGS_x86_64-unknown-linux-gnu",
                "CARGO_ENCODED_RUSTFLAGS",
            ):
                self.assertFalse(env.get(name), name)

    def test_sysroot_with_whitespace_is_rejected_before_cargo(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "void root"
            root.mkdir()
            result = subprocess.run(
                [Path(__file__).with_name("build-void.sh")],
                cwd=root,
                check=False,
                env={"PATH": os.defpath, "VOID_SYSROOT": str(root)},
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 2)
            self.assertIn("whitespace", result.stderr)


class RuntimeContract(unittest.TestCase):
    def test_void_record_loader_and_libraries_must_match_the_root(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "void"
            library = root / "lib64"
            library.mkdir(parents=True)
            (library / "libc.so.6").write_bytes(
                b"GNU C Library (GNU libc) version 2.41"
            )
            record = {
                "target": "x86_64-unknown-linux-gnu",
                "void_root": "CrowbarOS Base x86_64",
                "glibc": "2.41",
                "required_glibc": "2.39",
            }
            sections = {
                "--version-info": "Name: GLIBC_2.39",
                "--dynamic": "Shared library: [libm.so.6]",
                "--program-headers": "[Requesting program interpreter: /lib64/ld.so]",
            }

            def check(**changes):
                with patch.object(
                    void_runtime, "readelf", side_effect=lambda _, key: sections[key]
                ):
                    void_runtime.check(root / "fjord", root, record=record | changes)

            with self.assertRaisesRegex(ValueError, "dynamic loader"):
                check()
            (library / "ld.so").touch()
            with self.assertRaisesRegex(ValueError, "missing libm"):
                check()
            # An absolute sysroot symlink can otherwise resolve on the build host.
            external = Path(folder) / "libm.so.6"
            external.touch()
            (library / external.name).symlink_to(external)
            with self.assertRaisesRegex(ValueError, "missing libm"):
                check()
            (library / external.name).unlink()
            (library / external.name).touch()
            check()
            for field in record:
                with (
                    self.subTest(field=field),
                    self.assertRaisesRegex(ValueError, "record"),
                ):
                    check(**{field: "wrong"})
            with (
                patch.dict(sections, {"--dynamic": ""}),
                self.assertRaisesRegex(ValueError, "directly linked"),
            ):
                check()
            sections["--version-info"] = "no symbol versions"
            with self.assertRaisesRegex(ValueError, "record"):
                check()

            sections["--version-info"] = "Name: GLIBC_2.44"
            with self.assertRaisesRegex(ValueError, "needs glibc 2.44"):
                check(required_glibc="2.44")

    def test_required_glibc_is_the_highest_symbol_version(self):
        info = "Name: GLIBC_2.35\nName: GLIBC_2.39\nName: GLIBC_2.34"
        self.assertEqual(void_runtime.required_glibc(info), (2, 39))

    def test_newer_glibc_symbols_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "needs glibc 2.44"):
            void_runtime.check_glibc(
                void_runtime.version("2.44"), void_runtime.version("2.41")
            )

    def test_equal_glibc_versions_are_allowed(self):
        void_runtime.check_glibc(
            void_runtime.version("2.41"), void_runtime.version("2.41")
        )

    def test_unversioned_binary_has_no_glibc_requirement(self):
        self.assertIsNone(void_runtime.required_glibc("no version section"))


if __name__ == "__main__":
    unittest.main()
