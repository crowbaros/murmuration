"""A local collection of illustrated openings. Choosing one never starts playback."""

import gi

gi.require_version("Adw", "1")
gi.require_version("Gtk", "4.0")
gi.require_version("Graphene", "1.0")
from gi.repository import Adw, Gdk, Graphene, Gtk
from openings import SCENES

STYLE = b"""
.scene-cover { border-radius: 10px; }
.scene-choice { padding: 6px; min-width: 172px; border-radius: 14px; }
.scene-choice .heading { margin-top: 4px; }
.scene-choice:hover { background-color: alpha(currentColor, 0.08); }
.scene-choice:active { background-color: alpha(currentColor, 0.14); }
"""


class Cover(Gtk.Widget):
    """Size the artwork to a column without requesting the source bitmap's width."""

    def __init__(self, opening):
        super().__init__(
            accessible_role=Gtk.AccessibleRole.PRESENTATION,
            css_classes=["scene-cover"],
            overflow=Gtk.Overflow.HIDDEN,
        )
        self.texture = Gdk.Texture.new_from_filename(str(opening.picture))

    def do_get_request_mode(self):
        return Gtk.SizeRequestMode.HEIGHT_FOR_WIDTH

    def do_measure(self, direction, extent):
        if direction == Gtk.Orientation.HORIZONTAL:
            return 164, 212, -1, -1
        h = round((212 if extent < 0 else extent) * 9 / 16)
        return h, h, -1, -1

    def do_snapshot(self, snapshot):
        bounds = Graphene.Rect().init(0, 0, self.get_width(), self.get_height())
        snapshot.append_texture(self.texture, bounds)


class SceneDialog(Adw.Dialog):
    def __init__(self, select, current):
        super().__init__(title="Explore The Fjord", content_width=768)
        view = Adw.ToolbarView()
        view.add_top_bar(Adw.HeaderBar())
        scenes = Gtk.FlowBox(
            homogeneous=True,
            valign=Gtk.Align.START,
            min_children_per_line=1,
            max_children_per_line=3,
            selection_mode=Gtk.SelectionMode.NONE,
            column_spacing=6,
            row_spacing=12,
            margin_start=12,
            margin_end=12,
            margin_bottom=12,
        )
        self.choices = []

        def choose(_, child):
            select(SCENES[child.get_index()])
            self.close()

        scenes.connect("child-activated", choose)
        for opening in SCENES:
            button = Gtk.FlowBoxChild(
                accessible_role=Gtk.AccessibleRole.BUTTON, css_classes=["scene-choice"]
            )
            button.update_property(
                [Gtk.AccessibleProperty.LABEL, Gtk.AccessibleProperty.DESCRIPTION],
                [opening.title, opening.subject],
            )
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            box.append(Cover(opening))
            box.append(Gtk.Label(label=opening.title, xalign=0, css_classes=["heading"]))
            box.append(
                Gtk.Label(label=opening.subject, xalign=0, wrap=True, css_classes=["caption"])
            )
            button.set_child(box)
            scenes.append(button)
            self.choices.append(button)
        view.set_content(
            Gtk.ScrolledWindow(
                child=scenes,
                hscrollbar_policy=Gtk.PolicyType.NEVER,
                propagate_natural_height=True,
            )
        )
        self.set_child(view)
        self.set_focus(self.choices[SCENES.index(current) if current else 0])
