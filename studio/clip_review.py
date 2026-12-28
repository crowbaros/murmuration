"""Play the completed silent recording and keep its original bytes for Save As."""

import gi

gi.require_version("Adw", "1")
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from display_layout import dimensions
from gi.repository import Adw, Gdk, Gtk
from scene import capture_text
from snapshot import ReviewDialog
from widgets import weak_callback


class ClipDialog(ReviewDialog):
    def __init__(self, window, picture, stream, request, accepted):
        super().__init__(
            window,
            picture,
            accepted,
            back=True,
            clip=True,
            title="Clip preview",
            content_width=784,
            content_height=544,
        )
        # The decoder seeks independently of the save stream. Both handles
        # survive removal of the private render directory after this call.
        self.stream = stream
        self.media = Gtk.MediaFile.new_for_input_stream(stream)
        self.media.set_muted(True)
        self.media.connect("notify::prepared", weak_callback(self.update))
        self.media.connect("notify::seekable", weak_callback(self.update))
        self.media.connect("notify::error", weak_callback(self.update))
        self.video = Gtk.Picture(
            paintable=self.media,
            content_fit=Gtk.ContentFit.CONTAIN,
            can_shrink=True,
            focusable=True,
            alternative_text="The recorded flight",
        )
        self.views = Gtk.Stack(hhomogeneous=False, vhomogeneous=False, vexpand=True)
        self.views.add_named(Adw.Spinner(halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER), "load")
        self.views.add_named(self.video, "movie")
        self.views.add_named(
            Gtk.Label(
                label="Could not play the clip here.\nSave the MP4 to watch it in a video player.",
                wrap=True,
                xalign=0.5,
                justify=Gtk.Justification.CENTER,
                margin_start=12,
                margin_end=12,
            ),
            "error",
        )
        self.controls = Gtk.MediaControls(media_stream=self.media)
        when = capture_text(request.offset, frames=request.timecode)
        size = dimensions(request.size.width, request.size.height)
        self.caption = f"{size} · {request.seconds} s · From\u00a0{when} · {request.weather_label}"
        footer = Gtk.Box(spacing=8)
        self.note = Gtk.Label(
            label=self.caption, wrap=True, xalign=0, hexpand=True, css_classes=["caption"]
        )
        footer.append(self.note)
        self.frame = request.preview_frame
        self.cue = Gtk.Button(valign=Gtk.Align.CENTER, visible=False)
        if self.frame is not None:
            label = f"Frame {self.frame + 1}"
            self.cue.set_label(label)
            self.cue.set_tooltip_text(f"Pause at the chosen moment · {label} (P)")
            self.cue.connect("clicked", weak_callback(self.jump))
        footer.append(self.cue)
        body = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            margin_start=14,
            margin_end=14,
            margin_top=4,
            margin_bottom=12,
            spacing=6,
        )
        body.append(self.views)
        body.append(self.controls)
        body.append(footer)
        self.toolbar.set_content(body)
        self.resizing = False
        self.back_pending = False
        self.saved_path = None
        self.toolbar.connect("unmap", weak_callback(self.reflow))
        self.connect("close-attempt", weak_callback(self.close_attempt))
        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", weak_callback(self.key))
        self.add_controller(keys)
        self.save.set_sensitive(True)
        self.update()
        if not self.media.get_error():
            self.media.play()

    def reflow(self, *_):
        # During a change between a sheet and a floating dialog, Adwaita
        # hides the toolbar and holds a snapshot of the last video frame.
        # Closing before it remaps can strand that frame and its GL context.
        if self.get_mapped() and not self.cancel.is_cancelled() and not self.resizing:
            self.resizing = True
            self.set_can_close(False)
            self.add_tick_callback(weak_callback(self.remapped))

    def close_attempt(self, *_):
        if self.resizing and self.save.get_sensitive():
            self.back_pending = True

    def remapped(self, *_):
        if self.cancel.is_cancelled():
            return False
        if not self.toolbar.get_mapped():
            return True
        self.resizing = False
        if self.saved_path is not None:
            self.complete(self.saved_path)
        elif self.save.get_sensitive():
            self.set_can_close(True)
            if self.back_pending:
                self.close()
        return False

    def complete(self, target):
        if self.resizing:
            self.saved_path = target
        else:
            super().complete(target)

    def update(self, *_):
        if self.cancel.is_cancelled():
            return
        self.cue.set_visible(
            self.frame is not None and not self.media.get_error() and self.media.is_seekable()
        )
        if self.media.get_error():
            self.views.set_visible_child_name("error")
            self.controls.set_visible(False)
        elif self.media.is_prepared():
            self.views.set_visible_child_name("movie")
            self.controls.set_visible(True)
            self.set_focus(self.video)
        else:
            self.views.set_visible_child_name("load")
            self.controls.set_visible(False)

    def jump(self, *_):
        self.media.pause()
        # Seek just inside the selected picture. Rounding its start down
        # to a whole microsecond can select the preceding frame.
        self.media.seek(self.frame * 1_000_000 // 30 + 1_000)
        self.video.grab_focus()

    def key(self, _, key, code, state):
        if state & Gtk.accelerator_get_default_mod_mask() or not self.controls.is_sensitive():
            return False
        if Gdk.keyval_to_lower(key) == Gdk.KEY_p and self.cue.get_visible():
            self.jump()
            return True
        if key == Gdk.KEY_space and self.video.is_focus():
            self.media.set_playing(not self.media.get_playing())
            return True
        return False

    def enable_review(self, enabled):
        self.set_can_close(enabled and not self.resizing)
        if not enabled:
            self.media.pause()
        self.controls.set_sensitive(enabled)
        self.cue.set_sensitive(enabled)

    def show_note(self, text=None, *, error=False):
        self.note.set_text(text or self.caption)
        self.note.set_css_classes(["caption", "error"] if error else ["caption"])

    def release(self, *_):
        super().release()
        self.media.pause()
        self.controls.set_media_stream(None)
        self.video.set_paintable(None)
        self.media.clear()
        # A backend can retain an unreadable stream after reporting an
        # error. Release the unlinked file even if the decoder keeps a ref.
        self.stream.close(None)
