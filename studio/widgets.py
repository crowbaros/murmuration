"""Shared GTK controls and signal helpers for Studio."""

import gi

gi.require_version("Adw", "1")
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk
from scene import PICTURE_SIZES


def weak_callback(method):
    """A child signal handler must not keep the whole editor and its parent alive."""
    owner, callback = method.__self__.weak_ref(), method.__func__

    def invoke(*args):
        if widget := owner():
            return callback(widget, *args)
        return None

    return invoke


class GuideDialog(Adw.Dialog):
    """Read one small local report without blocking the editor or starting a visit."""

    def request(self, argv, limit, timeout=2000):
        self.limit = limit
        self.output = bytearray()
        self.cancel_io = Gio.Cancellable()
        self.deadline = self.query = None
        self.connect("closed", weak_callback(self.cancel_query))
        try:
            flags = Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE
            self.query = Gio.Subprocess.new(argv, flags)
        except GLib.Error:
            return self.unavailable()
        self.deadline = GLib.timeout_add(timeout, weak_callback(self.expired))
        self.read_next()

    def cancel_query(self, *_):
        if self.deadline is not None:
            GLib.source_remove(self.deadline)
            self.deadline = None
        self.cancel_io.cancel()
        if self.query:
            self.query.force_exit()
            self.query = None

    def expired(self):
        self.deadline = None
        self.failed()
        return GLib.SOURCE_REMOVE

    def failed(self):
        if self.query:
            self.cancel_query()
            self.unavailable()

    def read_next(self):
        # Stop on the first extra byte, including when stdout never closes.
        self.query.get_stdout_pipe().read_bytes_async(
            self.limit + 1 - len(self.output), GLib.PRIORITY_DEFAULT, self.cancel_io, self.received
        )

    def received(self, stream, result):
        try:
            chunk = stream.read_bytes_finish(result).get_data()
        except GLib.Error:
            return self.failed()
        if not self.query:
            return
        if not chunk:
            self.query.wait_check_async(self.cancel_io, self.finished)
            return
        self.output.extend(chunk)
        if len(self.output) > self.limit:
            return self.failed()
        self.read_next()

    def finished(self, query, result):
        try:
            query.wait_check_finish(result)
        except GLib.Error:
            return self.failed()
        if query != self.query:
            return
        self.query = None
        self.cancel_query()
        try:
            self.show_guide(bytes(self.output))
        except (ValueError, RecursionError):
            self.unavailable()


def colour(css):
    value = Gdk.RGBA()
    value.parse(css)
    return value


def integer_scale(title, minimum=0, maximum=100, page=10):
    scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, minimum, maximum, 1)
    scale.set_round_digits(0)
    scale.set_increments(1, page)
    scale.update_property([Gtk.AccessibleProperty.LABEL], [title])

    def accept(controller, key, code, state):
        if (
            key in (Gdk.KEY_Return, Gdk.KEY_KP_Enter)
            and not state & Gtk.accelerator_get_default_mod_mask()
        ):
            controller.get_widget().activate_default()
            return True
        return False

    keys = Gtk.EventControllerKey()
    keys.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
    keys.connect("key-pressed", accept)
    scale.add_controller(keys)
    return scale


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
