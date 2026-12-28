"""A local collection of illustrated openings. Choosing one never starts playback."""

import gi

gi.require_version("Adw", "1")
gi.require_version("Gtk", "4.0")
gi.require_version("Graphene", "1.0")
from gi.repository import Adw, Gdk, Graphene, Gtk
from openings import FIGURES, SCENES, SEASONAL, WEATHER

STYLE = b"""
.scene-cover { border-radius: 10px; }
.scene-choice { padding: 6px; min-width: 172px; border-radius: 14px; }
.scene-choice .heading { margin-top: 4px; }
.scene-choice:hover { background-color: alpha(currentColor, 0.08); }
.scene-choice:active { background-color: alpha(currentColor, 0.14); }
"""


class Cover(Gtk.Widget):
    """Size the artwork to a column without requesting the source bitmap's width."""

    def __init__(self, opening, width=212):
        super().__init__(
            accessible_role=Gtk.AccessibleRole.PRESENTATION,
            css_classes=["scene-cover"],
            overflow=Gtk.Overflow.HIDDEN,
        )
        self.texture = Gdk.Texture.new_from_filename(str(opening.picture))
        self.natural_width = width

    def do_get_request_mode(self):
        return Gtk.SizeRequestMode.HEIGHT_FOR_WIDTH

    def do_measure(self, direction, extent):
        if direction == Gtk.Orientation.HORIZONTAL:
            return min(164, self.natural_width), self.natural_width, -1, -1
        # A centred thumbnail keeps its width. A row can offer it more
        # space while measuring a longer time label in another column.
        if extent < 0 or self.get_halign() != Gtk.Align.FILL:
            extent = self.natural_width
        h = round(extent * 9 / 16)
        return h, h, -1, -1

    def do_snapshot(self, snapshot):
        bounds = Graphene.Rect().init(0, 0, self.get_width(), self.get_height())
        snapshot.append_texture(self.texture, bounds)


