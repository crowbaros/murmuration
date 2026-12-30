"""Starting, timing, marking and cancelling a flight."""

import os
import subprocess
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

from wayland_checks.helpers import panorama, resize, visible_labels


def timer_controls(window, studio, until):
    from openings import SCENES

    def find(widget):
        if isinstance(widget, studio["Adw"].SplitButton):
            yield widget
        child = widget.get_first_child()
        while child:
            yield from find(child)
            child = child.get_next_sibling()

    (button,) = find(window)
    timer = window.lookup_action("timer")
    assert button.get_action_name() == "win.watch" and timer.get_state().get_int32() == 0
    menu = button.get_menu_model().get_item_link(0, "submenu")
    choices = [menu.get_item_attribute_value(i, "target", None) for i in range(menu.get_n_items())]
    assert [state.get_int32() for state in choices] == [0, 1, 5, 10, 20, 30, 60]

    def choose_item(*names):
        button.popup()
        until(button.get_popover().get_mapped)
        _, height, *_ = button.get_popover().measure(studio["Gtk"].Orientation.VERTICAL, -1)
        assert 0 < height <= 360, "Watch menu hides the idle controls on a small screen"
        args = [word for name in names for word in ("-k", name)]
        keys = subprocess.Popen(["wtype", "-s", "170", "-d", "100", *args, "-k", "Return"])
        until(lambda: keys.poll() is not None and not button.get_popover().get_mapped(), timeout=5)
        assert keys.returncode == 0

    original = window.scene()
    with patch.object(window, "launch") as start:
        for state in choices:
            timer.activate(state)
            minutes = state.get_int32()
            assert timer.get_state().get_int32() == minutes
            label = f"Watch {minutes} min" if minutes else "Watch"
            assert button.get_child().get_label() == label
            start.reset_mock()
            assert button.activate()
            until(lambda: start.called)
            start.assert_called_once()
            (args,) = start.call_args.args
            if minutes:
                assert args[-2:] == ["--stop-after", str(minutes * 60)]
            else:
                assert "--stop-after" not in args
            assert window.scene() == original
        assert "--stop-after" not in original.viewfinder().still("frame.png", 0)
        assert "--stop-after" not in SCENES[0].scene.opening()
        timer.activate(studio["GLib"].Variant.new_int32(1234))
        assert timer.get_state().get_int32() == 60
        timer.activate(choices[0])
        window.watch()
        assert "--stop-after" not in start.call_args.args[0]
        choose_item("Right", "Down", "Down")
        assert timer.get_state().get_int32() == 1
        timer.activate(choices[0])
    print("Watch timer applies only to playback and starts with no limit")

    with patch.object(window, "launch") as start:
        choose_item("Down")
        until(lambda: isinstance(window.get_visible_dialog(), studio["WatchFromDialog"]), 4)
        until(window.get_visible_dialog().get_mapped, 4)
        keys = subprocess.Popen(["wtype", "-s", "160", "-k", "Escape"])
        until(lambda: keys.poll() is not None and not window.get_visible_dialog(), 4)
        assert keys.returncode == 0 and window.scene() == original
        start.assert_not_called()
    preview = button.get_menu_model().get_item_link(2, "section")
    assert [
        preview.get_item_attribute_value(i, "action", None).get_string()
        for i in range(preview.get_n_items())
    ] == ["win.idle", "win.motion-wake"]
    motion = window.lookup_action("motion-wake")
    assert motion.get_state().get_boolean()
    timer.activate(choices[-1])
    window.paused.set_active(True)
    window.audio.set_active(True)
    chosen = window.scene()
    with patch.object(window, "launch") as start:
        for wake in (True, False):
            start.reset_mock()
            choose_item("Down", "Down")
            start.assert_called_once()
            args = start.call_args.args[0]
            assert args == chosen.idle_preview(
                Path(studio["GLib"].get_user_state_dir()) / "murmuration", wake_on_motion=wake
            )
            assert timer.get_state().get_int32() == 60 and window.scene() == chosen
            assert ("--ignore-pointer-motion" in args) != wake
            window.watch()
            args = start.call_args.args[0]
            assert "--idle" not in args and "--ignore-pointer-motion" not in args
            assert "--paused" in args and "--audio" in args and args[-1] == "3600"
            choose_item("Down", "Down", "Down")
            assert motion.get_state().get_boolean() != wake
    timer.activate(choices[0])
    keys = subprocess.Popen(["wtype", "-s", "160", "-M", "ctrl", "-k", "i", "-m", "ctrl"])
    until(lambda: keys.poll() is not None and not window.get_visible())
    assert keys.returncode == 0
    until(lambda: window.process is None and window.get_mapped())
    assert window.scene() == chosen and window.get_visible_dialog() is None
    window.paused.set_active(False)
    window.audio.set_active(False)
    assert window.scene() == original
    print("Ctrl+I plays a silent idle preview and leaves the next Watch unchanged")


