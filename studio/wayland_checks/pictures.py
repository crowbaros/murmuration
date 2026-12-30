"""Returned pictures, the original pixels at 1:1 and framing."""

import os
import shutil
import subprocess
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock, patch

from wayland_checks.helpers import choose, panorama, resize, viewfinder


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
