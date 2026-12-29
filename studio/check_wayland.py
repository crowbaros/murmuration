"""Exercise Studio on a private Wayland desktop with a fixture and optional player."""

import argparse
import fcntl
import json
import os
import runpy
import shutil
import subprocess
import sys
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "studies/fjord/native/tests"))
from audio import SINK
from wayland import keyboard_desktop


def panorama():
    def visit(node):
        if node.get("visible") and node.get("app_id") == "murmuration":
            return True
        return any(visit(child) for child in node["nodes"] + node.get("floating_nodes", []))

    tree = json.loads(subprocess.check_output(["swaymsg", "-rt", "get_tree"], timeout=4))
    return {n["name"] for n in tree["nodes"] if visit(n)} == {"HEADLESS-1", "HEADLESS-2"}


def choose(window, picker, settings):
    window.pick(picker, settings)
    _, _, complete, request = picker.save.call_args.args
    complete(picker, None, request)


def fields_in(widget, adw):
    def entries(widget):
        if isinstance(widget, adw.PreferencesRow):
            yield widget.get_title(), widget
        else:
            child = widget.get_first_child()
            while child:
                yield from entries(child)
                child = child.get_next_sibling()

    return dict(entries(widget))


def viewfinder(window, until):
    window.frame_button.emit("clicked")
    assert window.progress.get_heading() == "Preparing the view…"
    until(lambda: window.process is None, timeout=90)
    dialog = window.get_visible_dialog()
    until(lambda: dialog.finder.get_width() > 0)
    return dialog


def screen_controls(app, studio, options, until, real):
    from openings import SCENES

    settings = SimpleNamespace(player=str(real.player or options.player), pack=real.pack)
    window = studio["Studio"](app, settings)
    window.present()
    until(lambda: window.is_active() and window.get_width() > 0)
    left, right = "HEADLESS-1", "HEADLESS-2"

    def sway(action):
        subprocess.run(["swaymsg", "-q", action], check=True, timeout=5)

    def key(name):
        proc = subprocess.Popen(["wtype", "-s", "170", "-k", name])
        until(lambda: proc.poll() is not None, timeout=4)
        assert proc.returncode == 0

    def edit():
        window.screens.emit("clicked")
        dialog = window.get_visible_dialog()
        until(lambda: dialog.diagram.get_width() > 0 and dialog.query is None, timeout=5)
        assert dialog.names == (left, right)
        return dialog

    def close(dialog, button):
        button.emit("clicked")
        until(lambda: window.get_visible_dialog() is None and not dialog.watchers)
        assert dialog.query is None and dialog.pending is None and dialog.deadline is None

    try:
        assert not window.screens.get_visible()
        window.display_mode.set_selected(1)
        assert not window.screens.get_visible()
        window.display_mode.set_selected(2)
        assert window.screens.get_visible()
        dialog = edit()
        assert dialog.diagram.active == [True, True] and dialog.apply.get_sensitive()
        assert not dialog.reset.get_sensitive()
        first, second = dialog.diagram.layout()
        assert first.film == second.film and first.sample == second.sample
        until(dialog.checks[0].is_focus, timeout=4)
        key("space")
        until(lambda: dialog.diagram.active == [False, True], timeout=4)
        box = second.screen
        dialog.diagram.press(None, 1, box.x + box.width / 2, box.y + box.height / 2)
        assert not dialog.apply.get_sensitive()
        assert not any(item.film for item in dialog.diagram.layout())
        dialog.reset.emit("clicked")
        assert dialog.diagram.active == [True, True]
        dialog.checks[1].set_active(False)
        key("Escape")
        until(lambda: window.get_visible_dialog() is None and not dialog.watchers)
        assert window.scene().show_on == ()
        dialog = edit()
        dialog.checks[1].set_active(False)
        close(dialog, dialog.apply)
        assert window.scene().show_on == (left,)
        assert window.display_mode.get_subtitle() == "1 screen"
        window.display_mode.set_selected(0)
        window.apply_opening(SCENES[0].scene, SCENES[0])
        assert window.show_on == (left,) and "--show-on" not in window.scene().watch("state")
        window.display_mode.set_selected(3)
        window.display_mode.set_use_subtitle(True)
        assert window.opening == SCENES[0]
        assert window.display_mode.get_subtitle() == "Mirror"
        window.display_mode.set_use_subtitle(False)
        dialog = edit()
        assert dialog.diagram.mirror and dialog.diagram.active == [True, False]
        scroll = dialog.get_child().get_content().get_vadjustment()
        assert scroll.get_upper() <= scroll.get_page_size(), "Mirror hid a screen row"
        if real.player:
            assert [s.reported for s in dialog.diagram.screens] == [(1920, 1080), (1440, 900)]
        dialog.checks[1].grab_focus()
        until(dialog.checks[1].is_focus, timeout=4)
        sway(f"output {right} transform 90")
        until(
            lambda: dialog.diagram.screens[1].area.width == 720 and dialog.query is None, timeout=6
        )
        assert dialog.checks[1].is_focus(), "rotation moved focus to a different screen"
        if real.player:
            assert dialog.diagram.screens[1].reported == (900, 1440)
        assert dialog.diagram.active == [True, False]
        sway(f"output {right} pos -720 -100")
        until(lambda: dialog.names == (right, left), timeout=5)
        assert dialog.diagram.active == [False, True] and dialog.checks[0].is_focus()
        key("space")
        until(lambda: dialog.diagram.active == [True, True], timeout=4)
        key("space")
        until(lambda: dialog.diagram.active == [False, True], timeout=4)
        sway(f"output {right} pos 1920 0")
        until(lambda: dialog.names == (left, right) and dialog.query is None, timeout=5)
        assert dialog.diagram.active == [True, False] and dialog.checks[1].is_focus()
        dialog.reset.emit("clicked")
        a, b = dialog.diagram.layout()
        if real.player:
            assert [s.reported for s in dialog.diagram.screens] == [(1920, 1080), (900, 1440)]
            assert a.film == a.screen and b.film.height < b.screen.height
        dialog.checks[1].set_active(False)
        sway(f"output {right} disable")
        until(lambda: dialog.names == (left,), timeout=6)
        assert dialog.picked == {left}
        sway(f"output {right} enable transform normal pos 1920 0")
        until(lambda: dialog.names == (left, right), timeout=6)
        assert dialog.diagram.active == [True, False]
        close(dialog, dialog.apply)
        saved = window.scene()
        assert saved.show_on == (left,) and saved.display == "Mirror"
        window.show_on = ("MISSING",)
        window.watch()
        error = window.get_visible_dialog()
        assert error.get_heading() == "No selected screen is connected"
        assert "MISSING" not in error.get_body() and window.process is None
        error.force_close()
        until(lambda: not window.get_visible_dialog())
        window.show_on = saved.show_on
        if real.player:
            window.paused.set_active(True)
            window.watch()
            until(lambda: not window.get_visible() and panorama(), timeout=40)

            def lit(which):
                frame = subprocess.check_output(["grim", "-t", "ppm", "-o", which, "-"], timeout=5)
                return any(frame.split(b"\n", 3)[-1])

            until(lambda: lit(left) and not lit(right), timeout=8)
            sway(f"focus output {right}")
            key("Escape")
            until(lambda: window.get_mapped() and window.process is None, timeout=8)
            assert window.scene() == replace(saved, paused=True)
            assert window.get_visible_dialog() is None
            assert all(name.encode() not in window.diagnostics for name in (left, right))
            print(
                "Native Mirror shows the selected screen and accepts Escape from the black screen"
            )
        dialog = edit()
        dialog.reset.emit("clicked")
        close(dialog, dialog.apply)
        assert not window.show_on

        def measure():
            dialog.measure.emit("clicked")
            until(lambda: dialog.editor and dialog.editor.diagram.get_width() > 0, timeout=4)
            assert window.get_visible_dialog() == dialog.editor
            return dialog.editor

        def place(editor):
            editor.width.grab_focus()
            editor.width.select_region(0, -1)
            typed = subprocess.Popen(["wtype", "-s", "150", "480", "-k", "Tab"])
            until(lambda: typed.poll() is not None and editor.width.get_value() == 480, timeout=4)
            assert typed.returncode == 0
            editor.top.set_value(40)
            assert editor.width.get_subtitle() == "Height · 270 mm"
            tile = editor.diagram.layout()[1].screen
            editor.diagram.press(None, 1, tile.x + tile.width / 2, tile.y + tile.height / 2)
            assert editor.selector.get_selected() == 1
            editor.width.set_value(320)
            editor.left.set_value(479)
            assert not editor.done.get_sensitive() and "overlap" in editor.note.get_text()
            editor.left.set_value(501)
            assert editor.done.get_sensitive()
            editor.left.set_text("500")
            assert editor.width.get_subtitle() == "Height · 200 mm"
            editor.done.emit("clicked")
            until(lambda: not dialog.editor, timeout=4)
            assert window.get_visible_dialog() == dialog and dialog.measurements
            a, b = dialog.diagram.layout()
            assert a.film == b.film
            assert abs((b.screen.x - a.screen.x) / a.screen.width - 500 / 480) < 1e-7
            # The taller measured diagram must leave both rows visible
            # when the window has room for them.
            scroll = dialog.get_child().get_content().get_vadjustment()
            assert scroll.get_upper() <= scroll.get_page_size(), "measurement hid a screen row"

        window.display_mode.set_selected(2)
        with patch.dict(os.environ, SCREEN_QUERY="sizes"):
            dialog = edit()
            until(dialog.measure.get_sensitive, timeout=4)
            editor = measure()
            editor.width.set_value(700)
            key("Escape")
            until(lambda: not dialog.editor, timeout=4)
            assert not dialog.measurements
            place(measure())
            close(dialog, dialog.cancel)
            assert not window.scene().measurements
            dialog = edit()
            place(measure())
            close(dialog, dialog.apply)
            marks = window.scene().measurements
            assert [m.value() for m in marks] == [left + ",0,40,480,270", right + ",500,0,320,200"]
            window.apply_opening(SCENES[-1].scene, SCENES[-1])
            assert window.scene().measurements == marks
            assert window.scene().watch("state").count("--screen-mm") == 2
            assert not any(s in a for s in (left, right) for a in window.scene().opening())
            window.display_mode.set_selected(3)
            dialog = edit()
            assert not dialog.measure.get_visible() and not dialog.automatic.get_visible()
            assert "--screen-mm" not in window.scene().watch("state")
            close(dialog, dialog.apply)
            window.display_mode.set_selected(2)
            dialog = edit()
            editor = measure()
            assert editor.width.get_value() == 480
            sway(f"output {right} pos 1980 0")
            until(lambda: editor.changed_layout and not editor.done.get_sensitive(), timeout=5)
            assert "Screens changed" in editor.note.get_text()
            editor.cancel.emit("clicked")
            until(lambda: not dialog.editor, timeout=4)
            sway(f"output {right} pos 1920 0")
            until(lambda: dialog.logical[1].area.x == 1920 and dialog.query is None, timeout=5)
            assert dialog.measurements == marks
            if real.player:
                # Put a new output first in the desktop order. Leave it
                # dark and check that clicks still reach the numbered row.
                sway("create_output")
                until(lambda: len(dialog.names) == 3, timeout=5)
                extra = next(n for n in dialog.names if n not in (left, right))
                try:
                    sway(f"output {extra} mode 1280x720 pos -1280 0")
                    until(
                        lambda: dialog.names == (extra, left, right) and dialog.query is None,
                        timeout=5,
                    )
                    assert "Desktop layout" in dialog.caption.get_text()
                    dialog.checks[0].set_active(False)
                    assert dialog.diagram.indices == [1, 2]
                    tile = dialog.diagram.layout()[0].screen
                    dialog.diagram.press(None, 1, tile.x + tile.width / 2, tile.y + tile.height / 2)
                    assert dialog.picked == {right}
                    dialog.checks[1].set_active(True)
                    assert dialog.diagram.indices == [1, 2]
                    dialog.reset.emit("clicked")
                finally:
                    sway(f"output {extra} disable")
                until(lambda: dialog.names == (left, right) and dialog.query is None, timeout=6)
                assert dialog.caption.get_text() == "Measured layout"
            dialog.automatic.emit("clicked")
            close(dialog, dialog.apply)
            assert not window.scene().measurements
            assert "--screen-mm" not in window.scene().watch("state")
        print("Measured gaps stay local to Panorama, cancel, reset and follow the connectors")
        if not real.player:
            with patch.dict(os.environ, SCREEN_QUERY="stall"):
                window.screens.emit("clicked")
                dialog = window.get_visible_dialog()
                until(lambda: dialog.query is not None, timeout=4)
                close(dialog, dialog.cancel)
        print(
            "The map follows rotation and hotplug, cancels edits and preserves local display choices"
        )
    finally:
        if window.process:
            window.process.force_exit()
            window.process.wait()
        window.destroy()
        sway(f"output {right} enable transform normal pos 1920 0")


def inspect_scales(view, studio, until):
    # Move the dialog without touching the controls or resizing the picture.
    # GTK must draw a new crop at the new surface scale.
    area, drawn = view.area, []
    w, h = view.size

    def observe():
        box = area()
        drawn.append(box.width)
        return box

    def sway(action):
        subprocess.run(["swaymsg", "-q", action], check=True, timeout=4)

    sway("mark --add picture")
    # A fresh test desktop can open on the fractional output. Start on
    # the first panel so the first move really does change the scale.
    if view.scale() != 1:
        sway("[con_mark=picture] move container to output HEADLESS-1, focus")
        until(lambda: view.scale() == 1, timeout=4)
    with patch.object(view, "area", observe):
        for output, scale in (("HEADLESS-2", 1.25), ("HEADLESS-1", 1)):
            sway(f"[con_mark=picture] move container to output {output}, focus")
            until(lambda scale=scale: view.scale() == scale, timeout=4)
            until(lambda scale=scale: drawn and drawn[-1] == w / scale, timeout=3)
            assert view.centre == (w / 2, h / 2)
            if scale == 1.25 and shutil.which("grim"):
                try:
                    sway("output HEADLESS-2 scale 2")
                    until(lambda: view.scale() == 2, timeout=4)
                    inspect_checkerboard(view, studio, until)
                finally:
                    sway("output HEADLESS-2 scale 1.25")