def watch_from_controls(app, studio, options, until, real):
    from openings import WEATHER, camera_view

    settings = SimpleNamespace(player=str(real.player or options.player), pack=real.pack)
    window = studio["Studio"](app, settings)
    window.present()
    until(lambda: window.is_active() and window.get_width() > 0)

    def keys(*actions):
        proc = subprocess.Popen(["wtype", "-s", "160", "-d", "60", *actions])
        until(lambda: proc.poll() is not None, 5)
        assert proc.returncode == 0

    def editor():
        keys("-M", "ctrl", "-k", "t", "-m", "ctrl")
        dialog = window.get_visible_dialog()
        assert isinstance(dialog, studio["WatchFromDialog"])
        until(lambda: dialog.begin.get_width() > 0 and dialog.offset.get_delegate().is_focus(), 4)
        assert dialog.offset.get_selection_bounds() == (0, len(dialog.offset.get_text()))
        assert window.process is None
        return dialog

    try:
        original = window.scene()
        resize(window, until, 320, 360)
        dialog = editor()
        assert studio["choice"](dialog.front) == "Clearing" and not dialog.away.get_visible()
        front = next(
            label
            for label in visible_labels(dialog.front, studio["Gtk"])
            if label.get_text() == "Clearing"
        )
        assert not front.get_layout().is_ellipsized(), "The weather name is clipped"
        dialog.offset.set_text("20:00:01")
        assert not dialog.begin.get_sensitive() and dialog.offset.has_css_class("error")
        keys("-k", "Return", "-k", "Escape")
        until(lambda: window.get_visible_dialog() is None)
        assert window.scene() == original and not window.busy()
        refs = [w.weak_ref() for w in (dialog, dialog.offset, dialog.away, dialog.front)]
        del front, dialog
        until(lambda: all(ref() is None for ref in refs), 4)

        opening = WEATHER[2]
        window.apply_opening(opening.scene, opening)
        window.set_speed(37)
        window.fixed.set_active(True)
        opening = camera_view(opening, True)
        assert window.opening is opening and opening.scene.fixed
        window.timer.activate(studio["GLib"].Variant.new_int32(5))
        source = window.scene()
        dialog = editor()
        assert dialog.offset.seconds == opening.second and dialog.away.selected == 240
        dialog.offset.set_text("0:09:00")
        keys("-k", "Up")
        assert dialog.offset.get_text() == "0:09:01"
        dialog.away.emit("activated")
        guide = window.get_visible_dialog()
        until(lambda: guide.query is None and guide.history.samples, 5)
        guide.picks["Rain"].emit("clicked")
        guide.apply.emit("clicked")
        until(lambda: window.get_visible_dialog() is dialog)
        assert dialog.away.selected == 150 and window.away.selected == 240
        assert dialog.offset.grab_focus()
        with patch.object(window, "launch") as launch:
            keys("-k", "Return")
            until(lambda: not window.get_visible_dialog())
            expected = replace(source, weather_minute=150).watch("unused", offset=271 / 30)
            launch.assert_called_once_with(
                [*expected, "--stop-after", "300"],
                sky_input=None,
                photo_origin=replace(source, weather_minute=150),
            )
        assert window.scene() == source and window.opening is opening
        print("Ctrl+T changes one visit's time and weather while keeping the camera and timer")

        state = Path(studio["GLib"].get_user_state_dir()) / "murmuration"
        assert not state.exists()
        resize(window, until, 908, 714)
        window.display_mode.set_selected(3)
        source = window.scene()
        assert source.display == "Mirror" and not source.paused
        window.watch_from("20:00")
        keys("-k", "Return")

        def advancing():
            progress = window.progress
            bar = progress and progress.get_extra_child()
            return isinstance(bar, studio["Gtk"].ProgressBar) and 0 < bar.get_fraction() < 1

        until(advancing, 30)
        player = window.process
        assert (
            window.get_visible()
            and "Flying to the start" in window.progress.get_extra_child().get_text()
        )
        keys("-k", "Escape")
        until(lambda: window.process is None and not window.get_visible_dialog(), 5)
        assert player.get_identifier() is None and window.cancelled
        assert window.scene() == source and not state.exists() and not panorama()
        print("Escape during steering cancels the player before either screen opens")

        if real.player:
            from scene import command
            from snapshots import decode

            with TemporaryDirectory() as folder:
                still = Path(folder) / "Turn.png"
                subprocess.run(
                    command(real.player, real.pack, source.still(still, 271 / 30)),
                    check=True,
                    capture_output=True,
                    timeout=90,
                )
                expected = decode(still.read_bytes())
            window.watch_from("0:09:01")
            keys("-k", "Return")
            until(lambda: not window.get_visible() and panorama(), 40)
            subprocess.run(["swaymsg", "-q", "focus output HEADLESS-1"], check=True, timeout=4)

            def picture():
                frame = subprocess.check_output(
                    ["grim", "-t", "ppm", "-o", "HEADLESS-1", "-"], timeout=5
                )
                return frame.split(b"\n", 3)[-1]

            until(lambda: any(picture()), 5)
            assert picture() == expected
            held = window.process
            keys("-k", "F12")
            until(lambda: window.process is None and window.get_visible_dialog(), 10)
            review = window.get_visible_dialog()
            until(review.save.get_sensitive, 5)
            assert decode(os.pread(review.picture.fileno(), 16 << 20, 0)) == expected
            assert window.held and window.held.process is held
            review.discard.emit("clicked")
            until(lambda: not window.get_visible_dialog(), 4)
            until(lambda: held.get_identifier() is None, 5)
            assert held.get_successful() and not window.held
            assert window.scene() == source and window.opening is opening and not state.exists()
            print("Open paused and F12 reproduce frame 271 from shore at 37% speed")
    finally:
        if window.process:
            window.process.force_exit()
            window.process.wait()
        window.destroy()


