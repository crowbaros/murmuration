"""Review one picture returned by an interactive flight."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory

import gi

gi.require_version("Adw", "1")
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("GioUnix", "2.0")
from gi.repository import Adw, Gdk, GdkPixbuf, Gio, GioUnix, GLib, Gtk


def start_watch(argv, flags, picture):
    # Give the player only an open descriptor. The FileDialog stays in
    # Studio and the destination need not exist when playback starts.
    launcher = Gio.SubprocessLauncher.new(flags)
    try:
        launcher.take_stdout_fd(os.dup(picture.fileno()))
        return launcher.spawnv([*argv, "--ready", "--snapshot"])
    finally:
        launcher.close()


def save_dialog(kind, suffix):
    picker = Gtk.FileDialog(title=f"Save {kind}", initial_name="Fjord" + suffix)
    folder = GLib.get_user_special_dir(
        GLib.UserDirectory.DIRECTORY_VIDEOS
        if kind == "clip"
        else GLib.UserDirectory.DIRECTORY_PICTURES
    )
    directory = folder if folder and Path(folder).is_dir() else GLib.get_home_dir()
    picker.set_initial_folder(Gio.File.new_for_path(directory))
    return picker


def dimensions(picture):
    header = os.pread(picture.fileno(), 24, 0)
    if not header:
        return None
    width = int.from_bytes(header[16:20], "big")
    height = int.from_bytes(header[20:24], "big")
    if (
        len(header) != 24
        or not header.startswith(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
        or not 0 < width <= 16384
        or not 0 < height <= 16384
    ):
        raise ValueError("The player returned an invalid picture.")
    return width, height


class SnapshotDialog(Adw.Dialog):
    def __init__(self, window, picture, size):
        width, height = size
        super().__init__(title="Save still", content_width=680, content_height=474)
        self.window = window
        self.picture = picture
        self.cancel = Gio.Cancellable()
        self.connect("closed", self.release)
        toolbar = Adw.ToolbarView()
        header = Adw.HeaderBar(show_start_title_buttons=False, show_end_title_buttons=False)
        self.discard = Gtk.Button(label="Discard")
        self.discard.connect("clicked", lambda *_: self.close())
        header.pack_start(self.discard)
        self.save = Gtk.Button(label="Save As…", css_classes=["suggested-action"], sensitive=False)
        self.save.connect("clicked", self.choose)
        header.pack_end(self.save)
        toolbar.add_top_bar(header)
        body = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=10,
            margin_start=16,
            margin_end=16,
            margin_top=4,
            margin_bottom=14,
        )
        self.preview = Gtk.Picture(
            alternative_text="The last picture from your flight",
            content_fit=Gtk.ContentFit.CONTAIN,
            can_shrink=True,
            hexpand=True,
            vexpand=True,
        )
        body.append(self.preview)
        self.caption = f"{width} × {height} · PNG"
        self.note = Gtk.Label(label="Preparing picture…", wrap=True, css_classes=["caption"])
        body.append(self.note)
        toolbar.set_content(body)
        self.set_child(toolbar)
        self.set_default_widget(self.save)
        GdkPixbuf.Pixbuf.new_from_stream_at_scale_async(
            self.reader(), 1296, 768, True, self.cancel, self.ready
        )

    def reader(self):
        self.picture.seek(0)
        return GioUnix.InputStream.new(os.dup(self.picture.fileno()), True)

    def ready(self, stream, result):
        try:
            image = GdkPixbuf.Pixbuf.new_from_stream_finish(result)
        except GLib.Error:
            self.note.set_text("The player returned an unreadable picture.")
            self.note.add_css_class("error")
            return
        finally:
            stream.close(None)
        if not self.cancel.is_cancelled():
            self.preview.set_paintable(Gdk.Texture.new_for_pixbuf(image))
            self.note.set_text(self.caption)
            self.save.set_sensitive(True)
            self.save.grab_focus()

    def release(self, *_):
        self.cancel.cancel()
        self.picture.close()

    def choose(self, *_):
        if not self.save.get_sensitive():
            return
        self.save.set_sensitive(False)
        self.discard.set_sensitive(False)
        self.set_can_close(False)
        picker = save_dialog("still", ".png")
        picker.save(self.window, self.cancel, self.chosen)

    def retry(self, message=None):
        self.set_can_close(True)
        self.discard.set_sensitive(True)
        self.save.set_sensitive(True)
        self.note.set_text(message or self.caption)
        if message:
            self.note.add_css_class("error")
        else:
            self.note.remove_css_class("error")
        self.save.grab_focus()

    def chosen(self, picker, result):
        if self.cancel.is_cancelled():
            return
        try:
            path = picker.save_finish(result).get_path()
        except GLib.Error as error:
            dismissed = error.matches(Gtk.dialog_error_quark(), Gtk.DialogError.DISMISSED)
            self.retry(None if dismissed else "Could not choose a file. Try again.")
            return
        if not path or Path(path).suffix.lower() != ".png":
            self.retry("Choose a local filename ending in .png.")
            return
        # Stage beside the destination so a short or failed write never
        # replaces an existing picture. The original stays open for retry.
        target = Path(path)
        folder = None
        try:
            folder = TemporaryDirectory(prefix=".fjord-still-", dir=target.parent)
            staged = Path(folder.name) / "Fjord.png"
            output = Gio.File.new_for_path(str(staged)).create(Gio.FileCreateFlags.PRIVATE, None)
            self.note.remove_css_class("error")
            self.note.set_text("Saving…")
            output.splice_async(
                self.reader(),
                Gio.OutputStreamSpliceFlags.CLOSE_SOURCE | Gio.OutputStreamSpliceFlags.CLOSE_TARGET,
                GLib.PRIORITY_DEFAULT,
                self.cancel,
                self.copied,
                (folder, staged, target),
            )
        except (GLib.Error, OSError):
            if folder:
                folder.cleanup()
            self.retry("Could not start saving. Choose another location.")

    def copied(self, output, result, files):
        folder, staged, target = files
        try:
            written = output.splice_finish(result)
            if self.cancel.is_cancelled():
                return
            if written != os.fstat(self.picture.fileno()).st_size:
                raise OSError("Incomplete picture")
            staged.replace(target)
        except (GLib.Error, OSError):
            if not self.cancel.is_cancelled():
                self.retry("Could not save the picture. Choose another location.")
            return
        finally:
            folder.cleanup()
        self.set_can_close(True)
        self.close()
        self.window.overlay.add_toast(Adw.Toast(title=f"Saved {target.name}", use_markup=False))
