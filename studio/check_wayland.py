"""Exercise GTK and subprocess handling on a private desktop with a silent fixture."""

import os
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "studies/fjord/native/tests"))
from wayland import desktop


def exercise(root, env):
    # Import GTK only after switching to the private compositor.
    with patch.dict(os.environ, env, clear=True):
        studio = runpy.run_path(str(HERE / "murmuration-studio"), run_name="studio")
        GLib, Gio, Adw = (studio[name] for name in ("GLib", "Gio", "Adw"))
        app = Adw.Application(flags=Gio.ApplicationFlags.NON_UNIQUE)
        app.register()
        player = root / "test player"
        player.write_text("""#!/usr/bin/env python3
from pathlib import Path
import sys
import time

assert '--audio' not in sys.argv
if sys.argv[1] == 'still':
    Path(sys.argv[sys.argv.index('--output') + 1]).write_bytes(b'new')
time.sleep(0.3)
""")
        player.chmod(0o700)
        options = SimpleNamespace(player=str(player), pack=None)
        window = studio["Studio"](app, options)
        window.present()

        def until(test):
            loop = GLib.MainLoop()

            def poll():
                if not test():
                    return GLib.SOURCE_CONTINUE
                loop.quit()
                return GLib.SOURCE_REMOVE

            timer = GLib.timeout_add(8000, loop.quit)
            GLib.timeout_add(10, poll)
            loop.run()
            assert test(), "GTK transition timed out"
            GLib.source_remove(timer)

        until(lambda: window.get_width() > 0)
        assert window.scene() == studio["Scene"]()
        window.spectacles.set_selected(3)
        window.pace.set_selected(1)
        assert window.scene().spectacles == "None" and window.scene().fixed
        window.pace.set_selected(0)
        assert window.scene().spectacles == "The Eclipse" and not window.scene().fixed
        window.seed.set_value(2**32 - 1)
        assert window.scene().seed == 2**32 - 1

        keys = subprocess.Popen(
            ["wtype", "-s", "150", "-d", "40", "-M", "ctrl", "-k", "Return", "-m", "ctrl"],
            env=env,
        )
        until(lambda: not window.get_visible())
        keys.wait(timeout=4)
        assert keys.returncode == 0
        until(lambda: window.get_mapped() and window.process is None)
        print("Watch hides Studio and restores the same controls")

        path = root / "still.png"
        picker = Mock()
        picker.save_finish.return_value = Gio.File.new_for_path(str(path))
        settings = studio["Scene"](weather="Fair"), 0
        for outcome in ("cancel", "save", "fail"):
            path.write_bytes(b"old")
            if outcome == "fail":
                options.player = "/usr/bin/false"
            window.chosen(picker, None, settings)
            if outcome == "cancel":
                window.progress.close()
            until(lambda: window.process is None)
            assert path.read_bytes() == (b"new" if outcome == "save" else b"old")
            if outcome == "fail":
                assert window.get_visible_dialog().get_heading() == "The Fjord stopped"
                window.get_visible_dialog().force_close()
        print("Only a successful render replaces an existing still")

        options.player = str(root / "missing")
        window.watch()
        assert window.get_visible() and window.process is None
        assert window.get_visible_dialog().get_heading() == "Could not start The Fjord"
        window.destroy()
        print("Launch failure leaves Studio available")


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        root = Path(folder)
        private = {
            "HOME": folder,
            "PATH": os.environ["PATH"],
            "LD_LIBRARY_PATH": os.environ.get("LD_LIBRARY_PATH", ""),
            "GSETTINGS_BACKEND": "memory",
            "DBUS_SESSION_BUS_ADDRESS": f"unix:path={root}/none",
            "GDK_BACKEND": "wayland",
            "GTK_A11Y": "none",
            "GSK_RENDERER": "cairo",
            "GIO_USE_VFS": "local",
        }
        with patch.dict(os.environ, private, clear=True), desktop(root, root) as env:
            exercise(root, env)
