"""Review an interactive picture or an exact frame of an export."""

import os
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

import gi

gi.require_version("Adw", "1")
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("GioUnix", "2.0")
gi.require_version("Graphene", "1.0")
from display_layout import Box
from display_layout import dimensions as pixel_label
from gi.repository import Adw, Gdk, GdkPixbuf, Gio, GioUnix, GLib, GObject, Graphene, Gtk
from scene import (
    CLIP_RATES,
    FLIGHT_MIX,
    MAX_OFFSET,
    ORIGINAL_MIX,
    PICTURE_SIZES,
    SHORE_MIX,
    SUBFRAMES,
    TICKS_PER_SECOND,
    capture_text,
    capture_time,
)
from widgets import weak_callback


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


class FlightTime(Adw.EntryRow):
    """A world offset. Keep the original text while the user edits or previews."""

    def __init__(self, seconds, rate, *, clip=False):
        title = "Clip start" if clip else "Time into flight"
        if rate != 1:
            title = f"{title if clip else 'World time'} · {rate:.0%}"
        super().__init__(title=title, activates_default=True)
        self.set_input_hints(Gtk.InputHints.NO_SPELLCHECK)
        self.set_text(capture_text(seconds))
        self.steps = {}
        buttons = Gtk.Box(
            spacing=10, valign=Gtk.Align.CENTER, margin_end=2, css_classes=["time-steps"]
        )
        for delta, name in ((-1, "list-remove-symbolic"), (1, "list-add-symbolic")):
            button = Gtk.Button(
                child=Gtk.Image(icon_name=name, pixel_size=14), css_classes=["circular"]
            )
            button.connect("clicked", weak_callback(self.step), delta)
            self.steps[delta] = button
            buttons.append(button)
        self.add_suffix(buttons)
        keys = Gtk.EventControllerKey()
        keys.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", weak_callback(self.key))
        text = self.get_delegate()
        text.add_controller(keys)
        # Adwaita moves a focused entry between a dialog and a bottom
        # sheet during resize. GTK may collapse a selection, then select
        # everything as focus returns, replacing the next digit we type.
        self.selection = None
        text.connect("unmap", weak_callback(self.remember))
        text.connect("notify::cursor-position", weak_callback(self.restore))
        text.connect("notify::selection-bound", weak_callback(self.restore))
        text.connect_after("map", weak_callback(self.restore))

    def finish(self, dialog):
        # During a resize we give GTK its selection back. On dismissal
        # relinquish it while the old entry still owns a live buffer.
        self.selection = None
        self.set_position(-1)

    def remember(self, text):
        self.selection = None
        if text.is_focus():
            self.selection = text.get_text(), text.props.selection_bound, text.get_position()

    def restore(self, text, *_):
        saved = self.selection
        if text.get_mapped():
            self.selection = None
        if not saved or not text.is_focus():
            return
        value, anchor, cursor = saved
        # A blinking caret must stay collapsed through the resize. A range
        # can only return on map. Reclaiming the primary selection while
        # GTK detaches it can leave the clipboard pointing at a dead entry.
        if anchor != cursor and not text.get_mapped():
            return
        if value == text.get_text() and (anchor, cursor) != (
            text.props.selection_bound,
            text.get_position(),
        ):
            text.select_region(anchor, cursor)

    def key(self, _, key, code, state):
        mods = state & Gtk.accelerator_get_default_mod_mask()
        if mods and mods != Gdk.ModifierType.SHIFT_MASK:
            return False
        if key in (Gdk.KEY_Up, Gdk.KEY_Down):
            self.step(None, 1 if key == Gdk.KEY_Up else -1, half=bool(mods))
            return True
        return False

    def step(self, _, delta, *, half=False):
        if self.seconds is None:
            return
        frames = half or self.get_text().count(":") == 2
        step = SUBFRAMES if frames else TICKS_PER_SECOND // 10
        if half:
            step //= 2
        ticks = round(self.seconds * TICKS_PER_SECOND) + delta * step
        target = max(0, min(MAX_OFFSET, ticks / TICKS_PER_SECOND))
        self.set_text(capture_text(target, frames=frames))
        self.set_position(-1)

    def validate(self):
        frames = self.get_text().count(":") == 2
        try:
            self.seconds = capture_time(self.get_text())
            hint = (
                "30 fps clock · Shift+↑/↓ by ½ frame"
                if frames
                else "Seconds, m:ss or m:ss:ff · Up to 20:00"
            )
            self.remove_css_class("error")
        except ValueError as error:
            self.seconds = None
            hint = str(error)
            self.add_css_class("error")
        valid = self.seconds is not None
        self.update_property([Gtk.AccessibleProperty.DESCRIPTION], [hint])
        self.steps[-1].set_sensitive(valid and self.seconds > 0)
        self.steps[1].set_sensitive(valid and self.seconds < MAX_OFFSET)
        for delta, label in ((-1, "Earlier"), (1, "Later")):
            unit = "one frame" if frames else "0.1 seconds"
            arrow = "↑" if delta > 0 else "↓"
            self.steps[delta].set_tooltip_text(
                f"{label} by {unit} · Shift+{arrow} for half a frame"
            )
        return hint


