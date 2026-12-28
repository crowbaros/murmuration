"""Pick an opening from a fresh weather history without reading a saved visit."""

import gi

gi.require_version("Adw", "1")
gi.require_version("Gtk", "4.0")
gi.require_version("Graphene", "1.0")
gi.require_version("Gsk", "4.0")
from forecast import duration, forecast, landmarks, shows_rain
from gi.repository import Adw, Gio, GLib, Graphene, Gsk, Gtk
from scene import MAX_AWAY
from widgets import integer_scale, weak_callback


class History(Gtk.Widget):
    """Show rain or cloud cover. A dashed line follows the water that lingers."""

    def __init__(self, scale):
        super().__init__(
            hexpand=True,
            height_request=122,
            accessible_role=Gtk.AccessibleRole.PRESENTATION,
        )
        self.set_cursor_from_name("crosshair")
        self.add_css_class("accent")
        self.scale = scale
        self.samples = ()
        self.show_rain = True
        drag = Gtk.GestureDrag(button=1)
        drag.connect("drag-begin", weak_callback(self.pick_time))
        drag.connect("drag-update", weak_callback(self.scrub))
        self.add_controller(drag)

    def point(self, fraction):
        if self.get_direction() == Gtk.TextDirection.RTL:
            fraction = 1 - fraction
        return 12 + (self.get_width() - 24) * fraction

    def pick_time(self, _, x, y):
        self.scale.grab_focus()
        a, b = self.point(0), self.point(1)
        if b != a:
            self.scale.set_value(round(MAX_AWAY * (x - a) / (b - a)))

    def scrub(self, drag, dx, dy):
        valid, x, y = drag.get_start_point()
        if valid:
            self.pick_time(drag, x + dx, y + dy)

    def do_snapshot(self, snapshot):
        if not self.samples or self.get_width() <= 24:
            return
        height = self.get_height() - 12
        ink = self.scale.get_color()
        rain = self.get_color()
        base = height + 6
        points = [self.point(m / MAX_AWAY) for m in range(MAX_AWAY + 1)]
        guide = Gsk.PathBuilder.new()
        for x in points[::180]:
            guide.move_to(x, 6)
            guide.line_to(x, base)
        for y in (6, 6 + height / 2, base):
            guide.move_to(points[0], y)
            guide.line_to(points[-1], y)
        snapshot.push_opacity(0.19)
        snapshot.append_stroke(guide.to_path(), Gsk.Stroke.new(1), ink)
        snapshot.pop()
        area = Gsk.PathBuilder.new()
        wet = Gsk.PathBuilder.new()
        area.move_to(points[0], base)
        for i, (x, sample) in enumerate(zip(points, self.samples, strict=True)):
            value = sample.rain if self.show_rain else sample.cover
            area.line_to(x, base - height * value)
            (wet.line_to if i else wet.move_to)(x, base - height * sample.wetness)
        area.line_to(points[-1], base)
        cloud = area.to_path()
        snapshot.append_stroke(cloud, Gsk.Stroke.new(1.7), rain)
        snapshot.push_opacity(0.30)
        snapshot.append_fill(cloud, Gsk.FillRule.WINDING, rain)
        snapshot.pop()
        dash = Gsk.Stroke.new(1.7)
        dash.set_dash([5, 4])
        snapshot.append_stroke(wet.to_path(), dash, ink)
        minute = round(self.scale.get_value())
        x = points[minute]
        snapshot.append_color(ink, Graphene.Rect().init(x - 1, 1, 2, base + 4))
        now = self.samples[minute]
        for value, colour in (
            (now.wetness, ink),
            (now.rain if self.show_rain else now.cover, rain),
        ):
            dot = Gsk.PathBuilder.new()
            dot.add_circle(Graphene.Point().init(x, base - height * value), 4.5)
            snapshot.append_fill(dot.to_path(), Gsk.FillRule.WINDING, colour)


