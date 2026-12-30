"""Exercise Studio on a private Wayland desktop with a fixture and optional player."""

import argparse
import importlib
import os
import runpy
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "engine/tests"))
from wayland import keyboard_desktop
from wayland_checks.clips import clip_review_controls, place_clip_controls
from wayland_checks.closing import (
    release_captures,
    release_controls,
    release_illustrations,
    time_entry_resize,
)
from wayland_checks.exports import (
    clip_outcomes,
    frame_export,
    interrupted_export,
    open_picker,
    preview_controls,
    retake_controls,
    still_outcomes,
)
from wayland_checks.helpers import waiter
from wayland_checks.layout import reflow_controls, release_during_resize, screen_controls
from wayland_checks.levels import (
    clip_sound_controls,
    flight_controls,
    highlight_controls,
    sound_controls,
    speed_controls,
)
from wayland_checks.native import matched, save_turn
from wayland_checks.openings import (
    comfort_controls,
    illustrated_controls,
    opening_controls,
    paired_controls,
)
from wayland_checks.picture_times import picture_time_controls, picture_time_failures
from wayland_checks.pictures import camera_controls, picture_controls, snapshot_controls
from wayland_checks.seasons import calendar_controls, seasonal_controls, weather_controls
from wayland_checks.spectacles import shortcut_controls, spectacle_controls, spectacle_time_controls
from wayland_checks.watching import (
    cancel_startup,
    launch_failures,
    marked_controls,
    timer_controls,
    watch_and_return,
    watch_from_controls,
)


def load_studio():
    # The scenarios look up Studio's classes and GTK modules in this dictionary.
    # Run the real entry point first, then add the modules behind it.
    studio = runpy.run_path(str(HERE / "murmuration-studio"), run_name="studio")
    for name in (
        "scene",
        "captures",
        "clip_review",
        "rows",
        "snapshot",
        "watch_from",
        "window",
    ):
        studio.update(vars(importlib.import_module(name)))
    return studio


def contrast_controls(studio):
    style = Mock()
    style.get_high_contrast.return_value = True
    css = studio["appearance"](style)
    assert ".world" in css.to_string() and "window.studio" not in css.to_string()
    signal, refresh = style.connect.call_args.args
    assert signal == "notify::high-contrast"
    for contrast in (False, True, False):
        style.get_high_contrast.return_value = contrast
        refresh()
        assert ".world" in css.to_string()
        assert ("window.studio" in css.to_string()) != contrast
    print("High contrast keeps the title legible and follows live preference changes")


def sample_pictures(studio, root):
    texture = studio["Gdk"].Texture.new_from_filename(str(HERE / "fjord.jpg"))
    assert texture.save_to_png(str(root / "sample.png"))
    pix = studio["GdkPixbuf"]
    for size in {p.preview for p in studio["PICTURE_SIZES"]}:
        w, h = map(int, size.split("x"))
        sample = pix.Pixbuf.new(pix.Colorspace.RGB, False, 8, w, h)
        sample.fill(0x1B303FFF)
        assert sample.savev(str(root / f"{size}.png"), "png", [], [])
    sample = pix.Pixbuf.new(pix.Colorspace.RGB, False, 8, 1080, 1920)
    sample.fill(0x204459FF)
    assert sample.savev(str(root / "portrait.png"), "png", [], [])