class ClipPosition(Adw.ActionRow):
    """Keep a selected moment in view while editing the first frame."""

    def __init__(self, offset, duration):
        super().__init__(use_markup=False, visible=False)
        self.offset = offset
        self.mark = None
        self.position = None
        self.fps = 30
        self.peek = Gtk.Button(
            icon_name="view-reveal-symbolic",
            valign=Gtk.Align.CENTER,
            css_classes=["flat"],
            sensitive=False,
        )
        self.add_suffix(self.peek)
        self.menu = Gtk.MenuButton(
            label="Place",
            direction=Gtk.ArrowType.UP,
            always_show_arrow=True,
            valign=Gtk.Align.CENTER,
        )
        self.add_suffix(self.menu)
        self.set_activatable_widget(self.menu)
        place = Gio.SimpleAction.new("place", GLib.VariantType.new("s"))
        place.connect("activate", weak_callback(self.choose))
        group = Gio.SimpleActionGroup()
        group.add_action(place)
        self.insert_action_group("clip", group)
        self.resize(duration)
        duration.connect("notify::value", weak_callback(self.resize))
        offset.connect("changed", weak_callback(self.edited))

    def target(self, mark, position=None):
        self.mark = replace(mark, fps=self.fps)
        self.position = position
        self.refresh()
        text = self.starts["start"]
        self.set_title(f"Moment {text}")
        self.menu.update_property([Gtk.AccessibleProperty.LABEL], [f"Place {text} in the clip"])
        self.set_visible(bool(mark.ticks))

    def resize(self, duration, *_):
        self.seconds = int(duration.get_value())
        self.lead = min(6, self.seconds / 2)
        if self.mark:
            self.refresh()

    @property
    def frames(self):
        return self.seconds * self.fps

    def set_rate(self, fps):
        if self.fps != fps:
            self.fps = fps
            if self.mark:
                self.mark = replace(self.mark, fps=fps)
                self.refresh()

    def refresh(self):
        self.starts = self.mark.starts(self.seconds)
        self.starts["approach"] = self.mark.approach(self.lead)
        menu = Gio.Menu()
        menu.append("At start", "clip.place::start")
        middle, end = self.starts["middle"], self.starts["end"]
        if middle not in (self.starts["start"], end):
            n = self.mark.frame(capture_time(middle))
            menu.append(f"Middle · frame {n + 1}", "clip.place::middle")
        if end != self.starts["start"]:
            n = self.mark.frame(capture_time(end))
            label = "At end" if n + 1 == self.frames else f"Latest · frame {n + 1}"
            menu.append(label, "clip.place::end")
        self.menu.set_menu_model(menu)
        self.menu.get_popover().set_halign(Gtk.Align.END)
        if self.position:
            self.apply(self.position)
        self.describe()

    def choose(self, _, position):
        if self.mark and position.get_string() in self.starts:
            self.apply(position.get_string())

    def apply(self, position):
        self.offset.set_text(self.starts[position])
        self.offset.set_position(-1)
        self.position = position

    def edited(self, *_):
        # Preserve a manual entry even when the clip length changes.
        self.position = None
        if self.mark:
            self.describe()

    @property
    def frame_index(self):
        if self.mark and self.offset.seconds is not None:
            index = self.mark.frame(self.offset.seconds)
            if index is not None and 0 <= index < self.frames:
                return index
        return None

    def describe(self):
        index = self.frame_index
        self.peek.set_sensitive(bool(index))
        if index is None:
            label = "Place the moment on a frame to preview it"
        elif index == 0:
            label = "Use First frame (Ctrl+P)"
        else:
            label = f"Preview frame {index + 1} at {self.starts['start']} (Ctrl+Shift+P)"
        self.peek.set_tooltip_text(label)
        self.peek.update_property([Gtk.AccessibleProperty.LABEL], [label])
        start = self.offset.seconds
        if start is None:
            self.set_subtitle("Choose a start time")
            return
        if not self.mark.in_clip(start, self.frames):
            self.set_subtitle("Outside this clip")
        elif index is None:
            self.set_subtitle("Between frames")
        else:
            self.set_subtitle(f"Frame {index + 1} of {self.frames}")