class WeatherDialog(Adw.Dialog):
    def __init__(self, player, seed, minute, save):
        super().__init__(
            title="Time away", content_width=448, width_request=288, height_request=240
        )
        self.seed = seed
        self.query = self.deadline = None
        dialog = self.weak_ref()
        toolbar = Adw.ToolbarView()
        bar = Adw.HeaderBar(show_start_title_buttons=False, show_end_title_buttons=False)
        cancel = Gtk.Button(label="Cancel")
        cancel.connect("clicked", lambda *_: dialog().close())
        bar.pack_start(cancel)
        self.apply = Gtk.Button(label="Apply", css_classes=["suggested-action"])

        def accept(*_):
            current = dialog()
            save(round(current.scale.get_value()))
            current.close()

        self.apply.connect("clicked", accept)
        bar.pack_end(self.apply)
        toolbar.add_top_bar(bar)
        body = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=10,
            margin_top=8,
            margin_bottom=18,
            margin_start=18,
            margin_end=18,
        )
        top = Gtk.Box(spacing=8)
        self.value = Gtk.Label(xalign=0, hexpand=True, css_classes=["title-1", "numeric"])
        self.condition = Gtk.Label(xalign=1, wrap=True, css_classes=["heading"])
        top.append(self.value)
        top.append(self.condition)
        body.append(top)
        self.scale = integer_scale("Time away in minutes", maximum=MAX_AWAY, page=30)
        self.scale.set_value(minute)
        for hour in (0, 3, 6, 9, 12):
            self.scale.add_mark(hour * 60, Gtk.PositionType.BOTTOM, f"{hour} h")
        self.history = History(self.scale)
        self.history.set_tooltip_text("Choose a minute on the graph or use the arrow keys")
        body.append(self.history)
        body.append(self.scale)
        legend = Gtk.Box(spacing=8, homogeneous=True)
        self.rain = Gtk.Label(css_classes=["accent", "numeric"])
        self.wet = Gtk.Label(css_classes=["numeric"])
        self.wet.set_tooltip_text("Water remaining on the rocks after rain")
        legend.append(self.rain)
        legend.append(self.wet)
        body.append(legend)
        self.shortcuts = Gtk.Box(
            halign=Gtk.Align.CENTER, spacing=6, height_request=36, css_classes=["presets"]
        )
        body.append(self.shortcuts)
        self.note = Gtk.Label(
            label=f"Seed {seed} · Loading weather…",
            wrap=True,
            justify=Gtk.Justification.CENTER,
            css_classes=["caption", "dim-label"],
        )
        body.append(self.note)
        compact = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-height: 336sp"))
        compact.add_setter(body, "spacing", 4)
        compact.add_setter(body, "margin-top", 0)
        compact.add_setter(body, "margin-bottom", 8)
        compact.add_setter(self.history, "height-request", 86)
        self.add_breakpoint(compact)
        toolbar.set_content(
            Gtk.ScrolledWindow(
                child=body, hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True
            )
        )
        self.set_child(toolbar)
        self.set_focus(self.scale)
        self.set_default_widget(self.apply)
        self.scale.connect("value-changed", weak_callback(self.changed))
        self.changed()
        self.connect("closed", weak_callback(self.cancel_query))
        try:
            flags = Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE
            self.query = Gio.Subprocess.new([str(player), "--forecast", str(seed)], flags)
        except GLib.Error:
            self.unavailable()
        else:
            self.deadline = GLib.timeout_add(2000, weak_callback(self.expired))
            self.query.communicate_async(None, None, self.received)

    def cancel_query(self, *_):
        if self.deadline is not None:
            GLib.source_remove(self.deadline)
            self.deadline = None
        if self.query:
            self.query.force_exit()
            self.query = None

    def expired(self):
        self.deadline = None
        self.cancel_query()
        self.unavailable()
        return GLib.SOURCE_REMOVE

    def unavailable(self):
        self.note.set_text("Weather guide unavailable. You can still select a time.")
        self.history.set_visible(False)
        self.shortcuts.set_visible(False)
        self.rain.get_parent().set_visible(False)

    def received(self, query, result):
        try:
            _, stdout, _ = query.communicate_finish(result)
        except GLib.Error:
            stdout = None
        if query != self.query:
            return
        self.query = None
        self.cancel_query()
        if not stdout or not query.get_successful() or stdout.get_size() > 96 * 1024:
            return self.unavailable()
        try:
            self.history.samples = forecast(stdout.get_data(), self.seed)
        except (ValueError, RecursionError):
            return self.unavailable()
        self.history.show_rain = shows_rain(self.history.samples)
        self.rain.set_tooltip_text(
            "Strength of the rain" if self.history.show_rain else "Cloud cover during a dry spell"
        )
        self.note.set_text(f"Seed {self.seed} · Starts fresh each time")
        self.picks = {}
        for name, minute in landmarks(self.history.samples).items():
            button = Gtk.Button(label=name, tooltip_text=duration(minute))
            button.update_property([Gtk.AccessibleProperty.DESCRIPTION], [duration(minute)])
            button.connect("clicked", weak_callback(self.choose), minute)
            self.picks[name] = button
            self.shortcuts.append(button)
        self.changed()

    def choose(self, button, minute):
        self.scale.set_value(minute)
        self.scale.grab_focus()

    def changed(self, *_):
        minute = round(self.scale.get_value())
        text = duration(minute)
        self.value.set_text(text)
        if self.history.samples:
            now = self.history.samples[minute]
            self.condition.set_text(now.description)
            label = f"Rain {now.rain:.0%}" if self.history.show_rain else f"Cloud {now.cover:.0%}"
            self.rain.set_text(f"━  {label}")
            self.wet.set_text(f"┄  Wetness {now.wetness:.0%}")
            text += (
                f", {now.description}, rain {now.rain:.0%}, wet ground {now.wetness:.0%}, "
                f"cloud cover {now.cover:.0%}"
            )
            self.history.queue_draw()
        self.scale.update_property([Gtk.AccessibleProperty.VALUE_TEXT], [text])


class TimeAway(Adw.ActionRow):
    """An independent copy for the main window, scene chooser or capture editor."""

    def __init__(self, weather, player, seed, minute=None, changed=None):
        super().__init__(title="Time away", activatable=True)
        self.player = player
        self.seed = seed
        self.changed = changed
        self.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
        self.connect("activated", weak_callback(self.edit))
        self.set_minute(minute if minute is not None else 240)
        self.show_for(weather)
        weather.connect("notify::selected", weak_callback(self.show_for))

    def show_for(self, weather, *_):
        self.set_visible(weather.get_selected_item().get_string() == "Cycle")

    @property
    def selected(self):
        return self.minute if self.get_visible() else None

    def set_minute(self, minute):
        self.minute = minute
        self.set_subtitle(duration(minute))

    def save(self, minute):
        if minute != self.minute:
            self.set_minute(minute)
            if self.changed:
                self.changed()

    def edit(self, *_):
        WeatherDialog(self.player, self.seed(), self.minute, weak_callback(self.save)).present(self)