def exercise(root, env, real):
    # Import GTK only after switching to the private compositor.
    with patch.dict(os.environ, env, clear=True):
        studio = load_studio()
        GLib, Gio, Adw = (studio[name] for name in ("GLib", "Gio", "Adw"))
        app = Adw.Application(flags=Gio.ApplicationFlags.NON_UNIQUE)
        app.register()
        contrast_controls(studio)
        sample_pictures(studio, root)
        player = root / "test player"
        shutil.copyfile(HERE / "wayland_checks/fake_player.py", player)
        player.chmod(0o700)
        options = SimpleNamespace(player=str(player), pack=None)
        window = studio["Studio"](app, options)
        window.present()

        until = waiter(GLib)
        until(lambda: window.is_active() and window.get_width() > 0)
        assert window.scene() == studio["Scene"]()
        release_illustrations(window, until)
        release_captures(window, until)
        release_controls(window, until)
        timer_controls(window, studio, until)
        time_entry_resize(app, studio, options, until)
        spectacle_time_controls(app, studio, options, until, real)
        watch_from_controls(app, studio, options, until, real)
        picture_time_controls(app, studio, options, real, root, until)
        picture_time_failures(app, studio, options, root, until)
        place_clip_controls(app, studio, options, until)
        marked_controls(app, studio, options, real, root, until)
        comfort_controls(app, studio, options, root, until)
        opening_controls(app, studio, real, root, until)
        shortcut_controls(app, studio, options, until)
        screen_controls(app, studio, options, until, real)
        snapshot_controls(app, studio, options, root, until, real)
        release_during_resize(app, studio, options, until)
        reflow_controls(app, studio, options, until)
        illustrated_controls(app, studio, options, until)
        seasonal_controls(app, studio, options, until)
        paired_controls(app, studio, options, until)
        weather_controls(app, studio, options, until, real)
        spectacle_controls(app, studio, options, until)
        window.present()
        # The dark screen can still have compositor focus when the other
        # Studio windows close. Direct the virtual keyboard to the survivor.
        subprocess.run(["swaymsg", "-q", f"[pid={os.getpid()}] focus"], check=True, timeout=4)
        camera_controls(root, window, until)
        picture_controls(app, studio, options, root, until)
        frame_export(app, studio, options, until)
        retake_controls(app, studio, options, root, until, real)
        preview_controls(app, studio, options, root, until, real)
        clip_review_controls(app, studio, options, root, until, real)
        clip_sound_controls(app, studio, options, until)
        speed_controls(window, until)
        highlight_controls(window, until)
        sound_controls(window, studio, until)
        flight_controls(window)
        calendar_controls(window, studio, until)
        window.seed.set_value(2**32 - 1)
        assert window.scene().seed == 2**32 - 1

        cancel_startup(window, until)
        watch_and_return(window, env, until)

        path = root / "still.png"
        picker = Mock()
        picker.save_finish.return_value = Gio.File.new_for_path(str(path))
        settings = studio["Export"](studio["Scene"](weather="Fair"), "still")
        open_picker(window, studio, root, path, picker, until)
        still_outcomes(window, options, root, path, picker, settings, until)

        options.player = str(player)
        clip_outcomes(window, studio, root, picker, until)
        options.player = "/usr/bin/false"
        picker.save_finish.return_value = Gio.File.new_for_path(str(path))

        interrupted_export(window, studio, path, settings)
        launch_failures(window, options, root, until)
        try:
            if real.player:
                matched(root, window, real.player, real.pack, until, picker, studio)
                save_turn(app, studio, root, real, until)
            window.pick(picker, settings)
            _, cancellation, complete, request = picker.save.call_args.args
            window.close()
            assert cancellation.is_cancelled()
            complete(picker, None, request)
            assert window.process is None
            print("A closed window ignores late chooser results")
        finally:
            if window.process:
                window.process.force_exit()
                window.process.wait()
            window.destroy()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--player", type=Path)
    parser.add_argument("--pack", type=Path)
    parser.add_argument(
        "--require-clip-playback",
        action="store_true",
        help="require GTK to play and seek H.264 clips with and without AAC stereo",
    )
    args = parser.parse_args()
    if bool(args.player) != bool(args.pack):
        parser.error("Supply a matched --player and --pack together")
    if args.require_clip_playback and not args.player:
        parser.error("Supply a matched --player and --pack to check clip playback")
    with TemporaryDirectory() as folder:
        root = Path(folder)
        private = {
            "HOME": folder,
            "XDG_CONFIG_HOME": str(root / "preferences"),
            "XDG_STATE_HOME": str(root / "state"),
            "PATH": os.environ["PATH"],
            "LD_LIBRARY_PATH": os.environ.get("LD_LIBRARY_PATH", ""),
            "GSETTINGS_BACKEND": "memory",
            "DBUS_SESSION_BUS_ADDRESS": f"unix:path={root}/none",
            "GDK_BACKEND": "wayland",
            "GTK_A11Y": "none",
            "GSK_RENDERER": "cairo",
            "GIO_USE_VFS": "local",
            "GST_PLUGIN_FEATURE_RANK": "fakeaudiosink:512,pulsesink:0,alsasink:0,pipewiresink:0",
            "PULSE_SERVER": f"unix:{root}/no-pulse",
            "PIPEWIRE_REMOTE": "studio-no-audio",
            "ALSA_CONFIG_PATH": str(root / "alsa.conf"),
        }
        (root / "alsa.conf").write_text("pcm.!default { type null }\n")
        with patch.dict(os.environ, private, clear=True), keyboard_desktop(root, root) as env:
            exercise(root, env, args)
