"""The Studio window, its controls and its shortcuts."""

import gi

gi.require_version("Adw", "1")
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from exports import Exports
from flights import Flights
from gi.repository import Adw, Gdk, Gio, GLib, Gtk
from jobs import Jobs
from moments import spectacle_shortcut
from rows import column, combo, group, inset, on_choice
from scene import (
    DISPLAYS,
    FLOCKS,
    FRONTS,
    LIGHT,
    ORIGINAL_MIX,
    PICTURE_SIZES,
    ROUTES,
    SEASONS,
    SPECTACLES,
)
from settings import Settings
from shortcuts import ShortcutDialog
from snapshot import ReviewDialog
from watch_from import WatchFromDialog
from weather import TimeAway
from widgets import weak_callback


def watch_dialogs(dialogs, position, removed, added):
    # Resizing can turn a closing dialog into a sheet. Adwaita may drop
    # its last reference inside the allocation that unmaps it. Let GTK
    # finish the layout before releasing the widget and its children.
    def unmap(dialog):
        GLib.idle_add(lambda closing: GLib.SOURCE_REMOVE, dialog)

    for index in range(position, position + added):
        dialogs.get_item(index).connect("unmap", unmap)


def landscape():
    art = Gtk.Picture(content_fit=Gtk.ContentFit.COVER)
    card = Gtk.Overlay(overflow=Gtk.Overflow.HIDDEN, css_classes=["landscape"])
    card.set_child(art)
    band = Gtk.Box(spacing=8, valign=Gtk.Align.END, css_classes=["world"])
    labels = column(0)
    labels.set_hexpand(True)
    title = Gtk.Label(xalign=0, wrap=True)
    caption = Gtk.Label(xalign=0, css_classes=["caption"])
    labels.append(title)
    labels.append(caption)
    band.append(labels)
    browse = Gtk.Button(
        icon_name="view-grid-symbolic",
        tooltip_text="Explore The Fjord (Ctrl+E)",
        action_name="win.explore",
        valign=Gtk.Align.END,
        halign=Gtk.Align.END,
        css_classes=["osd", "circular"],
    )
    browse.update_property([Gtk.AccessibleProperty.LABEL], ["Explore The Fjord"])
    band.append(browse)
    card.add_overlay(band)
    return card, browse, title, caption