class CaptureDialog(Adw.Dialog):
    """Keep the actions in reach while the picture settings scroll."""

    def __init__(self, clip, controls, offset, sizes, scene):
        title = "Record a clip" if clip else "Save a still"
        super().__init__(title=title, content_width=388, width_request=320, height_request=240)
        self.controls = controls
        self.sizes = sizes
        self.framing = scene.framing
        self.light_held = False
        self.description = "Silent MP4" if clip else "PNG"
        self.heading = Adw.WindowTitle(title=title, subtitle=self.description)
        header = Adw.HeaderBar(title_widget=self.heading)
        header.pack_start(self.camera_menu(scene))
        toolbar = Adw.ToolbarView()
        toolbar.add_top_bar(header)
        controls.add_css_class("capture-controls")
        controls.set_margin_start(14)
        controls.set_margin_end(14)
        controls.set_margin_top(4)
        controls.set_margin_bottom(4)
        if clip:
            controls.add_css_class("clip")
            short = Adw.Breakpoint.new(
                Adw.BreakpointCondition.parse(
                    "max-height: 380sp or (max-width: 360sp and max-height: 480sp)"
                )
            )
            styles = GObject.Value(GObject.TYPE_STRV, [*controls.get_css_classes(), "short"])
            short.add_setter(controls, "css-classes", styles)
            self.add_breakpoint(short)
        toolbar.set_content(
            Gtk.ScrolledWindow(
                child=controls,
                hscrollbar_policy=Gtk.PolicyType.NEVER,
                propagate_natural_height=True,
            )
        )
        actions = Gtk.Box(
            spacing=6 if clip else 10,
            margin_top=8,
            margin_bottom=10,
            margin_start=14,
            margin_end=14,
        )
        title = "Preview first frame" if clip else "Preview still"
        self.preview = Gtk.Button(
            label="First frame" if clip else title, hexpand=True, tooltip_text=f"{title} (Ctrl+P)"
        )
        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", weak_callback(self.preview_key))
        self.add_controller(keys)
        actions.append(self.preview)
        self.play = None
        if clip:
            actions.add_css_class("clip-actions")
            self.play = Gtk.Button(
                label="Play clip",
                hexpand=True,
                tooltip_text="Record and play before saving (Ctrl+Shift+R)",
            )
            actions.append(self.play)
        self.save = Gtk.Button(label="Save As…", css_classes=["suggested-action"], hexpand=True)
        actions.append(self.save)
        if clip:
            # Keep the labels readable with large text on a narrow sheet.
            for button in (self.preview, self.play, self.save):
                label = button.get_child()
                label.set_wrap(True)
                label.set_justify(Gtk.Justification.CENTER)
        footer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.hint = Gtk.Label(xalign=0, wrap=True, margin_top=6, margin_start=20, margin_end=20)
        if clip:
            short.add_setter(controls, "margin-top", 1)
            short.add_setter(self.hint, "margin-top", 3)
            short.add_setter(actions, "margin-top", 4)
            short.add_setter(actions, "margin-bottom", 6)
        footer.append(self.hint)
        footer.append(actions)
        toolbar.add_bottom_bar(footer)
        self.set_default_widget(self.save)
        self.offset = offset
        self.connect("closed", weak_callback(offset.finish))
        offset.connect("changed", weak_callback(self.check_time))
        self.check_time(offset)
        self.set_child(toolbar)

    def preview_key(self, _, key, code, state):
        key = Gdk.keyval_to_lower(key)
        if (
            key not in (Gdk.KEY_m, Gdk.KEY_p, Gdk.KEY_r)
            or self.get_root().get_visible_dialog() is not self
        ):
            return False
        mods = state & Gtk.accelerator_get_default_mod_mask()
        if key == Gdk.KEY_p and mods == Gdk.ModifierType.CONTROL_MASK:
            button = self.preview
        elif key == Gdk.KEY_m and self.play and mods == Gdk.ModifierType.CONTROL_MASK:
            button = self.mix_button
        elif (
            key in (Gdk.KEY_p, Gdk.KEY_r)
            and self.play
            and mods == Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.SHIFT_MASK
        ):
            button = self.placement.peek if key == Gdk.KEY_p else self.play
        else:
            return False
        if button.get_sensitive():
            button.emit("clicked")
        return True

    def place_moment(self, section, duration):
        self.placement = ClipPosition(self.offset, duration)
        section.add(self.placement)
        self.frame_rate = Gtk.DropDown(
            model=Gtk.StringList.new([f"{fps} fps" for fps in CLIP_RATES]),
            valign=Gtk.Align.CENTER,
            tooltip_text="60 fps records twice as many pictures in the same length of time",
        )
        self.frame_rate.update_property([Gtk.AccessibleProperty.LABEL], ["Frame rate"])
        self.frame_rate.connect("notify::selected", weak_callback(self.change_rate))
        self.sizes.add_css_class("clip-size")
        self.sizes.add_suffix(self.frame_rate)

    def change_rate(self, row, *_):
        self.placement.set_rate(CLIP_RATES[row.get_selected()])

    def add_sound(self, section, levels, mixer):
        self.levels = levels
        self.mixer = mixer
        self.sound = Adw.SwitchRow(title="Clip sound")
        self.mix_button = Gtk.Button(
            label="Mix…",
            valign=Gtk.Align.CENTER,
            tooltip_text="Mix sound for this clip only (Ctrl+M)",
        )
        self.sound.add_suffix(self.mix_button)
        self.mix_button.connect("clicked", weak_callback(self.edit_mix))
        self.sound.connect("notify::active", weak_callback(self.update_sound))
        self.update_sound()
        section.add(self.sound)

    @property
    def clip_mix(self):
        return self.levels if self.sound.get_active() else None

    def edit_mix(self, *_):
        dialog = self.mixer(self.levels, self.sound.get_active(), clip=True)
        dialog.connect("response", weak_callback(self.apply_mix))
        dialog.present(self.get_root())

    def apply_mix(self, dialog, response):
        if response == "apply" and any(dialog.levels()):
            self.levels = dialog.levels()
            self.sound.set_active(True)
            self.update_sound()

    def update_sound(self, *_):
        if self.sound.get_active() and not any(self.levels):
            self.sound.set_active(False)
            self.edit_mix()
            return
        label = {
            (0, 0, 0): "All layers muted",
            ORIGINAL_MIX: "Water, wind and wings",
            SHORE_MIX: "Shore mix",
            FLIGHT_MIX: "Flight mix",
        }.get(self.levels, "Custom mix")
        self.sound.set_subtitle(label)
        sound = "Stereo" if self.clip_mix else "Silent"
        self.description = f"{sound} MP4"
        if self.light_held:
            self.hold_light()
        else:
            self.heading.set_subtitle(self.description)

    def camera_menu(self, scene):
        menu = Gio.Menu()
        menu.append("Moving camera", "capture.mode::moving")
        menu.append("Fixed camera", "capture.mode::fixed")
        frame = Gio.Menu()
        frame.append("Frame fixed view…", "capture.frame")
        menu.append_section(None, frame)
        self.camera = Gtk.MenuButton(menu_model=menu)
        self.camera.get_popover().set_halign(Gtk.Align.START)
        self.camera.set_tooltip_text("Camera for this export · Frame a fixed view with Ctrl+F")

        mode = "fixed" if scene.fixed or scene.gentle else "moving"
        self.mode = Gio.SimpleAction.new_stateful(
            "mode", GLib.VariantType.new("s"), GLib.Variant("s", mode)
        )
        self.mode.set_enabled(not scene.gentle)
        self.mode.connect("change-state", weak_callback(self.change_mode))
        self.frame = Gio.SimpleAction.new("frame", None)
        actions = Gio.SimpleActionGroup()
        actions.add_action(self.mode)
        actions.add_action(self.frame)
        self.insert_action_group("capture", actions)
        self.change_mode(self.mode, self.mode.get_state())
        keys = Gtk.ShortcutController()
        keys.add_shortcut(
            Gtk.Shortcut.new(
                Gtk.ShortcutTrigger.parse_string("<Control>f"), Gtk.NamedAction.new("capture.frame")
            )
        )
        self.add_controller(keys)
        return self.camera

    @property
    def fixed(self):
        return self.mode.get_state().get_string() == "fixed"

    def change_mode(self, action, mode):
        action.set_state(mode)
        label = "Fixed" if self.fixed else "Moving"
        if self.fixed and self.framing:
            label += f" {self.framing.zoom}%"
        self.camera.set_label(label)
        self.camera.update_property(
            [Gtk.AccessibleProperty.LABEL], [f"Camera for export · {label}"]
        )

    def use_frame(self, framing, size):
        self.framing = framing
        self.sizes.set_selected(PICTURE_SIZES.index(size))
        self.change_mode(self.mode, GLib.Variant("s", "fixed"))

    def check_time(self, row):
        hint = row.validate()
        valid = row.seconds is not None
        self.frame.set_enabled(valid)
        self.preview.set_sensitive(valid)
        if self.play:
            self.play.set_sensitive(valid)
        self.save.set_sensitive(valid)
        self.hint.set_text(hint)
        self.hint.set_css_classes(["caption", "dim-label" if valid else "error"])

    def hold_light(self):
        self.light_held = True
        status = "Light held"
        if self.play:
            status = ("Stereo" if self.clip_mix else "Silent") + " · " + status
        self.heading.set_subtitle(status)
        info = self.description + " · Opening light held for this export"
        self.heading.set_tooltip_text(info)
        self.heading.update_property([Gtk.AccessibleProperty.DESCRIPTION], [info])


