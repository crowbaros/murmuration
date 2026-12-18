import os
import subprocess
import tempfile
import unittest
from pathlib import Path


def stub(path, script):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/sh\nset -eu\n" + script + "\n")
    path.chmod(0o700)


class BuildLimits(unittest.TestCase):
    def test_worker_limit_applies_to_compilation_and_cooking(self):
        source = Path(__file__).with_name("build.sh")
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            engine = root / "source engine"
            tools = engine / "Engine/Build/BatchFiles"
            stub(tools / "Linux/Build.sh", 'printf "build %s\\n" "$*"')
            (tools.parent / "Build.version").touch()
            stub(
                engine / "Engine/Binaries/Linux/UnrealEditor-Cmd",
                'printf "cook %s\\n" "$*"\nexit 41',
            )
            stub(
                root / "cargo",
                'mkdir -p "$CARGO_TARGET_DIR/release"\ntouch "$CARGO_TARGET_DIR/release/libfjord_unreal.so"',
            )
            stub(root / "python3", "exit 0")
            for jobs, expected in [("", "6"), ("8", "8")]:
                result = subprocess.run(
                    ["bash", source, engine, root / "cook folder"],
                    check=False,
                    env={
                        **os.environ,
                        "PATH": f"{root}:{os.environ['PATH']}",
                        "CARGO_TARGET_DIR": str(root / "target"),
                        "FJORD_JOBS": jobs,
                    },
                    stdout=subprocess.PIPE,
                    text=True,
                    timeout=15,
                )
                self.assertEqual(result.returncode, 41)
                lines = result.stdout.splitlines()
                self.assertEqual(len(lines), 5)
                for target in lines[:4]:
                    self.assertIn(f"-MaxParallelActions={expected}", target.split())
                self.assertIn(f"-corelimit={expected}", lines[4].split())
