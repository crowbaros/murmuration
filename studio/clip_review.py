"""Review the completed film, initially muted, and keep its original bytes for Save As."""

from dataclasses import replace

import gi

gi.require_version("Adw", "1")
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from display_layout import dimensions
from gi.repository import Adw, Gdk, Gio, Gtk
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
        self.request = request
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
        size = dimensions(request.size.width, request.size.height)
        self.length = f"{size} · {request.seconds}\u00a0s · {request.fps}\u00a0fps"
        self.paused_frame = None
        self.caption = self.describe_frame()
        footer = Gtk.Box(spacing=8)
        self.note = Gtk.Label(
            label=self.caption, wrap=True, xalign=0, hexpand=True, css_classes=["caption"]
        )
        footer.append(self.note)
        self.count = request.frames
        self.pending = None
        self.from_playback = False
        self.heading = Adw.WindowTitle(title=self.get_title())
        self.header.set_title_widget(self.heading)
        self.actions = Gtk.Box(spacing=8, valign=Gtk.Align.CENTER)
        self.other = request.scene.other_camera()
        self.still = self.camera_button()
        self.still.connect("clicked", weak_callback(self.preview))
        self.actions.append(self.still)
        self.steps = Gtk.Box(css_classes=["linked"])
        self.previous = Gtk.Button(
            icon_name="media-skip-backward-symbolic", tooltip_text="Previous frame while paused (,)"
        )
        self.following = Gtk.Button(
            icon_name="media-skip-forward-symbolic", tooltip_text="Next frame while paused (.)"
        )
        for button in (self.previous, self.following):
            button.connect("clicked", weak_callback(self.step))
            self.steps.append(button)
        self.actions.append(self.steps)
        self.frame = request.preview_frame
        self.cue = Gtk.Button(valign=Gtk.Align.CENTER, visible=False)
        if self.frame is not None:
            self.cue.set_child(
                Adw.ButtonContent(icon_name="user-bookmarks-symbolic", label=str(self.frame + 1))
            )
            hint = f"Pause at the chosen moment · Frame {self.frame + 1}"
            self.cue.set_tooltip_text(f"{hint} (P)")
            self.cue.update_property([Gtk.AccessibleProperty.LABEL], [hint])
            self.cue.connect("clicked", weak_callback(self.jump))
        self.actions.append(self.cue)
        footer.append(self.actions)
        compact = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 420sp"))
        compact.add_setter(self.heading, "title", "Clip")
        compact.add_setter(footer, "orientation", Gtk.Orientation.VERTICAL)
        compact.add_setter(self.note, "xalign", 0.5)
        compact.add_setter(self.note, "justify", Gtk.Justification.CENTER)
        compact.add_setter(self.actions, "halign", Gtk.Align.CENTER)
        self.add_breakpoint(compact)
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
        for prop in ("playing", "ended", "seeking", "timestamp"):
            self.media.connect(f"notify::{prop}", weak_callback(self.playback))
        if request.clip_mix:
            self.media.connect("notify::muted", weak_callback(self.playback))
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
        seekable = not self.media.get_error() and self.media.is_seekable()
        self.cue.set_visible(self.frame is not None and seekable)
        self.steps.set_visible(seekable)
        self.still.set_visible(seekable)
        self.playback()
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

    def position(self):
        if self.media.is_seeking():
            return self.pending
        if self.media.get_ended():
            # GTK can already be showing the first frame again. Treat
            # the end as a boundary so comma always finds the last one.
            return self.count
        ticks = self.media.get_timestamp() * self.request.fps
        # GStreamer prerolls the next picture on pause. An explicit seek
        # instead lands inside the frame containing its timestamp.
        if self.from_playback:
            ticks += 999_999
        return min(ticks // 1_000_000, self.count - 1)

    def playback(self, stream=None, prop=None):
        if self.cancel.is_cancelled():
            return
        if prop and prop.name == "timestamp" and stream.get_playing():
            return
        if not self.media.is_seeking():
            self.pending = None
        current = None
        if self.media.get_playing():
            self.from_playback = True
        elif self.steps.get_visible():
            if self.media.is_seeking():
                self.from_playback = False
            current = self.position()
        self.update_still(current)
        self.previous.set_sensitive(current is not None and current > 0)
        self.following.set_sensitive(current is not None and current < self.count - 1)
        if self.media.is_seeking():
            return
        if current is None:
            self.heading.set_subtitle("")
            self.heading.set_tooltip_text(None)
        elif current == self.count:
            self.heading.set_subtitle("End")
            self.heading.set_tooltip_text("End of clip")
        else:
            self.heading.set_subtitle(f"\u2066{current + 1} / {self.count}\u2069")
            self.heading.set_tooltip_text(f"Frame {current + 1} of {self.count}")

    def update_still(self, current):
        # A pending seek has a destination, but no paused picture to keep yet.
        self.paused_frame = None
        hint = "Pause to render a still (Ctrl+P)"
        if not self.media.is_seeking() and current is not None and current < self.count:
            self.paused_frame = self.request.still_at(current)
            if self.paused_frame is None:
                hint = "Still previews are available through 20:00 of flight"
            else:
                hint = f"Render frame {current + 1} as a still (Ctrl+P)"
        self.still.set_sensitive(self.paused_frame is not None)
        self.still.set_tooltip_text(hint)
        if not self.media.is_seeking():
            old, self.caption = self.caption, self.describe_frame()
            if old != self.caption and self.note.get_text() == old:
                self.note.set_text(self.caption)

    def describe_frame(self):
        when = f"From\u00a0{self.request.time_label}"
        if self.paused_frame and (at := self.paused_frame.time_label):
            when = f"At\u00a0{at}"
        text = f"{self.length}\u2003{when}\u2003{self.request.weather_label}"
        if self.request.clip_mix:
            if self.media.get_error() or (self.media.is_prepared() and not self.media.has_audio()):
                return text + "\u2003Sound unavailable here"
            text += "\u2003Muted (M)" if self.media.get_muted() else "\u2003Sound on (M)"
        return text

    def camera_button(self):
        icon = "camera-photo-symbolic"
        if not self.other:
            return Gtk.Button(icon_name=icon)
        camera = "fixed" if self.other.fixed else "moving"
        label = f"Still from the {camera} camera"
        menu = Gio.Menu()
        menu.append(label, "frame.other")
        button = Adw.SplitButton(
            icon_name=icon,
            menu_model=menu,
            direction=Gtk.ArrowType.UP,
            dropdown_tooltip=f"{label} (Ctrl+Shift+P)",
        )
        group = Gio.SimpleActionGroup()
        action = Gio.SimpleAction.new("other", None)
        action.connect("activate", weak_callback(self.preview_other))
        group.add_action(action)
        button.insert_action_group("frame", group)
        return button

    def preview_other(self, *_):
        self.preview(other=True)

    def preview(self, *_, other=False):
        frame = self.paused_frame
        if not frame or not self.still.is_sensitive() or self.window.busy():
            return
        if other:
            if not self.other:
                return
            frame = replace(frame, scene=self.other)
        self.window.render_frame(frame, review=weak_callback(self.kept_frame))

    def kept_frame(self, _path):
        self.window.picture_size = self.request.size

    def step(self, button):
        if button.is_sensitive():
            self.seek(self.position() + (-1 if button == self.previous else 1))

    def jump(self, *_):
        self.seek(self.frame)

    def seek(self, index):
        self.media.pause()
        # Count repeated presses from the last request until the decoder
        # catches up. Never show a requested number as a decoded frame.
        self.pending = index
        # Seek just inside the selected picture. Rounding its start down
        # to a whole microsecond can select the preceding frame.
        self.media.seek(index * 1_000_000 // self.request.fps + 1_000)
        # Replacing a pending seek does not emit notify::seeking again.
        self.playback()
        self.video.grab_focus()

    def key(self, _, key, code, state):
        if not self.controls.is_sensitive():
            return False
        modifiers = state & Gtk.accelerator_get_default_mod_mask()
        control = Gdk.ModifierType.CONTROL_MASK
        if Gdk.keyval_to_lower(key) == Gdk.KEY_p:
            if modifiers == control:
                self.preview()
                return True
            if modifiers == control | Gdk.ModifierType.SHIFT_MASK:
                self.preview_other()
                return True
        if modifiers:
            return False
        if (
            Gdk.keyval_to_lower(key) == Gdk.KEY_m
            and self.request.clip_mix
            and self.media.has_audio()
        ):
            self.media.set_muted(not self.media.get_muted())
            return True
        if Gdk.keyval_to_lower(key) == Gdk.KEY_p and self.cue.get_visible():
            self.jump()
            return True
        if key in (Gdk.KEY_comma, Gdk.KEY_period) and self.steps.get_visible():
            self.step(self.previous if key == Gdk.KEY_comma else self.following)
            return True
        if self.video.is_focus():
            if key == Gdk.KEY_space:
                self.media.set_playing(not self.media.get_playing())
                return True
            if key in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
                self.video.activate_default()
                return True
        return False

    def enable_review(self, enabled):
        self.set_can_close(enabled and not self.resizing)
        if not enabled:
            self.media.pause()
        self.controls.set_sensitive(enabled)
        self.actions.set_sensitive(enabled)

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
