"""Choose lit screens locally. The Wayland compositor owns their arrangement."""

import gi

gi.require_version("Adw", "1")
gi.require_version("Gtk", "4.0")
gi.require_version("Graphene", "1.0")
gi.require_version("Gsk", "4.0")
from display_layout import Box, Screen, arrange, bounds, with_sizes
from gi.repository import Adw, Gdk, Gio, GLib, Graphene, Gsk, Gtk
from openings import SCENES
from scene import selectable
from viewfinder import colour


def connected(monitors):
    screens = []
    for monitor in monitors:
        if monitor.is_valid():
            area = monitor.get_geometry()
            if area.width > 0 and area.height > 0:
                box = Box(area.x, area.y, area.width, area.height)
                screens.append(Screen(monitor.get_connector(), box, monitor.get_scale()))
    return sorted(screens, key=lambda screen: screen.area)


class Diagram(Gtk.Widget):
    """A clickable example. The rows below provide keyboard and accessible controls."""

    def __init__(self, mirror, toggle):
        super().__init__(hexpand=True, accessible_role=Gtk.AccessibleRole.PRESENTATION)
        self.texture = Gdk.Texture.new_from_filename(str(SCENES[0].picture))
        self.mirror = mirror
        self.toggle = toggle
        self.screens = []
        self.active = []
        self.black = colour("black")
        self.white = colour("white")
        self.ink = colour("rgba(6, 16, 24, 0.88)")
        self.line = colour("rgba(190, 206, 218, 0.58)")
        click = Gtk.GestureClick(button=1)
        click.connect("released", self.press)
        self.add_controller(click)

    def do_get_request_mode(self):
        return Gtk.SizeRequestMode.HEIGHT_FOR_WIDTH

    def do_measure(self, orientation, size):
        if orientation == Gtk.Orientation.HORIZONTAL:
            return 0, 460, -1, -1
        if not self.screens:
            return 0, 0, -1, -1
        desk = bounds([s.area for s in self.screens])
        height = min(200, max(72, round((size if size > 0 else 460) * desk.height / desk.width)))
        return height, height, -1, -1

    def layout(self):
        return arrange(
            self.screens,
            self.active,
            self.mirror,
            self.get_width(),
            self.get_height(),
            (self.texture.get_width(), self.texture.get_height()),
        )

    def press(self, _, count, x, y):
        if count == 1:
            for i, tile in reversed(list(enumerate(self.layout()))):
                if tile.screen.contains(x, y):
                    self.toggle(i)
                    return

    def do_snapshot(self, snapshot):
        def rect(area):
            return Graphene.Rect().init(*area)

        def fill(area, radius, color):
            clip = Gsk.RoundedRect()
            clip.init_from_rect(rect(area), radius)
            snapshot.push_rounded_clip(clip)
            snapshot.append_color(color, rect(area))
            snapshot.pop()

        for i, (panel, film, sample) in enumerate(self.layout()):
            x, y, w, h = panel
            if min(w, h) < 6:
                continue
            fill(Box(x + 1, y + 1, w - 2, h - 2), 6, self.line)
            inside = rect(Box(x + 2, y + 2, w - 4, h - 4))
            clip = Gsk.RoundedRect()
            clip.init_from_rect(inside, 5)
            snapshot.push_rounded_clip(clip)
            snapshot.append_color(self.black, inside)
            if film:
                snapshot.push_clip(rect(film))
                snapshot.append_texture(self.texture, rect(sample))
                snapshot.pop()
            label = self.create_pango_layout("")
            label.set_markup(f"<b>{i + 1}</b>", -1)
            width, height = label.get_pixel_size()
            d = max(width, height) + 10
            if min(w, h) > d + 8:
                x += min(10, (w - d) / 2)
                y += min(10, (h - d) / 2)
                fill(Box(x, y, d, d), d / 2, self.ink)
                snapshot.save()
                snapshot.translate(
                    Graphene.Point().init(round(x + (d - width) / 2), round(y + (d - height) / 2))
                )
                snapshot.append_layout(label, self.white)
                snapshot.restore()
            snapshot.pop()


