"""Keyboard reference for Studio and the native player."""

import gi

gi.require_version("Adw", "1")
gi.require_version("Gtk", "4.0")
from gallery import Cover
from gi.repository import Adw, Gdk, Gtk
from openings import FIGURES

STUDIO = (
    (
        "Direct a flight",
        (
            ("Ctrl+E", "Explore The Fjord"),
            ("Ctrl+PgDn", "Switch gallery tabs"),
            ("C", "Change camera in the gallery"),
            ("Ctrl+K", "Filter spectacles"),
            ("Ctrl+F", "Frame a fixed view"),
            ("Ctrl+Enter", "Watch"),
            ("Ctrl+T", "Watch from a time"),
            ("Ctrl+G", "Find a spectacle in a time editor"),
            ("Shift + ↑ / ↓", "Move half a frame in a time field"),
            ("Ctrl+I", "Preview idle playback"),
        ),
    ),
    (
        "Pictures and scenes",
        (
            ("Ctrl+S", "Save still"),
            ("Ctrl+R", "Record clip"),
            ("Ctrl+M", "Mix sound for one recording"),
            ("Ctrl+P", "Preview the still or first frame"),
            ("Ctrl+Shift+P", "Preview the moment in a clip"),
            ("Ctrl+Shift+R", "Play a clip before saving"),
            ("Ctrl+O", "Open scene"),
            ("Ctrl+Shift+S", "Save scene"),
        ),
    ),
    (
        "Picture preview",
        (
            ("1 / 0", "Inspect detail or fit"),
            ("Arrows", "Move around the picture"),
            ("Shift + arrows", "Take larger steps"),
        ),
    ),
    (
        "Clip preview",
        (
            ("Space", "Pause or resume with the film focused"),
            ("Enter", "Save As with the film focused"),
            ("P", "Pause at the chosen moment"),
            ("M", "Mute or unmute clip sound"),
            ("Ctrl+P", "Render the paused frame as a still"),
            ("Ctrl+Shift+P", "Render it from the other camera"),
            ("Comma (,)", "Previous frame while paused"),
            ("Period (.)", "Next frame while paused"),
        ),
    ),
    (
        "Studio",
        (
            ("Ctrl+,", "Comfort defaults"),
            ("F1", "Keyboard shortcuts"),
            ("Ctrl+Q", "Quit Studio"),
        ),
    ),
)
FLIGHT = (
    (
        "While watching",
        (
            ("Space", "Pause or resume"),
            ("Comma (,)", "Previous frame while paused"),
            ("Period (.)", "Next frame while paused"),
            ("< / >", "Step by half a frame while paused"),
            ("Backspace", "First available frame while paused"),
            ("End", "Latest frame while paused"),
            ("← / →", "Seek 30 seconds"),
            ("↓ / ↑", "Slow down or speed up"),
            ("F", "Fullscreen in one window"),
            ("Esc", "Return to Studio"),
        ),
    ),
    (
        "Keep a picture",
        (
            ("F12", "Keep a still or a paused moment"),
            ("PgUp / PgDn", "Zoom while paused"),
            ("Shift + arrows", "Move the zoomed view"),
            ("Home", "Reset the paused view"),
        ),
    ),
    (
        "Picture and sound",
        (
            ("C", "Fixed camera"),
            ("M", "Gentle motion"),
            ("D", "Dim light"),
            ("N", "Toggle spectacles"),
            ("F2", "Mute or resume sound"),
            ("− / +", "Softer or louder"),
        ),
    ),
)
# The native schedule comes from the Fjord pack. Keep labels and thumbnails
# tied to the cue name, independent of the order of the illustrated openings.
FIGURE_KEYS = {
    "great": "G",
    "eclipse": "E",
    "passage": "P",
    "plume": "V",
    "still": "T",
    "inversion": "I",
    "leviathan": "K",
    "awakening": "O",
    "last": "B",
}
SHOTS = (
    (
        "The Witness",
        (
            ("W", "Meet the Witness"),
            ("A", "Fly alongside"),
            ("R", "Perch"),
            ("L", "Land"),
            ("Z", "Approach the lookout"),
            ("Q", "Study the profile"),
            ("4", "Both eyes", "awakening"),
            ("5", "Catchlight", "awakening"),
            ("6", "The Answer", "awakening"),
        ),
    ),
    (
        "Across the inlet",
        (
            ("1", "Blue hour", "great"),
            ("2", "The Gathering"),
            ("3", "The Hanging River"),
            ("J", "The cove"),
            ("S", "The treeline"),
            ("X", "Crosswind"),
            ("Y", "The Narrows"),
            ("U", "The Divide"),
            ("0", "Return to the world clock"),
        ),
    ),
)