class Studio(Settings, Flights, Exports, Jobs, Adw.ApplicationWindow):
    def __init__(self, app, options):
        super().__init__(
            application=app,
            title="Murmuration Studio",
            default_width=908,
            default_height=714,
            width_request=320,
            height_request=360,
        )
        self.options = options
        self.dialogs = self.get_dialogs()
        self.dialogs.connect("items-changed", watch_dialogs)
        self.process = None
        self.held = None
        self.progress = None
        self.picking = None
        self.closing = False
        self.cancelled = False
        self.diagnostics = b""
        self.add_css_class("studio")
        title = Adw.WindowTitle(title=self.get_title())
        header = Adw.HeaderBar(title_widget=title)
        shortcuts = Gtk.Button(
            icon_name="input-keyboard-symbolic",
            tooltip_text="Keyboard shortcuts (F1)",
            action_name="win.keys",
        )
        shortcuts.update_property([Gtk.AccessibleProperty.LABEL], ["Keyboard shortcuts"])
        files = Gio.Menu()
        files.append("Explore The Fjord…", "win.explore")
        files.append("Filter spectacles…", "win.spectacles")
        files.append("Open scene…", "win.open")
        files.append("Save scene…", "win.share")
        help_menu = Gio.Menu()
        help_menu.append("Comfort defaults…", "win.comfort")
        help_menu.append("Keyboard shortcuts", "win.keys")
        files.append_section(None, help_menu)
        header.pack_start(Gtk.MenuButton(label="Scene", menu_model=files))
        header.pack_end(shortcuts)
        left = column(24)
        self.poster, self.browse, self.poster_title, self.poster_caption = landscape()
        left.append(self.poster)
        self.light = combo("Light", LIGHT)
        self.inlet = Adw.EntryRow(title="Opening in world seconds", text="383600")
        self.moment = self.location = None
        self.calendar = Adw.ActionRow(title="Date and place", activatable=True)
        self.calendar.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
        self.calendar.connect("activated", self.edit_calendar)
        self.season = combo("Season", list(SEASONS)[:-1])
        self.season.connect("notify::use-subtitle", self.describe_season)
        self.weather = combo("Weather", ("Persistent", *FRONTS))
        self.route = combo("Route", ROUTES)
        self.route.set_tooltip_text("Choose an opening route or let the flock find its way")
        self.seed = Adw.SpinRow.new_with_range(0, 2**32 - 1, 1)
        self.seed.set_title("Seed")
        self.seed.set_value(9801)
        self.away = TimeAway(
            self.weather,
            self.options.player,
            weak_callback(self.current_seed),
            changed=weak_callback(self.change_minute),
        )
        self.paused = Adw.SwitchRow(title="Start paused", subtitle="Press Space to begin")
        group(
            left,
            "Inlet",
            self.light,
            self.inlet,
            self.calendar,
            self.season,
            self.weather,
            self.away,
            self.route,
            self.seed,
        )

        right = column(24)
        self.exclude = frozenset()
        self.soft_light = False
        self.spectacles = combo("Spectacles", SPECTACLES)
        self.spectacles.connect("notify::use-subtitle", self.describe_spectacles)
        self.gallery_origin = None
        self.switching_pace = False
        self.scene_mark = None
        self.illustrate(None)
        self.filter_button = Gtk.Button(
            label="Filter…",
            action_name="win.spectacles",
            valign=Gtk.Align.CENTER,
            tooltip_text="Choose which spectacles can appear (Ctrl+K)",
        )
        self.spectacles.add_suffix(self.filter_button)
        self.flock = combo("Live flock", [f"{n:,} birds" if n else "Off" for n in FLOCKS], 1)
        self.pace = combo("Motion", ["Standard", "Gentle"])
        self.speed = 100
        self.pace.connect("notify::use-subtitle", self.describe_speed)
        self.speed_button = Gtk.Button(
            label="Speed…", valign=Gtk.Align.CENTER, tooltip_text="Set flight speed"
        )
        self.speed_button.update_property([Gtk.AccessibleProperty.LABEL], ["Flight speed"])
        self.speed_button.connect("clicked", self.edit_speed)
        self.pace.add_suffix(self.speed_button)
        group(right, "Flight", self.spectacles, self.flock, self.pace)
        self.display_mode = combo("Display", DISPLAYS)
        self.picture_size = PICTURE_SIZES[0]
        self.show_on = ()
        self.measurements = ()
        self.screens = Gtk.Button(
            label="Screens…",
            valign=Gtk.Align.CENTER,
            tooltip_text="Choose which screens show the flight",
        )
        self.screens.connect("clicked", self.edit_screens)
        self.display_mode.add_suffix(self.screens)
        self.display_mode.connect("notify::selected", self.describe_screens)
        self.display_mode.connect("notify::use-subtitle", self.describe_screens)
        self.describe_screens()
        self.quality = combo("Quality", ["Automatic", "Balanced", "Eco"])
        self.framing = None
        self.camera = Adw.ActionRow(title="Fixed camera")
        self.fixed = Gtk.Switch(valign=Gtk.Align.CENTER)
        self.fixed.connect("notify::active", self.describe_camera)
        self.camera.add_suffix(self.fixed)
        self.camera.set_activatable_widget(self.fixed)
        self.frame_button = Gtk.Button(
            label="Frame…",
            action_name="win.frame",
            valign=Gtk.Align.CENTER,
            tooltip_text="Frame a fixed view (Ctrl+F)",
        )
        self.camera.add_suffix(self.frame_button)
        self.dim = Adw.SwitchRow(title="Dim light")
        self.highlights = 100
        self.limiter = Gtk.Button(
            label="Limit…",
            valign=Gtk.Align.CENTER,
            tooltip_text="Limit highlights and soften light changes",
        )
        self.limiter.update_property(
            [Gtk.AccessibleProperty.LABEL], ["Limit highlights and soften light changes"]
        )
        self.limiter.connect("clicked", self.edit_highlights)
        self.dim.add_suffix(self.limiter)
        self.mix = ORIGINAL_MIX
        self.audio = Adw.SwitchRow(title="Sound", subtitle="Water, wind and wings")
        self.mixer = Gtk.Button(
            label="Mix…", valign=Gtk.Align.CENTER, tooltip_text="Adjust environmental sound"
        )
        self.mixer.connect("clicked", self.edit_mix)
        self.audio.add_suffix(self.mixer)
        buttons = Gtk.SizeGroup(mode=Gtk.SizeGroupMode.HORIZONTAL)
        buttons.add_widget(self.frame_button)
        buttons.add_widget(self.limiter)
        buttons.add_widget(self.mixer)
        group(
            right,
            "Playback",
            self.display_mode,
            self.quality,
            self.camera,
            self.dim,
            self.audio,
            self.paused,
        )
        self.light.connect("notify::selected", self.change_light)
        for control in (self.season, self.weather, self.quality, self.spectacles):
            control.connect("notify::selected", self.describe)
        on_choice(self.pace, self.change_pace)
        on_choice(self.route, self.change_direction, self.leave_opening)
        on_choice(self.spectacles, self.change_direction, self.leave_opening)
        self.describe()
        for row in (self.light, self.season, self.weather, self.flock):
            on_choice(row, self.leave_opening)
        self.inlet.connect("changed", self.leave_opening)
        self.seed.connect("notify::value", self.leave_opening)

        columns = Gtk.Box(spacing=24, homogeneous=True, margin_top=12, margin_bottom=16)
        columns.add_css_class("directions")
        columns.append(left)
        columns.append(right)
        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        scroll.set_child(inset(columns))
        scroll.get_child().set_vscroll_policy(Gtk.ScrollablePolicy.NATURAL)

        footer = Gtk.Box(spacing=12, css_classes=["footer"])
        save = Gtk.Button(
            label="Save still…", action_name="win.save", tooltip_text="Save still (Ctrl+S)"
        )
        footer.append(save)
        record = Gtk.Button(
            label="Record clip…", action_name="win.record", tooltip_text="Record clip (Ctrl+R)"
        )
        footer.append(record)
        hint = Gtk.Label(label="Esc returns to Studio", css_classes=["dim-label"])
        spacer = Gtk.Box(hexpand=True)
        footer.append(spacer)
        footer.append(hint)
        choices = (0, 1, 5, 10, 20, 30, 60)
        durations = Gio.Menu()
        for minutes in choices:
            label = (
                "No timer" if not minutes else f"{minutes} minute" + ("s" if minutes > 1 else "")
            )
            item = Gio.MenuItem.new(label, None)
            item.set_action_and_target_value("win.timer", GLib.Variant.new_int32(minutes))
            durations.append_item(item)
        menu = Gio.Menu()
        menu.append_submenu("Set a timer", durations)
        menu.append("Watch from…", "win.watch-from")
        preview = Gio.Menu()
        preview.append("Play for 15 seconds", "win.idle")
        preview.append("Stop on mouse movement", "win.motion-wake")
        menu.append_section("Idle preview", preview)
        self.motion_wake = Gio.SimpleAction.new_stateful(
            "motion-wake", None, GLib.Variant.new_boolean(True)
        )
        self.add_action(self.motion_wake)
        self.timer = Gio.SimpleAction.new_stateful(
            "timer", GLib.VariantType.new("i"), GLib.Variant.new_int32(0)
        )
        play = Adw.ButtonContent(icon_name="media-playback-start-symbolic", label="Watch")
        watch = Adw.SplitButton(
            child=play,
            menu_model=menu,
            direction=Gtk.ArrowType.UP,
            dropdown_tooltip="Choose a start time, set a timer or preview idle playback",
            action_name="win.watch",
            css_classes=["suggested-action", "watch"],
            tooltip_text=(
                "Watch (Ctrl+Enter) · F12 keeps a still. "
                "Pause first to keep the scene time when available."
            ),
        )
        watch.get_popover().set_halign(Gtk.Align.END)

        def set_timer(action, state):
            minutes = state.get_int32()
            if minutes in choices and not self.busy() and not self.get_visible_dialog():
                action.set_state(state)
                play.set_label(f"Watch {minutes} min" if minutes else "Watch")

        self.timer.connect("change-state", set_timer)
        self.add_action(self.timer)
        footer.append(watch)
        compact = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 740sp"))
        small = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 480sp"))
        small.add_setter(title, "title", "Studio")
        small.add_setter(shortcuts, "visible", False)
        small.add_setter(self.season, "use-subtitle", True)
        small.add_setter(self.route, "use-subtitle", True)
        small.add_setter(self.spectacles, "use-subtitle", True)
        small.add_setter(self.pace, "use-subtitle", True)
        small.add_setter(self.display_mode, "use-subtitle", True)
        for button, label, icon in [
            (save, "Save still", "camera-photo-symbolic"),
            (record, "Record clip", "camera-video-symbolic"),
            (self.filter_button, "Filter spectacles", "view-list-symbolic"),
            (self.screens, "Choose screens", "video-joined-displays-symbolic"),
        ]:
            button.update_property([Gtk.AccessibleProperty.LABEL], [label])
            small.add_setter(button, "child", Gtk.Image(icon_name=icon))
        for breakpoint in (compact, small):
            breakpoint.add_setter(columns, "orientation", Gtk.Orientation.VERTICAL)
            breakpoint.add_setter(columns, "homogeneous", False)
            breakpoint.add_setter(hint, "visible", False)
            self.add_breakpoint(breakpoint)
        toolbar = Adw.ToolbarView(top_bar_style=Adw.ToolbarStyle.FLAT)
        toolbar.add_top_bar(header)
        toolbar.add_bottom_bar(inset(footer))
        self.overlay = Adw.ToastOverlay(child=scroll)
        toolbar.set_content(self.overlay)
        self.set_content(toolbar)
        self.drop = Gtk.DropTarget.new(Gdk.FileList, Gdk.DragAction.COPY)
        self.drop.connect("drop", self.drop_scene)
        self.add_controller(self.drop)
        spectacle_shortcut(self)
        self.add_action_key("explore", "<Control>e", self.explore)
        self.add_action_key("spectacles", "<Control>k", self.edit_spectacles)
        self.add_action_key("watch", "<Control>Return", self.watch)
        self.add_action_key("watch-from", "<Control>t", self.watch_from)
        self.add_action_key("idle", "<Control>i", lambda: self.watch(idle=True))
        self.add_action_key("save", "<Control>s", self.save)
        self.add_action_key("record", "<Control>r", self.record)
        self.add_action_key("frame", "<Control>f", self.frame)
        self.add_action_key("open", "<Control>o", self.open_scene)
        self.add_action_key("share", "<Control><Shift>s", self.save_scene)
        self.add_action_key("comfort", "<Control>comma", self.edit_comfort)
        self.add_action_key("keys", "F1", self.shortcuts)
        self.add_action_key("close", "<Control>q", self.close)
        self.connect("close-request", self.on_close)
        self.connect("unrealize", weak_callback(self.release_shot))
        self.restore_comfort()
        watch.grab_focus()

    def on_close(self, *_):
        dialog = self.get_visible_dialog()
        if self.process is not None or (
            isinstance(dialog, ReviewDialog) and not dialog.get_can_close()
        ):
            return True
        self.closing = True
        self.release_shot()
        if self.picking:
            self.picking.cancel()
            self.picking = None
        return False

    def add_action_key(self, name, key, callback):
        action = Gio.SimpleAction.new(name, None)

        def activate(*_):
            if self.busy():
                return
            dialog = self.get_visible_dialog()
            if isinstance(dialog, WatchFromDialog) and name in ("save", "record"):
                # The window can still own focus while the sheet opens.
                kind = "still" if name == "save" else "clip"
                dialog.activate_action("moment." + kind, None)
            elif not dialog:
                try:
                    callback()
                except ValueError as error:
                    self.message("Check the scene", str(error))

        action.connect("activate", activate)
        self.add_action(action)
        self.get_application().set_accels_for_action("win." + name, [key])

    def shortcuts(self):
        ShortcutDialog(self.exclude).present(self)

    def message(self, title, body):
        dialog = Adw.AlertDialog(heading=title, body=body)
        dialog.add_response("close", "Close")
        dialog.present(self)
