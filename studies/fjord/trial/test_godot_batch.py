import socket
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from godot_batch import run_batch
from measure import wayland


class GodotExit(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        root = Path(work.name)
        (root / "config").write_text(wayland.CONFIG)
        sock = socket.socket(socket.AF_UNIX)
        self.addCleanup(sock.close)
        address = str(root / "sway-ipc.0.1.sock")
        sock.bind(address)
        self.env = {
            "XDG_RUNTIME_DIR": str(root),
            "WLR_BACKENDS": "headless",
            "SWAYSOCK": address,
        }
        self.log = (root / "log").open("w")
        self.addCleanup(self.log.close)
        self.command = ["godot", "--disable-render-loop"]
        self.child = MagicMock()
        self.child.__enter__.return_value = self.child
        self.child.poll.return_value = 0
        self.calls = []

    def exercise(self, messages, status=0):
        def wait(timeout=None):
            if timeout is None or not messages:
                return status
            print(messages.pop(0), file=self.log, flush=True)
            raise subprocess.TimeoutExpired(self.command, timeout)

        self.child.wait.side_effect = wait
        with (
            patch("subprocess.Popen", return_value=self.child),
            patch(
                "godot_batch.output_rate", side_effect=lambda *a: self.calls.append(a)
            ),
        ):
            run_batch(self.command, env=self.env, stdout=self.log, count=2, timeout=90)

    def test_finished_batch_gets_a_display_event_then_exits_cleanly(self):
        self.exercise(["completed 2", ""])
        self.assertEqual(self.calls, [(self.env, 75), (self.env, 60)])

    def test_waits_for_clean_exit_even_on_recovery(self):
        with self.assertRaises(subprocess.CalledProcessError):
            self.exercise(["completed 2", ""], 1)
        self.assertEqual(self.calls, [(self.env, 75), (self.env, 60)])

    def test_timeout_restores_the_original_mode_and_rejects_the_images(self):
        with self.assertRaises(subprocess.TimeoutExpired):
            self.exercise(["completed 2", "", ""])
        self.assertEqual(self.calls, [(self.env, 75), (self.env, 60)])

    def test_quick_exit_does_not_change_the_output(self):
        self.exercise(["completed 2"])
        self.assertFalse(self.calls)

    def test_does_not_use_the_previous_attempt_or_an_inexact_job_count(self):
        for bad in ("completed 20", "failed", "ERROR: error\ncompleted 2"):
            with self.subTest(bad=bad):
                print("completed 2", file=self.log)
                with self.assertRaises(RuntimeError):
                    self.exercise([bad, "", ""])
                self.assertFalse(self.calls)

    def test_only_the_trial_compositor_can_receive_a_refresh_change(self):
        for key in ("WLR_BACKENDS", "XDG_RUNTIME_DIR", "SWAYSOCK"):
            with self.subTest(key=key), patch.dict(self.env, {key: "other"}):
                self.exercise(["completed 2"])
                self.assertFalse(self.calls)