def marked_controls(app, studio, options, real, root, until):
    """Send the time and weather beside Open paused without starting a visit."""
    from openings import WEATHER, camera_view
    from scene import Scene

    Gtk, GLib, Gio = studio["Gtk"], studio["GLib"], studio["Gio"]
    settings = SimpleNamespace(player=str(real.player or options.player), pack=real.pack)
    window = studio["Studio"](app, settings)
    window.present()
    until(lambda: window.is_active() and window.get_width() > 0)

    def share():
        keys = ["-M", "ctrl", "-M", "shift", "-k", "s", "-m", "shift", "-m", "ctrl"]
        process = subprocess.Popen(["wtype", "-s", "160", "-d", "40", *keys])
        until(lambda: process.poll() is not None, 5)
        assert process.returncode == 0

    def close():
        window.get_visible_dialog().close()
        until(lambda: not window.get_visible_dialog())

    def check_buttons(dialog):
        # A toast over a short sheet would hide both buttons.
        elapsed = []
        GLib.timeout_add(450, lambda: elapsed.append(True))
        until(lambda: elapsed)
        for button in (dialog.save, dialog.begin):
            valid, area = button.compute_bounds(window)
            x = area.get_x() + area.get_width() / 2
            y = area.get_y() + area.get_height() / 2
            target = Gtk.Widget.pick(window, x, y, Gtk.PickFlags.DEFAULT)
            assert valid and target and (target == button or target.is_ancestor(button)), (
                "Confirmation covered a button"
            )

    try:
        resize(window, until, 320, 360)
        window.watch_from("0:00:00")
        dialog = window.get_visible_dialog()
        until(lambda: dialog.offset.get_delegate().is_focus())
        share()
        light = window.get_visible_dialog()
        assert light.get_heading() == "Choose an opening light"
        until(lambda: light.get_mapped() and light.get_width() > 0)
        choice = next(
            label for label in visible_labels(light, Gtk) if label.get_text() == "Blue hour"
        )
        assert not choice.get_layout().is_ellipsized(), "The light name is clipped"
        with patch.object(window, "pick") as pick:
            light.emit("response", "save")
            light.force_close()
            selected = pick.call_args.args[1].scene
            assert selected.mark == "0:00:00" and selected.light == "Blue hour"
            assert "--moment" in selected.opening()
        until(lambda: window.get_visible_dialog() is dialog)
        assert window.scene() == Scene()
        close()
        window.apply_opening(Scene(light="Calendar", weather="Fair", custom_time=100))
        window.location = (0, 0)
        window.watch_from("0:07")
        dialog = window.get_visible_dialog()
        with patch.object(window, "pick") as pick:
            dialog.save.emit("clicked")
            warning = window.get_visible_dialog()
            assert "Private coordinates" in warning.get_body()
            warning.force_close()
            pick.assert_not_called()
        until(lambda: window.get_visible_dialog() is dialog)
        close()
        window.apply_opening(WEATHER[2].scene, WEATHER[2])
        window.set_speed(37)
        window.audio.set_active(True)
        window.display_mode.set_selected(3)
        source = window.scene()
        window.watch_from("20:00:01")
        dialog = window.get_visible_dialog()
        until(lambda: dialog.offset.get_delegate().is_focus())
        assert not dialog.save.get_sensitive() and not dialog.begin.get_sensitive()
        assert not dialog.capture.get_sensitive()
        assert dialog.activate_action("moment.clip", None)
        assert window.get_visible_dialog() is dialog
        dialog.away.set_minute(150)
        dialog.offset.set_text("0:09:01")
        assert dialog.capture.get_sensitive()
        for kind, key in (("clip", "r"), ("still", "s"), ("clip", None), ("still", None)):
            if key:
                dialog.offset.grab_focus()
                process = subprocess.Popen(
                    ["wtype", "-s", "140", "-M", "ctrl", "-k", key, "-m", "ctrl"]
                )
                until(lambda process=process: process.poll() is not None, 5)
                assert process.returncode == 0
            else:
                assert dialog.activate_action("moment." + kind, None)
            editor = window.get_visible_dialog()
            assert isinstance(editor, studio["CaptureDialog"])
            until(lambda editor=editor: editor.offset.get_width() and editor.get_mapped())
            assert editor.offset.get_text() == "0:09:01"
            if kind == "clip":
                assert editor.placement.get_subtitle() == "Frame 1 of 360"
                # Even the short sheet must show Place above the pinned footer.
                ok, area = editor.placement.menu.compute_bounds(editor)
                assert ok and area.get_height() > 0
                ok, hint = editor.hint.compute_bounds(editor)
                assert ok and area.get_y() + area.get_height() <= hint.get_y(), (
                    "Time away pushed Place under the footer"
                )
            # A shortcut for the underlying visit must never cover another editor.
            assert dialog.activate_action("moment.clip", None)
            assert window.get_visible_dialog() is editor
            with patch.object(window, "pick") as pick:
                editor.save.emit("clicked")
            request = pick.call_args.args[1]
            assert request.kind == kind and request.timecode and request.offset == 271 / 30
            assert request.scene == replace(source, weather_minute=150)
            until(lambda: window.get_visible_dialog() is dialog)
            window.saved(root / ("Turn" + request.suffix), request.kind)
            assert dialog.hint.get_text() == f"Saved {kind}"
            assert dialog.offset.get_text() == "0:09:01" and dialog.away.selected == 150
            assert window.scene() == source
        check_buttons(dialog)
        print("Stills and clips keep the time and weather chosen in Watch from")
        picker = Mock()
        with patch.object(Gtk, "FileDialog", return_value=picker):
            share()
        picker.set_initial_name.assert_called_once_with("Fjord at 0-09-01.json")
        _, _, complete, request = picker.save.call_args.args
        expected = replace(source, weather_minute=150, mark="0:09:01")
        assert request[1].scene == expected
        picker.save_finish.side_effect = GLib.Error.new_literal(
            Gtk.dialog_error_quark(), "Cancelled", Gtk.DialogError.DISMISSED
        )
        complete(picker, None, request)
        assert not window.busy() and window.get_visible_dialog() is dialog
        assert dialog.offset.get_text() == "0:09:01" and dialog.away.selected == 150
        assert window.scene() == source
        print("Saving a time keeps the clock and private sky local and survives cancellation")
        if not real.player:
            return

        path = root / "A new name.json"
        path.write_bytes(b"previous")
        picker.save_finish.side_effect = None
        picker.save_finish.return_value = Gio.File.new_for_path(str(path))
        with patch.object(Gtk, "FileDialog", return_value=picker):
            dialog.save.emit("clicked")
        _, _, complete, request = picker.save.call_args.args
        complete(picker, None, request)
        until(lambda: not window.busy() and window.get_visible_dialog() is dialog)
        original = path.read_bytes()
        assert Scene.from_opening(original) == replace(expected, audio=False, display="Window")
        assert not list(root.glob(".fjord-scene-*"))
        check_buttons(dialog)
        assert "0:09:01" in dialog.hint.get_text()
        close()
        window.set_speed(25)
        window.fixed.set_active(True)
        with patch.object(window, "launch", wraps=window.launch) as launch:
            assert window.open_file(path)
            until(lambda: not window.busy())
            launch.assert_called_once_with(["scene", "--replay", str(path)], edit=None)
        dialog = window.get_visible_dialog()
        assert isinstance(dialog, studio["WatchFromDialog"])
        assert dialog.offset.get_text() == "0:09:01" and dialog.away.selected == 150
        assert window.opening == camera_view(WEATHER[1], True)
        assert window.scene().fixed and window.scene().speed == 25
        assert window.scene().audio and window.scene().display == "Mirror"
        check_buttons(dialog)
        close()
        with patch.object(window, "pick") as pick:
            window.save_scene()
            ordinary = window.get_visible_dialog()
            ordinary.emit("response", "save")
            ordinary.force_close()
            assert pick.call_args.args[1].scene.mark is None
        until(lambda: not window.get_visible_dialog())
        for action in (window.watch_from, window.save, window.record):
            action()
            assert window.get_visible_dialog().offset.get_text() == "0:09:01"
            close()
        assert window.open_file(path, edit=("clip", "0:07:00"))
        until(lambda: not window.busy())
        assert window.get_visible_dialog().offset.get_text() == "0:07:00"
        close()
        window.away.save(240)
        window.watch_from()
        assert window.get_visible_dialog().offset.seconds == WEATHER[2].second
        close()
        assert path.read_bytes() == original and not panorama()
        print("A renamed scene restores the time and weather, waiting for an explicit start")
    finally:
        if window.process:
            window.process.force_exit()
            window.process.wait()
        window.destroy()


