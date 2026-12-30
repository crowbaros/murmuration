"""Join a flight at a chosen time."""

from dataclasses import replace

import gi

gi.require_version("Adw", "1")
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Adw, Gdk, GLib, Gtk
from moments import offer_spectacles
from rows import choice, column, export_weather, group
from scene import capture_text
from snapshot import FlightTime, moment_menu
from widgets import weak_callback


class WatchFromDialog(Adw.Dialog):
    """Choose where to join a flight or save the time for another visit."""

    def __init__(self, scene, player, pack, time, start, share):
        super().__init__(
            title="Watch from", content_width=388, width_request=320, height_request=240
        )
        toolbar = Adw.ToolbarView()
        header = Adw.HeaderBar(
            title_widget=Adw.WindowTitle(title="Watch from", subtitle="Press Space to play")
        )
        self.scene = scene
        menu, self.shortcuts = moment_menu(self, self.capture_at_time, ("still", "clip"))
        self.capture = Gtk.MenuButton(
            icon_name="camera-photo-symbolic",
            menu_model=menu,
            tooltip_text="Save a still or record a clip at this time",
        )
        self.capture.update_property([Gtk.AccessibleProperty.LABEL], ["Capture at this time"])
        self.capture.get_popover().set_halign(Gtk.Align.START)
        header.pack_start(self.capture)
        toolbar.add_top_bar(header)
        controls = column(8)
        controls.add_css_class("capture-controls")
        controls.set_margin_start(14)
        controls.set_margin_end(14)
        controls.set_margin_top(4)
        controls.set_margin_bottom(4)
        self.offset = FlightTime(0, scene.rate)
        self.connect("closed", weak_callback(self.offset.finish))
        self.offset.set_text(time)
        self.front, self.away = export_weather(scene, player)
        if scene.weather == "Persistent":
            self.front.set_subtitle("This visit only")
            hint = "Choose weather for this visit without changing your saved weather"
            self.front.set_tooltip_text(hint)
            self.front.update_property([Gtk.AccessibleProperty.DESCRIPTION], [hint])
        section = group(controls, "", self.offset, self.front, self.away)
        toolbar.set_content(
            Gtk.ScrolledWindow(
                child=controls,
                hscrollbar_policy=Gtk.PolicyType.NEVER,
                propagate_natural_height=True,
            )
        )
        footer = column(8)
        footer.set_margin_top(6)
        footer.set_margin_start(14)
        footer.set_margin_end(14)
        footer.set_margin_bottom(10)
        self.hint = Gtk.Label(xalign=0, wrap=True, margin_start=6, margin_end=6)
        footer.append(self.hint)
        actions = Gtk.Box(spacing=10, homogeneous=True)
        dialog = self.weak_ref()
        self.save = Gtk.Button(
            label="Save scene…",
            tooltip_text="Keep this flight and time in a scene file (Ctrl+Shift+S)",
        )
        actions.append(self.save)
        self.begin = Gtk.Button(label="Open paused", css_classes=["suggested-action"])
        actions.append(self.begin)
        footer.append(actions)
        toolbar.add_bottom_bar(footer)
        self.set_child(toolbar)
        self.set_default_widget(self.begin)
        self.set_focus(self.offset)
        self.offset.select_region(0, -1)
        self.offset.connect("changed", weak_callback(self.check_time))
        self.check_time(self.offset)

        offer_spectacles(self, section, player, pack, lambda: (dialog().visit(), 6))

        def choose(button):
            current = dialog()
            offset = current.offset.seconds
            if offset is None:
                return
            visit = current.visit()
            if button == current.save:
                frames = current.offset.get_text().count(":") == 2
                share(replace(visit, mark=capture_text(offset, frames=frames)))
                return
            current.close()
            start(visit, offset)

        self.begin.connect("clicked", choose)
        self.save.connect("clicked", choose)
        keys = Gtk.EventControllerKey()
        keys.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", weak_callback(self.shortcut))
        self.add_controller(keys)

    def visit(self):
        return replace(self.scene, weather=choice(self.front), weather_minute=self.away.selected)

    def capture_at_time(self, action, _):
        window = self.get_root()
        if not window or window.get_visible_dialog() is not self or window.busy():
            return
        if self.offset.seconds is not None:
            window.save(action.get_name(), self.offset.get_text(), visit=self.visit())

    def shortcut(self, _, key, code, state):
        mods = state & Gtk.accelerator_get_default_mod_mask()
        if name := self.shortcuts.get((Gdk.keyval_to_lower(key), mods)):
            return self.activate_action(name, None)
        if mods != Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.SHIFT_MASK:
            return False
        if Gdk.keyval_to_lower(key) != Gdk.KEY_s:
            return False
        if self.save.get_sensitive():
            self.save.emit("clicked")
        return True

    def check_time(self, row):
        self.hint.set_text(row.validate())
        valid = row.seconds is not None
        self.begin.set_sensitive(valid)
        self.save.set_sensitive(valid)
        self.capture.set_sensitive(valid)
        self.hint.set_css_classes(["caption", "dim-label" if valid else "error"])

    def saved(self, kind, mark):
        # Keep both buttons reachable even in a short bottom sheet.
        notice = f"Saved scene at {mark}" if kind == "scene" and mark else f"Saved {kind}"
        self.hint.set_text(notice)
        self.announce(notice, Gtk.AccessibleAnnouncementPriority.MEDIUM)
        GLib.timeout_add(3000, weak_callback(self.restore_hint), notice)

    def restore_hint(self, notice):
        if self.hint.get_text() == notice:
            self.check_time(self.offset)
        return GLib.SOURCE_REMOVE
