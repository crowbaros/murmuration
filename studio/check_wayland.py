"""Exercise Studio on a private Wayland desktop with a fixture and optional player."""

import argparse
import json
import os
import runpy
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "studies/fjord/native/tests"))
from audio import SINK
from wayland import desktop


def matched(root, window, player, pack, until, picker):
    # All audio goes to a private byte sink, including on a misconfigured host.
    sink = root / "pw-cat"
    sink.write_text("#!/usr/bin/env python3\n" + SINK)
    sink.chmod(0o700)
    os.environ["PATH"] = str(root) + os.pathsep + os.environ["PATH"]
    window.options.player = str(player)
    window.options.pack = pack
    window.seed.set_value(9801)
    window.display_mode.set_selected(2)
    window.audio.set_active(True)
    initial = window.scene()
    window.watch()
    until(lambda: any(p.stat().st_size >= 19200 for p in root.glob("*.pcm")))
    assert not window.get_visible()
    subprocess.run(["swaymsg", "-q", '[app_id="murmuration"] focus'], check=True, timeout=4)
    subprocess.run(["wtype", "-s", "150", "-k", "Escape"], check=True, timeout=4)
    until(lambda: window.get_mapped() and window.process is None)
    assert window.scene() == initial and window.get_visible_dialog() is None
    (pcm,) = root.glob("*.pcm")
    assert any(pcm.read_bytes())
    (state,) = (root / "state/murmuration").glob("fjord-9801-*.json")
    saved = state.read_bytes()
    assert json.loads(saved)["clock"]["simulation_steps"] > 0
    print("Native panorama, one audio stream, Escape and persistent weather passed")

    # The saved still is a fresh directed rendering with no changes to state.
    window.weather.set_selected(1)
    scene = window.scene()
    path = root / "still.png"
    window.chosen(picker, None, (scene, 9.6))
    until(lambda: window.process is None)
    assert window.get_visible_dialog() is None
    data = path.read_bytes()
    assert data.startswith(bytes.fromhex("89504e470d0a1a0a"))
    assert data[16:24] == bytes.fromhex("0000078000000438")
    reference = root / "reference.png"
    subprocess.run(
        [
            player,
            "still",
            "--pack",
            pack,
            "--size",
            "1920x1080",
            "--flock",
            "2048",
            "--cue",
            "eclipse",
            "--weather",
            "fair",
            "--at",
            "9.6",
            "--output",
            reference,
        ],
        check=True,
        timeout=30,
    )
    assert reference.read_bytes() == data and state.read_bytes() == saved
    print("Native still matches the direct 1920 × 1080 render and leaves weather alone")


def exercise(root, env, real):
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

            timer = GLib.timeout_add(30000, loop.quit)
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
        window.get_visible_dialog().force_close()
        print("Launch failure leaves Studio available")
        try:
            if real.player:
                matched(root, window, real.player, real.pack, until, picker)
        finally:
            if window.process:
                window.process.force_exit()
                window.process.wait()
            window.destroy()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--player", type=Path)
    parser.add_argument("--pack", type=Path)
    args = parser.parse_args()
    if bool(args.player) != bool(args.pack):
        parser.error("Supply a matched --player and --pack together")
    with TemporaryDirectory() as folder:
        root = Path(folder)
        private = {
            "HOME": folder,
            "XDG_STATE_HOME": str(root / "state"),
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
            exercise(root, env, args)