def cancel_startup(window, until):
    window.paused.set_active(True)
    window.watch()
    assert window.get_visible(), "A stalled player left Studio hidden"
    assert window.progress.get_heading() == "Opening The Fjord…"
    stalled = window.process
    window.progress.close()
    until(lambda: window.process is None)
    assert stalled.get_if_signaled(), "Cancel let the stalled player run to completion"
    assert window.get_mapped() and window.get_visible_dialog() is None
    window.paused.set_active(False)
    print("Startup can be cancelled before a player window appears")


def watch_and_return(window, env, until):
    keys = subprocess.Popen(
        ["wtype", "-s", "150", "-d", "40", "-M", "ctrl", "-k", "Return", "-m", "ctrl"],
        env=env,
    )
    until(lambda: not window.get_visible())
    keys.wait(timeout=4)
    assert keys.returncode == 0
    until(lambda: window.get_mapped() and window.process is None)
    print("Watch hides Studio and restores the same controls")


def launch_failures(window, options, root, until):
    window.watch()
    until(lambda: window.process is None)
    assert window.get_visible_dialog().get_heading() == "The Fjord stopped"
    window.get_visible_dialog().force_close()

    options.player = str(root / "missing")
    window.watch()
    assert window.get_visible() and window.process is None
    assert window.get_visible_dialog().get_heading() == "Could not start The Fjord"
    window.get_visible_dialog().force_close()
    print("Launch failure leaves Studio available")