class Photograph(Gtk.Widget):
    """Show the whole composition or a movable window on the original pixels."""

    def __init__(self, title, size, inspect):
        super().__init__(
            hexpand=True,
            vexpand=True,
            overflow=Gtk.Overflow.HIDDEN,
            accessible_role=Gtk.AccessibleRole.IMG,
        )
        self.update_property([Gtk.AccessibleProperty.LABEL], [title])
        self.size = size
        self.inspect = inspect
        self.texture = self.centre = self.origin = None
        drag = Gtk.GestureDrag()
        drag.connect("drag-begin", weak_callback(self.begin))
        drag.connect("drag-update", weak_callback(self.update))
        drag.connect("drag-end", weak_callback(self.end))
        self.add_controller(drag)

    def do_realize(self):
        Gtk.Widget.do_realize(self)
        # GTK can reuse the same snapshot after a move between monitors.
        # Our 1:1 rectangle changes even when the widget allocation does not.
        self.surface = self.get_native().get_surface()
        self.handlers = [
            self.surface.connect("notify::" + name, lambda *_: self.queue_draw())
            for name in ("scale", "width", "height")
        ]

    def do_unrealize(self):
        for handler in self.handlers:
            self.surface.disconnect(handler)
        self.surface = None
        Gtk.Widget.do_unrealize(self)

    def show_picture(self, texture, centre=None):
        self.texture = texture
        self.centre = centre
        self.origin = None
        self.set_cursor_from_name("grab" if centre else "zoom-in")
        self.queue_draw()

    def scale(self):
        return self.surface.get_scale()

    def area(self):
        box = Box(0, 0, self.get_width(), self.get_height())
        if self.centre:
            return box.actual_size(self.size, self.centre, self.scale())
        return box.fit(*self.size)

    def do_snapshot(self, snapshot):
        if not self.texture:
            return
        x, y, w, h = self.area()
        if self.centre:
            # Snap the picture to surface pixels, including the window shadow.
            # A scaled texture node would first resample at logical resolution.
            native = self.get_native()
            ok, bounds = self.compute_bounds(native)
            if ok:
                scale = self.scale()
                dx, dy = native.get_surface_transform()
                left = dx + bounds.get_x()
                top = dy + bounds.get_y()
                x = round((left + x) * scale) / scale - left
                y = round((top + y) * scale) / scale - top
        snapshot.append_texture(self.texture, Graphene.Rect().init(x, y, w, h))

    def source_at(self, x, y):
        left, top, width, height = self.area()
        return (x - left) * self.size[0] / width, (y - top) * self.size[1] / height

    def middle(self):
        # A request near an edge may have been clamped. Start dragging
        # from the visible centre so the first movement takes effect.
        return self.source_at(self.get_width() / 2, self.get_height() / 2)

    def begin(self, _, x, y):
        self.origin = None
        if self.texture and self.area().contains(x, y):
            self.origin = self.middle() if self.centre else self.source_at(x, y)
            self.dragged = False
            if self.centre:
                self.set_cursor_from_name("grabbing")

    def update(self, _, dx, dy):
        if self.origin and (self.dragged or max(abs(dx), abs(dy)) >= 4):
            self.dragged = True
            if self.centre:
                x, y = self.origin
                self.centre = x - dx * self.scale(), y - dy * self.scale()
                self.queue_draw()

    def end(self, *_):
        if self.origin:
            point, self.origin = self.origin, None
            if self.centre:
                self.set_cursor_from_name("grab")
            if not self.dragged:
                self.inspect(point)


