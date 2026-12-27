"""Compose a fixed shot on a still of the full inlet."""

import gi

gi.require_version("Adw", "1")
gi.require_version("Gtk", "4.0")
gi.require_version("Graphene", "1.0")
from gi.repository import Adw, Gdk, Graphene, Gtk
from scene import Framing

WHOLE = Framing(100, 50, 50)


def colour(css):
    value = Gdk.RGBA()
    value.parse(css)
    return value


class Finder(Gtk.Widget):
    def __init__(self, picture, move):
        super().__init__(hexpand=True, accessible_role=Gtk.AccessibleRole.IMG)
        self.update_property([Gtk.AccessibleProperty.LABEL], ["Fixed view of The Fjord"])
        self.picture = picture
        self.move = move
        self.origin = None
        self.set_frame(WHOLE)
        self.shade = colour("rgba(0, 0, 0, 0.59)")
        self.white = colour("white")
        self.guide = colour("rgba(255, 255, 255, 0.52)")
        self.drag = Gtk.GestureDrag()
        self.drag.connect("drag-begin", self.begin)
        self.drag.connect("drag-update", self.update)
        self.drag.connect("drag-end", self.end)
        self.add_controller(self.drag)

    def do_get_request_mode(self):
        return Gtk.SizeRequestMode.HEIGHT_FOR_WIDTH

    def do_measure(self, orientation, for_size):
        if orientation == Gtk.Orientation.HORIZONTAL:
            return 0, 560, -1, -1
        height = round((560 if for_size < 0 else for_size) * 9 / 16)
        return height, height, -1, -1

    def set_frame(self, frame):
        self.frame = frame
        self.set_cursor_from_name("zoom-in" if frame.zoom == 100 else "move")
        self.queue_draw()

    def begin(self, _, x, y):
        px, py = x / self.get_width(), y / self.get_height()
        frame = self.frame
        left, top, w, h = frame.rectangle()
        if frame.zoom == 100 or not (left <= px <= left + w and top <= py <= top + h):
            if frame.zoom == 100:
                frame = Framing(150, 50, 50)
                _, _, w, h = frame.rectangle()
            frame = frame.at(px - w / 2, py - h / 2)
            self.move(frame)
        self.origin = frame
        self.queue_draw()

    def update(self, _, dx, dy):
        if self.origin:
            x, y, *_ = self.origin.rectangle()
            self.move(self.origin.at(x + dx / self.get_width(), y + dy / self.get_height()))

    def end(self, *_):
        self.origin = None
        self.queue_draw()

    def do_snapshot(self, snapshot):
        width, height = self.get_width(), self.get_height()
        snapshot.append_texture(self.picture, Graphene.Rect().init(0, 0, width, height))
        if self.frame.zoom == 100:
            return
        left, top, w, h = self.frame.rectangle()
        x, y = round(left * width), round(top * height)
        right, bottom = round((left + w) * width), round((top + h) * height)
        w, h = right - x, bottom - y

        def paint(fill, x, y, w, h):
            if w > 0 and h > 0:
                snapshot.append_color(fill, Graphene.Rect().init(x, y, w, h))

        paint(self.shade, 0, 0, width, y)
        paint(self.shade, 0, bottom, width, height - bottom)
        paint(self.shade, 0, y, x, h)
        paint(self.shade, right, y, width - right, h)
        for edge in (x, right - 2):
            paint(self.white, edge, y, 2, h)
        for edge in (y, bottom - 2):
            paint(self.white, x, edge, w, 2)
        if self.origin:
            for i in (1, 2):
                paint(self.guide, x + round(w * i / 3), y, 1, h)
                paint(self.guide, x, y + round(h * i / 3), w, 1)


class FrameDialog(Adw.Dialog):
    def __init__(self, picture, framing, caption, apply):
        super().__init__(title="Fixed camera", content_width=600)
        toolbar = Adw.ToolbarView()
        header = Adw.HeaderBar(show_start_title_buttons=False, show_end_title_buttons=False)
        self.cancel = Gtk.Button(label="Cancel")
        self.cancel.connect("clicked", lambda *_: self.close())
        header.pack_start(self.cancel)
        self.apply = Gtk.Button(label="Apply", css_classes=["suggested-action"])

        def keep(*_):
            frame = self.finder.frame
            apply(frame if frame.zoom > 100 else None)
            self.close()

        self.apply.connect("clicked", keep)
        header.pack_end(self.apply)
        toolbar.add_top_bar(header)
        content = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=10,
            margin_start=16,
            margin_end=16,
            margin_top=6,
            margin_bottom=16,
        )
        self.finder = Finder(picture, self.set_frame)
        content.append(self.finder)
        bar = Gtk.Box(spacing=8)
        self.caption = Gtk.Label(
            label=caption, xalign=0, hexpand=True, wrap=True, css_classes=["dim-label", "caption"]
        )
        bar.append(self.caption)
        self.reset = Gtk.Button(label="Reset", tooltip_text="Return to the whole view")
        self.reset.connect("clicked", lambda *_: self.set_frame(WHOLE))
        bar.append(self.reset)
        content.append(bar)
        controls = Gtk.Grid(column_spacing=8, row_spacing=4)
        self.scales = []
        self.values = []
        for row, label in enumerate(("Zoom", "Across", "Down")):
            lower = 0 if row else 100
            scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, lower, lower + 100, 1)
            scale.set_round_digits(0)
            scale.set_increments(1, 10)
            scale.set_hexpand(True)
            scale.update_property([Gtk.AccessibleProperty.LABEL], [label])
            value = Gtk.Label(width_chars=5, xalign=1, css_classes=["numeric"])
            controls.attach(Gtk.Label(label=label, xalign=0), 0, row, 1, 1)
            controls.attach(scale, 1, row, 1, 1)
            controls.attach(value, 2, row, 1, 1)
            self.scales.append(scale)
            self.values.append(value)
        for scale in self.scales:
            scale.connect("value-changed", self.changed)
        content.append(controls)
        self.hint = Gtk.Label(wrap=True, xalign=0, css_classes=["dim-label", "caption"])
        content.append(self.hint)
        scroll = Gtk.ScrolledWindow(
            child=content, hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True
        )
        toolbar.set_content(scroll)
        self.set_child(toolbar)
        self.set_default_widget(self.apply)
        self.set_frame(framing or WHOLE)

    def set_frame(self, frame):
        for scale, n in zip(self.scales, (frame.zoom, frame.left, frame.top), strict=True):
            scale.set_value(n)
        self.changed()

    def changed(self, *_):
        frame = Framing(*(round(s.get_value()) for s in self.scales))
        self.finder.set_frame(frame)
        zoomed = frame.zoom > 100
        for i, (scale, value) in enumerate(zip(self.scales, self.values, strict=True)):
            percent = f"{scale.get_value():.0f}%"
            scale.update_property([Gtk.AccessibleProperty.VALUE_TEXT], [percent])
            value.set_text(percent if not i or zoomed else "—")
            if i:
                scale.set_sensitive(zoomed)
        self.reset.set_sensitive(zoomed)
        self.hint.set_text(
            "Drag the frame or use the sliders to move it."
            if zoomed
            else "Click the picture or raise Zoom to move closer."
        )