class Page(Gtk.Grid):
    def __init__(self):
        super().__init__(
            column_spacing=12,
            row_spacing=5,
            margin_start=18,
            margin_end=18,
            margin_top=12,
            margin_bottom=12,
            valign=Gtk.Align.START,
        )
        self.row = 0

    def heading(self, title):
        label = Gtk.Label(label=title, xalign=0, wrap=True, css_classes=["heading"])
        label.set_margin_top(10 if self.row else 0)
        self.attach(label, 0, self.row, 3, 1)
        self.row += 1

    def note(self, text):
        self.attach(
            Gtk.Label(label=text, xalign=0, wrap=True, css_classes=["caption"]), 0, self.row, 3, 1
        )
        self.row += 1

    def shortcut(self, key, title, skipped=False, picture=None):
        if picture:
            self.attach(Cover(picture, width=64), 0, self.row, 1, 1)
        if skipped:
            title += " · skipped"
        name = Gtk.Label(label=title, xalign=0, wrap=True, hexpand=True)
        keycap = Gtk.Label(label=key, xalign=1, css_classes=["heading"])
        self.attach(name, int(bool(picture)), self.row, 1 if picture else 2, 1)
        self.attach(keycap, 2, self.row, 1, 1)
        self.row += 1

    def sections(self, groups, exclude=()):
        for title, rows in groups:
            self.heading(title)
            for key, name, *filter_by in rows:
                self.shortcut(key, name, filter_by and filter_by[0] in exclude)


class ShortcutDialog(Adw.Dialog):
    def __init__(self, exclude):
        super().__init__(title="Keyboard shortcuts", content_width=444, content_height=628)
        toolbar = Adw.ToolbarView()
        toolbar.add_top_bar(Adw.HeaderBar())
        self.pages = Gtk.Stack()
        self.tabs = Gtk.StackSwitcher(
            stack=self.pages,
            margin_start=18,
            margin_end=18,
            margin_top=2,
            margin_bottom=8,
        )
        self.tabs.add_css_class("shortcut-tabs")
        toolbar.add_top_bar(self.tabs)
        toolbar.set_content(self.pages)
        self.set_child(toolbar)
        self.page("Studio").sections(STUDIO)
        self.page("Flight").sections(FLIGHT)
        cues = self.page("Cues")
        cues.set_row_spacing(7)
        cues.heading("Spectacles")
        cues.note(
            "Call these up while watching. Gentle and None hide spectacles. Your filter still applies."
        )
        for item in FIGURES:
            cues.shortcut(FIGURE_KEYS[item.name], item.title, item.name in exclude, item)
        cues.sections(SHOTS, exclude)
        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        dialog = self.weak_ref()
        keys.connect("key-pressed", lambda *args: dialog().navigate(*args))
        self.add_controller(keys)
        self.set_focus(self.pages.get_visible_child())

    def page(self, name):
        content = Page()
        scroller = Gtk.ScrolledWindow(child=content, hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.pages.add_titled(scroller, name, name)
        return content

    def navigate(self, _, key, code, state):
        if state & Gtk.accelerator_get_default_mod_mask():
            return False
        if key in (Gdk.KEY_Left, Gdk.KEY_Right):
            pages = self.pages.get_pages()
            step = 1 if key == Gdk.KEY_Right else -1
            if self.tabs.get_direction() == Gtk.TextDirection.RTL:
                step = -step
            count = pages.get_n_items()
            current = next(i for i in range(count) if pages.is_selected(i))
            pages.select_item((current + step) % count, True)
            self.pages.get_visible_child().grab_focus()
            return True
        adjustment = self.pages.get_visible_child().get_vadjustment()
        value, page = adjustment.get_value(), adjustment.get_page_increment()
        targets = {
            Gdk.KEY_Up: value - adjustment.get_step_increment(),
            Gdk.KEY_Down: value + adjustment.get_step_increment(),
            Gdk.KEY_Page_Up: value - page,
            Gdk.KEY_Page_Down: value + page,
            Gdk.KEY_Home: adjustment.get_lower(),
            Gdk.KEY_End: adjustment.get_upper(),
        }
        if key not in targets:
            return False
        adjustment.set_value(targets[key])
        return True