def moment_menu(owner, callback, kinds):
    """Keep the time menu and keyboard choices together across picture and time editors."""
    options = {
        "scene": ("Save scene…", "<Control><Shift>s"),
        "clip": ("Record clip…", "<Control>r"),
        "still": ("Render still…", "<Control>s"),
    }
    menu = Gio.Menu()
    actions = Gio.SimpleActionGroup()
    shortcuts = {}
    for kind in kinds:
        label, shortcut = options[kind]
        action = Gio.SimpleAction.new(kind, None)
        action.connect("activate", weak_callback(callback))
        actions.add_action(action)
        name = "moment." + kind
        item = Gio.MenuItem.new(label, name)
        item.set_attribute_value("accel", GLib.Variant("s", shortcut))
        menu.append_item(item)
        _, key, mods = Gtk.accelerator_parse(shortcut)
        shortcuts[key, mods] = name
    owner.insert_action_group("moment", actions)
    return menu, shortcuts


class ReviewDialog(Adw.Dialog):
    """A private render stays readable across cancelled or failed saves."""

    def __init__(self, window, picture, accepted, *, back, clip, render_clip=False, **kwargs):
        super().__init__(width_request=320, height_request=240, **kwargs)
        self.clip = clip
        self.render_clip = render_clip
        self.accepted = accepted
        self.window = window
        self.picture = picture
        self.cancel = Gio.Cancellable()
        self.connect("closed", type(self).release)
        toolbar = Adw.ToolbarView()
        header = Adw.HeaderBar(show_start_title_buttons=False, show_end_title_buttons=False)
        self.discard = Gtk.Button(label="Back" if back else "Discard")
        dialog = self.weak_ref()
        self.discard.connect("clicked", lambda *_: dialog().close())
        header.pack_start(self.discard)
        self.save = Gtk.Button(label="Save As…", css_classes=["suggested-action"], sensitive=False)
        self.save.connect("clicked", weak_callback(self.choose))
        header.pack_end(self.save)
        toolbar.add_top_bar(header)
        self.header = header
        self.toolbar = toolbar
        self.set_child(toolbar)
        self.set_default_widget(self.save)

    def release(self, *_):
        self.cancel.cancel()
        self.picture.close()

    def reader(self):
        self.picture.seek(0)
        return GioUnix.InputStream.new(os.dup(self.picture.fileno()), True)

    def saved(self, kind):
        notice = f"Saved {kind}"
        self.show_note(notice)
        self.announce(notice, Gtk.AccessibleAnnouncementPriority.MEDIUM)
        GLib.timeout_add(3000, weak_callback(self.restore_note), notice)

    def restore_note(self, notice):
        if self.note.get_text() == notice:
            self.show_note()
        return GLib.SOURCE_REMOVE

    def choose(self, *_):
        if not self.save.get_sensitive():
            return
        self.save.set_sensitive(False)
        self.discard.set_sensitive(False)
        self.enable_review(False)
        picker = save_dialog("clip", ".mp4") if self.clip else save_dialog("still", ".png")
        picker.save(self.window, self.cancel, self.chosen)

    def retry(self, message=None):
        self.discard.set_sensitive(True)
        self.enable_review(True)
        self.save.set_sensitive(True)
        self.show_note(message, error=bool(message))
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
        suffix = ".mp4" if self.clip else ".png"
        if not path or Path(path).suffix.lower() != suffix:
            self.retry(f"Choose a local filename ending in {suffix}.")
            return
        # A still preview of a clip needs a render. A finished movie can
        # follow the same atomic copy path as a photograph.
        if self.render_clip:
            self.complete(Path(path))
            return
        # Stage beside the destination so a short or failed write never
        # replaces an existing file. The original stays open for retry.
        target = Path(path)
        folder = None
        try:
            kind = "clip" if self.clip else "still"
            folder = TemporaryDirectory(prefix=f".fjord-{kind}-", dir=target.parent)
            staged = Path(folder.name) / ("Fjord" + suffix)
            output = Gio.File.new_for_path(str(staged)).create(Gio.FileCreateFlags.PRIVATE, None)
            self.show_note("Saving…")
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
                raise OSError("Incomplete file")
            staged.replace(target)
        except (GLib.Error, OSError):
            if not self.cancel.is_cancelled():
                name = "clip" if self.clip else "picture"
                self.retry(f"Could not save the {name}. Choose another location.")
            return
        finally:
            folder.cleanup()
        self.complete(target)
        kind = "clip" if self.clip else "still"
        self.window.saved(target, kind if self.accepted else None)

    def complete(self, target):
        self.set_can_close(True)
        self.close()
        if self.accepted:
            self.accepted(target)


