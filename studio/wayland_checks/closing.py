"""What Studio lets go of when a window, editor or guide closes."""

import os
from pathlib import Path
from unittest.mock import patch

from wayland_checks.helpers import resize, viewfinder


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