def grid(index=0):
    collection = Gtk.FlowBox(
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

    def cursor(box, _):
        # Adw.Dialog focuses the chosen card when mapped. Give the flow
        # box the same cursor before the first arrow key moves it.
        # A tab switch can unmap the old page before its first tick.
        # Moving its cursor then would steal focus from the visible page.
        if not box.get_mapped():
            return False
        box.emit("move-cursor", Gtk.MovementStep.BUFFER_ENDS, -1, False, False)
        if index:
            step = -index if box.get_direction() == Gtk.TextDirection.RTL else index
            box.emit("move-cursor", Gtk.MovementStep.VISUAL_POSITIONS, step, False, False)
        return False

    collection.add_tick_callback(cursor)
    return collection


def scroll(child):
    return Gtk.ScrolledWindow(
        child=child,
        hscrollbar_policy=Gtk.PolicyType.NEVER,
        propagate_natural_height=True,
    )


class SceneDialog(Adw.Dialog):
    def __init__(self, select, current):
        super().__init__(title="Explore The Fjord", content_width=768)
        view = Adw.ToolbarView()
        self.pages = Gtk.Stack()
        tabs = Gtk.StackSwitcher(stack=self.pages, css_classes=["shortcut-tabs"])
        view.add_top_bar(Adw.HeaderBar(title_widget=tabs))
        self.cards = {}
        # Child signal handlers must not keep the dialog and all its
        # decoded pictures alive after the window releases it.
        dialog = self.weak_ref()

        def choose(_, child, openings):
            select(openings[child.get_index()])
            dialog().close()

        focus = 0
        for name, openings in (("Flights", SCENES), ("Seasons", SEASONAL), ("Weather", WEATHER)):
            index = openings.index(current) if current in openings else 0
            scenes = grid(index)
            scenes.connect("child-activated", choose, openings)
            self.cards[name] = self.populate(scenes, openings, current)
            self.pages.add_titled(scroll(scenes), name, name)
            if current in openings:
                self.pages.set_visible_child_name(name)
                focus = index
        view.set_content(self.pages)
        self.set_child(view)
        self.set_focus(self.choices[focus])
        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", lambda *args: dialog().navigate(*args))
        self.add_controller(keys)

    @property
    def choices(self):
        return self.cards[self.pages.get_visible_child_name()]

    def navigate(self, _, key, code, state):
        if state & Gtk.accelerator_get_default_mod_mask() != Gdk.ModifierType.CONTROL_MASK:
            return False
        if key not in (Gdk.KEY_Page_Up, Gdk.KEY_Page_Down):
            return False
        names = tuple(self.cards)
        page = names.index(self.pages.get_visible_child_name())
        step = 1 if key == Gdk.KEY_Page_Down else -1
        self.pages.set_visible_child_name(names[(page + step) % len(names)])
        return True

    @staticmethod
    def populate(scenes, openings, current):
        cards = []
        for opening in openings:
            button = Gtk.FlowBoxChild(
                accessible_role=Gtk.AccessibleRole.BUTTON, css_classes=["scene-choice"]
            )
            title = opening.title
            heading = Gtk.Box(spacing=4, css_classes=["heading"])
            heading.append(Gtk.Label(label=title, xalign=0, hexpand=True))
            if opening == current:
                title += ", current opening"
                heading.append(
                    Gtk.Image(icon_name="object-select-symbolic", css_classes=["accent"])
                )
            button.update_property(
                [Gtk.AccessibleProperty.LABEL, Gtk.AccessibleProperty.DESCRIPTION],
                [title, opening.subject],
            )
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            box.append(Cover(opening, width=176))
            box.append(heading)
            box.append(
                Gtk.Label(
                    label=opening.subject,
                    xalign=0,
                    wrap=True,
                    max_width_chars=24,
                    css_classes=["caption"],
                )
            )
            button.set_child(box)
            scenes.append(button)
            cards.append(button)
        return cards


class SpectacleDialog(Adw.Dialog):
    """Keep the selection private until Apply, including when closed with Esc."""

    def __init__(self, exclude, select):
        super().__init__(title="Spectacles", content_width=732)
        self.exclude = set(exclude)
        self.choices = []
        self.covers = []
        self.checks = []
        self.title = Adw.WindowTitle(title="Spectacles")
        dialog = self.weak_ref()
        header = Adw.HeaderBar(
            title_widget=self.title, show_start_title_buttons=False, show_end_title_buttons=False
        )
        self.cancel = Gtk.Button(label="Cancel")
        self.cancel.connect("clicked", lambda *_: dialog().close())
        self.apply = Gtk.Button(label="Apply", css_classes=["suggested-action"])

        def commit(*_):
            select(frozenset(dialog().exclude))
            dialog().close()

        self.apply.connect("clicked", commit)
        header.pack_start(self.cancel)
        header.pack_end(self.apply)
        view = Adw.ToolbarView()
        view.add_top_bar(header)
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        summary = Gtk.Box(spacing=12, margin_start=18, margin_end=18, margin_top=4)
        summary.append(
            Gtk.Label(
                label="Choose what can appear.",
                wrap=True,
                xalign=0,
                hexpand=True,
            )
        )
        bulk = Gtk.Box(css_classes=["linked"], valign=Gtk.Align.CENTER)
        self.all = Gtk.Button(label="All")
        self.none = Gtk.Button(label="None")
        self.all.connect("clicked", lambda *_: dialog().include_all(True))
        self.none.connect("clicked", lambda *_: dialog().include_all(False))
        bulk.append(self.all)
        bulk.append(self.none)
        summary.append(bulk)
        body.append(summary)
        figures = grid()
        figures.set_row_spacing(2)
        figures.connect("child-activated", lambda *args: dialog().toggle(*args))
        for item in FIGURES:
            button = Gtk.FlowBoxChild(
                accessible_role=Gtk.AccessibleRole.CHECKBOX,
                css_classes=["scene-choice"],
                tooltip_text=item.subject,
            )
            button.update_property(
                [Gtk.AccessibleProperty.LABEL, Gtk.AccessibleProperty.DESCRIPTION],
                [item.title, item.subject],
            )
            cover = Cover(item, width=176)
            # The entire card is one checkbox, with one keyboard stop.
            check = Gtk.CheckButton(
                label=item.title,
                focusable=False,
                can_focus=False,
                can_target=False,
                accessible_role=Gtk.AccessibleRole.PRESENTATION,
            )
            content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            content.append(cover)
            content.append(check)
            button.set_child(content)
            self.choices.append(button)
            self.covers.append(cover)
            self.checks.append(check)
            figures.append(button)
        body.append(figures)
        view.set_content(scroll(body))
        self.set_child(view)
        self.refresh()
        self.set_focus(self.choices[0])

    def toggle(self, _, child):
        self.exclude.symmetric_difference_update({FIGURES[child.get_index()].name})
        self.refresh()

    def include_all(self, included):
        self.exclude = set() if included else {item.name for item in FIGURES}
        self.refresh()

    def refresh(self):
        count = len(FIGURES) - len(self.exclude)
        self.title.set_subtitle(f"{count} of {len(FIGURES)} included")
        for item, button, check, cover in zip(FIGURES, self.choices, self.checks, self.covers):
            included = item.name not in self.exclude
            check.set_active(included)
            cover.set_opacity(1 if included else 0.42)
            state = Gtk.AccessibleTristate.TRUE if included else Gtk.AccessibleTristate.FALSE
            button.update_state([Gtk.AccessibleState.CHECKED], [state])