class SnapshotDialog(ReviewDialog):
    def __init__(self, window, picture, size, request=None, accepted=None, *, moment=None):
        width, height = size
        title = "Save still"
        if request:
            title = "First frame" if request.kind == "clip" else "Still preview"
            if request.preview_frame is not None:
                title = f"Frame {request.preview_frame + 1} of {request.frames}"
        clip = bool(request and request.kind == "clip")
        super().__init__(
            window,
            picture,
            accepted,
            back=bool(request),
            clip=clip,
            render_clip=clip,
            title=title,
            content_width=680,
            content_height=474,
        )
        self.moment = (
            request.scene.preview_scene(request.offset, frames=request.timecode)
            if request
            else moment
        )
        # Only an F12 picture owns a flight. Closing an export preview
        # leaves the editor's flight available for the next choice.
        self.session = object() if moment else None
        dialog = self.weak_ref()
        body = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=10,
            margin_start=16,
            margin_end=16,
            margin_top=4,
            margin_bottom=14,
        )
        self.fitted = self.original = None
        self.preview = Photograph(
            title if request else "The last picture from your flight",
            size,
            weak_callback(self.inspect),
        )
        body.append(self.preview)
        pixels = pixel_label(width, height)
        self.caption = f"{pixels} · PNG"
        if request:
            self.caption = f"{pixels} · {request.weather_label}"
            time = request.time_label
            if self.clip:
                where = f"{title} at {time}" if request.preview_frame else f"From {time}"
                self.caption += f"\n{where} · {request.seconds} s clip"
                if request.clip_mix:
                    self.caption += " · Stereo"
            else:
                if time:
                    self.caption += f" · {time}"
                if request.preview_frame is not None:
                    self.caption += "\nFixed camera" if request.scene.fixed else "\nMoving camera"
        footer = Gtk.Box(spacing=8)
        # Reserve the caption's height even during a shorter confirmation.
        # The picture must stay under the viewer's eye at the same scale.
        self.notes = Gtk.Stack(hexpand=True)
        self.notes.add_named(
            Gtk.Label(label=self.caption, wrap=True, xalign=0, css_classes=["caption"]), "caption"
        )
        self.notes.add_named(Gtk.Label(wrap=True, xalign=0, css_classes=["caption"]), "status")
        self.show_note("Preparing picture…")
        footer.append(self.notes)
        buttons = Gtk.Box(spacing=8, valign=Gtk.Align.CENTER)
        self.when = None
        if self.moment:
            self.when = self.time_actions(preview=bool(request))
            buttons.append(self.when)
        if request and (self.when or request.preview_frame is not None):
            narrow = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 460sp"))
            if self.when:
                narrow.add_setter(footer, "orientation", Gtk.Orientation.VERTICAL)
                narrow.add_setter(self.when, "hexpand", True)
            if request.preview_frame is not None:
                # Both editors can show a numbered picture. Name the file
                # that Save As will keep and fit the counter at large sizes.
                kind = "Clip" if self.clip else "Still"
                heading = Adw.WindowTitle(
                    title=f"{kind} preview",
                    subtitle=f"\u2066{request.preview_frame + 1} / {request.frames}\u2069",
                    tooltip_text=title,
                )
                self.header.set_title_widget(heading)
                narrow.add_setter(heading, "title", kind)
            self.add_breakpoint(narrow)
        self.zoom = Gtk.Button(label="1:1", sensitive=False, width_request=54)
        self.zoom.connect("clicked", lambda *_: dialog().inspect())
        buttons.append(self.zoom)
        footer.append(buttons)
        body.append(footer)
        keys = Gtk.EventControllerKey()
        keys.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", weak_callback(self.key))
        self.add_controller(keys)
        self.toolbar.set_content(body)
        GdkPixbuf.Pixbuf.new_from_stream_at_scale_async(
            self.reader(), min(width, 1296), min(height, 768), True, self.cancel, self.ready
        )

    def time_actions(self, *, preview):
        kinds = ("scene",) if preview else ("scene", "clip", "still")
        menu, self.shortcuts = moment_menu(self, self.use_time, kinds)
        if preview:
            return Gtk.Button(
                label="Save scene…",
                action_name="moment.scene",
                tooltip_text=f"Keep the camera and time at {self.moment.mark} (Ctrl+Shift+S)",
                sensitive=False,
            )
        hint = f"Use {self.moment.mark} for a scene, clip or still"
        button = Gtk.MenuButton(
            label=self.moment.mark,
            menu_model=menu,
            tooltip_text=hint,
            direction=Gtk.ArrowType.UP,
            always_show_arrow=True,
            sensitive=False,
        )
        button.update_property([Gtk.AccessibleProperty.LABEL], [hint])
        return button

    def use_time(self, action, _):
        if not self.when.get_sensitive() or self.window.busy():
            return
        kind = action.get_name()
        if kind == "scene":
            self.window.save_scene(self.moment)
        else:
            self.window.save(kind, self.moment.mark, photo=self)

    @property
    def note(self):
        return self.notes.get_visible_child()

    def show_note(self, text=None, *, error=False):
        status = self.notes.get_child_by_name("status")
        status.set_text(text or "")
        if error:
            status.add_css_class("error")
        else:
            status.remove_css_class("error")
        self.notes.set_visible_child_name("status" if text else "caption")

    def ready(self, stream, result, centre=None):
        try:
            image = GdkPixbuf.Pixbuf.new_from_stream_finish(result)
        except GLib.Error:
            if self.cancel.is_cancelled():
                return
            if centre:
                self.retry("Could not load the full picture.")
            else:
                self.show_note("The player returned an unreadable picture.", error=True)
            return
        finally:
            stream.close(None)
        if self.cancel.is_cancelled():
            return
        texture = Gdk.Texture.new_for_pixbuf(image)
        if centre:
            self.original = texture
        else:
            self.fitted = texture
            if (texture.get_width(), texture.get_height()) == self.preview.size:
                self.original = texture
        self.retry()
        self.show_picture(centre)

    def show_picture(self, centre):
        if centre:
            self.preview.show_picture(self.original, centre)
            self.zoom.set_label("Fit")
            self.zoom.set_tooltip_text("Show the whole picture (0)")
        else:
            self.preview.show_picture(self.fitted)
            self.zoom.set_label("1:1")
            self.zoom.set_tooltip_text("Inspect detail (1) · Drag or use arrows to move")

    def inspect(self, point=None):
        if not self.zoom.get_sensitive():
            return
        if self.preview.centre:
            self.show_picture(None)
            return
        width, height = self.preview.size
        point = point or (width / 2, height / 2)
        if self.original:
            self.show_picture(point)
            return
        # Duplicated file descriptors share a seek position. Decode and
        # save in sequence so a second reader can never move the first.
        self.save.set_sensitive(False)
        self.zoom.set_sensitive(False)
        if self.when:
            self.when.set_sensitive(False)
        self.show_note("Loading detail…")
        try:
            GdkPixbuf.Pixbuf.new_from_stream_async(self.reader(), self.cancel, self.ready, point)
        except (GLib.Error, OSError):
            self.retry("Could not load the full picture.")

    def key(self, _, key, code, state):
        if self.when and self.when.get_sensitive():
            mods = state & Gtk.accelerator_get_default_mod_mask()
            if name := self.shortcuts.get((Gdk.keyval_to_lower(key), mods)):
                return self.activate_action(name, None)
        if not self.zoom.get_sensitive() or state & (
            Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.ALT_MASK | Gdk.ModifierType.SUPER_MASK
        ):
            return False
        if key in (Gdk.KEY_1, Gdk.KEY_KP_1, Gdk.KEY_0, Gdk.KEY_KP_0):
            if bool(self.preview.centre) != (key in (Gdk.KEY_1, Gdk.KEY_KP_1)):
                self.inspect()
            return True
        moves = {
            Gdk.KEY_Left: (-1, 0),
            Gdk.KEY_Right: (1, 0),
            Gdk.KEY_Up: (0, -1),
            Gdk.KEY_Down: (0, 1),
        }
        if self.preview.centre and key in moves:
            step = 256 if state & Gdk.ModifierType.SHIFT_MASK else 64
            x, y = self.preview.middle()
            dx, dy = moves[key]
            self.preview.centre = x + step * dx, y + step * dy
            self.preview.queue_draw()
            return True
        return False

    def release(self, *_):
        super().release()
        if self.session:
            self.window.release_shot(session=self.session)
        self.fitted = self.original = self.preview.texture = None

    def enable_review(self, enabled):
        self.set_can_close(enabled)
        self.zoom.set_sensitive(enabled)
        if self.when:
            self.when.set_sensitive(enabled)