def inspect_checkerboard(view, studio, until):
    # A texture resampled to logical size drops every other pixel at 2×.
    Gdk, GLib = studio["Gdk"], studio["GLib"]
    w, h = view.size
    pair = bytes((255, 0, 0, 0, 255, 0))
    row = pair * (w // 2)
    pixels = GLib.Bytes.new((row + row[3:] + row[:3]) * (h // 2))
    checker = Gdk.MemoryTexture.new(w, h, Gdk.MemoryFormat.R8G8B8, pixels, w * 3)
    original = view.texture
    view.show_picture(checker, view.centre)

    def alternating():
        frame = subprocess.check_output(["grim", "-t", "ppm", "-o", "HEADLESS-2", "-"], timeout=4)
        line = frame.find(pair * 16)
        return line >= 0 and frame.startswith(pair * 16, line + 1440 * 3 + 3)

    try:
        until(alternating, timeout=3)
    finally:
        view.show_picture(original, view.centre)


def inspect_picture(dialog, studio, until, *, keyboard=False):
    view = dialog.preview
    # The decoder and the first allocation can both finish before GTK maps
    # the sheet. Only a mapped picture has a surface for the 1:1 check.
    until(
        lambda: (
            view.get_mapped()
            and view.get_width() > 0
            and view.get_height() > 0
            and dialog.zoom.get_sensitive()
        )
    )
    w, h = view.size
    assert dialog.zoom.get_label() == "1:1" and view.centre is None
    fitted = view.area()
    if fitted.x > 1:
        view.begin(None, 0, 2)
        view.end()
        assert view.centre is None and dialog.zoom.get_sensitive()
    lazy = dialog.original is None
    if lazy and keyboard:
        # A failed second decode leaves the fitted picture available.
        with patch.object(dialog, "reader", return_value=studio["Gio"].MemoryInputStream.new()):
            dialog.inspect()
        until(lambda: dialog.save.get_sensitive() and dialog.note.has_css_class("error"))
        assert view.texture == dialog.fitted and dialog.zoom.get_sensitive()
        # Make a layout change during the retry reproducible.
        resize(dialog.window, until, 320, 480)
        until(lambda: view.get_mapped() and view.area() != fitted)
    # A new allocation or the error message can move the fitted picture.
    # Pick the point in the same layout that receives the click.
    area = view.area()
    x, y = area.x + area.width * 0.4, area.y + area.height * 0.6
    view.begin(None, x, y)
    view.end()
    if lazy:
        assert not dialog.save.get_sensitive() and not dialog.zoom.get_sensitive()
        with patch.object(studio["Gtk"], "FileDialog") as picker:
            dialog.choose()
            picker.assert_not_called()
    until(lambda: view.get_mapped() and view.centre and dialog.save.get_sensitive(), timeout=8)
    assert dialog.zoom.get_label() == "Fit" and dialog.zoom.get_sensitive()
    assert not dialog.note.has_css_class("error")
    assert (view.texture.get_width(), view.texture.get_height()) == (w, h)
    assert abs(view.centre[0] - 0.4 * w) < 1e-6 and abs(view.centre[1] - 0.6 * h) < 1e-6
    assert abs(view.area().width * view.scale() - w) < 1e-6
    assert abs(view.area().height * view.scale() - h) < 1e-6
    view.begin(None, view.get_width() / 2, view.get_height() / 2)
    view.update(None, w * 3, h * 3)
    view.end()
    if w > view.get_width() * view.scale():
        assert view.area().x == 0
    if h > view.get_height() * view.scale():
        assert view.area().y == 0
    if keyboard:
        keys = subprocess.Popen(["wtype", "-s", "180", "-d", "60", "-k", "Right", "-k", "Down"])
        until(
            lambda: keys.poll() is not None and view.area().x < 0 and view.area().y < 0, timeout=4
        )
        assert keys.returncode == 0
        keys = subprocess.Popen(["wtype", "-s", "180", "-k", "0"])
        until(lambda: keys.poll() is not None and view.centre is None, timeout=4)
        assert keys.returncode == 0 and dialog.zoom.get_label() == "1:1"
        keys = subprocess.Popen(["wtype", "-s", "180", "-k", "1"])
        until(lambda: keys.poll() is not None and view.centre is not None, timeout=4)
        assert keys.returncode == 0 and view.centre == (w / 2, h / 2)
        inspect_scales(view, studio, until)
    dialog.zoom.emit("clicked")
    assert view.centre is None and view.texture == dialog.fitted
    dialog.zoom.emit("clicked")
    assert view.texture == dialog.original and view.centre == (w / 2, h / 2)


def snapshot_controls(app, studio, options, root, until, real):
    from openings import SCENES

    Gio, GLib = studio["Gio"], studio["GLib"]
    window = studio["Studio"](
        app, SimpleNamespace(player=str(real.player or options.player), pack=real.pack)
    )
    window.present()
    until(lambda: window.is_active() and window.get_width() > 0)
    window.apply_opening(SCENES[0].scene, SCENES[0])
    window.display_mode.set_selected(2)
    window.set_highlights(61)
    window.paused.set_active(True)
    initial = window.scene()
    target = root / "Last <light>.PNG"
    target.write_bytes(b"previous")
    picker = Mock()

    def choose_file(dialog, path=None):
        with (
            patch.object(studio["Gtk"], "FileDialog", return_value=picker),
            patch.object(GLib, "get_user_special_dir", return_value=None),
        ):
            dialog.save.emit("clicked")
        assert picker.set_initial_folder.called, "missing default folder without Pictures"
        assert picker.set_initial_folder.call_args.args[0].get_path() == str(root)
        parent, cancel, complete = picker.save.call_args.args
        assert parent == window and not cancel.is_cancelled() and not dialog.get_can_close()
        assert not dialog.discard.get_sensitive() and not dialog.save.get_sensitive()
        assert not dialog.zoom.get_sensitive()
        assert not dialog.when or not dialog.when.get_sensitive()
        if path:
            picker.save_finish.side_effect = None
            picker.save_finish.return_value = Gio.File.new_for_path(str(path))
        else:
            picker.save_finish.side_effect = GLib.Error.new_literal(
                studio["Gtk"].dialog_error_quark(), "Cancelled", studio["Gtk"].DialogError.DISMISSED
            )
        complete(picker, None)

    def review():
        until(
            lambda: window.get_mapped() and window.process is None and window.get_visible_dialog(),
            timeout=30,
        )
        dialog = window.get_visible_dialog()
        assert isinstance(dialog, studio["SnapshotDialog"])
        until(lambda: dialog.save.get_sensitive() and dialog.preview.texture)
        assert dialog.note.get_text() == dialog.caption and window.scene() == initial
        assert not dialog.picture.closed
        assert os.fstat(dialog.picture.fileno()).st_nlink == 0
        return dialog

    try:
        if real.player:
            window.watch()
            until(lambda: not window.get_visible() and panorama(), timeout=30)
            subprocess.run(["swaymsg", "-q", "focus output HEADLESS-2"], check=True, timeout=4)

            def right():
                frame = subprocess.check_output(
                    ["grim", "-t", "ppm", "-o", "HEADLESS-2", "-"], timeout=5
                )
                return frame.split(b"\n", 3)[-1]

            until(lambda: any(right()), timeout=6)
            expected = right()
            subprocess.run(["wtype", "-s", "170", "-k", "F12"], check=True, timeout=4)
        else:
            with patch.dict(os.environ, RETURN_PICTURE="valid"):
                window.watch()
        dialog = review()
        if real.player:
            assert dialog.moment == replace(initial, mark="0:00:00")
        else:
            assert dialog.when is None, "A picture without a time is still a valid PNG"
        inspect_picture(dialog, studio, until)
        if real.player:
            from display_layout import dimensions

            assert dialog.caption == f"{dimensions(1440, 900)} · PNG"
        window.lookup_action("watch").activate(None)
        assert window.process is None
        choose_file(dialog)
        assert dialog.save.get_sensitive() and not dialog.note.has_css_class("error")
        choose_file(dialog, target.with_suffix(".jpg"))
        assert dialog.save.get_sensitive() and dialog.note.has_css_class("error")
        impossible = root / "not-a-file.png"
        impossible.mkdir()
        choose_file(dialog, impossible)
        until(lambda: dialog.save.get_sensitive())
        assert dialog.note.has_css_class("error") and target.read_bytes() == b"previous"
        assert impossible.is_dir() and not list(root.glob(".fjord-still-*"))
        choose_file(dialog, target)
        until(lambda: dialog.picture.closed and not window.get_visible_dialog())
        assert not list(root.glob(".fjord-still-*"))
        assert target.stat().st_mode & 0o777 == 0o600
        if real.player:
            rgb = subprocess.check_output(
                ["ffmpeg", "-v", "error", "-i", target, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                timeout=10,
            )
            assert rgb == expected
            print("F12 returned from a native flight and saved the focused panel pixel for pixel")
        else:
            assert target.read_bytes() == (root / "sample.png").read_bytes()
            with patch.dict(os.environ, RETURN_PICTURE="valid"):
                window.watch()
            again = review()
            again.discard.emit("clicked")
            until(lambda: again.picture.closed and not window.get_visible_dialog())
            with patch.dict(os.environ, RETURN_PICTURE="truncated"):
                window.watch()
            until(lambda: window.process is None and window.get_visible_dialog())
            broken = window.get_visible_dialog()
            until(lambda: broken.note.has_css_class("error"))
            assert broken.discard.get_sensitive() and not broken.save.get_sensitive()
            broken.discard.emit("clicked")
            until(lambda: broken.picture.closed and not window.get_visible_dialog())
            with patch.dict(os.environ, RETURN_PICTURE="crash"):
                window.watch()
            until(lambda: window.process is None and window.get_visible_dialog())
            failed = window.get_visible_dialog()
            assert failed.get_heading() == "The Fjord stopped"
            assert failed.get_body() == "Check the player, pack and Vulkan driver."
            failed.force_close()
            until(lambda: not window.get_visible_dialog())
            with patch.dict(os.environ, RETURN_PICTURE="bad"):
                window.watch()
            until(
                lambda: (
                    window.get_mapped() and window.process is None and window.get_visible_dialog()
                )
            )
            assert window.get_visible_dialog().get_heading() == "Could not finish"
            window.get_visible_dialog().force_close()
            until(lambda: not window.get_visible_dialog())
            assert target.read_bytes() == (root / "sample.png").read_bytes()
            print(
                "F12 retries a failed destination, cancels, discards and rejects a broken picture"
            )
    finally:
        if window.process:
            window.process.force_exit()
            window.process.wait()
        window.destroy()


def shortcut_controls(app, studio, options, until):
    from openings import FIGURES, SCENES

    window = studio["Studio"](app, options)
    window.present()
    until(lambda: window.is_active() and window.get_width() > 0)
    opening = SCENES[-1]
    window.apply_opening(opening.scene, opening)
    window.exclude = frozenset({"passage", "awakening"})
    window.update_spectacles("Occasional")
    initial = window.scene()

    def keys(*names):
        args = [item for name in names for item in ("-k", name)]
        proc = subprocess.Popen(["wtype", "-s", "150", "-d", "40", *args])
        until(lambda: proc.poll() is not None, timeout=4)
        assert proc.returncode == 0

    def labels(widget):
        if isinstance(widget, studio["Gtk"].Label):
            yield widget.get_text()
        child = widget.get_first_child()
        while child is not None:
            yield from labels(child)
            child = child.get_next_sibling()

    try:
        keys("F1")
        until(lambda: window.get_visible_dialog(), timeout=4)
        guide = window.get_visible_dialog()
        text = set(labels(guide))
        for shot in FIGURES:
            assert any(shot.title in row for row in text), f"Missing {shot.title} in F1"
        assert "The Passage · skipped" in text and "The Stillness" in text
        assert guide.pages.get_visible_child_name() == "Studio"
        assert {
            "1 / 0",
            "Arrows",
            "Shift + arrows",
            "Ctrl+I",
            "Ctrl+,",
            "Ctrl+T",
            "Ctrl+G",
            "Shift + ↑ / ↓",
            "Move half a frame in a time field",
            "Ctrl+P",
            "Ctrl+Shift+P",
            "Ctrl+Shift+R",
            "Ctrl+M",
            "Mix sound for one recording",
            "Clip preview",
            "M",
            "Mute or unmute clip sound",
            "Enter",
            "Save As with the film focused",
            "P",
            "Pause at the chosen moment",
            "Render the paused frame as a still",
            "Render it from the other camera",
            "Comma (,)",
            "Previous frame while paused",
            "Period (.)",
            "Next frame while paused",
        } <= set(labels(guide.pages.get_visible_child()))
        minimum, *_ = guide.tabs.measure(studio["Gtk"].Orientation.HORIZONTAL, -1)
        assert minimum <= 320, "F1 tabs extend past the right edge on narrow windows"
        keys("Right")
        until(lambda: guide.pages.get_visible_child_name() == "Flight", timeout=4)
        assert {
            "Comma (,)",
            "Previous frame while paused",
            "Period (.)",
            "Next frame while paused",
            "< / >",
            "Step by half a frame while paused",
            "Backspace",
            "First available frame while paused",
            "End",
            "Latest frame while paused",
            "F12",
            "Keep a still or a paused moment",
            "Home",
            "F2",
        } <= set(labels(guide.pages.get_visible_child()))
        keys("Right")
        until(lambda: guide.pages.get_visible_child_name() == "Cues", timeout=4)
        scroller = guide.pages.get_visible_child()
        vertical = scroller.get_vadjustment()
        until(lambda: vertical.get_upper() > vertical.get_page_size(), timeout=4)
        keys("End")
        until(lambda: vertical.get_value() + vertical.get_page_size() >= vertical.get_upper() - 1)
        keys("Home")
        until(lambda: vertical.get_value() == 0, timeout=4)
        keys("Left", "Escape")
        until(lambda: not window.get_visible_dialog(), timeout=4)
        assert window.scene() == initial and window.opening == opening and window.process is None
        print("The F1 guide shows all nine spectacles, local exclusions and every playback key")
    finally:
        window.destroy()


def release_during_resize(app, studio, options, until):
    """Closing a dialog can finish inside the allocation of a shrinking window."""
    glib = studio["GLib"]
    window = studio["Studio"](app, options)
    window.present()
    until(lambda: window.is_active() and window.get_width() > 0)
    try:
        resize(window, until, 908, 714)
        window.record()
        dialog = window.get_visible_dialog()
        until(lambda dialog=dialog: dialog.get_mapped() and dialog.get_width() > 0)
        alive = dialog.weak_ref()
        checked = []

        def unmapped(*_):
            # Check on the way out of this allocation, before a normal idle
            # can release the dialog. It must then go away on its own.
            glib.idle_add(
                lambda: checked.append(alive() is not None), priority=glib.PRIORITY_HIGH_IDLE
            )

        dialog.connect("unmap", unmapped)
        dialog.close()
        del dialog
        resize(window, until, 320, 360)
        until(lambda: checked and alive() is None, timeout=4)
        assert checked == [True], "the closing dialog vanished during allocation"
        assert window.get_visible_dialog() is None
        print("A resize can finish the closing animation and then release the dialog")
    finally:
        window.destroy()


def reflow_controls(app, studio, options, until):
    from openings import SCENES

    window = studio["Studio"](app, options)
    window.present()
    until(lambda: window.is_active() and window.get_width() > 0)
    try:
        opening = SCENES[0]
        window.apply_opening(opening.scene, opening)
        for row in (window.pace, window.spectacles, window.season):
            for narrow in (True, False):
                row.set_use_subtitle(narrow)
                assert window.opening == opening, "a layout change left the gallery opening"
                assert window.scene() == opening.scene
        window.spectacles.set_selected(3)
        assert window.opening is None and window.scene().spectacles == "The Eclipse"
        before = window.scene()
        window.pace.set_selected(1)
        for narrow in (True, False):
            window.pace.set_use_subtitle(narrow)
            assert window.scene().fixed and window.scene().spectacles == "None"
        window.pace.set_selected(0)
        assert window.scene() == before, "resizing during Gentle lost the previous camera or cue"
        window.light.set_selected(list(studio["LIGHT"]).index("Calendar"))
        window.season.set_selected(list(studio["SEASONS"]).index("Follow date"))
        expected = window.scene()
        resize(window, until, 320, 360)
        # A resize can allocate the new window before Adw applies the
        # breakpoint. Wait for the columns to reflow in both directions.
        until(
            lambda: window.poster.get_width() > window.get_width() / 2 and window.get_focus(),
            timeout=4,
        )
        assert window.season.get_subtitle() == "Follow date"
        assert window.scene() == expected
        small_highlights(window, until)
        assert window.season.grab_focus()
        for key, target in (("Home", "Original"), ("End", "Follow date")):
            for press in ("Return", key, "Return"):
                proc = subprocess.Popen(["wtype", "-s", "160", "-k", press])
                until(lambda proc=proc: proc.poll() is not None, timeout=4)
                assert proc.returncode == 0
            until(lambda name=target: window.season.get_subtitle() == name, timeout=4)
            assert window.scene() == replace(expected, season=target)
        resize(window, until, 908, 714)
        until(lambda: 0 < window.poster.get_width() < window.get_width() / 2, timeout=4)
        assert window.scene() == expected
        adjustment = window.overlay.get_child().get_vadjustment()
        assert adjustment.get_upper() <= adjustment.get_page_size(), "Calendar needs to scroll"
        print("Narrow and wide layouts keep the gallery timing and pre-Gentle direction")
    finally:
        window.destroy()


def illustrated_controls(app, studio, options, until):
    from openings import SCENES, camera_view

    window = studio["Studio"](app, options)

    def capture(kind):
        with patch.object(window, "pick") as pick:
            window.save(kind)
            window.get_visible_dialog().save.emit("clicked")
            until(lambda: window.get_visible_dialog() is None)
            return pick.call_args.args[1]

    window.present()
    until(lambda: window.is_active() and window.get_width() > 0)
    try:
        window.lookup_action("explore").activate(None)
        dialog = window.get_visible_dialog()
        assert len(dialog.choices) == len(SCENES)
        until(dialog.choices[0].is_focus, timeout=4)
        dialog.close()
        until(lambda: window.get_visible_dialog() is None)
        assert window.opening is None and window.scene() == studio["Scene"]()
        for index, item in enumerate(SCENES):
            window.browse.emit("clicked")
            dialog = window.get_visible_dialog()
            until(dialog.choices[max(0, index - 1)].is_focus, timeout=4)
            dialog.choices[index].activate()
            until(lambda: window.get_visible_dialog() is None)
            assert window.scene() == item.scene, item.title
            assert window.opening == item and window.process is None
            assert window.poster.get_child().get_alternative_text() == item.subject
            assert window.poster_title.get_text() == item.title
            assert window.poster_caption.get_visible()
            assert window.still_time(window.scene()) == item.second
        assert capture("still").offset == window.opening.second
        clip = capture("clip")
        assert clip.offset == window.opening.second - 6 and clip.seconds == 12
        window.set_speed(37)
        assert capture("still").offset == window.opening.second
        clip = capture("clip")
        assert clip.seconds == 12 and clip.offset == 57.8
        window.apply_opening(replace(SCENES[0].scene, speed=50))
        assert window.scene().speed == 37 and window.opening == SCENES[0]
        assert capture("clip").offset == 17.3
        window.apply_opening(SCENES[-1].scene, SCENES[-1])
        assert window.scene().spectacles == "Occasional"
        window.set_speed(100)
        window.fixed.set_active(True)
        window.spectacles.set_selected(1)
        for item in (SCENES[0], SCENES[-1]):
            window.apply_opening(item.scene, item)
            assert window.scene().fixed and window.scene().spectacles == "None"
        window.fixed.set_active(False)
        window.apply_opening(SCENES[1].scene, SCENES[1])
        assert not window.scene().fixed
        window.pace.set_selected(1)
        window.dim.set_active(True)
        window.set_highlights(61)
        window.audio.set_active(True)
        window.browse.emit("clicked")
        dialog = window.get_visible_dialog()
        dialog.choices[-1].activate()
        until(lambda: window.get_visible_dialog() is None)
        scene = window.scene()
        assert scene.dim and scene.audio and scene.fixed and scene.gentle
        assert scene.highlights == 61
        assert scene.spectacles == "None" and window.process is None
        clip = capture("clip")
        assert clip.offset < window.opening.second < clip.offset + 0.48 * clip.seconds
        window.set_speed(25)
        assert capture("clip").offset == window.opening.second - 1.5
        window.seed.set_value(314)
        assert window.opening is None and window.still_time(window.scene()) == 0
        assert not window.poster_caption.get_visible()
        window.apply_opening(SCENES[1].scene)
        assert window.opening == camera_view(SCENES[1], True)
        assert window.still_time(window.scene()) == 6.2
        assert window.scene().gentle and window.scene().highlights == 61
        assert window.scene().speed == 25
        print("Local scenes load without playback and keep comfort and sound choices")
    finally:
        window.destroy()


def release_captures(window, until):
    from snapshot import SnapshotDialog, dimensions

    def discard_picture():
        with (Path.home() / "sample.png").open("rb") as picture:
            dialog = SnapshotDialog(window, picture, dimensions(picture))
            dialog.present(window)
            until(lambda: dialog.save.get_sensitive() and dialog.preview.texture)
            refs = [
                widget.weak_ref() for widget in (dialog, dialog.preview, dialog.preview.texture)
            ]
            dialog.discard.emit("clicked")
            until(lambda: not window.get_visible_dialog() and picture.closed, 4)
            return refs

    def open_and_close(kind):
        window.save(kind)
        dialog = window.get_visible_dialog()
        until(lambda: dialog.get_mapped() and dialog.get_width() > 0, 4)
        dialog.offset.set_text("17:40.3")
        refs = [
            widget.weak_ref() for widget in (dialog, dialog.offset, dialog.save, dialog.preview)
        ]
        dialog.close()
        until(lambda: not window.get_visible_dialog(), 4)
        return refs

    def leave_frame(keep):
        dialog = viewfinder(window, until)
        refs = [
            widget.weak_ref()
            for widget in (dialog, dialog.finder, dialog.finder.picture, dialog.sizes)
        ]
        (dialog.apply if keep else dialog.cancel).emit("clicked")
        until(lambda: not window.get_visible_dialog(), 4)
        return refs

    for keep in (False, True):
        refs = leave_frame(keep)
        until(lambda refs=refs: all(ref() is None for ref in refs), 4)
    window.fixed.set_active(False)
    for kind in ("still", "clip"):
        refs = open_and_close(kind)
        until(lambda refs=refs: all(ref() is None for ref in refs), 4)
    refs = discard_picture()
    until(lambda: all(ref() is None for ref in refs), 4)
    print("Closing a viewfinder or capture releases the editor and picture")


def release_controls(window, until):
    def dismiss(open_dialog, children):
        open_dialog()
        dialog = window.get_visible_dialog()
        until(dialog.get_mapped)
        refs = [widget.weak_ref() for widget in (dialog, *children(dialog))]
        dialog.close()
        until(lambda: not window.get_visible_dialog())
        return refs

    def dismiss_screens():
        with patch.dict(os.environ, SCREEN_QUERY="sizes"):
            window.edit_screens()
            screens = window.get_visible_dialog()
            until(lambda: screens.get_mapped() and screens.measure.get_sensitive())
        screens.measure.emit("clicked")
        ruler = screens.editor
        until(ruler.get_mapped)
        refs = [
            widget.weak_ref()
            for dialog in (screens, ruler)
            for widget in (dialog, dialog.diagram, dialog.diagram.texture)
        ]
        ruler.cancel.emit("clicked")
        until(lambda: not screens.editor)
        screens.cancel.emit("clicked")
        until(lambda: not window.get_visible_dialog() and not screens.watchers)
        return refs

    original = window.scene()
    for action, children in (
        (window.edit_calendar, lambda d: (d.date, d.latitude, d.longitude)),
        (window.edit_comfort, lambda d: (d.forget, d.save, d.cancel)),
        (
            window.edit_highlights,
            lambda d: (d.example, d.scale, d.soften, d.picture, d.picture.get_paintable()),
        ),
        (window.edit_mix, lambda d: d.sliders),
        (window.edit_speed, lambda d: (d.scale, d.value)),
    ):
        refs = dismiss(action, children)
        until(lambda refs=refs: all(ref() is None for ref in refs), 4)
    window.display_mode.set_selected(2)
    refs = dismiss_screens()
    window.display_mode.set_selected(0)
    until(lambda: all(ref() is None for ref in refs), 4)
    assert window.scene() == original
    print("Closing settings releases the maps, private entries, highlight sample and sliders")


def release_illustrations(window, until):
    from gallery import Cover

    def textures(node):
        if isinstance(node, Cover):
            yield node.texture.weak_ref()
        child = node.get_first_child()
        while child:
            yield from textures(child)
            child = child.get_next_sibling()

    def open_and_close(action):
        window.lookup_action(action).activate(None)
        dialog = window.get_visible_dialog()
        until(lambda: dialog.get_mapped() and dialog.get_width() > 0, 4)
        pictures = list(textures(dialog))
        assert pictures
        dialog.close()
        until(lambda: not window.get_visible_dialog(), 4)
        return [dialog.weak_ref(), *pictures]

    for action in ("explore", "spectacles", "keys"):
        refs = open_and_close(action)
        until(lambda refs=refs: all(ref() is None for ref in refs), 4)
    print("Closing the gallery, spectacle filter and keyboard guide releases every illustration")


def seasonal_controls(app, studio, options, until):
    from openings import SCENES, SEASONAL, camera_view

    window = studio["Studio"](app, options)
    window.present()
    until(lambda: window.is_active() and window.get_width() > 0)

    def keys(*actions):
        proc = subprocess.Popen(["wtype", "-s", "160", "-d", "40", *actions])
        until(lambda: proc.poll() is not None, timeout=4)
        assert proc.returncode == 0

    def browse(name, index):
        window.browse.emit("clicked")
        dialog = window.get_visible_dialog()
        assert dialog.pages.get_visible_child_name() == name
        until(lambda: dialog.choices[index].get_width() and dialog.choices[index].is_focus(), 4)
        return dialog

    def change_page(dialog, key, name, index):
        keys("-M", "ctrl", "-k", key, "-m", "ctrl")
        until(lambda: dialog.pages.get_visible_child_name() == name, 4)
        until(lambda: dialog.choices[index].is_focus(), 4)

    def close(key):
        keys("-k", key)
        until(lambda: not window.get_visible_dialog(), 4)
        assert window.process is None

    try:
        dialog = browse("Flights", 0)
        change_page(dialog, "Page_Down", "Seasons", 0)
        assert len(dialog.choices) == len(SEASONAL)
        keys("-k", "Right")
        until(dialog.choices[1].is_focus, 4)
        change_page(dialog, "Page_Up", "Flights", 0)
        change_page(dialog, "Page_Down", "Seasons", 1)
        close("Escape")
        assert window.opening is None and window.scene() == studio["Scene"]()
        for index, item in enumerate(SEASONAL):
            if index:
                dialog = browse("Seasons", index - 1)
            else:
                dialog = browse("Flights", 0)
                dialog.pages.set_visible_child_name("Seasons")
                until(dialog.choices[0].is_focus, 4)
            dialog.choices[index].activate()
            until(lambda: not window.get_visible_dialog(), 4)
            assert window.scene() == item.scene and window.opening == item, item.title
            assert window.poster_title.get_text() == item.title
            assert window.poster.get_child().get_alternative_text() == item.subject
            assert window.still_time(window.scene()) == item.second and window.process is None

        for width, columns in ((748, 3), (520, 2)):
            resize(window, until, width, 630)
            dialog = browse("Seasons", -1)
            rows = []
            for card in dialog.choices:
                valid, bounds = card.compute_bounds(card.get_parent())
                assert valid
                rows.append(bounds.get_y())
            assert rows.count(rows[0]) == columns, width
            dialog.close()
            until(lambda: not window.get_visible_dialog(), 4)
        resize(window, until, 320, 360)
        dialog = browse("Seasons", -1)
        scroller = dialog.pages.get_visible_child()
        adjustment = scroller.get_vadjustment()
        until(
            lambda: (
                adjustment.get_value() + adjustment.get_page_size() >= adjustment.get_upper() - 12
            ),
            4,
        )
        assert scroller.get_hadjustment().get_upper() <= scroller.get_width()
        keys("-k", "Up")
        until(dialog.choices[-2].is_focus, 4)
        close("Return")
        assert window.scene() == SEASONAL[-2].scene
        window.pace.set_selected(1)
        window.dim.set_active(True)
        window.set_highlights(63)
        window.set_speed(40)
        window.audio.set_active(True)
        window.apply_opening(SEASONAL[0].scene)
        assert window.opening == camera_view(SEASONAL[0], True)
        assert window.scene().season == "Follow date"
        assert window.scene().speed == 40 and window.scene().highlights == 63
        assert window.scene().gentle and window.scene().fixed and window.scene().dim
        assert window.scene().audio and window.still_time(window.scene()) == SEASONAL[0].second
        dialog = browse("Seasons", 0)
        change_page(dialog, "Page_Up", "Flights", 0)
        close("Return")
        assert window.opening == camera_view(SCENES[0], True)
        assert window.scene().season == "Original"
        assert window.scene().gentle and window.scene().fixed and window.scene().dim
        print("Flights and Seasons keep keyboard focus, capture timing and comfort settings")
    finally:
        window.destroy()


def paired_controls(app, studio, options, until):
    from openings import QUIET, RIDGE, SCENES, WATER, camera_view
    from scene import LIGHT, ROUTES, SPECTACLES

    window = studio["Studio"](app, options)
    window.present()
    until(lambda: window.is_active() and window.get_width() > 0)

    def keys(*actions):
        proc = subprocess.Popen(["wtype", "-s", "165", "-d", "50", *actions])
        until(lambda: proc.poll() is not None, 5)
        assert proc.returncode == 0

    def browse(tab, index):
        window.browse.emit("clicked")
        dialog = window.get_visible_dialog()
        assert dialog.pages.get_visible_child_name() == tab
        until(lambda: dialog.choices[index].is_focus() and dialog.choices[index].get_width(), 4)
        return dialog

    def change(dialog, fixed, index):
        button = dialog.choices[index]
        picture = button.get_child().get_first_child().texture.weak_ref()
        keys("-k", "c")
        until(lambda: dialog.shore.get_active() == fixed and not picture(), 4)
        assert dialog.moving.get_active() != fixed
        assert button.is_focus()

    def select(item):
        keys("-k", "Return")
        until(lambda: not window.get_visible_dialog(), 4)
        assert window.opening == item
        assert window.poster_title.get_text() == item.title
        assert window.poster.get_child().get_alternative_text() == item.subject
        assert window.still_time(window.scene()) == item.second
        assert not window.process and window.scene_mark is None

    try:
        dialog = browse("Flights", 0)
        assert dialog.cameras.get_visible() and dialog.original.get_active()
        change(dialog, True, 0)
        select(camera_view(SCENES[0], True))
        assert window.scene() == camera_view(SCENES[0], True).scene
        dialog = browse("Flights", 0)
        assert dialog.shore.get_active()
        change(dialog, False, 0)
        select(SCENES[0])
        assert not window.scene().fixed

        # Start on a composed fixed view. C should open up the frame and
        # keep this card selected, even though most cards start in flight.
        window.apply_opening(SCENES[3].scene, SCENES[3])
        dialog = browse("Flights", 3)
        assert dialog.original.get_active()
        change(dialog, False, 3)
        select(camera_view(SCENES[3], False))
        assert window.scene() == SCENES[3].scene.other_camera()
        window.fixed.set_active(True)
        assert window.scene() == SCENES[3].scene and window.opening == SCENES[3]
        window.fixed.set_active(False)
        dialog = browse("Flights", 3)
        assert dialog.moving.get_active()
        dialog.original.set_active(True)
        assert dialog.choices[3].is_focus()
        select(SCENES[3])
        dialog = browse("Flights", 3)
        assert dialog.original.get_active()
        keys("-M", "ctrl", "-k", "Page_Up", "-m", "ctrl")
        until(lambda: dialog.pages.get_visible_child_name() == "Quiet", 4)
        until(lambda: dialog.choices[0].is_focus() and dialog.cameras.get_mapped(), 4)
        assert dialog.moving.get_active() and not dialog.original.get_visible()
        keys("-k", "Right")
        until(dialog.choices[1].is_focus, 4)
        change(dialog, True, 1)
        viewport = dialog.pages.get_visible_child().get_child()

        def card_visible():
            card = dialog.choices[1]
            ok, box = card.compute_bounds(viewport)
            return (
                ok
                and card.is_focus()
                and box.get_y() >= -1
                and box.get_y() + box.get_height() <= viewport.get_height() + 1
            )

        # The focused picture moves down a row when the columns collapse.
        for width, height in ((639, 700), (405, 695)):
            resize(window, until, width, height)
            until(card_visible, 4)

        # Scrolling away by hand must not snap the viewport back.
        scroll = viewport.get_vadjustment()
        assert scroll.get_value() > 0
        scroll.set_value(0)
        clock = window.get_frame_clock()
        for _ in range(2):
            frame = clock.get_frame_counter()
            window.queue_draw()
            until(lambda frame=frame: clock.get_frame_counter() > frame, 4)
        assert scroll.get_value() == 0 and not card_visible()
        resize(window, until, 930, 710)
        until(card_visible, 4)
        change(dialog, False, 1)
        keys("-k", "End")
        until(dialog.choices[-1].is_focus, 4)
        change(dialog, True, -1)
        select(camera_view(QUIET[-1], True))
        assert window.scene().spectacles == "None" and window.scene().fixed
        window.watch_from()
        sheet = window.get_visible_dialog()
        assert sheet.offset.seconds == 1180 and sheet.visit() == window.scene()
        sheet.close()
        until(lambda: not window.get_visible_dialog(), 4)
        dialog = browse("Quiet", -1)
        change(dialog, False, -1)
        keys("-M", "ctrl", "-k", "Page_Up", "-m", "ctrl")
        until(lambda: dialog.pages.get_visible_child_name() == "Ridge", 4)
        until(lambda: dialog.choices[0].is_focus() and dialog.cameras.get_mapped(), 4)
        assert dialog.moving.get_active() and not dialog.shore.get_active()
        change(dialog, True, 0)
        change(dialog, False, 0)
        keys("-k", "Right")
        until(dialog.choices[1].is_focus, 4)
        change(dialog, True, 1)
        shore = camera_view(RIDGE[1], True)
        select(shore)
        assert window.scene() == replace(shore.scene, mark=None)
        window.fixed.set_active(False)
        assert window.opening == RIDGE[1] and window.scene().route == "divide"
        assert window.poster_title.get_text() == RIDGE[1].title

        dialog = browse("Ridge", 1)
        # Cross the collection switcher breakpoint and then the sheet
        # boundary, keeping the cursor on the same illustration.
        clock = window.get_frame_clock()
        for width, height in ((930, 710), (639, 700), (572, 600), (380, 600), (320, 360)):
            resize(window, until, width, height)
            frame = clock.get_frame_counter()
            window.queue_draw()
            until(
                lambda frame=frame: (
                    clock.get_frame_counter() > frame and dialog.choices[1].is_focus()
                ),
                4,
            )
        until(lambda: dialog.sections.get_mapped() and dialog.cameras.get_width(), 4)
        assert dialog.sections.get_selected_item().get_string() == "Ridge"
        assert dialog.cameras.get_width() <= window.get_width()
        assert dialog.choices[1].is_focus()
        dialog.sections.set_selected(list(dialog.cards).index("Water"))
        until(
            lambda: (
                dialog.pages.get_visible_child_name() == "Water" and dialog.choices[0].is_focus()
            ),
            4,
        )
        keys("-k", "End")
        until(dialog.choices[-1].is_focus, 4)
        change(dialog, True, -1)
        scroller = dialog.pages.get_visible_child()
        assert scroller.get_hadjustment().get_upper() <= scroller.get_width()
        scroll = scroller.get_vadjustment()
        until(lambda: scroll.get_value() + scroll.get_page_size() >= scroll.get_upper() - 12, 4)
        select(camera_view(WATER[-1], True))
        assert window.scene().fixed and window.scene().route == "falls"

        window.apply_opening(RIDGE[3].scene)
        assert window.opening == camera_view(RIDGE[3], True)
        assert window.scene_mark == "5:12:00"
        window.fixed.set_active(False)
        assert window.opening == RIDGE[3] and window.scene_mark == "5:12:00"
        window.apply_opening(WATER[0].scene)
        assert window.opening == WATER[0] and window.scene_mark == "1:07:00"
        assert window.scene().spectacles == "None"
        window.spectacles.set_selected(0)
        window.apply_opening(WATER[4].scene)
        assert window.opening == WATER[4] and window.scene().route == "crosswind"
        window.pace.set_selected(1)
        assert window.opening == camera_view(WATER[4], True)
        assert window.scene_mark == "0:58:15" and window.scene().route == "crosswind"
        assert window.scene().gentle and window.scene().spectacles == "None"
        window.pace.set_selected(0)
        assert window.opening == WATER[4] and window.scene_mark == "0:58:15"
        assert window.scene().spectacles == "Occasional"
        for width in (740, 520, 320):
            resize(window, until, width, 560)
            assert window.opening == WATER[4] and window.scene_mark == "0:58:15"
        window.spectacles.set_selected(list(SPECTACLES).index("The Eclipse"))
        assert window.scene().route is None and window.scene().cue == "eclipse"
        assert window.opening is None and window.scene_mark is None
        window.pace.set_selected(1)
        window.route.set_selected(list(ROUTES.values()).index("cove"))
        assert window.scene().gentle and window.scene().route == "cove"
        window.pace.set_selected(0)
        assert window.scene().spectacles == "Occasional" and window.scene().route == "cove"
        window.spectacles.set_selected(1)
        assert window.scene().route == "cove" and window.scene().spectacles == "None"
        window.light.set_selected(list(LIGHT).index("Calendar"))
        assert not window.route.get_visible() and window.scene().route is None
        window.light.set_selected(0)
        assert window.route.get_visible() and window.scene().route is None

        window.pace.set_selected(1)
        window.dim.set_active(True)
        window.set_speed(40)
        window.apply_opening(RIDGE[0].scene)
        dialog = browse("Ridge", 0)
        assert dialog.shore.get_active() and not dialog.cameras.is_sensitive()
        keys("-k", "c")
        assert dialog.shore.get_active() and not dialog.moving.get_active()
        select(camera_view(RIDGE[0], True))
        scene = window.scene()
        assert scene.gentle and scene.fixed and scene.dim and scene.speed == 40
        assert scene.route == "divide" and scene.spectacles == "None"
        assert not scene.audio and window.process is None
        print("Both cameras keep the flight, mark, focus, route and comfort choices")
    finally:
        window.destroy()


def weather_controls(app, studio, options, until, real):
    from openings import WEATHER, camera_view

    window = studio["Studio"](
        app, SimpleNamespace(player=str(real.player or options.player), pack=real.pack)
    )
    window.present()
    until(lambda: window.is_active() and window.get_width() > 0)
    first, rain, later = WEATHER[:3]

    def keys(*actions):
        player = subprocess.Popen(["wtype", "-s", "160", "-d", "55", *actions])
        until(lambda: player.poll() is not None, 5)
        assert player.returncode == 0

    def guide(row):
        until(lambda: row.get_mapped() and row.get_width() > 0, 4)
        assert row.grab_focus()
        keys("-k", "Return")
        until(lambda: window.get_visible_dialog() is not None, 4)
        dialog = window.get_visible_dialog()
        until(lambda: dialog.scale.is_focus() and dialog.query is None, 5)
        assert dialog.history.samples and window.process is None
        return dialog

    def dismiss(dialog):
        dialog.close()
        until(lambda: window.get_visible_dialog() is not dialog, 4)

    def cancelled():
        with patch.dict(os.environ, FORECAST_FAULT="stall"):
            window.away.emit("activated")
        dialog = window.get_visible_dialog()
        assert dialog.query is not None
        refs = [w.weak_ref() for w in (dialog, dialog.history, dialog.scale)]
        dismiss(dialog)
        assert dialog.query is None
        return refs

    try:
        assert not window.away.get_visible()
        window.browse.emit("clicked")
        gallery = window.get_visible_dialog()
        until(gallery.choices[0].is_focus)
        keys("-M", "ctrl", "-k", "Page_Down", "-k", "Page_Down", "-m", "ctrl")
        until(lambda: gallery.pages.get_visible_child_name() == "Weather", 4)
        until(gallery.choices[0].is_focus, 4)
        assert len(gallery.choices) == len(WEATHER)
        resize(window, until, 320, 360)
        until(lambda: gallery.original.get_mapped() and gallery.shore.get_width(), 4)
        assert gallery.cameras.get_width() <= gallery.get_width()
        keys("-k", "c")
        until(gallery.shore.get_active, 4)
        assert gallery.choices[2].opening == camera_view(later, True)
        assert gallery.choices[0].is_focus()
        gallery.original.set_active(True)
        assert gallery.choices[2].opening == later
        gallery.choices[2].activate()
        until(lambda: window.get_visible_dialog() is None and not gallery.get_mapped())
        assert window.scene() == later.scene and window.away.get_subtitle() == "4 h"
        dialog = guide(window.away)
        assert list(dialog.picks) == ["Start", "Rain", "After rain"]
        assert dialog.condition.get_text() == "After rain"

        def visible(widget):
            valid, area = widget.compute_bounds(window)
            return (
                valid
                and area.get_width() > 0
                and area.get_height() > 0
                and area.get_y() >= 0
                and area.get_y() + area.get_height() <= window.get_height()
            )

        # On a small screen the sheet can still be sliding up when it gets focus.
        rows = (dialog.history, dialog.scale, dialog.shortcuts, dialog.note)
        until(lambda: all(visible(widget) for widget in rows), 4)
        keys("-k", "End", "-k", "Left")
        until(lambda: dialog.value.get_text() == "11 h 59 min")
        keys("-k", "Escape")
        until(lambda: not window.get_visible_dialog())
        assert window.scene() == later.scene and window.opening == later

        window.fixed.set_active(True)
        window.set_speed(37)
        dialog = guide(window.away)
        dialog.picks["Rain"].emit("clicked")
        assert dialog.condition.get_text() == "Heavy rain"
        keys("-k", "Return")
        until(lambda: not window.get_visible_dialog(), 4)
        rain, later = camera_view(rain, True), camera_view(later, True)
        live = replace(rain.scene, speed=37)
        assert window.scene() == live and window.opening == rain
        assert window.still_time(live) == rain.second
        window.away.save(151)
        assert window.opening is None and window.still_time(window.scene()) == 0
        window.away.save(240)
        assert window.opening == later and window.still_time(window.scene()) == later.second
        window.away.save(150)
        assert window.opening == rain and window.scene() == live
        # The fifth row must be visible above the pinned hint and actions
        # even when the compact editor opens directly on a weather cycle.
        window.record()
        clip = window.get_visible_dialog()
        fields = fields_in(clip.controls, studio["Adw"])
        until(lambda: clip.preview.get_mapped() and visible(clip.preview), 4)
        bottom = fields["Clip length (s)"]
        _, area = bottom.compute_bounds(clip)
        _, hint = clip.hint.compute_bounds(clip)
        assert area.get_height() > 0 and area.get_y() + area.get_height() <= hint.get_y(), (
            "Time away pushed the clip length under the footer"
        )
        dismiss(clip)
        # Share, save and record each get an independent time picker.
        resize(window, until, 908, 714)
        for kind in ("scene", "still", "clip"):
            with patch.object(window, "pick") as pick:
                if kind == "scene":
                    window.save_scene()
                else:
                    window.save(kind)
                editor = window.get_visible_dialog()
                rows = fields_in(editor, studio["Adw"])
                away, front = rows["Time away"], rows["Weather"]
                assert away.selected == 150
                front.set_selected(0)
                assert not away.get_visible() and away.selected is None
                front.set_selected(studio["FRONTS"].index("Cycle"))
                nested = guide(away)
                nested.picks["Start"].emit("clicked")
                nested.apply.emit("clicked")
                until(lambda editor=editor: window.get_visible_dialog() is editor, 4)
                assert away.selected == 0
                if kind == "scene":
                    editor.emit("response", "save")
                    editor.force_close()
                else:
                    editor.save.emit("clicked")
                until(lambda: window.get_visible_dialog() is None)
                request = pick.call_args.args[1]
                assert request.scene == replace(first.scene, fixed=True, speed=37)
                assert window.scene() == live
        if real.player:
            window.record()
            editor = window.get_visible_dialog()
            rows = fields_in(editor, studio["Adw"])
            rows["Clip length (s)"].set_value(1)
            editor.offset.set_text("0:01:00")
            editor.preview.emit("clicked")
            until(lambda: not window.process, 90)
            before = window.get_visible_dialog()
            until(before.save.get_sensitive)
            assert "2 h 30 min away" in before.caption
            previous = window.held.process
            before.discard.emit("clicked")
            until(lambda: window.get_visible_dialog() is editor)
            nested = guide(rows["Time away"])
            nested.picks["After rain"].emit("clicked")
            nested.apply.emit("clicked")
            until(lambda: window.get_visible_dialog() is editor)
            editor.preview.emit("clicked")
            until(lambda: not window.process, 90)
            assert window.held.process != previous
            until(lambda: previous.get_identifier() is None)
            record_return(window, studio, until, real, replace(live, weather_minute=240))
            assert window.scene() == live and window.opening == rain
        window.seed.set_value(32)
        dry = guide(window.away)
        assert not dry.history.show_rain and "Cloud" in dry.rain.get_text()
        assert "Rain" not in dry.picks and "Clearest" in dry.picks
        dry.scale.set_value(720)
        dry.history.pick_time(None, dry.history.point(1 / 3), 0)
        assert dry.scale.get_value() == 240
        keys("-k", "Page_Down")
        until(lambda: dry.scale.get_value() == 210)
        dismiss(dry)
        assert window.scene().weather_minute == 150 and window.opening is None
        window.away.save(240)
        assert window.opening is None, "A different seed must not restore the picture"
        if not real.player:
            refs = cancelled()
            until(lambda: all(ref() is None for ref in refs), 4)
            for fault in ("wrong", "stall"):
                with patch.dict(os.environ, FORECAST_FAULT=fault):
                    window.away.emit("activated")
                failed = window.get_visible_dialog()
                until(lambda failed=failed: failed.query is None, 5)
                assert not failed.history.get_visible() and failed.scale.get_sensitive()
                assert "unavailable" in failed.note.get_text()
                dismiss(failed)
        window.weather.set_selected(0)
        assert not window.away.get_visible() and window.scene().weather_minute is None
        assert "--weather-minute" not in window.scene().watch("state")
        print("Weather guide, keyboard, poster, capture, sharing and cancellation passed")
    finally:
        window.destroy()


def record_return(window, studio, until, real, scene):
    """Compare a retake after changing the minute with a fresh scene replay."""
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        preview = window.get_visible_dialog()
        until(preview.save.get_sensitive)
        assert "4 h away" in preview.caption
        held = window.held.process
        clip = root / "After rain.mp4"
        picker = Mock()
        picker.save_finish.return_value = studio["Gio"].File.new_for_path(str(clip))
        with patch.object(studio["Gtk"], "FileDialog", return_value=picker):
            preview.save.emit("clicked")
        _, _, finish = picker.save.call_args.args
        finish(picker, None)
        assert window.process == held
        until(lambda: window.process is None, 120)
        assert not window.get_visible_dialog() and not window.held
        check_movie(clip)
        native = [real.player]
        if real.pack:
            native.extend(["--pack", real.pack])
        visit = root / "Return.json"
        visit.write_bytes(subprocess.check_output([*native, *scene.opening()], timeout=20))
        replay = root / "Replay.mp4"
        # fmt: off
        subprocess.run(
            [
                *native, "record", "--replay", visit, "--from-launch", "--at", "1",
                "--size", "1920x1080", "--fps", "30", "--frames", "30", "--mp4", replay,
            ],
            timeout=120, check=True,
        )
        report = subprocess.check_output(
            [
                "ffmpeg", "-v", "error", "-xerror", "-i", clip, "-i", replay,
                "-filter_complex", "psnr=stats_file=-", "-f", "null", "-",
            ],
            timeout=30, text=True,
        )
        # fmt: on
        readings = [dict(item.split(":") for item in row.split()) for row in report.splitlines()]
        assert len(readings) == 30 and all(float(r["mse_y"]) < 1 for r in readings)
        print("Changing the weather released the old shot. All 30 new frames matched replay")


def spectacle_controls(app, studio, options, until):
    from openings import FIGURES, SCENES

    window = studio["Studio"](app, options)
    window.present()
    until(lambda: window.is_active() and window.get_width() > 0)
    names = [item.name for item in FIGURES]

    def edit():
        window.filter_button.emit("clicked")
        dialog = window.get_visible_dialog()
        until(dialog.choices[0].is_focus, timeout=4)
        assert dialog.exclude == window.scene().exclude
        for name, check in zip(names, dialog.checks, strict=True):
            assert check.get_active() == (name not in dialog.exclude)
        return dialog

    def close(button):
        button.emit("clicked")
        until(lambda: window.get_visible_dialog() is None)
        assert window.process is None

    def select(name):
        values = [item.get_string() for item in window.spectacles.get_model()]
        window.spectacles.set_selected(values.index(name))

    def keys(*actions):
        proc = subprocess.Popen(["wtype", "-s", "160", "-d", "40", *actions])
        until(lambda: proc.poll() is not None, timeout=4)
        assert proc.returncode == 0

    try:
        keys("-M", "ctrl", "-k", "k", "-m", "ctrl")
        until(lambda: window.get_visible_dialog() is not None, timeout=4)
        dialog = window.get_visible_dialog()
        until(dialog.choices[0].is_focus, timeout=4)
        keys("-k", "Right", "-k", "Right", "-k", "space")
        until(lambda: dialog.exclude == {"passage"}, timeout=4)
        keys("-k", "Tab")
        until(dialog.choices[3].is_focus, timeout=4)
        keys("-k", "Escape")
        until(lambda: window.get_visible_dialog() is None, timeout=4)
        assert not window.scene().exclude
        keys("-M", "ctrl", "-k", "e", "-m", "ctrl")
        until(lambda: window.get_visible_dialog() is not None, timeout=4)
        gallery = window.get_visible_dialog()
        until(
            lambda: gallery.choices[0].get_width() > 0 and gallery.choices[0].is_focus(), timeout=4
        )
        keys("-k", "Right")
        until(gallery.choices[1].is_focus, timeout=4)
        keys("-k", "Escape")
        until(lambda: window.get_visible_dialog() is None, timeout=4)
        dialog = edit()
        dialog.none.emit("clicked")
        assert dialog.exclude == set(names)
        close(dialog.cancel)
        assert window.scene() == studio["Scene"]()
        for item in FIGURES:
            select(item.title)
            assert window.poster_title.get_text() == item.title
            assert window.poster.get_child().get_alternative_text() == item.subject
            assert window.still_time(window.scene()) == item.second
        dialog = edit()
        dialog.choices[0].activate()
        close(dialog.apply)
        assert window.scene().spectacles == "The Last Bird"
        assert window.scene().exclude == {"great"}
        window.spectacles.set_use_subtitle(True)
        assert window.spectacles.get_subtitle() == "The Last Bird"
        assert "8 of 9" in window.spectacles.get_title()
        window.spectacles.set_use_subtitle(False)
        assert window.spectacles.get_subtitle() == "8 of 9 included"
        dialog = edit()
        dialog.choices[0].activate()
        dialog.choices[-1].activate()
        close(dialog.apply)
        assert window.scene().spectacles == "Occasional"
        assert window.scene().exclude == {"last"}
        select("The Great Crow")
        window.pace.set_selected(1)
        assert window.scene().spectacles == "None"
        window.pace.set_selected(0)
        assert window.scene().spectacles == "The Great Crow"
        window.light.set_selected(list(studio["LIGHT"]).index("Calendar"))
        assert window.scene().spectacles == "Occasional"
        assert window.spectacles.get_model().get_n_items() == 2
        dialog = edit()
        dialog.none.emit("clicked")
        close(dialog.apply)
        assert window.scene().exclude == set(names)
        window.apply_opening(SCENES[-1].scene, SCENES[-1])
        assert window.scene().exclude == set(names)
        window.browse.emit("clicked")
        gallery = window.get_visible_dialog()
        gallery.choices[0].get_parent().set_direction(studio["Gtk"].TextDirection.RTL)
        until(
            lambda: gallery.choices[-1].get_width() > 0 and gallery.choices[-1].is_focus(),
            timeout=4,
        )
        keys("-k", "Right")
        until(gallery.choices[-2].is_focus, timeout=4)
        keys("-k", "Escape")
        until(lambda: window.get_visible_dialog() is None, timeout=4)
        dialog = edit()
        dialog.all.emit("clicked")
        dialog.choices[2].activate()
        close(dialog.apply)
        assert window.opening == SCENES[-1]
        assert window.still_time(window.scene()) == SCENES[-1].second
        assert window.scene().exclude == {"passage"}
        assert window.scene().spectacles == "Occasional"
        window.apply_opening(FIGURES[2].scene)
        assert window.scene().spectacles == "Occasional"
        assert window.scene().light == FIGURES[2].scene.light
        assert window.scene().exclude == {"passage"}
        select("None")
        dialog = edit()
        dialog.all.emit("clicked")
        close(dialog.apply)
        assert not window.scene().exclude and window.scene().spectacles == "None"
        print("Filters keep the selected name, gallery timing and local comfort choices")
    finally:
        window.destroy()


def camera_controls(root, window, until):
    def close(button):
        button.emit("clicked")
        until(lambda: window.get_visible_dialog() is None)
        assert not list(root.glob(".fjord-preview-*"))

    original = window.scene()
    dialog = viewfinder(window, until)
    assert "Clearing" in dialog.caption.get_text()
    finder = dialog.finder
    assert finder.frame.zoom == 100 and not dialog.scales[1].get_sensitive()
    width, height = finder.get_width(), finder.get_height()
    finder.drag.emit("drag-begin", 0.25 * width, 0.5 * height)
    assert finder.frame.zoom == 150 and finder.frame.left == 0
    finder.drag.emit("drag-update", width, -height)
    finder.drag.emit("drag-end", width, -height)
    assert (finder.frame.left, finder.frame.top) == (100, 0)
    assert dialog.scales[1].get_sensitive() and dialog.values[1].get_text() == "100%"
    close(dialog.cancel)
    assert window.scene() == original

    dialog = viewfinder(window, until)
    for scale, level in zip(dialog.scales, (173, 29, 41), strict=True):
        scale.set_value(level)
    close(dialog.apply)
    assert window.scene().fixed and window.camera.get_subtitle() == "173% zoom"
    assert "173,29,41" in window.scene().watch("state")
    window.fixed.set_active(False)
    assert window.scene() == original
    window.pace.set_selected(1)
    assert "173,29,41" in window.scene().watch("state")
    assert not window.fixed.get_sensitive() and window.frame_button.is_sensitive()
    dialog = viewfinder(window, until)
    assert dialog.finder.frame == window.scene().framing
    dialog.reset.emit("clicked")
    close(dialog.apply)
    window.pace.set_selected(0)
    assert window.scene().fixed and window.scene().framing is None
    window.fixed.set_active(False)
    for result in ("stall", "bad"):
        with patch.dict(os.environ, PREVIEW_RESULT=result):
            window.lookup_action("frame").activate(None)
        if result == "stall":
            window.progress.close()
        until(lambda: window.process is None)
        if result == "bad":
            error = window.get_visible_dialog()
            assert error.get_heading() == "Could not finish"
            error.force_close()
        until(lambda: window.get_visible_dialog() is None)
        assert not list(root.glob(".fjord-preview-*"))
        assert window.scene() == original
    print("Framing follows click, drag, keyboard values and Gentle and discards failed previews")


def resize(window, until, width, height):
    # On its first configure Studio may already be active but still report
    # its default size. Let it commit the compositor's tiled size first.
    def configured():
        node = json.loads(subprocess.check_output(["swaymsg", "-rt", "get_tree"], timeout=4))
        while not node.get("focused") and node["focus"]:
            children = node["nodes"] + node.get("floating_nodes", [])
            node = next(child for child in children if child["id"] == node["focus"][0])
        rect = node["rect"]
        return (
            node.get("pid") == os.getpid()
            and rect["width"] == window.get_width()
            and rect["height"] == window.get_height()
        )

    until(configured, timeout=4)
    subprocess.run(
        ["swaymsg", "-q", f"floating enable, resize set width {width} px height {height} px"],
        check=True,
        timeout=4,
    )
    until(lambda: window.get_height() == height and window.get_width() == width)


def picture_controls(app, studio, options, root, until):
    from scene import EPOCH

    window = studio["Studio"](app, options)
    window.present()
    sizes = studio["PICTURE_SIZES"]
    until(lambda: window.is_active() and window.get_width() > 0)
    original = window.scene()

    def close(button):
        button.emit("clicked")
        until(lambda: window.get_visible_dialog() is None)
        assert not list(root.glob(".fjord-preview-*"))

    def choices(widget):
        if isinstance(widget, studio["Adw"].ComboRow) and widget.get_title() == "Picture size":
            yield widget
        child = widget.get_first_child()
        while child is not None:
            yield from choices(child)
            child = child.get_next_sibling()

    try:
        editor = viewfinder(window, until)
        finder = editor.finder
        assert editor.sizes.get_subtitle() == sizes[0].label
        editor.sizes.set_selected(1)
        until(lambda: window.process is None and editor.size == sizes[1], timeout=4)
        until(lambda: finder.area().x > 0 and finder.get_width() > 0)
        area = finder.area()
        assert "9∶16" in editor.caption.get_text()
        assert abs(area.width * 16 / 9 - area.height) < 1e-6
        finder.drag.emit("drag-begin", area.x / 2, area.height / 2)
        finder.drag.emit("drag-update", area.width / 2, area.height / 2)
        finder.drag.emit("drag-end", area.width / 2, area.height / 2)
        assert finder.frame.zoom == 100, "A click outside the portrait moved it"
        finder.drag.emit("drag-begin", area.x + area.width / 2, area.y + area.height / 2)
        finder.drag.emit("drag-update", area.width / 12, -area.height / 12)
        finder.drag.emit("drag-end", area.width / 12, -area.height / 12)
        assert (finder.frame.zoom, finder.frame.left, finder.frame.top) == (150, 75, 25)
        current = finder.frame
        before = finder.picture
        for result in ("stall", "bad"):
            with patch.dict(os.environ, PREVIEW_RESULT=result):
                editor.sizes.set_selected(3)
            if result == "stall":
                window.progress.close()
            until(lambda: window.process is None)
            if result == "bad":
                error = window.get_visible_dialog()
                assert error.get_heading() == "Could not finish"
                error.force_close()
            until(lambda: window.get_visible_dialog() == editor)
            assert finder.picture == before and editor.sizes.get_selected() == 1
            assert finder.frame == current and editor.size == sizes[1]
            assert editor.sizes.get_subtitle() == sizes[1].label
        close(editor.cancel)
        assert window.picture_size == sizes[0] and window.scene() == original

        with (
            patch("scene.time", SimpleNamespace(time=lambda: EPOCH + 5376900)) as clock,
            patch.object(window, "launch", wraps=window.launch) as launch,
        ):
            editor = viewfinder(window, until)
            clock.time = lambda: EPOCH + 8139200
            for i in (5, 2, 3, 4, 1):
                editor.sizes.set_selected(i)
                until(
                    lambda active=i: window.process is None and editor.size == sizes[active],
                    timeout=4,
                )
                assert editor.sizes.get_subtitle() == sizes[i].label
                image = editor.finder.picture
                assert f"{image.get_width()}x{image.get_height()}" == sizes[i].preview
                args = launch.call_args.args[0]
                assert float(args[args.index("--moment") + 1]) == 5376900, (
                    "Changing the shape moved the light"
                )
        assert window.scene() == original
        # Portrait must fit above the fold even at Studio's minimum height.
        resize(window, until, 320, 360)
        finder = editor.finder
        until(lambda: 0 < finder.get_width() <= 320)
        scroll = editor.get_child().get_content()
        until(lambda: finder.get_height() <= scroll.get_height(), timeout=4)
        valid, bounds = finder.compute_bounds(scroll)
        assert (
            valid
            and bounds.get_y() >= 0
            and bounds.get_y() + bounds.get_height() <= scroll.get_height()
        ), "The bottom of the portrait is outside the visible preview"
        resize(window, until, 908, 714)
        until(lambda: finder.get_height() == 340, timeout=4)
        close(editor.apply)
        assert window.picture_size == sizes[1]
        for kind in ("still", "clip", "scene"):
            if kind == "scene":
                window.save_scene()
            else:
                window.save(kind)
            dialog = window.get_visible_dialog()
            controls = list(
                choices(dialog.get_extra_child() if kind == "scene" else dialog.controls)
            )
            if kind == "scene":
                assert not controls
            else:
                (size,) = controls
                assert size.get_selected() == 1
                assert size.get_subtitle() == sizes[1].label
                size.set_selected(4)
                assert size.get_subtitle() == sizes[4].label
                with patch.object(window, "pick") as pick:
                    dialog.save.emit("clicked")
                    request = pick.call_args.args[1]
                assert request.size == sizes[4]
                assert window.picture_size == sizes[1], "The chooser has not saved anything yet"
            dialog.force_close()
            until(lambda: not window.get_visible_dialog())
        picker = Mock()
        path = root / "wide.png"
        picker.save_finish.return_value = studio["Gio"].File.new_for_path(str(path))
        request = studio["Export"](studio["Scene"](weather="Fair"), "still", size=sizes[4])
        choose(window, picker, request)
        until(lambda: window.process is None)
        assert path.read_bytes() == b"new" and window.picture_size == sizes[4]
        window.apply_opening(replace(original, weather="Clearing"))
        assert window.picture_size == sizes[4]
        print(
            "Six sizes preserve the framed picture through resize, preview failure and cancellation"
        )
    finally:
        if window.process:
            window.process.force_exit()
            window.process.wait()
        window.destroy()


def frame_export(app, studio, options, until):
    """Frame a chosen instant without redirecting playback or the next export."""
    from scene import EPOCH, Framing, capture_time

    window = studio["Studio"](app, options)
    window.present()
    until(lambda: window.is_active() and window.get_width() > 0)
    sizes = studio["PICTURE_SIZES"]
    original = window.scene()

    def choose_camera(dialog, index):
        dialog.camera.grab_focus()
        dialog.camera.popup()
        menu = dialog.camera.get_popover()
        until(menu.get_mapped, 4)
        args = ["-k", "Down"] * index
        keys = subprocess.Popen(["wtype", "-s", "160", "-d", "80", *args, "-k", "Return"])
        until(lambda: keys.poll() is not None and not menu.get_mapped(), 4)
        assert keys.returncode == 0

    def close(dialog, parent=None):
        dialog.close()
        until(lambda: window.get_visible_dialog() == parent)

    def show_frame(dialog):
        keys = subprocess.Popen(["wtype", "-s", "160", "-M", "ctrl", "f", "-m", "ctrl"])
        until(lambda: keys.poll() is not None and window.get_visible_dialog() != dialog)
        assert keys.returncode == 0
        until(lambda: not window.process)
        return window.get_visible_dialog()

    # Keep only the command. A mock retaining the destination would also
    # retain the nested editors and their textures after window teardown.
    launch = window.launch
    commands = []

    def observe(args, *rest, **kwargs):
        commands.append(args)
        return launch(args, *rest, **kwargs)

    try:
        with (
            patch("scene.time", SimpleNamespace(time=lambda: EPOCH + 5376900)) as clock,
            patch.object(window, "launch", observe),
        ):
            window.record()
            dialog = window.get_visible_dialog()
            until(dialog.get_mapped)
            assert not dialog.fixed
            dialog.offset.set_text("20:01")
            assert not dialog.frame.get_enabled()
            dialog.offset.set_text("7:40:16")
            assert dialog.frame.get_enabled() and not window.process
            dialog.offset.grab_focus()
            dialog.offset.set_position(-1)
            finder = show_frame(dialog)
            args = commands[-1]
            assert float(args[args.index("--moment") + 1]) == 5376900
            assert "--locked" in args and "--framing" not in args and "--from-launch" in args
            assert float(args[args.index("--at") + 1]) == capture_time("7:40:16")
            assert "7:40:16" in finder.caption.get_text()
            first = finder.weak_ref()
            clock.time = lambda: EPOCH + 8139200
            chosen = Framing(157, 31, 54)
            finder.set_frame(chosen)
            finder.sizes.set_selected(1)
            until(lambda: not window.process and finder.size == sizes[1])
            args = commands[-1]
            assert float(args[args.index("--moment") + 1]) == 5376900
            finder.apply.emit("clicked")
            until(lambda: window.get_visible_dialog() == dialog)
            assert dialog.sizes.get_selected() == 1 and dialog.fixed and dialog.framing == chosen
            assert dialog.offset.get_text() == "7:40:16"
            assert window.scene() == original and window.picture_size == sizes[0]
            dialog.offset.grab_focus()
            resize(window, until, 320, 360)
            until(lambda: 0 < dialog.get_width() <= 320)
            heading = dialog.heading
            _, natural, *_ = heading.measure(studio["Gtk"].Orientation.HORIZONTAL, -1)
            assert 0 < natural <= heading.get_width(), "Camera hid the held light"
            choose_camera(dialog, 0)
            assert not dialog.fixed
            choose_camera(dialog, 1)
            assert dialog.fixed and dialog.framing == chosen
            choose_camera(dialog, 2)
            until(lambda: not window.process and window.get_visible_dialog() != dialog)
            finder = window.get_visible_dialog()
            assert finder.finder.frame == chosen and finder.size == sizes[1]
            until(lambda: first() is None, timeout=4)
            finder.reset.emit("clicked")
            close(finder, dialog)
            for response in ("stall", "bad"):
                with patch.dict(os.environ, PREVIEW_RESULT=response):
                    dialog.frame.activate(None)
                if response == "stall":
                    window.progress.close()
                until(lambda: window.process is None)
                if response == "bad":
                    error = window.get_visible_dialog()
                    assert error.get_heading() == "Could not finish"
                    close(error, dialog)
                assert window.get_visible_dialog() == dialog
                assert (
                    dialog.fixed and dialog.framing == chosen and dialog.sizes.get_selected() == 1
                )
            editors = (dialog.weak_ref(), finder.weak_ref(), finder.finder.picture.weak_ref())
            with patch.object(window, "pick") as pick:
                dialog.save.emit("clicked")
                request = pick.call_args.args[1]
            assert request.scene == replace(
                original.freeze_light(),
                custom_time=5376900,
                fixed=True,
                framing=chosen,
                weather="Clearing",
            )
            assert request.offset == capture_time("7:40:16")
            assert request.size == sizes[1] and request.seconds == 12
            until(lambda: not window.get_visible_dialog())
            assert window.scene() == original and window.picture_size == sizes[0]
        dialog = finder = heading = None
        until(lambda: all(ref() is None for ref in editors), timeout=4)
        window.save()
        dialog = window.get_visible_dialog()
        until(lambda: dialog.get_mapped() and dialog.get_width() > 0)
        assert not dialog.fixed and not dialog.framing and dialog.sizes.get_selected() == 0
        close(dialog)
        window.pace.set_selected(1)
        window.save()
        dialog = window.get_visible_dialog()
        until(lambda: dialog.get_mapped() and dialog.get_width() > 0)
        assert dialog.fixed and not dialog.mode.get_enabled()
        dialog.mode.activate(studio["GLib"].Variant("s", "moving"))
        assert dialog.fixed and dialog.frame.get_enabled()
        close(dialog)
        print("A late fixed frame stays with one export through resize, cancellation and retry")
    finally:
        if window.process:
            window.process.force_exit()
            window.process.wait()
        window.destroy()


def time_entry_resize(app, studio, options, until):
    """Changing between a floating dialog and a sheet must not replace a selection."""
    window = studio["Studio"](app, options)
    window.present()
    until(lambda: window.is_active() and window.get_width() > 0)
    try:
        resize(window, until, 908, 714)
        for action in (window.save, window.record, window.watch_from):
            action()
            dialog = window.get_visible_dialog()
            entry = dialog.offset
            text = entry.get_delegate()
            # When GTK hands off the primary selection, the departing text
            # widget must not claim it back with a soon-to-be-freed buffer.
            retained = []
            primary = text.get_primary_clipboard()

            def released(row, retained=retained, primary=primary):
                if row.has_focus() and row.get_selection_bounds() and primary.get_content():
                    retained.append(True)

            text.connect_after("unrealize", released)
            until(lambda row=text: row.get_mapped() and row.get_width() > 0, 4)
            assert entry.grab_focus()
            entry.set_text("17:40:09")
            for width, height, anchor, cursor in ((320, 360, 5, 5), (908, 714, 5, 3)):
                entry.select_region(anchor, cursor)
                resize(window, until, width, height)
                until(lambda row=text: row.get_mapped() and row.get_width() > 0, 4)
                assert text.is_focus() and entry.get_text() == "17:40:09"
                assert (text.props.selection_bound, text.get_position()) == (anchor, cursor)
                assert not retained, "Unrealized time entry reclaimed the primary selection"
            dialog.close()
            until(lambda: window.get_visible_dialog() is None)
            assert not entry.get_selection_bounds(), "Closed editor kept a live text selection"
        print("All three editors keep a selection across resize and release it on close")
    finally:
        window.destroy()


def visible_labels(widget, gtk):
    if isinstance(widget, gtk.Label) and widget.get_mapped():
        yield widget
    child = widget.get_first_child()
    while child:
        yield from visible_labels(child, gtk)
        child = child.get_next_sibling()


def spectacle_time_controls(app, studio, options, until, real):
    """Ask for a moment in this flight. Only the open editor should change."""
    from openings import SCENES
    from scene import FRONTS, Scene, capture_time

    settings = SimpleNamespace(player=str(real.player or options.player), pack=real.pack)
    window = studio["Studio"](app, settings)
    window.present()
    until(lambda: window.is_active() and window.get_width() > 0)
    action = "Find a spectacle…"
    evening = SCENES[-1]
    moving = [
        ("The Passage", "0:56:29"),
        ("The Feather", "4:03:14"),
        ("The Stillness", "7:36:27"),
        ("The Great Crow", "11:22:12"),
        ("The Last Bird", "13:36:10"),
        ("The Inversion", "19:14:14"),
    ]

    def keys(*args):
        process = subprocess.Popen(["wtype", "-s", "160", "-d", "50", *args])
        until(lambda: process.poll() is not None, 5)
        assert process.returncode == 0

    def fields(dialog):
        return fields_in(dialog.get_child(), studio["Adw"])

    def open_guide(editor, expected):
        held = window.held
        assert action in fields(editor)
        keys("-M", "ctrl", "-k", "g", "-m", "ctrl")
        until(lambda: window.get_visible_dialog() is not editor, 4)
        guide = window.get_visible_dialog()
        assert guide.get_title() == "Find a spectacle"
        until(lambda: guide.query is None and guide.picks and guide.picks[0][0].is_focus(), 6)
        choices = [(row.get_title(), time.get_text()) for row, time, _ in guide.picks]
        assert choices == expected, (choices, expected)
        assert not window.busy() and window.held is held
        until(lambda: all(time.get_width() > 0 for _, time, _ in guide.picks))
        for row, time, _ in guide.picks:
            for label in visible_labels(row, studio["Gtk"]):
                assert not label.get_layout().is_ellipsized(), "Clipped spectacle or time"
        return guide

    def chosen(editor, mark):
        until(
            lambda: (
                window.get_visible_dialog() == editor and editor.offset.get_delegate().is_focus()
            ),
            5,
        )
        assert editor.offset.get_text() == mark
        assert editor.offset.get_selection_bounds() == (0, len(mark))
        assert editor.save.get_sensitive()

    def close(dialog):
        dialog.close()
        until(lambda: window.get_visible_dialog() is None, 4)

    def quick_guide(key):
        # Send both shortcuts on one press of Control. The new editor
        # may not have allocated or focused its entry before G arrives.
        until(lambda: window.get_focus() and window.get_focus().is_ancestor(window.get_content()))
        process = subprocess.Popen(
            ["wtype", "-s", "120", "-M", "ctrl", "-k", key, "-k", "g", "-m", "ctrl"]
        )
        until(lambda: process.poll() is not None, 5)
        assert process.returncode == 0
        until(lambda: hasattr(window.get_visible_dialog(), "picks"), 4)
        guide = window.get_visible_dialog()
        until(lambda: guide.query is None and guide.picks, 6)
        guide.close()
        until(lambda: window.get_visible_dialog() is not guide)
        editor = window.get_visible_dialog()
        assert guide.offset() is editor.offset
        close(editor)

    try:
        resize(window, until, 320, 360)
        assert window.scene() == Scene()
        dated = Scene(light="Calendar", weather="Changing", custom_time=165900)
        for private in (False, True):
            if private:
                window.apply_opening(dated)
                window.location = (0, 0)
            window.watch_from("0:06")
            dialog = window.get_visible_dialog()
            assert action not in fields(dialog)
            keys("-M", "ctrl", "-k", "g", "-m", "ctrl")
            assert window.get_visible_dialog() == dialog and not window.busy()
            close(dialog)

        window.apply_opening(dated)
        window.watch_from("0:01")
        editor = window.get_visible_dialog()
        guide = open_guide(editor, moving)
        assert guide.scene == dated
        guide.close()
        until(lambda: window.get_visible_dialog() is editor)
        close(editor)
        window.apply_opening(evening.scene, evening)
        window.set_speed(37)
        source = window.scene()

        for key in ("t", "s", "r"):
            quick_guide(key)
        print("Ctrl+G works before focus reaches a new time entry")

        window.watch_from("20:00:01")
        dialog = window.get_visible_dialog()
        assert not dialog.save.get_sensitive()
        dialog.front.set_selected(FRONTS.index("Cycle"))
        dialog.away.set_minute(150)
        guide = open_guide(dialog, moving)
        assert guide.scene == replace(source, weather="Cycle", weather_minute=150)
        keys(*["-k", "Down"] * 5)
        assert guide.picks[-1][0].is_focus()
        refs = [w.weak_ref() for w in (guide, guide.approach, guide.picks[-1][0])]
        keys("-k", "Escape")
        until(lambda: window.get_visible_dialog() is dialog)
        assert dialog.offset.get_text() == "20:00:01" and not dialog.save.get_sensitive()
        del guide
        until(lambda: all(ref() is None for ref in refs), 4)

        guide = open_guide(dialog, moving)
        guide.approach.set_active(True)
        assert guide.picks[0][1].get_text() == "0:54:22"
        keys("-k", "Return")
        chosen(dialog, "0:54:22")
        keys("-k", "Up")
        with patch.object(window, "choose_scene_file") as save:
            dialog.save.emit("clicked")
            save.assert_called_once_with(replace(guide.scene, mark="0:54:23"))
        close(dialog)
        assert window.scene() == source and window.opening is evening
        print("Watch from keeps changes local and finds the approach at 37% speed")

        # A closing sheet may still have focus when the next editor opens.
        # Change the camera so a shortcut reaching the old guide is visible.
        resize(window, until, 908, 714)
        window.watch_from("0:01")
        editor = window.get_visible_dialog()
        guide = open_guide(editor, moving)
        keys("-k", "Up", "-k", "space", *["-k", "Down"] * 6, "-k", "Return")
        chosen(editor, "19:12:07")
        close(editor)
        assert not editor.offset.get_selection_bounds()
        del editor, guide
        window.record()
        clip = window.get_visible_dialog()
        clip.mode.change_state(studio["GLib"].Variant("s", "fixed"))
        guide = open_guide(clip, [item for item in moving if item != moving[4]])
        keys("-k", "Escape")
        until(lambda: window.get_visible_dialog() is clip)
        close(clip)
        del clip, guide
        window.save()
        still = window.get_visible_dialog()
        guide = open_guide(still, moving)
        keys(*["-k", "Down"] * 3, "-k", "Return")
        chosen(still, "11:22:12")
        close(still)
        assert not still.offset.get_selection_bounds()
        del still, guide
        print("The spectacle shortcut and text selection follow the active editor")

        resize(window, until, 320, 360)
        window.exclude = frozenset({"plume"})
        window.update_spectacles("Occasional")
        origin = window.scene()
        window.record()
        clip = window.get_visible_dialog()
        fields(clip)["Clip length (s)"].set_value(3)
        clip.mode.change_state(studio["GLib"].Variant("s", "fixed"))
        expected = [moving[i] for i in (0, 2, 3, 5)]
        guide = open_guide(clip, expected)
        assert guide.scene.fixed and guide.lead == 1.5
        guide.approach.set_active(True)
        until(lambda: guide.picks[0][1].get_text() == "0:56:12.35")
        for row, time, _ in guide.picks:
            for label in visible_labels(row, studio["Gtk"]):
                assert not label.get_layout().is_ellipsized(), label.get_text()
        guide.picks[0][0].emit("activated")
        chosen(clip, "0:56:12.35")
        point = clip.placement
        assert point.get_title() == "Moment 0:56:29"
        assert point.get_subtitle() == "Frame 46 of 90"
        clip.frame_rate.set_selected(1)
        assert clip.offset.get_text() == "0:56:12.35"
        assert point.get_subtitle() == "Frame 91 of 180"
        assert clip.frame_rate.get_selected_item().get_string() == "60 fps"
        assert point.activate_action("clip.place", studio["GLib"].Variant("s", "end"))
        assert point.get_subtitle() == "Frame 180 of 180"
        assert clip.offset.get_text() == "0:55:25.885"
        # Editing a start manually releases the placement. The other rate
        # can put a picture between frames without changing the typed start.
        clip.offset.set_text("0:56:28.815")
        assert point.get_subtitle() == "Frame 2 of 180"
        clip.frame_rate.set_selected(0)
        assert point.get_subtitle() == "Between frames"
        assert clip.offset.get_text() == "0:56:28.815" and not point.peek.get_sensitive()
        clip.frame_rate.set_selected(1)
        assert point.get_subtitle() == "Frame 2 of 180" and point.peek.get_sensitive()
        assert point.activate_action("clip.place", studio["GLib"].Variant("s", "middle"))
        clip.frame_rate.set_selected(0)
        assert point.get_subtitle() == "Frame 46 of 90"
        assert point.activate_action("clip.place", studio["GLib"].Variant("s", "approach"))
        fields(clip)["Clip length (s)"].set_value(30)
        assert clip.offset.get_text() == "0:54:22.40"
        assert point.get_subtitle() == "Frame 181 of 900"
        fields(clip)["Clip length (s)"].set_value(3)
        with patch.object(window, "pick") as pick:
            clip.save.emit("clicked")
            request = pick.call_args.args[1]
            assert request.offset == capture_time("0:56:12.35") and request.seconds == 3
            assert request.timecode and request.scene == replace(origin, fixed=True)
        until(lambda: window.get_visible_dialog() is None)
        assert window.scene() == origin

        resize(window, until, 908, 714)
        window.save()
        still = window.get_visible_dialog()
        guide = open_guide(still, [item for item in moving if item != moving[1]])
        assert guide.lead == 0 and not hasattr(guide, "approach")
        keys("-k", "Down", "-k", "Down", "-k", "Return")
        chosen(still, "11:22:12")
        close(still)
        assert window.scene() == origin
        print("The fixed clip skips The Last Bird. A still keeps the exact scheduled frame")

        if real.player:
            from scene import command
            from snapshots import decode

            window.record()
            clip = window.get_visible_dialog()
            held = None
            times = [item for item in moving if item != moving[1]]
            frames = []
            for approach in (False, True, False):
                guide = open_guide(clip, times)
                guide.approach.set_active(approach)
                mark = "0:54:22.40" if approach else "0:56:29"
                keys("-k", "Return")
                chosen(clip, mark)
                clip.preview.emit("clicked")
                if held is None:
                    held = window.process
                assert held and window.process is held
                until(lambda: not window.busy(), 90)
                preview = window.get_visible_dialog()
                until(preview.save.get_sensitive)
                assert window.held.process is held and preview.moment == replace(origin, mark=mark)
                frames.append(decode(os.pread(preview.picture.fileno(), 16 << 20, 0)))
                preview.discard.emit("clicked")
                until(lambda: window.get_visible_dialog() is clip)
            close(clip)
            until(lambda: not window.held and held.get_identifier() is None)
            assert held.get_successful()
            start, stop = map(capture_time, ("0:54:22.40", "0:56:29"))
            args = [
                "record",
                *origin.arguments(),
                "--size",
                "1920x1080",
                "--sample-at",
                f"0,{start},{stop}",
            ]
            rgba = bytearray(
                subprocess.check_output(command(real.player, real.pack, args), timeout=90)
            )
            del rgba[3::4]
            stride = 1920 * 1080 * 3
            assert len(rgba) == 3 * stride
            assert frames[0] == frames[2] == rgba[2 * stride :]
            assert frames[1] == rgba[stride : 2 * stride] and frames[1] != frames[0]
            assert window.scene() == origin
            print("The Passage, its approach and the return match a flight steered from launch")
        else:
            window.watch_from("0:04")
            editor = window.get_visible_dialog()
            row = fields(editor)[action]
            for fault in ("empty", "invalid", "long", "exit", "cancel", "stall"):
                with patch.dict(os.environ, MOMENTS_FAULT=fault):
                    row.emit("activated")
                report = window.get_visible_dialog()
                process = report.query
                assert process is not None
                if fault != "cancel":
                    until(lambda report=report: report.query is None, 7 if fault == "stall" else 3)
                    assert not report.picks
                    notice = "No spectacles" if fault == "empty" else "unavailable"
                    assert notice in report.note.get_text()
                report.close()
                until(lambda: window.get_visible_dialog() is editor)
                until(lambda process=process: process.get_identifier() is None)
                assert not window.busy() and editor.offset.get_text() == "0:04"
            close(editor)
            print("Empty, failed and cancelled guides leave the editable time alone")
    finally:
        if window.process:
            window.process.force_exit()
        window.release_shot()
        window.destroy()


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


def picture_time_controls(app, studio, options, real, root, until):
    """Use the submitted frame after changing this visit's weather, camera and pace."""
    from openings import WEATHER
    from scene import Framing, Scene, command

    Gtk, GLib, Gio = studio["Gtk"], studio["GLib"], studio["Gio"]
    settings = SimpleNamespace(player=str(real.player or options.player), pack=real.pack)
    window = studio["Studio"](app, settings)
    window.present()
    until(lambda: window.is_active() and window.get_width() > 0)

    def keys(*actions):
        proc = subprocess.Popen(["wtype", "-s", "160", "-d", "70", *actions])
        until(lambda: proc.poll() is not None, 5)
        assert proc.returncode == 0

    def shortcut(letter):
        keys("-M", "ctrl", "-k", letter, "-m", "ctrl")

    def picture_size(preview):
        # The bottom sheet can briefly grow past its final height while
        # opening, even after the caption has wrapped. Compare settled
        # allocations so a change in the footer still fails the check.
        clock = preview.get_frame_clock()
        frame = clock.get_frame_counter()
        size, changed = None, 0

        def settled():
            nonlocal size, changed
            current = preview.preview.get_width(), preview.preview.get_height()
            now = GLib.get_monotonic_time()
            if current != size:
                size, changed = current, now
            return min(size) > 0 and clock.get_frame_counter() > frame and now - changed >= 200_000

        preview.queue_draw()
        until(settled, 4)
        return size

    def share(target=None, *, owner=None, click=False):
        picker = Mock()
        with patch.object(Gtk, "FileDialog", return_value=picker):
            if click:
                owner.when.emit("clicked")
            else:
                keys("-M", "ctrl", "-M", "shift", "-k", "s", "-m", "shift", "-m", "ctrl")
        picker.set_initial_name.assert_called_once_with("Fjord at 0-09-02.json")
        _, _, complete, request = picker.save.call_args.args
        assert request[1].scene == expected
        if target:
            picker.save_finish.return_value = Gio.File.new_for_path(str(target))
        else:
            picker.save_finish.side_effect = GLib.Error.new_literal(
                Gtk.dialog_error_quark(), "Cancelled", Gtk.DialogError.DISMISSED
            )
        complete(picker, None, request)
        until(lambda: not window.busy() and window.get_visible_dialog() is (owner or photo))

    def play_from_picture():
        # The clip editor borrows the F12 flight. Keep it through a
        # fractional exposure, a return to the mark and Save As.
        shortcut("r")
        cut = window.get_visible_dialog()
        fields_in(cut.controls, studio["Adw"])["Clip length (s)"].set_value(1)
        assert cut.placement.activate_action("clip.place", GLib.Variant("s", "middle"))
        assert cut.offset.get_text() == "0:08:28.25"
        cut.play.emit("clicked")
        assert window.process is visit
        until(lambda: isinstance(window.get_visible_dialog(), studio["ClipDialog"]), 90)
        movie = window.get_visible_dialog()
        until(movie.cue.get_mapped, 5)
        assert window.held.process is visit and window.held.offset == 26825 / 3000
        assert movie.frame == 15
        stream = movie.media.get_input_stream()

        def inspect(index, *, other=False):
            until(lambda: movie.paused_frame and movie.paused_frame.preview_frame == index)
            assert movie.still.is_sensitive()
            if other:
                keys("-M", "ctrl", "-M", "shift", "-k", "p", "-m", "shift", "-m", "ctrl")
            else:
                shortcut("p")
            until(lambda: isinstance(window.get_visible_dialog(), studio["SnapshotDialog"]), 60)
            frame = window.get_visible_dialog()
            until(frame.save.get_sensitive)
            assert window.held.process is visit and not frame.session and not frame.clip
            assert ("Moving camera" if other else "Fixed camera") in frame.caption
            if index == 15:
                assert frame.moment == expected
                assert decode(os.pread(frame.picture.fileno(), 16 << 20, 0)) == decode(png)
            else:
                # Two video frames at 25% advance half a world frame.
                at = (26825 + 17 * 25) / 3000
                assert window.held.offset == at
                assert frame.when and frame.when.get_sensitive()
                assert "At" in movie.caption and "0:09:02.50" in movie.caption
                direct = root / ("Moving.png" if other else "Between marks.png")
                scene = replace(expected, fixed=False, framing=None) if other else expected
                assert frame.moment == replace(scene, mark="0:09:02.50")
                args = scene.still(direct, at, size="1920x1080")
                subprocess.run(
                    command(real.player, real.pack, args),
                    capture_output=True,
                    timeout=60,
                    check=True,
                )
                data = os.pread(frame.picture.fileno(), 16 << 20, 0)
                assert decode(data) == decode(direct.read_bytes())
            frame.discard.emit("clicked")
            until(lambda: window.get_visible_dialog() == movie and frame.picture.closed)

        keys("-k", "p")
        until(lambda: movie.paused_frame and movie.paused_frame.preview_frame == 15)
        keys("-k", "period", "-k", "period")
        inspect(17)
        inspect(17, other=True)
        assert movie.paused_frame.scene == expected and window.held.process is visit
        keys("-k", "p")
        inspect(15)
        saved = root / "From F12.mp4"
        picker = Mock()
        picker.save_finish.return_value = Gio.File.new_for_path(str(saved))
        with patch.object(Gtk, "FileDialog", return_value=picker):
            movie.save.emit("clicked")
            picker.save.call_args.args[2](picker, None)
        until(lambda: window.get_visible_dialog() is photo and movie.picture.closed)
        assert photo.note.get_text() == "Saved clip"
        assert window.held.process is visit and window.held.offset == 272 / 30
        assert os.pread(photo.picture.fileno(), len(png), 0) == png
        check_movie(saved)
        picker.reset_mock()
        movie = None
        until(stream.is_closed, 5)
        print("A slow film kept the F12 picture and flight through an exact half-frame")

    try:
        window.apply_opening(WEATHER[2].scene, WEATHER[2])
        window.display_mode.set_selected(3)
        window.set_speed(37)
        original = window.scene()
        expected = replace(
            original,
            weather_minute=150,
            fixed=True,
            framing=Framing(125, 60, 50),
            dim=True,
            speed=25,
            mark="0:09:02",
        )
        window.watch_from("0:09:03")
        editor = window.get_visible_dialog()
        editor.away.set_minute(150)
        with patch.dict(os.environ, RETURN_PICTURE="marked"):
            editor.begin.emit("clicked")
        visit = window.process
        if real.player:
            from snapshots import decode

            until(lambda: not window.get_visible() and panorama(), 40)
            subprocess.run(["swaymsg", "-q", "focus output HEADLESS-1"], check=True, timeout=4)
            keys("-k", "c", "-k", "Page_Up", "-M", "shift", "-k", "Right", "-m", "shift")
            keys("-k", "d", "-k", "Down", "-k", "comma")
            keys("-k", "F12")
        until(lambda: not window.process and window.get_visible_dialog(), 15)
        photo = window.get_visible_dialog()
        assert isinstance(photo, studio["SnapshotDialog"]) and photo.moment == expected
        until(lambda: photo.when.get_sensitive() and photo.save.is_focus(), 5)
        assert photo.when.get_label() == expected.mark
        assert window.held and window.held.process is visit and window.held.offset == 272 / 30
        assert visit.get_identifier() is not None and not panorama()
        png = os.pread(photo.picture.fileno(), 16 << 20, 0)
        resize(window, until, 320, 360)
        share()
        assert window.scene() == original and photo.save.get_sensitive()
        assert window.held.process is visit, "Cancelling a scene must keep the flock"
        shortcut("s")
        keys("-k", "Escape")
        until(lambda: window.get_visible_dialog() is photo)
        assert window.held.process is visit, "Closing an unused editor must keep the flock"
        if real.player:
            scene = root / "From a picture.json"
            share(scene)
            assert Scene.from_opening(scene.read_bytes()) == replace(expected, display="Window")
            assert photo.note.get_text() == "Saved scene"
            still = root / "From a picture.png"
            replay = [
                "still",
                "--replay",
                str(scene),
                "--at-mark",
                "--size",
                "1920x1080",
                "--output",
                str(still),
            ]
            subprocess.run(command(real.player, real.pack, replay), timeout=60, check=True)
            assert decode(png) == decode(still.read_bytes())
            if real.require_clip_playback:
                play_from_picture()
        for kind, key in (("clip", "r"), ("still", "s")):
            shortcut(key)
            capture = window.get_visible_dialog()
            until(lambda capture=capture: capture.get_mapped() and capture.get_width() > 0)
            assert capture.offset.get_text() == expected.mark and capture.fixed
            assert capture.framing == expected.framing
            if real.player:
                if kind == "clip":
                    fields_in(capture.controls, studio["Adw"])["Clip length (s)"].set_value(1)
                    point = capture.placement
                    assert point.activate_action("clip.place", GLib.Variant("s", "middle"))
                    # Frame 16 is the exact midpoint, even at quarter speed.
                    assert point.get_subtitle() == "Frame 16 of 30"
                    assert capture.offset.get_text() == "0:08:28.25"
                    keys("-M", "ctrl", "-M", "shift", "-k", "p", "-m", "shift", "-m", "ctrl")
                    assert window.process is visit or (window.held and window.held.process is visit)
                else:
                    shortcut("p")
                until(lambda: not window.process, 60)
                preview = window.get_visible_dialog()
                until(preview.save.get_sensitive)
                assert preview.moment == expected and preview.session is None
                if kind == "clip":
                    assert preview.get_title() == "Frame 16 of 30"
                    assert "Frame 16 of 30 at 0:09:02" in preview.caption
                assert preview.when.get_label() == "Save scene…" and preview.when.get_sensitive()
                assert expected.mark in preview.caption and not preview.activate_action(
                    "moment.clip", None
                )
                # The image can finish decoding before the narrow layout takes effect.
                until(
                    lambda preview=preview: (
                        preview.notes.get_width() > 0
                        and preview.notes.get_width() == preview.preview.get_width()
                    )
                )
                before = window.held
                size = picture_size(preview)
                assert preview.when.get_height() <= preview.save.get_height() + 2
                shared = root / f"From {kind} preview.json"
                share(owner=preview)
                share(shared, owner=preview, click=kind == "still")
                assert preview.note.get_text() == "Saved scene"
                assert window.held is before and shared.read_bytes() == scene.read_bytes()
                assert picture_size(preview) == size
                assert decode(os.pread(preview.picture.fileno(), 16 << 20, 0)) == decode(png)
                path = root / ("Look.mp4" if kind == "clip" else "Look.png")
                picker = Mock()
                picker.save_finish.return_value = Gio.File.new_for_path(str(path))
                with patch.object(Gtk, "FileDialog", return_value=picker):
                    preview.save.emit("clicked")
                _, _, complete = picker.save.call_args.args
                with patch.object(window, "export_to", wraps=window.export_to) as render:
                    complete(picker, None)
                if kind == "clip":
                    clip = render.call_args.args[0]
                    assert clip.offset == 26825 / 3000 and not clip.preview_frame
                    assert clip.seconds == 1 and clip.scene == expected
                    assert window.process is visit
                until(lambda: not window.busy() and window.get_visible_dialog() is photo, 90)
                assert photo.note.get_text() == f"Saved {kind}", (kind, photo.note.get_text())
                if kind == "clip":
                    assert visit.get_identifier() is None and not window.held
                    check_movie(path)
                else:
                    assert decode(path.read_bytes()) == decode(png)
                continue
            with patch.object(window, "pick") as pick:
                capture.save.emit("clicked")
                request = pick.call_args.args[1]
            assert request.kind == kind and request.offset == 272 / 30
            assert request.scene == expected
            until(lambda: window.get_visible_dialog() is photo)
        assert window.scene() == original and window.opening is WEATHER[2]
        assert os.pread(photo.picture.fileno(), len(png), 0) == png
        keys("-k", "1")
        until(lambda: photo.preview.centre)
        before = photo.preview.centre
        photo.when.popup()
        until(photo.when.get_popover().get_mapped)
        keys("-k", "Down", "-k", "Return")
        nested = window.get_visible_dialog()
        assert isinstance(nested, studio["CaptureDialog"])
        assert nested.get_title() == "Record a clip" and nested.offset.get_text() == expected.mark
        assert photo.preview.centre == before
        keys("-k", "Escape")
        until(lambda: window.get_visible_dialog() is photo)
        refs = [w.weak_ref() for w in (photo, photo.when, photo.preview)]
        photo.discard.emit("clicked")
        until(lambda: photo.picture.closed and not window.get_visible_dialog())
        until(lambda: visit.get_identifier() is None)
        assert visit.get_successful() and not window.held
        photo = None
        until(lambda: all(ref() is None for ref in refs), 4)
        print("F12 keeps the new frame, framing and weather for a scene, still and clip")

        # Start in motion. Only visits with a live bank need to keep a
        # process waiting for more camera requests after F12.
        def from_playback(count):
            window.flock.set_selected(studio["FLOCKS"].index(count))
            scene = window.scene()
            assert scene == replace(original, flock=count)
            with patch.dict(os.environ, RETURN_PICTURE="in-flight"):
                window.watch()
            launch = window.process
            if real.player:
                until(lambda: not window.get_visible() and panorama(), 40)
                subprocess.run(["swaymsg", "-q", "focus output HEADLESS-1"], check=True, timeout=4)
                keys("-s", "850", "-k", "space", "-s", "250", "-k", "comma")
                keys("-k", "period", "-s", "250", "-k", "F12")
            until(lambda: not window.process and window.get_visible_dialog(), 15)
            picture = window.get_visible_dialog()
            assert isinstance(picture, studio["SnapshotDialog"]) and picture.moment is not None
            until(picture.when.get_sensitive)
            assert picture.moment == replace(scene, mark=picture.moment.mark)
            assert picture.moment.mark != "0:00:00" and not panorama()
            if count:
                assert window.held and window.held.process is launch
            else:
                assert not window.held and launch.get_identifier() is None
            shortcut("r")
            dialog = window.get_visible_dialog()
            assert dialog.offset.get_text() == picture.moment.mark
            if real.player:
                dialog.preview.emit("clicked")
                assert window.process and (window.process is launch) == bool(count)
                until(lambda: not window.process, 60)
                frame = window.get_visible_dialog()
                until(frame.save.get_sensitive)
                assert os.pread(frame.picture.fileno(), 16 << 20, 0) == os.pread(
                    picture.picture.fileno(), 16 << 20, 0
                )
                frame.discard.emit("clicked")
                until(lambda: window.get_visible_dialog() is dialog)
            dialog.close()
            until(lambda: window.get_visible_dialog() is picture)
            picture.discard.emit("clicked")
            until(lambda: picture.picture.closed and not window.get_visible_dialog())
            until(lambda: launch.get_identifier() is None)
            assert launch.get_successful() and not window.held and window.scene() == scene

        from_playback(original.flock)
        from_playback(0)
        print("Watch, pause and F12 keep a clip time with and without a live flock")
    finally:
        if window.process:
            window.process.force_exit()
            window.process.wait()
        window.destroy()


def picture_time_failures(app, studio, options, root, until):
    """A bad optional report or failed retake must not lose a good PNG."""
    from openings import WEATHER

    window = studio["Studio"](app, options)
    window.present()
    until(lambda: window.is_active() and window.get_width() > 0)
    window.apply_opening(WEATHER[1].scene, WEATHER[1])

    def returned(mode):
        with patch.dict(os.environ, RETURN_PICTURE=mode):
            window.start_visit(window.scene(), offset=9)
        visit = window.process
        until(lambda: not window.busy() and window.get_visible_dialog(), 5)
        return visit, window.get_visible_dialog()

    def discard(photo):
        until(photo.save.get_sensitive)
        assert os.pread(photo.picture.fileno(), 16 << 20, 0) == (root / "sample.png").read_bytes()
        photo.discard.emit("clicked")
        until(lambda: photo.picture.closed and not window.get_visible_dialog())

    try:
        for mode in ("missing-mark", "bad-mark", "bad-header", "no-hold"):
            visit, dialog = returned(mode)
            until(lambda visit=visit: visit.get_identifier() is None)
            assert visit.get_successful() and window.held is None
            if mode == "bad-header":
                assert dialog.get_heading() == "Could not finish"
                dialog.force_close()
                until(lambda: not window.get_visible_dialog())
            else:
                assert bool(dialog.when) == (mode == "no-hold")
                discard(dialog)
        visit, photo = returned("bad-retake")
        until(photo.when.get_sensitive)
        assert photo.activate_action("moment.still", None)
        editor = window.get_visible_dialog()
        editor.preview.emit("clicked")
        assert window.process is visit
        until(lambda: not window.busy())
        failed = window.get_visible_dialog()
        assert failed.get_heading() == "Could not prepare the view" and window.held is None
        failed.force_close()
        until(lambda: window.get_visible_dialog() is editor)
        editor.close()
        until(lambda: window.get_visible_dialog() is photo)
        discard(photo)
        assert window.opening is WEATHER[1]
        print("F12 releases bad reports, falls back without a hold and survives a failed retake")
    finally:
        if window.process:
            window.process.force_exit()
            window.process.wait()
        window.destroy()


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


def place_clip_controls(app, studio, options, until):
    """Frame numbers in a clip count playback frames, including in a slow flight."""
    from openings import SCENES
    from scene import capture_time

    Gtk, GLib = studio["Gtk"], studio["GLib"]
    direction = Gtk.Widget.get_default_direction()
    window = studio["Studio"](app, options)

    def preview_key(*, shifted=False):
        modifiers = ["-M", "shift"] if shifted else []
        release = ["-m", "shift"] if shifted else []
        keys = ["-M", "ctrl", *modifiers, "-k", "p", *release, "-m", "ctrl"]
        process = subprocess.Popen(["wtype", "-s", "150", "-d", "40", *keys])
        until(lambda: process.poll() is not None, 5)
        assert process.returncode == 0

    try:
        window.present()
        until(lambda: window.is_active() and window.get_width() > 0)
        window.apply_opening(SCENES[-1].scene, SCENES[-1])
        resize(window, until, 320, 560)
        Gtk.Widget.set_default_direction(Gtk.TextDirection.RTL)
        window.set_speed(48)
        window.save("clip", "19:59.993")
        dialog = window.get_visible_dialog()
        point = dialog.placement
        until(lambda: point.get_mapped() and point.get_width() and dialog.offset.get_width())
        for widget in (point, dialog.offset):
            for label in visible_labels(widget, Gtk):
                assert not label.get_layout().is_ellipsized(), label.get_text()
        assert point.get_subtitle() == "Frame 1 of 360"
        assert not point.peek.get_sensitive()
        for label in visible_labels(point, Gtk):
            assert label.get_layout().get_line_count() == 1, label.get_text()
        assert point.activate_action("clip.place", GLib.Variant("s", "end"))
        assert point.get_subtitle() == "Frame 360 of 360"
        assert dialog.offset.get_text() == "19:54.249"
        assert point.peek.get_sensitive() and "360" in point.peek.get_tooltip_text()
        with patch.object(window, "render_frame") as view:
            point.peek.emit("clicked")
        frame = view.call_args.args[0]
        assert frame.offset == capture_time("19:59.993") and not frame.timecode
        assert frame.preview_frame == 359
        with patch.object(window, "export_to") as play:
            dialog.play.emit("clicked")
            recording, path = play.call_args.args
            assert path is None and recording.preview_frame == frame.preview_frame
            assert recording.offset == capture_time("19:54.249")
        assert dialog.offset.get_text() == "19:54.249"
        dialog.close()
        until(lambda: not window.get_visible_dialog())
        Gtk.Widget.set_default_direction(direction)
        resize(window, until, 320, 360)
        window.set_speed(100)
        source = window.scene()
        window.save("clip", "13:36:10")
        dialog = window.get_visible_dialog()
        point = dialog.placement
        length = fields_in(dialog.controls, studio["Adw"])["Clip length (s)"]
        until(lambda: point.menu.get_mapped() and point.menu.get_width())
        point.menu.grab_focus()
        keys = ["-k", "space", "-k", "Down", "-k", "Return"]
        process = subprocess.Popen(["wtype", "-s", "150", "-d", "100", *keys])
        until(lambda: process.poll() is not None, 5)
        assert process.returncode == 0
        until(lambda: point.get_subtitle() == "Frame 181 of 360", 4)
        assert dialog.offset.get_text() == "13:30:10"
        assert point.peek.get_sensitive() and "181" in point.peek.get_tooltip_text()
        with patch.object(window, "render_frame") as view:
            assert dialog.offset.grab_focus()
            preview_key(shifted=True)
            moment = view.call_args.args[0]
            assert moment.offset == capture_time("13:36:10") and moment.timecode
            assert moment.preview_frame == 180 and moment.seconds == 12
            preview_key()
            start = view.call_args.args[0]
            assert start == replace(moment, offset=capture_time("13:30:10"))
            assert not start.preview_frame and start.session is moment.session
        length.set_text("30")
        length.update()
        assert point.get_subtitle() == "Frame 451 of 900"
        assert dialog.offset.get_text() == "13:21:10"
        dialog.frame_rate.set_selected(1)
        assert point.get_subtitle() == "Frame 901 of 1800"
        assert dialog.offset.get_text() == "13:21:10"
        with patch.object(window, "export_to") as play:
            dialog.play.emit("clicked")
            request = play.call_args.args[0]
            assert request.fps == 60 and request.preview_frame == 900
            assert request.still_at(900).offset == moment.offset
        dialog.offset.set_text("13:36.333")
        dialog.frame_rate.set_selected(0)
        assert dialog.offset.get_text() == "13:36.333"
        assert point.get_subtitle() == "Between frames"
        assert not point.peek.get_sensitive()
        with patch.object(window, "export_to") as play:
            dialog.play.emit("clicked")
            assert play.call_args.args[0].preview_frame is None
        with patch.object(window, "render_frame") as view:
            preview_key(shifted=True)
            view.assert_not_called()
        dialog.offset.set_text("20:00:01")
        assert not dialog.save.get_sensitive() and not dialog.preview.get_sensitive()
        assert point.get_subtitle() == "Choose a start time"
        assert not point.peek.get_sensitive()
        dialog.offset.set_text("0:00")
        assert point.get_subtitle() == "Outside this clip"
        assert not point.peek.get_sensitive()
        length.set_value(1)
        assert dialog.offset.get_text() == "0:00"
        assert point.activate_action("clip.place", GLib.Variant("s", "end"))
        # Re-read the selection after committing a typed duration.
        length.set_text("3")
        with patch.object(window, "render_frame") as view:
            point.peek.emit("clicked")
        last = view.call_args.args[0]
        assert last.offset == moment.offset and last.preview_frame == 89
        assert last.seconds == 3 and last.timecode
        # Save also commits a typed duration before capturing the new offset.
        length.set_text("2")
        with patch.object(window, "pick") as pick:
            dialog.save.emit("clicked")
        request = pick.call_args.args[1]
        assert request.seconds == 2 and request.offset == capture_time("13:34:11")
        assert request.timecode and window.scene() == source and not window.busy()
        print("The marked picture follows the clip length until a manual edit")
    finally:
        Gtk.Widget.set_default_direction(direction)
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


def opening_controls(app, studio, real, root, until):
    """An offset belongs only to the requested editor after a successful replay."""
    from openings import ALTERNATES, ORIGINALS, PAIRS, SCENES, camera_view
    from scene import Framing, capture_time, command

    def parse(*args):
        return studio["parse_options"](list(args)).edit

    assert parse("opening.json") is None
    for kind, text in (("still", "0"), ("clip", "20:00"), ("watch", "17:40:09")):
        assert parse("opening.json", f"--{kind}-at", text) == (kind, text)
    for invalid in (
        ("--still-at", "1"),
        ("--watch-at", "1"),
        ("opening.json", "--watch-at", "0:09:30"),
        ("opening.json", "--watch-at", "1", "--clip-at", "2"),
        ("opening.json", "--still-at", "20:00:01"),
        ("opening.json", "--clip-at", "-2"),
        ("opening.json", "--clip-at", "1", "--still-at", "2"),
    ):
        with patch("sys.stderr"):
            try:
                parse(*invalid)
            except SystemExit as error:
                assert error.code == 2
            else:
                raise AssertionError("Invalid editor request")
    if not real.player:
        return
    window = studio["Studio"](app, SimpleNamespace(player=str(real.player), pack=real.pack))
    window.present()
    until(lambda: window.is_active() and window.get_width() > 0)
    source = replace(SCENES[-1].scene, fixed=True, framing=Framing(160, 60, 70), spectacles="None")
    path = root / "Marked scene.json"
    data = subprocess.check_output(command(real.player, real.pack, source.opening()), timeout=30)
    path.write_bytes(data)
    try:
        with patch.object(window, "launch", wraps=window.launch) as launch:
            requests = (
                ("still", "17:40:09"),
                ("clip", "0:00:01"),
                ("still", "0"),
                ("watch", "17:40:09"),
                ("watch", "0:12:00.50"),
                ("still", "0:12:00.50"),
                ("clip", "19:59:29.99"),
            )
            for kind, text in requests:
                edit = parse(str(path), f"--{kind}-at", text)
                assert window.open_file(path, edit=edit)
                until(lambda: not window.busy())
                dialog = window.get_visible_dialog()
                until(lambda dialog=dialog: dialog.get_width() > 0)
                assert dialog.offset.get_text() == text and dialog.offset.seconds == capture_time(
                    text
                )
                if kind == "watch":
                    assert isinstance(dialog, studio["WatchFromDialog"])
                    assert dialog.get_title() == "Watch from" and dialog.begin.get_sensitive()
                else:
                    assert isinstance(dialog, studio["CaptureDialog"])
                    assert dialog.fixed and dialog.framing == source.framing
                    assert dialog.get_title() == (
                        "Save a still" if kind == "still" else "Record a clip"
                    )
                    assert dialog.save.get_sensitive()
                assert window.scene() == source
                dialog.close()
                until(lambda: not window.get_visible_dialog())
            assert [c.args[0][0] for c in launch.call_args_list] == ["scene"] * len(requests)
        invalid = root / "Invalid opening.json"
        invalid.write_bytes(b"{}")
        assert window.open_file(invalid, edit=("watch", "4"))
        until(lambda: not window.busy())
        error = window.get_visible_dialog()
        assert error.get_heading() == "Could not open scene"
        error.force_close()
        until(lambda: not window.get_visible_dialog())
        assert window.open_file(path)
        until(lambda: not window.busy())
        assert not window.get_visible_dialog() and window.scene() == source
        assert path.read_bytes() == data and not window.held
        print("Opening at a timecode only opens the requested editor after a valid replay")

        views = ORIGINALS + ALTERNATES + PAIRS
        for item in views:
            # Reuse one filename. Only the direction and mark should tell
            # the two instants on the Divide or the inlet apart.
            window.spectacles.set_selected(0)
            window.fixed.set_active(False)
            data = subprocess.check_output(
                command(real.player, real.pack, item.scene.opening()), timeout=30
            )
            path.write_bytes(data)
            assert window.open_file(path)
            until(lambda: not window.busy())
            assert window.opening == item and not window.process
            assert window.poster.get_child().get_alternative_text() == item.subject
            assert window.still_time(window.scene()) == item.second
            dialog = window.get_visible_dialog()
            if item.scene.mark:
                assert isinstance(dialog, studio["WatchFromDialog"]), item.name
                assert dialog.offset.get_text() == item.scene.mark
                assert dialog.offset.seconds == item.second
                assert dialog.visit() == replace(item.scene, mark=None)
                dialog.close()
                until(lambda: not window.get_visible_dialog())
            else:
                assert dialog is None and window.scene() == item.scene, item.name
                other = camera_view(item, not item.scene.fixed)
                window.fixed.set_active(other.scene.fixed)
                assert window.opening == other and window.scene() == other.scene, item.name
                assert window.still_time(window.scene()) == item.second
        print(f"All {len(views)} views restore their picture and time without starting playback")
    finally:
        window.destroy()


def comfort_controls(app, studio, options, root, until):
    """Restore before opening a scene and never save a scene as a preference."""
    import comfort
    from openings import FIGURES, SCENES
    from scene import Scene

    path = comfort.location()
    assert path.is_relative_to(root) and not path.exists()

    def start():
        window = studio["Studio"](app, options)
        window.present()
        until(lambda: window.is_active() and window.get_width() > 0)
        return window

    def choose(button, *, saved, changed=True):
        window.lookup_action("comfort").activate(None)
        settings = window.get_visible_dialog()
        until(lambda: settings.get_width() > 0)
        assert settings.forget.get_visible() == saved
        assert settings.save.get_sensitive() == changed
        getattr(settings, button).emit("clicked")
        until(lambda: settings != window.get_visible_dialog())

    window = start()
    try:
        window.apply_opening(SCENES[1].scene)
        window.location = (63.1, -4.2)
        window.audio.set_active(True)
        window.quality.set_selected(2)
        window.display_mode.set_selected(2)
        window.show_on = ("test",)
        window.paused.set_active(True)
        window.set_speed(53)
        window.dim.set_active(True)
        window.set_highlights(68, soft_light=True)
        window.exclude = frozenset({"eclipse", "great"})
        window.update_spectacles("Occasional")
        window.pace.set_selected(1)
        before = window.scene()
        choose("cancel", saved=False)
        assert not path.exists() and window.scene() == before
        choose("save", saved=False)
        assert window.scene() == before
        assert comfort.load() == comfort.Comfort(
            speed=53, gentle=True, dim=True, highlights=68, soft_light=True, exclude=window.exclude
        )
        saved = path.read_bytes()
        window.destroy()
        window = start()
        current = Scene(
            speed=53,
            gentle=True,
            fixed=True,
            spectacles="None",
            exclude=before.exclude,
            dim=True,
            highlights=68,
            soft_light=True,
        )
        assert window.scene() == current
        choose("cancel", saved=True, changed=False)
        # A gallery visit during Gentle must not turn its temporary
        # restrictions into permanent Standard defaults.
        window.apply_opening(SCENES[-1].scene, SCENES[-1])
        assert window.scene().fixed and window.scene().spectacles == "None"
        choose("cancel", saved=True, changed=False)
        window.pace.set_selected(0)
        assert not window.scene().fixed and window.scene().spectacles == "Occasional"
        window.destroy()
        window = start()
        window.pace.set_selected(0)
        assert window.scene() == replace(
            current, fixed=False, gentle=False, spectacles="Occasional"
        )
        window.apply_opening(FIGURES[0].scene)
        scene = window.scene()
        assert scene.spectacles == "Occasional" and scene.exclude == before.exclude
        assert scene.dim and scene.soft_light and scene.speed == 53 and scene.highlights == 68
        window.apply_opening(replace(FIGURES[2].scene, speed=32, highlights=53))
        assert window.scene().speed == 32 and window.scene().highlights == 53
        assert path.read_bytes() == saved
        with patch.object(comfort, "save", side_effect=OSError):
            choose("save", saved=True)
        error = window.get_visible_dialog()
        assert error.get_heading() == "Could not change comfort defaults"
        error.force_close()
        until(lambda: not window.get_visible_dialog())
        assert path.read_bytes() == saved
        window.update_spectacles("None")
        window.fixed.set_active(True)
        choose("save", saved=True)
        window.destroy()
        window = start()
        window.apply_opening(SCENES[-1].scene, SCENES[-1])
        restored = window.scene()
        assert restored.fixed and restored.spectacles == "None" and restored.speed == 32
        assert restored.highlights == 53 and restored.dim and restored.soft_light
        choose("forget", saved=True, changed=False)
        assert not path.exists() and window.scene() == restored
        window.destroy()
        window = start()
        assert window.scene() == Scene() and not path.exists()
        window.destroy()
        path.write_bytes(b"{")
        window = start()
        assert window.comfort_error and window.scene() == Scene()
        resize(window, until, 320, 360)
        warning = window.comfort_error
        assert warning.get_action_name() == "win.comfort"
        message = warning.get_custom_title()
        until(lambda: message.get_mapped() and message.get_width() > 0)
        assert not message.get_layout().is_ellipsized()
        assert message.get_layout().get_pixel_size()[0] <= message.get_width()

        def labels(widget):
            if isinstance(widget, studio["Gtk"].Label) and widget.get_mapped():
                yield widget
            child = widget.get_first_child()
            while child:
                yield from labels(child)
                child = child.get_next_sibling()

        review = next(label for label in labels(window) if label.get_text() == "Review")
        assert not review.get_layout().is_ellipsized()
        button = review.get_ancestor(studio["Gtk"].Button)
        assert button.activate()
        until(lambda: window.get_visible_dialog() is not None)
        window.get_visible_dialog().cancel.emit("clicked")
        until(lambda: window.get_visible_dialog() is None)
        assert path.read_bytes() == b"{"
        choose("forget", saved=True)
        assert window.comfort_error is None and not path.exists()
        window.destroy()
        path.write_bytes(b"{")
        window = start()
        choose("save", saved=True)
        assert window.comfort_error is None and comfort.load() == comfort.Comfort()
        choose("forget", saved=True, changed=False)
        assert not path.exists()
        print("Comfort defaults survived restart and stricter scenes. Forget kept the current view")
    finally:
        window.destroy()


def retake_controls(app, studio, options, root, until, real):
    """A single export owns the waiting player, even with a chooser in front."""
    settings = SimpleNamespace(player=str(real.player or options.player), pack=real.pack)
    window = studio["Studio"](app, settings)
    window.present()
    until(lambda: window.is_active() and window.get_width() > 0)
    original = window.scene()
    picker = Mock()

    def start():
        window.save()
        draft = window.get_visible_dialog()
        until(lambda: draft.get_mapped() and draft.get_width() > 0)
        draft.offset.set_text("0:02:01")
        return draft

    def frame(draft, keep=None):
        with patch.dict(os.environ, RETAKE="yes"):
            draft.frame.activate(None)
        process = window.process
        assert process and (keep is None or keep == process)
        until(lambda: not window.process, timeout=90)
        assert window.held and window.held.process == process
        dialog = window.get_visible_dialog()
        until(lambda: dialog.finder.get_width() > 0)
        dialog.apply.emit("clicked")
        until(lambda: window.get_visible_dialog() == draft)
        return process

    def choose(draft):
        with patch.object(studio["Gtk"], "FileDialog", return_value=picker):
            draft.save.emit("clicked")
        until(lambda: not window.get_visible_dialog())
        assert window.held and window.picking
        parent, cancellation, complete, request = picker.save.call_args.args
        assert parent is window and window.picking == cancellation
        return complete, request

    def released(process):
        until(lambda: process.get_identifier() is None)
        assert process.get_successful()

    try:
        window.light.set_selected(list(studio["LIGHT"]).index("Last light"))
        draft = start()
        first = frame(draft)
        draft.sizes.set_selected(1)
        frame(draft, first)
        draft.offset.set_text("0:02:02")
        draft.preview.emit("clicked")
        assert window.process == first
        until(lambda: not window.process, timeout=90)
        preview = window.get_visible_dialog()
        until(preview.save.get_sensitive)
        image = os.pread(preview.picture.fileno(), os.fstat(preview.picture.fileno()).st_size, 0)
        assert preview.when and preview.moment.mark == "0:02:02"
        assert preview.moment.fixed and preview.moment.framing == draft.framing
        with patch.object(window, "pick") as save:
            preview.when.emit("clicked")
            chooser, request = save.call_args.args
            assert request.scene == preview.moment and request.session is None
            assert chooser.get_initial_name() == "Fjord at 0-02-02.json"
        if real.player:
            from scene import command
            from snapshots import decode

            saved = root / "Preview scene.json"
            window.export_to(request, saved)
            until(lambda: not window.busy() and window.get_visible_dialog() is preview)
            assert preview.note.get_text() == "Saved scene"
            replay = [
                "record",
                "--replay",
                str(saved),
                "--at-mark",
                "--size",
                "1080x1920",
                "--frames",
                "1",
            ]
            rgb = bytearray(
                subprocess.check_output(command(real.player, real.pack, replay), timeout=60)
            )
            del rgb[3::4]  # The player records RGBA. The saved PNG is RGB.
            assert rgb == decode(image)
        assert window.held.process == first
        preview.discard.emit("clicked")
        until(lambda: window.get_visible_dialog() == draft)
        done, request = choose(draft)
        path = root / "Held picture.png"
        picker.save_finish.return_value = studio["Gio"].File.new_for_path(str(path))
        done(picker, None, request)
        assert window.process == first and window.held is None
        until(lambda: not window.process, timeout=90)
        released(first)
        assert path.read_bytes() == image
        window.light.set_selected(list(studio["LIGHT"]).index(original.light))

        draft = start()
        previous = frame(draft)
        draft.offset.set_text("0:02:02")
        frame(draft, previous)
        draft.offset.set_text("0:02.3")
        frame(draft, previous)
        for when in ("0:02:02", "0:00", "0:02.3"):
            draft.offset.set_text(when)
            frame(draft, previous)
        done, request = choose(draft)
        window.picking.cancel()
        done(picker, None, request)
        released(previous)
        assert not window.held and not window.busy()

        if not real.player:
            # A player without rewind must receive no new argument.
            draft = start()
            with patch.dict(os.environ, FORWARD_ONLY="yes"):
                forward = frame(draft)
            draft.offset.set_text("0:02.3")
            frame(draft, forward)
            draft.offset.set_text("0:02:02")
            replacement = frame(draft)
            assert replacement != forward
            released(forward)
            draft.close()
            until(lambda: not window.get_visible_dialog() and window.held is None)
            released(replacement)

            # Older players can reframe a picture but reject a new time.
            draft = start()
            with patch.dict(os.environ, CAMERA_ONLY="yes"):
                original_player = frame(draft)
            frame(draft, original_player)
            draft.offset.set_text("0:02:02")
            replacement = frame(draft)
            assert replacement != original_player
            released(original_player)
            draft.close()
            until(lambda: not window.get_visible_dialog() and window.held is None)
            released(replacement)

        draft = start()
        process = frame(draft)
        if not real.player:
            process.force_exit()
            until(lambda: process.get_identifier() is None)
            replacement = frame(draft)
            assert replacement != process
            process = replacement
        draft.close()
        until(lambda: not window.get_visible_dialog() and window.held is None)
        released(process)
        assert window.scene() == original and not list(root.glob(".fjord-*"))
        print("One flight through resize, earlier and later frames, launch and save")
    finally:
        if window.process:
            window.process.force_exit()
            window.process.wait()
        window.destroy()


def check_numbered_frames(window, studio, root, until, watch_lifetime, *, stereo=False, fps=30):
    """Read the actual paused picture, independent of GTK's playback clock."""
    Gdk, Gio = studio["Gdk"], studio["Gio"]
    path = root / "Numbered frames.mp4"

    def picture(n):
        # Eight light or dark bars encode the one-based frame number.
        row = b"".join(bytes([240 if n & (1 << i) else 16]) * 40 for i in range(8))
        return row * 180

    raw = f"ffmpeg -v error -nostdin -n -f rawvideo -pix_fmt gray -s 320x180 -r {fps} -i -"
    # Test the decoder clock with and without a second stream. Use digital
    # silence even if the local GStreamer installation lacks a fake sink.
    track = "-f lavfi -i anullsrc=r=48000:cl=stereo:d=2 -c:a aac" if stereo else "-an"
    encode = f"{track} -c:v libx264 -threads 2 -pix_fmt yuv420p"
    subprocess.run(
        [*raw.split(), *encode.split(), path],
        input=b"".join(picture(n) for n in range(1, 2 * fps + 1)),
        check=True,
        timeout=15,
    )
    scene = replace(window.scene(), speed=37, weather="Clearing")
    request = studio["Export"](
        scene,
        "clip",
        offset=1199.63,
        seconds=2,
        preview_frame=fps,
        fps=fps,
        clip_mix=scene.mix if stereo else None,
    )
    stream = Gio.File.new_for_path(str(path)).read(None)
    movie = studio["ClipDialog"](window, path.open("rb"), stream, request, None)
    path.unlink()
    released = watch_lifetime(movie)
    movie.present(window)

    def visible():
        media = movie.media
        if media.get_playing() or media.is_seeking():
            return None
        image = media.get_current_image()
        if not isinstance(image, Gdk.Texture):
            return None
        assert (image.get_width(), image.get_height()) == (320, 180)
        download = Gdk.TextureDownloader.new(image)
        download.set_format(Gdk.MemoryFormat.R8G8B8A8)
        data, stride = download.download_bytes()
        pixels = data.get_data()
        centres = [pixels[90 * stride + x * 4] for x in range(20, 320, 40)]
        assert all(v < 60 or v > 190 for v in centres), centres
        return sum((v > 127) << i for i, v in enumerate(centres))

    def check(expected=None):
        # The texture and the timestamp can arrive on different iterations.
        def matches():
            number = visible()
            return (
                number is not None
                and (expected is None or number == expected)
                and movie.heading.get_tooltip_text() == f"Frame {number} of {2 * fps}"
            )

        try:
            until(matches, 5)
        except AssertionError as error:
            wanted = f"frame {expected}" if expected is not None else "a matching number"
            raise AssertionError(
                f"Expected {wanted}, saw {visible()}, labelled {movie.heading.get_tooltip_text()}"
            ) from error
        return visible()

    try:
        until(lambda: movie.cue.get_mapped() and movie.media.is_seekable(), 5)
        assert movie.media.get_muted() and movie.media.has_audio() == stereo
        if stereo:
            for muted, caption in ((False, "Sound on (M)"), (True, "Muted (M)")):
                press = subprocess.Popen(["wtype", "-s", "120", "-k", "m"])
                until(lambda press=press: press.poll() is not None)
                assert press.returncode == 0
                until(
                    lambda muted=muted, caption=caption: (
                        movie.media.get_muted() == muted and caption in movie.note.get_text()
                    )
                )
        movie.jump()
        check(fps + 1)
        assert movie.still.is_sensitive() and movie.paused_frame.time_label == "20:00:00"
        assert "20:00:00" in movie.note.get_text()
        movie.following.emit("clicked")
        check(fps + 2)
        assert not movie.still.is_sensitive() and movie.paused_frame is None
        with patch.object(window, "render_frame") as render:
            movie.preview_other()
            render.assert_not_called()
        movie.media.seek(392_000)
        index = 11 if fps == 30 else 23
        check(index + 1)
        with patch.object(window, "render_frame") as render:
            movie.still.emit("clicked")
            render.assert_called_once()
            view = render.call_args.args[0]
            assert view.preview_frame == index
            assert view.offset == (7_197_780 + index * 37 * (60 // fps)) / 6000
            assert view.clip_mix is None
            assert view.time_label == ("19:59:22.97" if fps == 30 else "19:59:23.155")
            assert "At" in movie.note.get_text() and view.time_label in movie.note.get_text()
            render.reset_mock()
            assert movie.still.activate_action("frame.other", None)
            render.assert_called_once()
            alternate = render.call_args.args[0]
            assert alternate == replace(view, scene=replace(scene, fixed=not scene.fixed))
            assert alternate.time_label == view.time_label and movie.paused_frame == view
        for _ in range(4):
            movie.following.emit("clicked")
        check(index + 5)
        assert movie.paused_frame.time_label == ("19:59.815" if fps == 30 else "19:59:23.895")
        movie.previous.emit("clicked")
        check(index + 4)
        movie.media.play()
        until(lambda: movie.media.get_timestamp() > 750_000, 5)
        movie.media.pause()
        paused = check()
        movie.previous.emit("clicked")
        check(paused - 1)
        movie.media.play()
        until(movie.media.get_ended, 5)
        movie.previous.emit("clicked")
        check(2 * fps)
        assert not movie.still.is_sensitive()

        # Seeking focuses the picture. Enter must still activate Save As.
        for key in ("Return", "KP_Enter"):
            movie.jump()
            check(fps + 1)
            assert movie.video.is_focus()
            with patch("snapshot.save_dialog") as dialog:
                press = subprocess.Popen(["wtype", "-s", "120", "-k", key])
                until(lambda press=press: press.poll() is not None)
                assert press.returncode == 0
                until(lambda: dialog.return_value.save.called, 3)
                dialog.assert_called_once_with("clip", ".mp4")
                dialog.reset_mock()
            movie.retry()
            check(fps + 1)
    finally:
        movie.discard.emit("clicked")
        until(lambda: window.get_visible_dialog() is None and movie.picture.closed)
        movie = None
        until(released, 5)
    playback = "Stereo" if stereo else "Silent"
    print(f"{playback} {fps} fps frame numbers match after pause, scrub, step, bookmark and end")


def clip_review_controls(app, studio, options, root, until, real):
    """Record once. Opening the chooser and retrying must never encode again."""
    Gtk, Gio = studio["Gtk"], studio["Gio"]
    window = studio["Studio"](
        app, SimpleNamespace(player=str(real.player or options.player), pack=real.pack)
    )
    window.present()
    until(lambda: window.is_active() and window.get_width() > 0)
    window.light.set_selected(list(studio["LIGHT"]).index("Last light"))
    initial = window.scene()
    picker = Mock()

    def cancelled(*_):
        # Storing an exception on the mock can retain the dialog through
        # its traceback until a later garbage collection.
        raise studio["GLib"].Error.new_literal(
            Gtk.dialog_error_quark(), "Cancelled", Gtk.DialogError.DISMISSED
        )

    def choose_path(dialog, path):
        picker.save_finish.side_effect = None
        if path is None:
            picker.save_finish.side_effect = cancelled
        else:
            picker.save_finish.return_value = Gio.File.new_for_path(str(path))
        with patch.object(Gtk, "FileDialog", return_value=picker):
            dialog.save.emit("clicked")
        parent, cancellation, done = picker.save.call_args.args
        assert parent == window and not cancellation.is_cancelled()
        assert not dialog.get_can_close() and not dialog.save.get_sensitive()
        assert not dialog.steps.is_sensitive() and not dialog.cue.is_sensitive()
        assert not dialog.still.is_sensitive()
        assert window.on_close() and not window.closing
        done(picker, None)

    try:
        resize(window, until, 320, 360)
        window.save("clip", "0:03:15")
        editor = window.get_visible_dialog()
        fields = fields_in(editor.controls, studio["Adw"])
        fields["Clip length (s)"].set_value(1)
        editor.offset.set_text("21:00")
        assert not editor.play.get_sensitive()
        editor.offset.set_text("0:03")
        assert editor.play.get_sensitive()
        until(lambda: editor.play.get_mapped() and editor.play.get_width() > 0)

        def actions_fit():
            for button in (editor.preview, editor.play, editor.save):
                ok, bounds = button.compute_bounds(editor)
                assert ok and bounds.get_x() >= 0 and bounds.get_x() + bounds.get_width() <= 320

        actions_fit()
        if not real.player:
            settings = Gtk.Settings.get_default()
            original = settings.props.gtk_font_name
            try:
                settings.props.gtk_font_name = "Sans 14"
                resize(window, until, 840, 680)
                resize(window, until, 320, 360)
                until(lambda: editor.play.get_mapped() and editor.play.get_width() > 0)
                actions_fit()
            finally:
                settings.props.gtk_font_name = original
        held = None
        if real.player:
            editor.placement.peek.emit("clicked")
            until(lambda: isinstance(window.get_visible_dialog(), studio["SnapshotDialog"]), 90)
            frame = window.get_visible_dialog()
            until(lambda: frame.save.get_sensitive())
            assert frame.get_title() == "Frame 16 of 30"
            held = window.held.process
            frame.discard.emit("clicked")
            until(lambda: window.get_visible_dialog() == editor)

        def watch_lifetime(movie):
            refs = [obj.weak_ref() for obj in (movie, movie.media, movie.video, movie.controls)]
            stream = movie.media.get_input_stream()

            def frame(media):
                # The last texture can keep an entire decoder alive after
                # both the stream and the dialog have gone away.
                image = media.get_current_image()
                if isinstance(image, studio["Gdk"].Texture):
                    refs.append(image.weak_ref())

            movie.media.connect("invalidate-contents", frame)
            frame(movie.media)

            def released():
                return stream.is_closed() and all(ref() is None for ref in refs)

            return released

        def review(*, shortcut=False):
            with patch.dict(os.environ, CLIP_RESULT="review"):
                if shortcut:
                    chord = ["-M", "ctrl", "-M", "shift", "-k", "r", "-m", "shift", "-m", "ctrl"]
                    keys = subprocess.Popen(["wtype", "-s", "150", *chord])
                    until(lambda: keys.poll() is not None and window.process is not None)
                    assert keys.returncode == 0
                else:
                    editor.play.emit("clicked")
            assert window.progress.get_heading() == "Recording clip…"
            if held is not None:
                assert window.process == held and window.held is None
            until(lambda: isinstance(window.get_visible_dialog(), studio["ClipDialog"]), 90)
            movie = window.get_visible_dialog()
            assert not window.busy()
            if real.player:
                assert window.held and window.held.clip and window.held.offset == 3
                assert window.held.process == held
            until(lambda: movie.media.is_prepared() or movie.media.get_error())
            return movie

        if not real.player:
            with patch.dict(os.environ, CLIP_RESULT="cancel"):
                editor.play.emit("clicked")
                window.progress.close()
                until(lambda: not window.process and window.get_visible_dialog() == editor)
            for mode, title in (("fail", "Could not record clip"), ("empty", "Could not finish")):
                with patch.dict(os.environ, CLIP_RESULT=mode):
                    editor.play.emit("clicked")
                    until(lambda: not window.process)
                error = window.get_visible_dialog()
                assert error.get_heading() == title
                error.force_close()
                until(lambda: window.get_visible_dialog() == editor)
            assert not list(root.glob(".fjord-clip-*"))

        previous = review()
        assert previous.request.clip_mix is None and not previous.media.has_audio()
        discarded = watch_lifetime(previous)
        playing = real.player and not previous.media.get_error()
        if playing:
            until(lambda: previous.media.get_timestamp() > 0)
        # Returning quickly to the short sheet used to give the covered
        # Picture size row a minimum height above its natural height.
        size = editor.sizes.get_subtitle()
        for width, height in ((840, 680), (320, 360)) * 2:
            resize(window, until, width, height)
        if playing:
            # The chooser may finish while Adwaita is still changing sheets.
            choose_path(previous, None)
            assert previous.save.get_sensitive()
            picker.reset_mock()
        else:
            assert previous.media.get_error() and previous.save.get_sensitive()
            assert not previous.cue.get_visible() and not previous.steps.get_visible()
        previous.discard.emit("clicked")
        until(lambda: window.get_visible_dialog() == editor and previous.picture.closed)
        until(lambda: editor.sizes.get_mapped() and editor.sizes.get_height() > 0)
        assert editor.sizes.get_subtitle() == size and editor.offset.get_text() == "0:03"
        actions_fit()
        previous = None
        until(discarded, 5)
        print("Back released the stream, playback controls and decoded pictures")
        if real.player:
            assert window.held.process == held and window.held.mix
            print("The original flight stayed available after the film closed")

        editor.sound.set_active(True)
        movie = review(shortcut=True)
        assert movie.request.clip_mix == initial.mix
        saved = watch_lifetime(movie)
        assert movie.get_mapped()
        assert movie.media.get_muted()
        if movie.media.get_error():
            assert movie.views.get_visible_child_name() == "error"
            assert not movie.controls.get_visible() and not movie.cue.get_visible()
            assert not movie.steps.get_visible() and not movie.still.get_visible()
            assert movie.save.get_sensitive()
            assert "Muted (M)" not in movie.note.get_text()
            print("The recording is still available when GTK cannot play it")
        if real.require_clip_playback:
            assert not movie.media.get_error(), "GTK could not decode the H.264 clip"
            assert movie.media.has_audio() and "Muted (M)" in movie.note.get_text()
            until(movie.media.is_seekable, 5)
        if real.player and not movie.media.get_error():
            until(lambda: movie.media.get_duration() == 1_000_000, 5)
            until(movie.media.get_ended)
            movie.media.play()
            until(lambda: movie.media.get_playing() and movie.media.get_timestamp() > 0)
            if movie.media.is_seekable():
                until(movie.cue.get_mapped)
                assert movie.cue.get_child().get_label() == "16"
                assert movie.steps.get_mapped()
                assert not movie.previous.is_sensitive() and not movie.following.is_sensitive()
                assert not movie.still.is_sensitive()
                jump = subprocess.Popen(["wtype", "-s", "120", "-k", "p"])
                until(lambda: jump.poll() is not None and not movie.media.get_playing())
                assert jump.returncode == 0
                until(lambda: not movie.media.is_seeking())
                assert 500_000 <= movie.media.get_timestamp() < 533_334
                print("GTK played the MP4 and paused at the selected moment")

                def inspect(n, *actions):
                    keys = [flag for key in actions for flag in ("-k", key)]
                    if keys:
                        press = subprocess.Popen(["wtype", "-s", "80", *keys])
                        until(lambda: press.poll() is not None)
                        assert press.returncode == 0
                    until(
                        lambda: (
                            not movie.media.get_playing()
                            and not movie.media.is_seeking()
                            and movie.media.get_timestamp() * 30 // 1_000_000 == n - 1
                        ),
                        5,
                    )
                    assert movie.heading.get_subtitle() == f"\u2066{n} / 30\u2069"
                    assert movie.heading.get_tooltip_text() == f"Frame {n} of 30"

                inspect(15, "comma")
                assert movie.cue.get_child().get_label() == "16"
                assert movie.still.get_mapped() and movie.still.is_sensitive()
                assert "0:03:14" in movie.note.get_text()
                preview = subprocess.Popen(
                    ["wtype", "-s", "120", "-M", "ctrl", "-k", "p", "-m", "ctrl"]
                )
                until(lambda: preview.poll() is not None)
                assert preview.returncode == 0
                until(lambda: isinstance(window.get_visible_dialog(), studio["SnapshotDialog"]), 90)
                picture = window.get_visible_dialog()
                until(picture.save.get_sensitive)
                assert picture.get_title() == "Frame 15 of 30" and not picture.clip
                assert picture.header.get_title_widget().get_title() == "Still"
                assert picture.header.get_title_widget().get_subtitle() == "\u206615 / 30\u2069"
                assert picture.moment.mark == "0:03:14"
                assert picture.moment.weather == movie.request.scene.weather
                assert picture.when.is_sensitive() and picture.zoom.is_sensitive()
                with patch.object(window, "save_scene") as save:
                    picture.when.emit("clicked")
                    save.assert_called_once_with(picture.moment)
                launch = window.held.process
                assert launch == held and window.held.offset == 104 / 30
                picture.discard.emit("clicked")
                until(lambda: window.get_visible_dialog() == movie and picture.picture.closed)
                inspect(15)
                assert not movie.picture.closed and window.held.process == launch
                # Keep this recording and time while changing only the still's camera.
                assert not movie.request.scene.fixed and movie.frame == 15
                assert isinstance(movie.still, studio["Adw"].SplitButton)
                assert "fixed camera" in movie.still.get_dropdown_tooltip()
                movie.still.popup()
                until(movie.still.get_popover().get_mapped)
                choose = subprocess.Popen(["wtype", "-s", "170", "-k", "Return"])
                until(
                    lambda: (
                        choose.poll() is not None and not movie.still.get_popover().get_mapped()
                    ),
                    5,
                )
                assert choose.returncode == 0
                until(lambda: isinstance(window.get_visible_dialog(), studio["SnapshotDialog"]), 90)
                other = window.get_visible_dialog()
                until(other.save.get_sensitive)
                assert other.moment == replace(picture.moment, fixed=True)
                assert "Fixed camera" in other.caption and "Moving camera" in picture.caption
                assert window.held.process == launch and window.held.offset == 104 / 30
                with patch.object(window, "save_scene") as save:
                    other.when.emit("clicked")
                    save.assert_called_once_with(other.moment)
                other.discard.emit("clicked")
                until(lambda: window.get_visible_dialog() == movie and other.picture.closed)
                inspect(15)
                assert not movie.paused_frame.scene.fixed and not movie.picture.closed
                other = None
                print("The other camera kept the paused frame, film and flock")
                movie.following.emit("clicked")
                inspect(16)
                movie.still.emit("clicked")
                until(lambda: isinstance(window.get_visible_dialog(), studio["SnapshotDialog"]), 90)
                picture = window.get_visible_dialog()
                until(picture.save.get_sensitive)
                assert picture.get_title() == "Frame 16 of 30"
                assert picture.moment.mark == "0:03:15" and window.held.process == launch
                still = root / "Paused frame.PNG"
                data = os.pread(
                    picture.picture.fileno(), os.fstat(picture.picture.fileno()).st_size, 0
                )
                with patch.object(Gtk, "FileDialog", return_value=picker):
                    picker.save_finish.side_effect = None
                    picker.save_finish.return_value = Gio.File.new_for_path(str(still))
                    picture.save.emit("clicked")
                    picker.save.call_args.args[2](picker, None)
                until(lambda: window.get_visible_dialog() == movie and picture.picture.closed)
                assert data.startswith(b"\x89PNG") and still.read_bytes() == data
                assert movie.note.get_text() == "Saved still" and not movie.picture.closed
                picker.reset_mock()
                picture = None
                inspect(16)
                inspect(15, "comma")
                print("A paused clip keeps its place and recording while saving a full PNG")
                inspect(18, "period", "period", "period")
                movie.previous.emit("clicked")
                inspect(17)
                movie.following.emit("clicked")
                inspect(18)
                inspect(16, "p")
                inspect(1, *(["comma"] * 18))
                assert not movie.previous.get_sensitive()
                assert movie.following.get_sensitive()
                inspect(2, "period")
                movie.media.play()
                until(movie.media.get_ended)
                assert movie.heading.get_subtitle() == "End"
                assert not movie.following.get_sensitive() and not movie.still.is_sensitive()
                inspect(30, "comma")
                inspect(29, "comma")
                inspect(30, "period", "period")
                inspect(16, "p")
                print("GTK stepped both ways, stopped at the ends and returned to the mark")
        expected = os.pread(movie.picture.fileno(), os.fstat(movie.picture.fileno()).st_size, 0)
        assert expected and not os.fstat(movie.picture.fileno()).st_nlink
        with patch.object(window, "launch", side_effect=AssertionError("Encoded twice")):
            choose_path(movie, None)
            assert movie.save.get_sensitive() and not movie.picture.closed
            wrong = root / "Keep.png"
            wrong.write_bytes(b"original")
            choose_path(movie, wrong)
            assert movie.save.get_sensitive() and wrong.read_bytes() == b"original"
            directory = root / "Keep.mp4"
            directory.mkdir()
            choose_path(movie, directory)
            until(movie.save.get_sensitive)
            assert directory.is_dir() and not movie.picture.closed
            target = root / "Kept clip.MP4"
            target.write_bytes(b"previous")
            choose_path(movie, target)
            until(lambda: window.get_visible_dialog() is None and movie.picture.closed)
            assert target.read_bytes() == expected and window.held is None
        # Drop the chooser's last bound callback and let the media backend
        # release its Wayland resources before the compositor exits.
        picker.reset_mock()
        movie = None
        until(saved, 5)
        if real.player:
            until(lambda: held.get_identifier() is None)
            check_movie(target, stereo=True)
            print("A muted preview saved its original stereo track without another encode")

            # Play without first preparing a PNG. The player must wait after
            # this direct encode too, then stop when the editor goes away.
            window.pace.set_selected(1)
            window.save("clip", "0:03:15")
            editor = window.get_visible_dialog()
            fields_in(editor.controls, studio["Adw"])["Clip length (s)"].set_value(1)
            assert editor.frame_rate.get_selected() == 0
            editor.frame_rate.set_selected(1)
            editor.offset.set_text("0:03")
            editor.play.emit("clicked")
            direct = window.process
            until(lambda: isinstance(window.get_visible_dialog(), studio["ClipDialog"]), 90)
            movie = window.get_visible_dialog()
            assert window.held.clip and window.held.mix and window.held.process == direct
            assert window.held.sixty and movie.request.fps == 60 and movie.count == 60
            assert movie.request.clip_mix is None
            closed = watch_lifetime(movie)
            until(lambda: movie.media.is_prepared() or movie.media.get_error())
            until(movie.discard.get_mapped)
            assert movie.request.scene.gentle and movie.request.scene.fixed
            assert isinstance(movie.still, Gtk.Button)
            if real.require_clip_playback:
                until(movie.media.is_seekable)
                movie.seek(10)
                until(lambda: movie.still.is_sensitive() and not movie.media.is_seeking())
                with patch.object(window, "render_frame") as render:
                    assert not movie.still.activate_action("frame.other", None)
                    movie.preview_other()
                    render.assert_not_called()
                    movie.still.emit("clicked")
                    render.assert_called_once()
                    assert render.call_args.args[0].scene == movie.request.scene
            movie.discard.emit("clicked")
            until(lambda: window.get_visible_dialog() == editor and movie.picture.closed)
            movie = None
            until(closed, 5)
            assert window.held.process == direct
            editor.force_close()
            until(lambda: not window.held and direct.get_identifier() is None)
            window.pace.set_selected(0)
            print("Gentle kept its fixed camera and released the flock on close")
        if real.require_clip_playback:
            for fps in (30, 60):
                for stereo in (False, True):
                    check_numbered_frames(
                        window, studio, root, until, watch_lifetime, stereo=stereo, fps=fps
                    )
        assert not list(root.glob(".fjord-*"))
        assert window.scene() == initial
        print("The clip survives Back, save errors and replacement without another render")
    finally:
        if window.process:
            window.process.force_exit()
            window.process.wait()
        window.destroy()


def preview_controls(app, studio, options, root, until, real):
    """Review an actual export without touching the live scene."""
    from display_layout import dimensions
    from scene import EPOCH, Framing

    Gtk, Gio = studio["Gtk"], studio["Gio"]
    window = studio["Studio"](
        app, SimpleNamespace(player=str(real.player or options.player), pack=real.pack)
    )
    window.present()
    until(lambda: window.is_active() and window.get_width() > 0)
    size = studio["PICTURE_SIZES"][1]
    picker = Mock()

    def save(dialog, path):
        picker.save_finish.return_value = Gio.File.new_for_path(str(path))
        with patch.object(Gtk, "FileDialog", return_value=picker):
            dialog.save.emit("clicked")
        parent, cancellation, finished = picker.save.call_args.args
        assert parent == window and not cancellation.is_cancelled()
        finished(picker, None)

    try:
        for clip in (False, True):
            if clip:
                window.light.set_selected(list(studio["LIGHT"]).index("Calendar"))
                window.location = 62, -6
                window.fixed.set_active(True)
                window.framing = Framing(137, 28, 73)
            initial = window.scene()
            kind = "clip" if clip else "still"
            target = root / ("Preview.mp4" if clip else "Preview.png")
            target.write_bytes(b"before")
            resize(window, until, 320, 360)
            window.save(kind)
            settings = window.get_visible_dialog()
            controls = settings.controls
            fields = fields_in(controls, studio["Adw"])
            fields["Picture size"].set_selected(1)
            fields["Weather"].set_selected(1)
            offset = settings.offset
            offset.set_text("20:00:00")
            assert offset.seconds == 1200 and not offset.steps[1].get_sensitive()
            offset.steps[-1].emit("clicked")
            assert offset.get_text() == "19:59:29"
            offset.steps[1].emit("clicked")
            assert offset.get_text() == "20:00:00"
            offset.set_text("19:59:29.50")
            offset.steps[1].emit("clicked")
            assert offset.get_text() == "20:00:00"
            offset.set_text("0:00:00.01")
            offset.steps[-1].emit("clicked")
            assert offset.get_text() == "0:00:00"
            offset.set_text("20:00.1")
            assert not settings.save.get_sensitive() and not settings.preview.get_sensitive()
            assert "20:00" in settings.hint.get_text()
            offset.set_text("17:40.3")
            assert settings.save.get_sensitive() and settings.preview.get_sensitive()
            assert offset.seconds == 1060.3
            offset.set_text("0:00")
            assert not offset.steps[-1].get_sensitive()
            until(lambda offset=offset: offset.get_mapped() and offset.get_width() > 0, 4)
            assert offset.grab_focus()
            offset.set_text("0:12")
            with subprocess.Popen(
                ["wtype", "-s", "150", "-M", "shift", "-k", "Up", "-m", "shift"]
            ) as shifted:
                until(
                    lambda offset=offset: (
                        shifted.poll() is not None and offset.get_text() == "0:12:00.50"
                    )
                )
                assert shifted.returncode == 0
            for text, key, expected in (
                ("0:12:00.50", "Up", "0:12:01.50"),
                ("7:40:17", "Down", "7:40:16"),
                ("0:01.4", "Up", "0:01.5"),
            ):
                offset.select_region(0, -1)
                keys = subprocess.Popen(["wtype", "-s", "150", "-d", "25", text, "-k", key])
                until(
                    lambda keys=keys, offset=offset, expected=expected: (
                        keys.poll() is not None and offset.get_text() == expected
                    )
                )
                assert keys.returncode == 0
            assert offset.seconds == 1.5
            if clip:
                fields["Clip length (s)"].set_value(1)
            button = settings.preview
            assert button.get_label() == ("First frame" if clip else "Preview still")

            def preview_visible(button=button, settings=settings):
                ok, bounds = button.compute_bounds(settings)
                if not ok or button.get_width() <= 0:
                    return False
                x, y = bounds.get_center().x, bounds.get_center().y
                if picked := settings.pick(x, y, Gtk.PickFlags.DEFAULT):
                    return picked == button or picked.is_ancestor(button)
                return False

            until(preview_visible, timeout=3)
            heading = settings.heading
            _, natural, *_ = heading.measure(Gtk.Orientation.HORIZONTAL, -1)
            assert 0 < natural <= heading.get_width(), "Camera hid the export format"
            ok, hint = settings.hint.compute_bounds(settings)
            assert ok and 0 < hint.get_height() and hint.get_y() >= 0
            last = fields["Clip length (s)"] if clip else offset
            ok, row = last.compute_bounds(settings)
            assert ok and row.get_y() + row.get_height() <= hint.get_y()
            assert hint.get_y() + hint.get_height() <= button.compute_bounds(settings)[1].get_y()
            with (
                patch("scene.time", SimpleNamespace(time=lambda: EPOCH + 5376900)) as clock,
                patch.object(window, "launch", wraps=window.launch) as launch,
            ):
                if real.player and clip:
                    offset.set_text("20:00")
                    button.emit("clicked")
                    _, pending = launch.call_args.args
                    assert pending.request.offset == 1200

                    def flying():
                        bar = window.progress.get_extra_child()
                        return isinstance(bar, Gtk.ProgressBar) and 0 < bar.get_fraction() < 1

                    until(flying)
                    window.progress.close()
                    until(
                        lambda settings=settings: (
                            window.process is None and window.get_visible_dialog() == settings
                        )
                    )
                    assert offset.get_text() == "20:00" and not pending.output.parent.exists()
                    assert target.read_bytes() == b"before"
                    offset.set_text("0:01.5")
                    print("Cancelled a flight to 20:00 and kept the editor and previous file")
                if not real.player:
                    for response in ("stall", "wrong"):
                        with patch.dict(os.environ, EXPORT_PREVIEW=response):
                            button.emit("clicked")
                        if response == "stall":
                            window.progress.close()
                        until(lambda: window.process is None)
                        if response == "wrong":
                            error = window.get_visible_dialog()
                            assert error.get_heading() == "Could not finish"
                            error.force_close()
                        until(lambda settings=settings: window.get_visible_dialog() == settings)
                        assert offset.get_text() == "0:01.5" and offset.seconds == 1.5
                        assert target.read_bytes() == b"before"
                for back in (True, False):
                    with patch.dict(os.environ, EXPORT_PREVIEW="ok"):
                        button.emit("clicked")
                    args, dest = launch.call_args.args
                    assert args[0] == "still" and dest.output.suffix == ".png"
                    assert dest.request.scene.custom_time == 5376900
                    assert dest.request.scene.weather == "Mist" and dest.request.offset == 1.5
                    assert dest.request.size == size and "--from-launch" in args
                    assert ("--framing" in args) == clip
                    assert launch.call_args.kwargs["sky_input"] == initial.sky_input()
                    assert "--state" not in args and "--audio" not in args
                    assert "62.0" not in args and "-6.0" not in args
                    until(lambda: window.process is None, timeout=90)
                    dialog = window.get_visible_dialog()
                    assert isinstance(dialog, studio["SnapshotDialog"])
                    until(dialog.save.get_sensitive)
                    if not back:
                        inspect_picture(dialog, studio, until, keyboard=not clip)
                    assert not dialog.when and not dialog.moment, "Unchosen clock in preview"
                    assert dialog.discard.get_label() == "Back" and "Mist" in dialog.caption
                    assert dimensions(size.width, size.height) in dialog.caption
                    assert dialog.get_title() == ("First frame" if clip else "Still preview")
                    assert not dest.output.exists()
                    assert os.fstat(dialog.picture.fileno()).st_nlink == 0
                    assert window.scene() == initial
                    image = os.pread(
                        dialog.picture.fileno(), os.fstat(dialog.picture.fileno()).st_size, 0
                    )
                    clock.time = lambda: EPOCH + 8139200
                    if back:
                        first = image
                        # Put the completion on hold until the dialog has closed.
                        with patch.object(dialog, "ready") as ready:
                            dialog.inspect()
                        assert not dialog.save.get_sensitive() and dialog.discard.get_sensitive()
                        dialog.discard.emit("clicked")
                        until(
                            lambda dialog=dialog, settings=settings: (
                                dialog.picture.closed and window.get_visible_dialog() == settings
                            )
                        )
                        until(lambda ready=ready: ready.called)
                        dialog.ready(*ready.call_args.args)
                        assert ready.call_args.args[0].is_closed() and dialog.cancel.is_cancelled()
                        assert dialog.original is None and dialog.preview.texture is None
                        assert target.read_bytes() == b"before"
                        until(preview_visible, timeout=3)
                        assert fields["Picture size"].get_selected() == 1
                        assert fields["Weather"].get_selected() == 1
                        assert offset.get_text() == "0:01.5" and offset.seconds == 1.5
                assert first == image
                count = launch.call_count
                save(dialog, target.with_suffix(".txt"))
                assert dialog.save.get_sensitive() and target.read_bytes() == b"before"
                with patch.dict(os.environ, CLIP_RESULT="done"):
                    save(dialog, target)
                until(
                    lambda dialog=dialog: dialog.picture.closed and window.process is None,
                    timeout=120,
                )
                assert not window.get_visible_dialog() and window.picture_size == size
                assert window.scene() == initial
                if clip:
                    movie, recorded = launch.call_args.args
                    assert movie[0] == "record" and recorded.request == dest.request
                    assert launch.call_count == count + 1
                    assert launch.call_args.kwargs["sky_input"] == initial.sky_input()
                    if real.player:
                        check_movie(target, (size.width, size.height))
                        raw = subprocess.run(
                            studio["command"](
                                real.player,
                                real.pack,
                                ["record", *args[1 : args.index("--output")], "--frames", "1"],
                            ),
                            input=initial.sky_input(),
                            capture_output=True,
                            check=True,
                            timeout=90,
                        ).stdout
                        from check_capture import pixels

                        frame = root / "First frame.png"
                        frame.write_bytes(image)
                        assert raw == pixels(frame)
                    else:
                        assert target.read_bytes() == b"movie"
                else:
                    assert target.read_bytes() == image and launch.call_count == count
                assert not list(root.glob(f".fjord-{kind}-*"))
        print("Export previews keep the opening light, exact PNG, clip frame, privacy and edits")
        print("Inspect detail uses the original pixels and keeps the whole file when saving")
    finally:
        if window.process:
            window.process.force_exit()
            window.process.wait()
        window.destroy()


def apply_dialog(dialog, window, until):
    dialog.emit("response", "apply")
    dialog.force_close()
    until(lambda: window.get_visible_dialog() is None)


def speed_controls(window, until):
    original = window.scene()
    window.speed_button.emit("clicked")
    dialog = window.get_visible_dialog()
    until(dialog.scale.is_focus)
    for speed in (50, 25, 100, 75):
        dialog.presets[speed].emit("clicked")
        assert dialog.speed == speed and dialog.value.get_text() == f"{speed}%"
    dialog.close()
    until(lambda: window.get_visible_dialog() is None)
    assert window.scene() == original
    window.speed_button.emit("clicked")
    dialog = window.get_visible_dialog()
    until(dialog.scale.is_focus)
    dialog.scale.set_value(64)
    keys = subprocess.Popen(["wtype", "-s", "160", "-d", "65", "-k", "Left", "-k", "Return"])
    until(lambda: window.get_visible_dialog() is None)
    assert keys.wait(timeout=4) == 0
    assert window.scene() == replace(original, speed=63)
    assert "63%" in window.pace.get_subtitle()
    window.pace.set_selected(1)
    assert window.scene().rate == 0.48 and "48%" in window.pace.get_subtitle()
    window.speed_button.emit("clicked")
    dialog = window.get_visible_dialog()
    assert dialog.speed == 63 and "4.8 s" in dialog.example.get_text()
    dialog.presets[25].emit("clicked")
    assert "2.5 s" in dialog.example.get_text()
    apply_dialog(dialog, window, until)
    assert window.scene().rate == 0.25 and "25%" in window.pace.get_subtitle()
    window.pace.set_selected(0)
    assert window.scene() == replace(original, speed=25)
    window.speed_button.emit("clicked")
    dialog = window.get_visible_dialog()
    dialog.presets[100].emit("clicked")
    apply_dialog(dialog, window, until)
    assert window.scene() == original and not window.pace.get_subtitle()
    print("Flight speed cancels, trims by keyboard and works independently of Gentle")


def small_highlights(window, until):
    original = window.scene()
    window.limiter.emit("clicked")
    dialog = window.get_visible_dialog()
    until(lambda: dialog.scale.is_focus() and dialog.scale.get_width() > 0)
    dialog.soften.set_active(True)
    dialog.scale.set_value(61)

    def visible(widget):
        valid, rect = widget.compute_bounds(window)
        return valid and 0 <= rect.get_y() < rect.get_y() + rect.get_height() <= window.get_height()

    # Let the bottom sheet finish sliding into place.
    until(
        lambda: all(
            visible(w) for w in (dialog.picture, dialog.example, dialog.scale, dialog.soften)
        ),
        4,
    )
    assert dialog.picture.get_width() >= 160 and dialog.picture.get_height() >= 90
    dialog.close()
    until(lambda: window.get_visible_dialog() is None)
    assert window.scene() == original


def highlight_controls(window, until):
    def apply(dialog):
        until(dialog.apply.get_mapped)
        dialog.apply.emit("clicked")
        until(lambda: not window.get_visible_dialog())

    original = window.scene()
    window.limiter.emit("clicked")
    dialog = window.get_visible_dialog()
    until(dialog.scale.is_focus)
    assert dialog.limit == 100 and not dialog.reset.get_sensitive()
    assert not dialog.soften.get_active()
    picture = dialog.picture.get_paintable()
    assert picture and picture.get_width() == 320
    dialog.scale.set_value(1)
    assert dialog.picture.get_paintable() != picture and dialog.value.get_text() == "1%"
    dialog.reset.emit("clicked")
    assert dialog.limit == 100
    dialog.show_cue("low-sun")
    low_sun = dialog.rgb
    dialog.soften.set_active(True)
    assert dialog.example.get_selected_item().get_string() == "The Passage"
    for name in ("passage", "eclipse"):
        dialog.show_cue(name)
        soft = dialog.rgb
        dialog.soften.set_active(False)
        assert dialog.rgb != soft and soft != low_sun
        dialog.soften.set_active(True)
        assert dialog.rgb == soft
    dialog.show_cue("low-sun")
    assert dialog.rgb == low_sun
    dialog.scale.set_value(76)
    dialog.close()
    until(lambda: window.get_visible_dialog() is None)
    assert window.scene() == original
    window.limiter.emit("clicked")
    dialog = window.get_visible_dialog()
    dialog.scale.set_value(61)
    dialog.soften.set_active(True)
    apply(dialog)
    assert window.scene().highlights == 61 and not window.scene().dim
    assert window.scene().soft_light
    assert "61%" in window.dim.get_subtitle() and "Softer" in window.dim.get_subtitle()
    window.dim.set_active(True)
    assert window.scene().highlights == 61 and window.scene().soft_light
    window.dim.set_active(False)
    window.limiter.emit("clicked")
    dialog = window.get_visible_dialog()
    assert dialog.limit == 61
    dialog.reset.emit("clicked")
    assert dialog.soften.get_active()
    apply(dialog)
    assert window.scene() == replace(original, soft_light=True)
    assert window.dim.get_subtitle() == "Softer light changes"
    window.limiter.emit("clicked")
    dialog = window.get_visible_dialog()
    dialog.soften.set_active(False)
    apply(dialog)
    assert window.scene() == original and not window.dim.get_subtitle()
    print("Highlight limits, softer spectacle light and Dim light work independently")


def clip_sound_controls(app, studio, options, until):
    Gtk = studio["Gtk"]
    window = studio["Studio"](app, options)
    window.present()
    until(lambda: window.is_active() and window.get_width() > 0)
    resize(window, until, 320, 360)

    def reachable(widget):
        ok, area = widget.compute_bounds(window)
        if not ok or area.get_height() <= 0:
            return False
        x = area.get_x() + area.get_width() / 2
        y = area.get_y() + area.get_height() / 2
        hit = Gtk.Widget.pick(window, x, y, Gtk.PickFlags.DEFAULT)
        return hit and (hit == widget or hit.is_ancestor(widget))

    try:
        window.mix = (30, 30, 100)
        window.audio.set_active(True)
        initial = window.scene()
        window.save("clip", "0:19:15")
        editor = window.get_visible_dialog()
        until(lambda: editor.play.get_mapped() and editor.play.get_width() > 0)
        assert editor.clip_mix is None and "Silent" in editor.heading.get_subtitle()

        def sound_fits():
            _, row = editor.mix_button.compute_bounds(editor)
            _, foot = editor.hint.compute_bounds(editor)
            return reachable(editor.mix_button) and row.get_y() + row.get_height() <= foot.get_y()

        until(lambda: reachable(editor.frame_rate) and sound_fits(), 4)
        # Choose a rate on the narrow sheet without also activating the
        # picture size menu or moving the sound controls below the footer.
        editor.sizes.set_selected(4)  # Double wide has the longest label.
        for direction, fps in (("Down", 60), ("Up", 30)):
            assert editor.frame_rate.grab_focus()
            keys = ["-k", "space", "-k", direction, "-k", "Return"]
            select = subprocess.Popen(["wtype", "-s", "150", "-d", "100", *keys])
            until(lambda: select.poll() is not None and editor.placement.fps == fps, 4)
            assert select.returncode == 0 and editor.sizes.get_selected() == 4
            assert editor.frame_rate.get_selected_item().get_string() == f"{fps} fps"
            assert sound_fits()
        editor.sizes.set_selected(0)
        editor.sound.set_active(True)
        assert editor.clip_mix == initial.mix
        editor.mix_button.emit("clicked")
        mixer = window.get_visible_dialog()
        widgets = [*mixer.sliders, *mixer.presets.values()]
        until(lambda: all(reachable(w) for w in widgets), 4)
        for scale in mixer.sliders:
            scale.set_value(0)
        assert not mixer.get_response_enabled("apply")
        mixer.close()
        until(lambda: window.get_visible_dialog() == editor)
        assert editor.clip_mix == initial.mix
        editor.sound.set_active(False)
        assert editor.clip_mix is None
        chord = subprocess.Popen(["wtype", "-s", "120", "-M", "ctrl", "-k", "m", "-m", "ctrl"])
        until(lambda: chord.poll() is not None and window.get_visible_dialog() != editor)
        assert chord.returncode == 0
        mixer = window.get_visible_dialog()
        mixer.presets["Shore"].emit("clicked")
        mixer.emit("response", "apply")
        mixer.force_close()
        until(lambda: window.get_visible_dialog() == editor)
        assert editor.clip_mix == (100, 40, 30) and "Stereo" in editor.heading.get_subtitle()
        editor.hold_light()
        editor.sound.set_active(False)
        assert editor.heading.get_subtitle() == "Silent · Light held"
        assert "Silent" in editor.heading.get_tooltip_text()
        editor.sound.set_active(True)
        assert editor.heading.get_subtitle() == "Stereo · Light held"
        assert "Stereo" in editor.heading.get_tooltip_text()
        with patch.object(window, "pick") as picker:
            editor.save.emit("clicked")
        request = picker.call_args.args[1]
        assert request.clip_mix == (100, 40, 30)
        assert request.still_at(3).clip_mix is None
        report = b"shot-clip\nshot-rewind\nshot-forward\nshot-ready\n"
        old = studio["HeldShot"].reported(request.shot, None, request.offset, report)
        current = studio["HeldShot"].reported(
            request.shot, None, request.offset, b"shot-mix\n" + report
        )
        take = SimpleNamespace(
            request=request,
            output="file.mp4",
            dimensions=request.size.dimensions,
            frame=False,
            playback=True,
        )
        assert old.clip and not old.mix and old.request(take) is None
        assert json.loads(current.request(take)[0])["clip_mix"] == [100, 40, 30]
        recent = studio["HeldShot"].reported(
            request.shot, None, request.offset, b"shot-60\nshot-mix\n" + report
        )
        take.request = replace(request, fps=60)
        assert current.request(take) is None
        assert json.loads(recent.request(take)[0])["fps"] == 60
        take.request = request
        take.frame, take.playback = True, None
        assert "clip_mix" not in json.loads(current.request(take)[0])
        assert old.request(take) == current.request(take)
        # A slow 60 fps exposure halfway between legacy ticks needs the
        # newer clock, even when the request itself is for a still.
        take.request = replace(request, offset=117037 / 6000, kind="still", clip_mix=None)
        assert old.request(take) is None and current.request(take) is None
        at = json.loads(recent.request(take)[0])
        assert at.get("advance_to", at.get("rewind_to")) == "0:19:15.185"
        assert "fps" not in at and "seconds" not in at
        assert window.scene() == initial
        until(lambda: window.get_visible_dialog() is None)
        window.mix = (0, 0, 0)
        window.record()
        editor = window.get_visible_dialog()
        assert editor.clip_mix is None
        editor.sound.set_active(True)
        until(lambda: window.get_visible_dialog() != editor)
        mixer = window.get_visible_dialog()
        assert not mixer.get_response_enabled("apply") and editor.clip_mix is None
        mixer.close()
        until(lambda: window.get_visible_dialog() == editor)
        assert editor.clip_mix is None
        editor.close()
        until(lambda: window.get_visible_dialog() is None)
        print("One clip can use its own mix without changing Watch, stills or the next recording")
    finally:
        window.destroy()


def sound_controls(window, studio, until):
    original = window.scene()
    window.mixer.emit("clicked")
    dialog = window.get_visible_dialog()
    assert dialog.levels() == studio["ORIGINAL_MIX"]
    dialog.presets["Shore"].emit("clicked")
    assert dialog.levels() == (100, 40, 30)
    dialog.close()
    until(lambda: window.get_visible_dialog() is None)
    assert window.scene() == original
    window.mixer.emit("clicked")
    dialog = window.get_visible_dialog()
    dialog.presets["Flight"].emit("clicked")
    apply_dialog(dialog, window, until)
    assert window.scene().mix == (30, 30, 100) and not window.scene().audio
    assert "--mix" not in window.scene().watch("weather")
    window.audio.set_active(True)
    assert "30,30,100" in window.scene().watch("weather")
    with patch.object(window.overlay, "add_toast") as notify:
        window.watch()
        until(lambda: not window.get_visible())
        until(lambda: window.process is None and window.get_mapped())
        notify.assert_called_once()
        assert "Sound unavailable" in notify.call_args.args[0].get_title()
    assert window.get_visible_dialog() is None and window.scene().audio
    window.mixer.emit("clicked")
    dialog = window.get_visible_dialog()
    assert dialog.levels() == (30, 30, 100)
    for scale in dialog.sliders:
        scale.set_value(0)
    apply_dialog(dialog, window, until)
    assert window.audio.get_subtitle() == "All layers muted" and window.scene().audio
    window.audio.set_active(False)
    window.mixer.emit("clicked")
    dialog = window.get_visible_dialog()
    assert dialog.levels() == (0, 0, 0)
    dialog.presets["Original"].emit("clicked")
    apply_dialog(dialog, window, until)
    assert window.scene() == original
    print("Sound presets, individual levels and Cancel leave playback opt-in")


def calendar_controls(window, studio, until):
    def set_light(name):
        window.light.set_selected(list(studio["LIGHT"]).index(name))

    choices = list(studio["SEASONS"])
    assert [row.get_string() for row in window.season.get_model()] == choices[:-1]
    window.season.set_selected(choices.index("Autumn"))
    set_light("Calendar")
    assert [row.get_string() for row in window.season.get_model()] == choices
    assert window.scene().season == "Autumn"
    window.season.set_selected(choices.index("Follow date"))
    assert window.calendar.get_visible() and not window.inlet.get_visible()
    assert window.scene().spectacles == "Occasional"
    assert window.spectacles.get_model().get_n_items() == 2
    window.calendar.emit("activated")
    dialog = window.get_visible_dialog()
    assert dialog.get_response_enabled("apply") and not dialog.latitude.get_visible()
    dialog.date.set_text("2026-02-29 01:02")
    assert not dialog.get_response_enabled("apply")
    assert "month and day" in dialog.note.get_text() and dialog.note.has_css_class("error")
    dialog.date.set_text("2026-03-04 05:35")
    assert not dialog.note.has_css_class("error")
    dialog.place.set_selected(1)
    assert dialog.latitude.get_visible() and not dialog.get_response_enabled("apply")
    dialog.latitude.set_text("90.01")
    dialog.longitude.set_text("-6")
    assert not dialog.get_response_enabled("apply")
    dialog.latitude.set_text("62")
    assert dialog.get_response_enabled("apply")
    dialog.emit("response", "apply")
    dialog.force_close()
    until(lambda: window.get_visible_dialog() is None)
    private = window.scene()
    assert private.location == (62, -6) and private.custom_time == 5376900
    assert private.season == "Follow date"
    assert window.calendar.get_subtitle() == "2026-03-04 05:35 UTC · Private"
    window.lookup_action("share").activate(None)
    assert "Private" in window.get_visible_dialog().get_body() and not window.picking
    window.get_visible_dialog().force_close()
    until(lambda: window.get_visible_dialog() is None)
    window.edit_calendar()
    dialog = window.get_visible_dialog()
    dialog.date.set_text("")
    dialog.place.set_selected(0)
    dialog.close()
    until(lambda: window.get_visible_dialog() is None)
    assert window.scene() == private
    dialog = viewfinder(window, until)
    dialog.cancel.emit("clicked")
    until(lambda: window.get_visible_dialog() is None)
    assert window.scene() == private
    failed = Mock()
    failed.get_stdin_pipe.return_value.write_all.side_effect = studio["GLib"].Error("Pipe closed")
    with patch.object(studio["Gio"].SubprocessLauncher, "spawnv", return_value=failed):
        window.watch()
    failed.force_exit.assert_called_once()
    failed.wait_async.assert_called_once()
    assert not window.busy() and window.get_visible_dialog() is not None
    window.get_visible_dialog().force_close()
    until(lambda: window.get_visible_dialog() is None)
    window.watch()
    until(lambda: not window.get_visible())
    until(lambda: window.process is None and window.get_mapped())
    assert window.get_visible_dialog() is None
    set_light("Automatic")
    assert window.scene().sky_input() is None
    assert window.scene().season == "Original"
    assert [row.get_string() for row in window.season.get_model()] == choices[:-1]
    window.spectacles.set_selected(3)
    window.pace.set_selected(1)
    set_light("Calendar")
    assert window.scene().location is None
    window.pace.set_selected(0)
    assert window.scene().spectacles == "Occasional"
    set_light("Automatic")
    window.spectacles.set_selected(3)
    assert window.scene().spectacles == "The Eclipse"
    print("Calendar validates UTC and private inputs, cancels edits and clears the position")


def check_movie(path, size=(1920, 1080), *, stereo=False):
    result = subprocess.check_output(
        ["ffprobe", "-v", "error", "-count_frames", "-show_streams", "-of", "json", path],
        timeout=15,
    )
    if stereo:
        from check_capture import check_soundtrack

        check_soundtrack(path)
        movie, _ = json.loads(result)["streams"]
    else:
        (movie,) = json.loads(result)["streams"]
    assert movie["codec_name"] == "h264" and movie["pix_fmt"] == "yuv420p"
    assert (movie["width"], movie["height"]) == size
    assert movie["avg_frame_rate"] == "30/1" and movie["nb_read_frames"] == "30"
    assert float(movie["duration"]) == 1 and movie["color_range"] == "tv"
    for key in ("color_space", "color_transfer", "color_primaries"):
        assert movie[key] == "bt709"


def stalled_encoder(root, window, picker, settings, until):
    # A child stuck before reading its first frame must die with the player.
    encoder = root / "ffmpeg"
    encoder.write_text("""#!/usr/bin/env python3
import fcntl
from pathlib import Path
import time
with Path.home().joinpath('encoding').open('w') as handle:
    fcntl.flock(handle, fcntl.LOCK_EX)
    Path.home().joinpath('started').touch()
    time.sleep(45)
""")
    encoder.chmod(0o700)
    try:
        choose(window, picker, settings)
        until((root / "started").exists)
        recording = window.process
        assert not window.open_file(root / "Another scene.json")
        assert recording is not None and window.process is recording
        with (root / "encoding").open() as handle:

            def exited():
                try:
                    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    return True
                except BlockingIOError:
                    return False

            assert not exited()
            window.progress.close()
            until(lambda: window.process is None and exited())
    finally:
        encoder.unlink()


def save_turn(app, studio, root, real, until):
    """Use the real time field and Save action. Substitute only the local chooser."""
    from check_capture import pixels, turn_frames
    from openings import SCENES

    window = studio["Studio"](app, real)
    window.present()
    until(lambda: window.is_active() and window.get_width() > 0)

    def type_keys(*args):
        keys = subprocess.Popen(["wtype", "-s", "150", "-d", "25", *args])
        until(lambda: keys.poll() is not None, timeout=5)
        assert keys.returncode == 0

    def save(text, scene, target):
        type_keys("-M", "ctrl", "s", "-m", "ctrl")
        until(lambda: window.get_visible_dialog() is not None)
        dialog = window.get_visible_dialog()
        dialog.offset.grab_focus()
        dialog.offset.select_region(0, -1)
        type_keys(text)
        assert dialog.offset.get_text() == text and dialog.save.get_sensitive()
        picker = Mock()
        picker.save_finish.return_value = studio["Gio"].File.new_for_path(str(target))
        with patch.object(studio["Gtk"], "FileDialog", return_value=picker):
            dialog.save.emit("clicked")
        _, _, finish, request = picker.save.call_args.args
        assert request[1] == studio["Export"](scene, "still", float(text))
        finish(picker, None, request)
        until(lambda: window.process is None, timeout=120)
        assert not window.get_visible_dialog() and window.scene() == scene
        assert not list(root.glob(".fjord-still-*"))

    try:
        window.apply_opening(SCENES[0].scene)
        for count in (2048, 0):
            window.flock.set_selected(studio["FLOCKS"].index(count))
            for fixed in (False, True):
                window.fixed.set_active(fixed)
                scene = replace(SCENES[0].scene, flock=count, fixed=fixed)
                assert window.scene() == scene
                frames = turn_frames(real.player, real.pack, scene)
                for text in ("0", "19.5"):
                    target = root / f"Turn {fixed}-{count}-{text}.png"
                    save(text, scene, target)
                    assert pixels(target) == frames[float(text)], (count, fixed, text)
                print(
                    f"Ctrl+S at 0 and 19.5 s matches continuous flight, flock={count}, fixed={fixed}"
                )
    finally:
        if window.process:
            window.process.force_exit()
            window.process.wait()
        window.destroy()


def matched(root, window, player, pack, until, picker, studio):
    from openings import SEASONAL, camera_view

    # All audio goes to a private byte sink, including on a misconfigured host.
    sink = root / "pw-cat"
    sink.write_text("#!/usr/bin/env python3\n" + SINK)
    sink.chmod(0o700)
    os.environ["PATH"] = str(root) + os.pathsep + os.environ["PATH"]
    window.options.player = str(player)
    window.options.pack = pack
    window.seed.set_value(9801)
    window.flock.set_selected(3)
    window.display_mode.set_selected(2)
    window.audio.set_active(True)
    window.mixer.emit("clicked")
    dialog = window.get_visible_dialog()
    for scale, value in zip(dialog.sliders, (73, 32, 90), strict=True):
        scale.set_value(value)
    apply_dialog(dialog, window, until)
    window.set_highlights(61, soft_light=True)
    window.set_speed(63)
    initial = window.scene()
    assert initial.flock == 8192 and initial.mix == (73, 32, 90)
    window.watch()
    until(lambda: any(p.stat().st_size >= 19200 for p in root.glob("*.pcm")))
    until(panorama)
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

    # The standalone preview shares the live weather and panorama. F12 is
    # just a dismissal key here, even if the next Watch starts paused.
    audio_size = pcm.stat().st_size
    window.paused.set_active(True)
    window.motion_wake.activate(None)
    window.lookup_action("idle").activate(None)
    until(lambda: not window.get_visible() and panorama())
    subprocess.run(["swaymsg", "-q", '[app_id="murmuration"] focus'], check=True, timeout=4)
    subprocess.run(["wtype", "-s", "160", "-k", "F12"], check=True, timeout=4)
    until(lambda: window.process is None and window.get_mapped(), timeout=5)
    assert window.get_visible_dialog() is None and window.scene() == replace(initial, paused=True)
    assert list(root.glob("*.pcm")) == [pcm] and pcm.stat().st_size == audio_size
    assert window.diagnostics == b"ready\n"
    window.paused.set_active(False)
    window.motion_wake.activate(None)
    previous = json.loads(saved)["clock"]["simulation_steps"]
    saved = state.read_bytes()
    assert json.loads(saved)["clock"]["simulation_steps"] > previous
    assert window.scene() == initial
    print("Idle preview dismissed by F12 returns without a picture or sound")

    # The saved still is a fresh directed rendering with no changes to state.
    window.weather.set_selected(1)
    path = root / "still.png"
    with patch.object(studio["Gtk"], "FileDialog", return_value=picker):
        window.save()
        window.get_visible_dialog().save.emit("clicked")
        _, _, complete, request = picker.save.call_args.args
        scene, offset = request[1].scene, request[1].offset
        assert scene.weather == "Fair" and scene.spectacles == "The Eclipse"
        assert scene.flock == 8192
        assert offset == 12.6
        complete(picker, None, request)
    # This is an offline render. The 8,192 birds fly every steering tick
    # through the approach even on a slow or busy host.
    until(lambda: window.process is None, timeout=120)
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
            "8192",
            "--cue",
            "eclipse",
            "--weather",
            "fair",
            "--highlights",
            "61",
            "--soft-light",
            "--at",
            "12.6",
            "--from-launch",
            "--output",
            reference,
        ],
        check=True,
        timeout=120,
    )
    assert reference.read_bytes() == data and state.read_bytes() == saved
    print("Native still matches the direct 1920 × 1080 render and leaves weather alone")

    clip = root / "Flight over water.mp4"
    picker.save_finish.return_value = studio["Gio"].File.new_for_path(str(clip))
    settings = studio["Export"](window.scene(), "clip", 0.5, 1)
    clip.write_bytes(b"old")
    stalled_encoder(root, window, picker, settings, until)
    assert clip.read_bytes() == b"old" and not list(root.glob(".fjord-clip-*"))
    assert window.get_visible_dialog() is None
    print("Cancel stops a blocked native encoder and keeps the previous clip")
    audio_size = pcm.stat().st_size
    choose(window, picker, settings)
    until(lambda: window.process is None, timeout=120)
    assert window.get_visible_dialog() is None and not list(root.glob(".fjord-clip-*"))
    check_movie(clip)
    assert list(root.glob("*.pcm")) == [pcm] and pcm.stat().st_size == audio_size
    assert window.scene() == settings.scene and state.read_bytes() == saved
    print("Native clip has 30 silent BT.709 frames with no changes to weather or sound")

    location = root / "Evening flight.json"
    picker.save_finish.return_value = studio["Gio"].File.new_for_path(str(location))
    picker.open_finish.return_value = picker.save_finish.return_value
    with patch.object(studio["Gtk"], "FileDialog", return_value=picker):
        window.lookup_action("share").activate(None)
        dialog = window.get_visible_dialog()
        dialog.emit("response", "save")
        dialog.force_close()
        _, _, complete, request = picker.save.call_args.args
        assert request[1].kind == "scene"
        complete(picker, None, request)
        until(lambda: window.process is None)
        assert window.get_visible_dialog() is None
        opening = json.loads(location.read_bytes())
        assert opening["moment_s"] == "7632" and opening["cue"] == "eclipse"
        assert opening["weather"] == "fair" and opening["flock"] == 8192
        assert opening["highlights"] == 61
        assert opening["soft_light"] is True
        assert opening["speed"] == 63
        assert not opening.keys() & {"state", "audio", "mix", "display", "paused", "agent", "path"}
        window.seed.set_value(1)
        window.flock.set_selected(0)
        window.weather.set_selected(0)
        window.spectacles.set_selected(0)
        window.dim.set_active(True)
        window.set_highlights(82, soft_light=False)
        window.set_speed(75)
        window.audio.set_active(False)
        window.display_mode.set_selected(0)

        def load():
            window.lookup_action("open").activate(None)
            _, _, complete, request = picker.open.call_args.args
            complete(picker, None, request)
            until(lambda: window.process is None)

        load()
        assert window.get_visible_dialog() is None
        chosen = window.scene()
        assert chosen.seed == 9801 and chosen.flock == 8192
        assert chosen.weather == "Fair" and chosen.spectacles == "The Eclipse"
        assert chosen.light == "Moonlight" and chosen.dim
        assert chosen.highlights == 61 and chosen.soft_light
        assert chosen.speed == 63
        assert not chosen.audio and chosen.display == "Window" and not chosen.paused
        assert chosen.mix == initial.mix

        def drop(*items):
            files = studio["Gdk"].FileList.new_from_array(items)
            return window.drop.emit("drop", files, 1.0, 1.0)

        local = studio["Gio"].File.new_for_path(str(location))
        assert not drop(local, local) and window.process is None
        window.open_scene()
        assert not drop(local) and window.process is None
        _, cancellation, complete, request = picker.open.call_args.args
        cancellation.cancel()
        complete(picker, None, request)
        assert not window.busy()
        for invalid in (
            studio["Gio"].File.new_for_uri("https://example.invalid/test.json"),
            studio["Gio"].File.new_for_path(str(root / "still.png")),
        ):
            assert not drop(invalid) and window.process is None
            assert window.get_visible_dialog().get_heading() == "Choose a local file"
            assert not drop(local)
            window.get_visible_dialog().force_close()
            until(lambda: window.get_visible_dialog() is None)
        window.seed.set_value(33)
        assert drop(local) and not drop(local)
        until(lambda: window.process is None)
        assert window.get_mapped() and window.scene() == chosen
        assert window.get_visible_dialog() is None and state.read_bytes() == saved
        print("One dropped scene restores controls without starting a flight")
        window.filter_button.emit("clicked")
        dialog = window.get_visible_dialog()
        dialog.choices[1].activate()  # Locally exclude the directed Eclipse.
        dialog.apply.emit("clicked")
        until(lambda: window.get_visible_dialog() is None)
        location.write_text(json.dumps({**opening, "exclude": ["passage", "last"]}))
        assert drop(local)
        until(lambda: window.process is None)
        assert window.scene().exclude == {"eclipse", "passage", "last"}
        assert window.scene().light == "Moonlight" and window.scene().spectacles == "Occasional"
        choose(window, picker, studio["Export"](window.scene(), "scene"))
        until(lambda: window.process is None)
        filtered = json.loads(location.read_bytes())
        assert filtered["cue"] is None and filtered["moment_s"] == "7632"
        assert filtered["exclude"] == ["eclipse", "passage", "last"]
        print("Dropped and local exclusions combine without changing the chosen light")
        window.pace.set_selected(1)
        window.set_highlights(37)
        window.set_speed(33)
        load()
        assert window.scene().gentle and window.scene().fixed
        assert window.scene().speed == 33
        assert window.scene().highlights == 37
        assert window.scene().spectacles == "None"
        assert window.scene().exclude == {"eclipse", "passage", "last"}
        assert not window.lookup_action("spectacles").get_enabled()
        before = window.scene()
        for contents in (json.dumps({**opening, "pack": "other"}), "a" * 8193):
            location.write_text(contents)
            load()
            assert window.get_visible_dialog().get_heading() == "Could not open scene"
            assert window.scene() == before
            window.get_visible_dialog().force_close()
            until(lambda: window.get_visible_dialog() is None)
        assert state.read_bytes() == saved and not list(root.glob(".fjord-scene-*"))
    print("Scene round trip keeps local comfort and rejects mismatched or oversize files")

    # Capture from a frozen private request after changing the controls.
    # The local pair here is the fictional inlet, so the pictures must match.
    dated = studio["Scene"](
        light="Calendar", custom_time=5376900, season="Follow date", weather="Fair", fixed=True
    )
    private = replace(dated, location=(62, -6))
    window.pace.set_selected(0)
    window.filter_button.emit("clicked")
    dialog = window.get_visible_dialog()
    dialog.all.emit("clicked")
    dialog.apply.emit("clicked")
    until(lambda: window.get_visible_dialog() is None)
    window.dim.set_active(False)
    window.set_highlights(100, soft_light=False)
    window.set_speed(100)
    window.mixer.emit("clicked")
    dialog = window.get_visible_dialog()
    dialog.presets["Original"].emit("clicked")
    apply_dialog(dialog, window, until)
    window.spectacles.set_selected(0)
    window.apply_opening(dated)
    window.location = private.location
    assert window.scene() == private
    calendar_file = root / "Moon.json"
    picker.save_finish.return_value = studio["Gio"].File.new_for_path(str(calendar_file))
    choose(window, picker, studio["Export"](dated, "scene"))
    until(lambda: window.process is None)
    opening = json.loads(calendar_file.read_bytes())
    assert opening["calendar"] is True and opening["moment_s"] == "5376900"
    assert opening["season"] == "calendar"
    assert not opening.keys() & {"location", "observer", "latitude", "longitude"}
    window.launch(["scene", "--replay", str(calendar_file)])
    until(lambda: window.process is None)
    assert window.scene() == dated and window.get_visible_dialog() is None
    picker.save_finish.return_value = studio["Gio"].File.new_for_path(str(path))
    choose(window, picker, studio["Export"](private, "still"))
    until(lambda: window.process is None, timeout=120)
    assert window.get_visible_dialog() is None
    subprocess.run(
        [player, "still", "--pack", pack, "--replay", calendar_file, "--output", reference],
        check=True,
        timeout=120,
    )
    assert path.read_bytes() == reference.read_bytes() and state.read_bytes() == saved
    assert window.scene() == dated
    print("Private sky input matches the fictional coordinates and stays out of scene files")

    window.location = private.location
    dialog = viewfinder(window, until)
    picture = dialog.finder.picture
    assert (picture.get_width(), picture.get_height()) == (960, 540)
    dialog.sizes.set_selected(1)
    until(lambda: window.process is None and dialog.sizes.get_selected() == 1, timeout=120)
    picture = dialog.finder.picture
    assert (picture.get_width(), picture.get_height()) == (540, 960)
    assert not list(root.glob(".fjord-preview-*"))
    for scale, level in zip(dialog.scales, (150, 25, 75), strict=True):
        scale.set_value(level)
    dialog.apply.emit("clicked")
    until(lambda: window.get_visible_dialog() is None)
    assert window.scene().location == private.location
    window.location = None
    framed = window.scene()
    assert "150,25,75" in framed.opening()
    picker.save_finish.return_value = studio["Gio"].File.new_for_path(str(calendar_file))
    choose(window, picker, studio["Export"](framed, "scene"))
    until(lambda: window.process is None)
    assert json.loads(calendar_file.read_bytes())["framing"] == [150, 25, 75]
    window.apply_opening(dated)
    assert window.scene() == dated
    window.launch(["scene", "--replay", str(calendar_file)])
    until(lambda: window.process is None)
    assert window.scene() == framed and state.read_bytes() == saved
    assert list(root.glob("*.pcm")) == [pcm] and pcm.stat().st_size == audio_size
    print("A private preview stays silent and a framed opening restores the camera")

    window.weather.set_selected(1 + studio["FRONTS"].index("Changing"))
    assert "clock" in window.weather.get_subtitle()
    changing = window.scene()
    assert "--state" not in changing.watch("weather")
    with patch.object(studio["Gtk"], "FileDialog", return_value=picker):
        window.save_scene()
        dialog = window.get_visible_dialog()
        dialog.emit("response", "save")
        dialog.force_close()
        _, _, complete, request = picker.save.call_args.args
        assert request[1].scene == changing
        complete(picker, None, request)
        until(lambda: window.process is None)
    assert json.loads(calendar_file.read_bytes())["weather"] == "changing"
    window.weather.set_selected(0)
    window.launch(["scene", "--replay", str(calendar_file)])
    until(lambda: window.process is None)
    assert window.scene() == changing and state.read_bytes() == saved
    print("Changing weather saves and reopens without a checkpoint")

    for item in SEASONAL:
        choose(window, picker, studio["Export"](item.scene, "scene"))
        until(lambda: window.process is None)
        assert window.open_file(calendar_file)
        until(lambda: window.process is None)
        assert window.opening == camera_view(item, True)
        assert window.scene() == replace(item.scene, fixed=True)
        assert window.still_time(window.scene()) == item.second
    assert state.read_bytes() == saved
    print("A renamed seasonal scene restores its picture and timing with Fixed camera on")

    from openings import WEATHER

    for item in WEATHER:
        choose(window, picker, studio["Export"](item.scene, "scene"))
        until(lambda: window.process is None)
        data = json.loads(calendar_file.read_bytes())
        assert data["weather_minute"] == item.scene.weather_minute
        assert window.open_file(calendar_file)
        until(lambda: window.process is None)
        assert window.scene() == replace(item.scene, fixed=True)
        assert window.opening == camera_view(item, True)
        assert window.away.selected == item.scene.weather_minute
    assert state.read_bytes() == saved
    print("The six weather visits reopen a renamed file without changing the live checkpoint")


def exercise(root, env, real):
    # Import GTK only after switching to the private compositor.
    with patch.dict(os.environ, env, clear=True):
        studio = runpy.run_path(str(HERE / "murmuration-studio"), run_name="studio")
        GLib, Gio, Adw = (studio[name] for name in ("GLib", "Gio", "Adw"))
        app = Adw.Application(flags=Gio.ApplicationFlags.NON_UNIQUE)
        app.register()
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
        player = root / "test player"
        player.write_text(r"""#!/usr/bin/env python3
import json
import os
from pathlib import Path
import sys
import time

if '--spectacle-times' in sys.argv:
    assert sys.argv[1] == 'scene' and '--moment' in sys.argv
    assert '--state' not in sys.argv and '--mark' not in sys.argv and '--audio' not in sys.argv
    assert float(sys.argv[sys.argv.index('--moment') + 1]) == 165900
    fault = os.getenv("MOMENTS_FAULT")
    if fault in ("stall", "cancel"):
        time.sleep(12)
    if fault == "long":
        print(" " * 4097, flush=True)
        time.sleep(12)
    moments = [
        ("passage","0:56:29"), ("plume","4:03:14"), ("still","7:36:27"),
        ("great","11:22:12"), ("last","13:36:10"), ("inversion","19:14:14")
    ]
    skip = {"last"} if "--locked" in sys.argv else set()
    if "--exclude" in sys.argv:
        skip.update(sys.argv[sys.argv.index('--exclude') + 1].split(","))
    times = [dict(name=name,mark=mark) for name,mark in moments if name not in skip]
    reply = json.dumps(dict(fps=60 if fault=='invalid' else 30,moments=[] if fault=='empty' else times))
    print(reply[:15], end="", flush=True)
    time.sleep(0.04)
    print(reply[15:])
    sys.exit(int(fault == "exit"))
if sys.argv[1] == '--forecast':
    assert len(sys.argv) == 3
    seed = int(sys.argv[2])
    fault = os.environ.get("FORECAST_FAULT")
    if fault == "stall":
        time.sleep(12)
    dry = dict.fromkeys(("rain","wetness","cover","fog","wind","heading"), 0)
    minutes = [dry] * 721
    if seed == 32:
        minutes = [dict(dry, cover=abs(350-m)*100) for m in range(721)]
    else:
        minutes[150] = dict(dry, rain=65000, wetness=59000)
        minutes[240] = dict(dry, wetness=30284)
    print(json.dumps(dict(seed=-1 if fault else seed, minutes=minutes)))
    sys.exit(0)
if sys.argv[1] == '--list-screens':
    assert len(sys.argv) == 2
    if os.environ.get("SCREEN_QUERY") == "stall":
        time.sleep(12)
    if os.environ.get("SCREEN_QUERY") == "sizes":
        print('[{"connector":"HEADLESS-1","pixels":[1920,1080]},{"connector":"HEADLESS-2","pixels":[1440,900]}]')
    else:
        print("unavailable")
    sys.exit(0)
if sys.argv[1] == 'watch':
    assert '--stats' not in sys.argv and '--ready' in sys.argv
    if '--idle' in sys.argv:
        assert not set(sys.argv) & {'--paused', '--audio', '--snapshot', '--desktop-v1'}
        assert sys.argv[sys.argv.index('--stop-after') + 1] == '15'
    else:
        assert '--snapshot' in sys.argv
if '--audio' in sys.argv:
    assert sys.argv[1] == 'watch' and sys.argv[sys.argv.index('--mix') + 1] == '30,30,100'
    print("Environmental aud", file=sys.stderr, end="", flush=True)
    time.sleep(0.04)
    print("io unavailable. Continuing silently.", file=sys.stderr, flush=True)
    print("frame=10\n" * 300, file=sys.stderr, flush=True)
else:
    assert '--mix' not in sys.argv
if '--sky' in sys.argv and sys.argv[sys.argv.index('--sky') + 1] == 'local':
    assert json.loads(sys.stdin.buffer.read(129)) == [62, -6]
    assert '62.0' not in sys.argv and '-6.0' not in sys.argv
if sys.argv[1] == 'still':
    target = Path(sys.argv[sys.argv.index('--output') + 1])
    size = sys.argv[sys.argv.index('--size') + 1]
    reference = Path.home() / (size + '.png')
    if os.getenv("RETAKE"):
        assert "--hold-shot" in sys.argv
        at = float(sys.argv[sys.argv.index("--at") + 1])
        while True:
            assert not target.exists()
            target.write_bytes(reference.read_bytes())
            if not os.getenv("CAMERA_ONLY"):
                if not os.getenv("FORWARD_ONLY"):
                    print("shot-rewind", file=sys.stderr, flush=True)
                print("shot-forward", file=sys.stderr, flush=True)
            print("shot-", end="", file=sys.stderr, flush=True)
            time.sleep(0.04)
            print("ready", file=sys.stderr, flush=True)
            line = sys.stdin.buffer.readline()
            if not line:
                sys.exit(0)
            view = json.loads(line)
            assert set(view) <= {"size","locked","framing","output","advance_to","rewind_to"}
            if "rewind_to" in view:
                assert not os.getenv("CAMERA_ONLY") and not os.getenv("FORWARD_ONLY")
                assert "advance_to" not in view
                label = view["rewind_to"]
                assert label in ("0:02:02", "0:00")
                new_at = 62 / 30 if label == "0:02:02" else 0
                assert new_at < at
                at = new_at
            if "advance_to" in view:
                assert not os.getenv("CAMERA_ONLY")
                label = view["advance_to"]
                assert label in ("0:02:02", "0:02.3")
                new_at = 62 / 30 if label == "0:02:02" else 2.3
                assert new_at > at
                at = new_at
            target = Path(view["output"])
            size = view["size"]
            name = "portrait" if size == "1080x1920" else size
            reference = Path.home() / (name + ".png")
    if result := os.environ.get("EXPORT_PREVIEW"):
        assert size == "1080x1920" and "--from-launch" in sys.argv
        assert sys.argv[sys.argv.index("--at") + 1] == "1.5"
        if result == "stall":
            time.sleep(30)
        name = "sample.png" if result == "wrong" else "portrait.png"
        target.write_bytes((Path.home() / name).read_bytes())
    elif reference.exists():
        assert '--locked' in sys.argv and '--framing' not in sys.argv and '--state' not in sys.argv
        result = os.getenv('PREVIEW_RESULT')
        if result == 'stall':
            time.sleep(30)
        target.write_bytes(b'invalid' if result == 'bad' else reference.read_bytes())
    else:
        target.write_bytes(b'new')
elif sys.argv[1] == 'record':
    movie = Path(sys.argv[sys.argv.index('--mp4') + 1])
    mode = os.environ['CLIP_RESULT']
    movie.write_bytes(b'' if mode == 'empty' else b'movie')
    total = int(sys.argv[sys.argv.index('--frames') + 1])
    print('lead=30 total=60\nrecor', file=sys.stderr, end='', flush=True)
    if mode in ('cancel', 'save'):
        for _ in range(500):
            if Path.home().joinpath('continue').exists():
                break
            time.sleep(0.01)
    print(f'ded=7 total={total}', file=sys.stderr, flush=True)
    if mode == 'fail':
        sys.exit("Missing video encoder")
    if mode == 'cancel':
        time.sleep(10)
    print(f'recorded={total} total={total}', file=sys.stderr, flush=True)
elif sys.argv[1] == 'watch' and os.getenv('RETURN_PICTURE'):
    assert '--snapshot' in sys.argv and '--output' not in sys.argv
    print("ready", file=sys.stderr, flush=True)
    image = Path.home().joinpath("sample.png").read_bytes()
    mode = os.environ['RETURN_PICTURE']
    if mode == 'crash':
        sys.stdout.buffer.write(image)
        sys.exit(1)
    if mode in ('marked', 'missing-mark', 'bad-mark', 'bad-header', 'no-hold', 'bad-retake', 'in-flight'):
        flock = int(sys.argv[sys.argv.index('--flock') + 1])
        assert '--snapshot-mark' in sys.argv and ('--hold-shot' in sys.argv) == bool(flock)
        if mode == 'in-flight':
            assert '--from-launch' not in sys.argv and '--paused' not in sys.argv
            assert sys.argv[sys.argv.index('--weather-minute') + 1] == "240"
        else:
            assert '--from-launch' in sys.argv and '--paused' in sys.argv
            assert sys.argv[sys.argv.index('--weather-minute') + 1] == "150"
        sys.stdout.buffer.write(b'bad' if mode == 'bad-header' else image)
        sys.stdout.buffer.flush()
        if mode != 'missing-mark':
            print('snap', file=sys.stderr, end="", flush=True)
            time.sleep(0.04)
            stamp = {"mark":"0:09:02","fixed":True,"framing":[125,60,50],"speed":25,"dim":True}
            if mode == 'in-flight':
                stamp = {"mark":"0:00:08","fixed":False,"framing":None,"speed":37,"dim":False}
            print('shot=' + ('?' if mode == 'bad-mark' else json.dumps(stamp)), file=sys.stderr)
        if mode == 'no-hold' or not flock:
            sys.exit(0)
        print("shot-forward\nshot-re", end="", file=sys.stderr, flush=True)
        time.sleep(0.04)
        print("ady", file=sys.stderr, flush=True)
        if mode == 'bad-retake':
            assert json.loads(sys.stdin.readline())["framing"] == [125,60,50]
            sys.exit("Could not load the pack")
        assert not sys.stdin.buffer.read(1)
        sys.exit(0)
    sys.stdout.buffer.write({'valid': image, 'truncated': image[:24], 'bad': b'broken'}[mode])
elif '--paused' in sys.argv and '--from-launch' in sys.argv:
    print("lead=0 total=72000\nlea", file=sys.stderr, end="", flush=True)
    time.sleep(0.04)
    print("d=720 total=72000", file=sys.stderr, flush=True)
    time.sleep(12)
elif '--paused' in sys.argv:
    print("initializing", file=sys.stderr, flush=True)
    time.sleep(4)
else:
    print("not ready\nrea", file=sys.stderr, end="", flush=True)
    time.sleep(0.04)
    print("dy", file=sys.stderr, flush=True)
time.sleep(0.3)
""")
        player.chmod(0o700)
        options = SimpleNamespace(player=str(player), pack=None)
        window = studio["Studio"](app, options)
        window.present()

        def until(test, timeout=30):
            loop = GLib.MainLoop()

            def poll():
                if not test():
                    return GLib.SOURCE_CONTINUE
                loop.quit()
                return GLib.SOURCE_REMOVE

            timer = GLib.timeout_add(timeout * 1000, loop.quit)
            check = GLib.timeout_add(10, poll)
            try:
                loop.run()
            finally:
                # If the deadline and the change arrive together, either
                # callback can have removed itself before we leave the loop.
                for handle in (timer, check):
                    if source := loop.get_context().find_source_by_id(handle):
                        source.destroy()
            assert test(), "GTK transition timed out"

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
        for index, count in enumerate((1024, 2048, 4096, 8192)):
            window.flock.set_selected(index)
            assert window.scene().flock == count
        window.flock.set_selected(1)
        window.spectacles.set_selected(3)
        window.pace.set_selected(1)
        assert window.scene().spectacles == "None" and window.scene().fixed
        window.pace.set_selected(0)
        assert window.scene().spectacles == "The Eclipse" and not window.scene().fixed
        calendar_controls(window, studio, until)
        window.seed.set_value(2**32 - 1)
        assert window.scene().seed == 2**32 - 1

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
        settings = studio["Export"](studio["Scene"](weather="Fair"), "still")
        with patch.object(studio["Gtk"], "FileDialog", return_value=picker):
            window.save()
            window.get_visible_dialog().save.emit("clicked")
            until(lambda: window.get_visible_dialog() is None)
            picker.save.assert_called_once()
            directory = Path(picker.set_initial_folder.call_args.args[0].get_path())
            assert directory == root
            _, cancellation, complete, options_for_still = picker.save.call_args.args
            scene, offset = options_for_still[1].scene, options_for_still[1].offset
            assert scene.weather == "Clearing" and offset == 12.6
            window.lookup_action("watch").activate(None)
            assert window.process is None, "A second action took the open picker's place"
            window.watch()
            assert window.process is None, "Playback displaced an open file chooser"
            assert isinstance(cancellation, Gio.Cancellable)
            path.write_bytes(b"old")
            complete(picker, None, options_for_still)
            rendering = window.process
            assert rendering is not None
            window.watch()
            assert window.process == rendering, "A second launch lost the capture process"
            until(lambda: window.process is None)
            assert path.read_bytes() == b"new" and window.progress is None
        print("An open picker and a running capture keep sole ownership of the next file")

        for outcome in ("cancel", "save", "fail"):
            path.write_bytes(b"old")
            if outcome == "fail":
                options.player = "/usr/bin/false"
            choose(window, picker, settings)
            if outcome == "cancel":
                window.progress.close()
            until(lambda: window.process is None)
            assert path.read_bytes() == (b"new" if outcome == "save" else b"old")
            if outcome == "fail":
                assert window.get_visible_dialog().get_heading() == "The Fjord stopped"
                window.get_visible_dialog().force_close()
        assert not list(root.glob(".fjord-still-*"))
        print("Only a successful render replaces an existing still")

        options.player = str(player)
        clip = root / "flight.mp4"
        picker.save_finish.return_value = Gio.File.new_for_path(str(clip))
        gate = root / "continue"

        def progress(text):
            child = window.progress and window.progress.get_extra_child()
            return isinstance(child, studio["Gtk"].ProgressBar) and child.get_text() == text

        for outcome in ("save", "cancel", "fail", "empty"):
            clip.write_bytes(b"old")
            gate.unlink(missing_ok=True)
            with patch.object(studio["Gtk"], "FileDialog", return_value=picker):
                window.lookup_action("record").activate(None)
                dialog = window.get_visible_dialog()
                assert dialog.get_title() == "Record a clip"
                dialog.save.emit("clicked")
                _, _, complete, request = picker.save.call_args.args
                assert request[1].kind == "clip" and request[1].suffix == ".mp4"
                assert request[1].scene.weather == "Clearing"
                assert request[1].seconds == 24 and request[1].offset == 0
                with patch.dict(os.environ, CLIP_RESULT=outcome):
                    complete(picker, None, request)
            assert isinstance(window.progress.get_extra_child(), studio["Adw"].Spinner)
            if outcome in ("save", "cancel"):
                until(lambda: progress("Flying to the start · 50%"))
                gate.touch()
                if outcome == "cancel":
                    until(lambda: progress("Frame 7 of 720"))
                    window.progress.close()
                else:
                    until(lambda: progress("Finishing clip…"))
            until(lambda: window.process is None)
            assert clip.read_bytes() == (b"movie" if outcome == "save" else b"old")
            if outcome in ("empty", "fail"):
                error = window.get_visible_dialog()
                if outcome == "fail":
                    assert error.get_heading() == "Could not record clip"
                    assert error.get_body() == "Missing video encoder"
                else:
                    assert error.get_heading() == "Could not finish"
                    assert "empty file" in error.get_body()
                error.force_close()
            until(lambda: window.get_visible_dialog() is None)
            assert not list(root.glob(".fjord-clip-*"))
        print("Clip progress survives split reads, and only a finished clip replaces the file")
        options.player = "/usr/bin/false"
        picker.save_finish.return_value = Gio.File.new_for_path(str(path))

        failed = Mock()
        failed.wait_finish.side_effect = OSError("Interrupted response")
        window.process = failed
        window.progress = spinner = Mock()
        staging = studio["Destination"](settings, path)
        window.finished(failed, None, ("still", staging, None, None))
        spinner.force_close.assert_called_once()
        assert not Path(staging.folder.name).exists() and not window.progress
        assert window.get_visible_dialog().get_heading() == "Could not finish"
        assert path.read_bytes() == b"old"
        window.get_visible_dialog().force_close()
        print("A communication error releases the progress dialog and staged file")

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