class ScreenDialog(Adw.Dialog):
    def __init__(self, monitors, mode, show_on, player, select):
        super().__init__(title="Screens", content_width=512)
        self.monitors = monitors
        self.player = player
        self.query = self.deadline = None
        self.watchers = []
        self.checks = []
        self.names = ()
        self.pending = None
        # None follows every screen, including new ones. An empty set is a
        # temporary choice in the dialog and must never start a flight.
        self.picked = set(show_on) if show_on else None
        toolbar = Adw.ToolbarView()
        header = Adw.HeaderBar(show_start_title_buttons=False, show_end_title_buttons=False)
        self.cancel = Gtk.Button(label="Cancel")
        self.cancel.connect("clicked", lambda *_: self.close())
        self.apply = Gtk.Button(label="Apply", css_classes=["suggested-action"])

        def commit(*_):
            if self.apply.get_sensitive():
                select(tuple(sorted(self.picked)) if self.picked else ())
                self.close()

        self.apply.connect("clicked", commit)
        header.pack_start(self.cancel)
        header.pack_end(self.apply)
        toolbar.add_top_bar(header)
        body = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=12,
            margin_start=18,
            margin_end=18,
            margin_top=4,
            margin_bottom=2,
        )
        mirror = mode == "Mirror"
        explanation = (
            "Repeat the view on each screen." if mirror else "Join screens into one panorama."
        )
        body.append(Gtk.Label(label=explanation, wrap=True, xalign=0))
        self.diagram = Diagram(mirror, self.toggle)
        body.append(self.diagram)
        self.caption = Gtk.Label(label="Sample layout · Last light", css_classes=["caption"])
        body.append(self.caption)
        self.rows = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"])
        body.append(self.rows)
        bar = Gtk.Box(spacing=10, margin_start=18, margin_end=18, margin_top=10, margin_bottom=12)
        self.note = Gtk.Label(wrap=True, hexpand=True, xalign=0, css_classes=["caption"])
        bar.append(self.note)
        self.reset = Gtk.Button(
            label="Use all",
            valign=Gtk.Align.CENTER,
            tooltip_text="Include every screen, even newly connected ones",
        )
        self.reset.connect("clicked", self.reset_all)
        bar.append(self.reset)
        toolbar.add_bottom_bar(bar)
        toolbar.set_content(
            Gtk.ScrolledWindow(
                child=body, hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True
            )
        )
        self.set_child(toolbar)
        self.set_default_widget(self.apply)
        self.connect("map", self.listen)
        self.connect("unmap", self.detach)
        self.rebuild()

    def listen(self, *_):
        self.watchers.append((self.monitors, self.monitors.connect("items-changed", self.changed)))
        for monitor in self.monitors:
            for signal in ("notify::geometry", "notify::scale", "notify::connector"):
                self.watchers.append((monitor, monitor.connect(signal, self.changed)))
        if connected(self.monitors) != self.logical:
            self.rebuild()
        # GDK can report the integer buffer scale after a fractional display
        # rotates. Ask for the actual surface sizes without blocking the map.
        if self.named:
            flags = Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE
            try:
                self.query = Gio.Subprocess.new([self.player, "--list-screens"], flags)
            except GLib.Error:
                return
            self.deadline = GLib.timeout_add(2000, self.stop_query)
            self.query.communicate_async(None, None, self.received)

    def stop_query(self):
        if self.query:
            self.query.force_exit()
        self.query = self.deadline = None
        return GLib.SOURCE_REMOVE

    def received(self, query, result):
        try:
            _, stdout, _ = query.communicate_finish(result)
        except GLib.Error:
            stdout = None
        if query != self.query:
            return
        GLib.source_remove(self.deadline)
        self.query = self.deadline = None
        if stdout and query.get_successful() and stdout.get_size() <= 8192:
            self.diagram.screens = with_sizes(self.logical, stdout.get_data())
            self.describe()
            self.diagram.queue_draw()

    def changed(self, *_):
        if self.pending is None:
            self.pending = GLib.idle_add(self.rescan)

    def rescan(self):
        self.pending = None
        self.detach()
        if self.get_mapped():
            self.listen()
        return GLib.SOURCE_REMOVE

    def detach(self, *_):
        if self.deadline is not None:
            GLib.source_remove(self.deadline)
            self.stop_query()
        if self.pending is not None:
            GLib.source_remove(self.pending)
            self.pending = None
        for source, handler in self.watchers:
            source.disconnect(handler)
        self.watchers.clear()

    def rebuild(self):
        focused = next(
            (name for name, check in zip(self.names, self.checks, strict=True) if check.is_focus()),
            None,
        )
        self.logical = connected(self.monitors)
        self.diagram.screens = self.logical
        self.diagram.queue_resize()
        self.names = tuple(s.connector for s in self.logical)
        self.named = selectable(self.names)
        self.rows.set_visible(bool(self.names))
        self.diagram.set_visible(bool(self.names))
        self.caption.set_visible(bool(self.names))
        self.diagram.set_cursor_from_name("pointer" if self.named else "default")
        # Update the existing rows in place. Replacing a focused list
        # loses the keyboard cursor when a monitor moves or rotates.
        while len(self.checks) > len(self.names):
            self.checks.pop()
            self.rows.remove(self.rows.get_row_at_index(len(self.checks)))
        for i in range(len(self.checks), len(self.names)):
            row = Adw.ActionRow(title=f"Screen {i + 1}", subtitle_lines=1, use_markup=False)
            check = Gtk.CheckButton(valign=Gtk.Align.CENTER)
            check.connect("toggled", self.toggled, i)
            row.add_suffix(check)
            row.set_activatable_widget(check)
            self.rows.append(row)
            self.checks.append(check)
        for check in self.checks:
            check.set_sensitive(self.named)
        self.describe()
        self.update()
        index = self.names.index(focused) if focused in self.names else 0
        target = self.checks[index] if self.named else self.cancel
        if not self.get_mapped():
            self.set_focus(target)
        elif focused is not None:
            target.grab_focus()

    def describe(self):
        confirmed = all(s.reported for s in self.diagram.screens)
        self.caption.set_text(
            "Sample layout · Last light" if confirmed else "Approximate layout · Last light"
        )
        for i, screen in enumerate(self.diagram.screens):
            row = self.rows.get_row_at_index(i)
            if screen.reported:
                width, height = screen.reported
                detail = f"{width} × {height}"
            else:
                detail = "Portrait" if screen.area.height > screen.area.width else "Landscape"
            if self.named:
                detail += f" · {screen.connector}"
            row.set_subtitle(detail)
            self.checks[i].update_property(
                [Gtk.AccessibleProperty.LABEL], [f"{row.get_title()}, {detail}"]
            )

    def toggle(self, i):
        if self.named:
            check = self.checks[i]
            check.set_active(not check.get_active())

    def toggled(self, check, index):
        if not self.named or check.get_active() == (
            self.picked is None or self.names[index] in self.picked
        ):
            return
        if self.picked is None:
            self.picked = set(self.names)
        key = self.names[index]
        if check.get_active():
            self.picked.add(key)
            if self.picked == set(self.names):
                self.picked = None
        else:
            self.picked.discard(key)
        self.update()

    def reset_all(self, *_):
        self.picked = None
        self.update()

    def update(self):
        all_screens = self.picked is None
        self.reset.set_sensitive(not all_screens)
        active = [all_screens or name in self.picked for name in self.names]
        for check, lit in zip(self.checks, active, strict=True):
            if check.get_active() != lit:
                check.set_active(lit)
        self.diagram.active = active
        self.diagram.queue_draw()
        valid = False
        if not self.names:
            note = "Waiting for a connected screen."
        elif len(self.names) > 8:
            note = "The player supports up to eight screens."
        elif not self.named:
            note = "Wayland hasn’t named each screen. Use all screens together."
            valid = all_screens
        elif not any(active):
            note = "Choose at least one connected screen."
        elif self.picked and len(self.picked) > 8:
            note = "Choose up to eight screens or use all."
        else:
            valid = True
            if all_screens:
                note = "All screens show the flight, including new ones."
            elif self.picked - set(self.names):
                note = "A selected screen is disconnected."
            else:
                note = "Unchecked and new screens stay black."
        self.note.set_text(note)
        self.apply.set_sensitive(valid)
