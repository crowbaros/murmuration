"""Shared GTK controls and signal helpers for Studio."""

import gi

gi.require_version("Adw", "1")
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Adw, Gdk, Gtk
from scene import PICTURE_SIZES


def weak_callback(method):
    """A child signal handler must not keep the whole editor and its parent alive."""
    owner, callback = method.__self__.weak_ref(), method.__func__

    def invoke(*args):
        if widget := owner():
            return callback(widget, *args)
        return None

    return invoke


def colour(css):
    value = Gdk.RGBA()
    value.parse(css)
    return value


def size_row(size):
    choices = Gtk.StringList.new([item.label for item in PICTURE_SIZES])
    row = Adw.ComboRow(
        title="Picture size", model=choices, selected=PICTURE_SIZES.index(size), use_subtitle=True
    )

    def describe(control, *_):
        control.set_subtitle(control.get_selected_item().get_string())

    describe(row)
    row.connect("notify::selected", describe)
    return row
