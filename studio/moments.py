"""Choose a frame of an ordinary flight without directing the flock."""

import gi

gi.require_version("Adw", "1")
gi.require_version("Gtk", "4.0")
from gallery import Cover, scroll
from gi.repository import Adw, Gtk
from openings import FIGURES, SOFTER
from scene import command
from widgets import GuideDialog, weak_callback


class SpectacleTimes(GuideDialog):
    def __init__(self, scene, lead, argv, editor):
        title = "Find a spectacle"
        super().__init__(title=title, content_width=414, width_request=288, height_request=240)
        self.scene = scene
        self.lead = lead
        self.offset = editor.offset.weak_ref()
        self.placement = editor.placement.weak_ref() if hasattr(editor, "placement") else None
        self.fps = editor.placement.fps if self.placement else 30
        self.picks = []
        self.selected = None
        self.connect("closed", weak_callback(self.apply_time))
        camera = "Fixed" if scene.fixed else "Moving"
        header = Adw.WindowTitle(title=title, subtitle=f"{camera} camera · First 20 minutes")
        toolbar = Adw.ToolbarView()
        toolbar.add_top_bar(Adw.HeaderBar(title_widget=header))
        self.body = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=12,
            margin_top=6,
            margin_start=14,
            margin_end=14,
            margin_bottom=14,
        )
        self.note = Gtk.Label(
            label="Finding spectacles…",
            wrap=True,
            justify=Gtk.Justification.CENTER,
            margin_start=4,
            margin_end=4,
            css_classes=["caption", "dim-label"],
        )
        self.body.append(self.note)
        toolbar.set_content(scroll(self.body))
        self.set_child(toolbar)
        self.request(argv, 4096, timeout=5000)

    def unavailable(self):
        self.note.set_text("Spectacle times unavailable. You can still enter a time.")

    def show_guide(self, data):
        times = self.scene.spectacle_times(data)
        if not times:
            self.note.set_text("No spectacles in these 20 minutes with your settings.")
            return
        self.note.set_text("Choose a start time. The pictures are examples.")
        if self.lead:
            self.approach = Adw.SwitchRow(
                title="Include approach", subtitle=f"Start up to {self.lead:g} s earlier"
            )
            self.approach.connect("notify::active", weak_callback(self.set_times))
            options = Adw.PreferencesGroup()
            options.add(self.approach)
            self.body.prepend(options)
        figures = {item.name: item for item in FIGURES}
        rows = Adw.PreferencesGroup()
        for name, mark in times:
            item = figures[name]
            row = Adw.ActionRow(title=item.title, activatable=True)
            picture = SOFTER.get(name, item) if self.scene.soft_light else item
            cover = Cover(picture, width=64)
            cover.set_halign(Gtk.Align.CENTER)
            cover.set_valign(Gtk.Align.CENTER)
            row.add_prefix(cover)
            time = Gtk.Label(css_classes=["numeric", "heading", "accent"])
            row.add_suffix(time)
            row.connect("activated", weak_callback(self.choose), time, mark)
            rows.add(row)
            self.picks.append((row, time, mark))
        self.body.insert_child_after(rows, options if self.lead else None)
        self.set_times()
        self.set_content_height(-1)
        self.set_focus(self.picks[0][0])

    def set_times(self, *_):
        earlier = self.lead and self.approach.get_active()
        for row, time, mark in self.picks:
            start = mark
            if earlier:
                if self.placement:
                    start = self.scene.clip_mark(mark, fps=self.fps).approach(self.lead)
                else:
                    start = self.scene.approach_time(mark, self.lead)
            time.set_text(start)
            row.update_property([Gtk.AccessibleProperty.LABEL], [f"{row.get_title()}, {start}"])

    def choose(self, row, time, mark):
        earlier = self.lead and self.approach.get_active()
        self.selected = time.get_text(), mark, earlier
        self.close()

    def apply_time(self, *_):
        if self.selected and (offset := self.offset()):
            start, mark, earlier = self.selected
            if self.placement and (point := self.placement()):
                point.target(self.scene.clip_mark(mark), "approach" if earlier else "start")
            else:
                offset.set_text(start)
            offset.grab_focus()
            offset.select_region(0, -1)


def offer_spectacles(editor, section, player, pack, settings):
    """Read the export's current camera and weather only when someone asks."""
    if settings()[0].spectacle_query() is None:
        return
    row = Adw.ActionRow(
        title="Find a spectacle…",
        activatable=True,
        tooltip_text="Find a spectacle in the first 20 minutes (Ctrl+G)",
    )
    row.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
    section.add(row)
    owner = editor.weak_ref()

    def open_guide(button):
        current = owner()
        root = button.get_root()
        if not root or root.get_visible_dialog() is not current or root.busy():
            return
        scene, lead = settings()
        if args := scene.spectacle_query():
            argv = command(str(player), pack, args)
            SpectacleTimes(scene, lead, argv, current).present(current)

    row.connect("activated", open_guide)
    editor.find_spectacle = row
    spectacle_shortcut(editor)


def spectacle_shortcut(owner):
    # Before a new sheet takes focus, Ctrl+G can arrive at the window
    # or the closing editor. Once focused, the modal sheet owns the key.
    def shortcut(widget, _):
        dialog = widget.get_root().get_visible_dialog()
        if row := getattr(dialog, "find_spectacle", None):
            row.emit("activated")
            return True
        return False

    keys = Gtk.ShortcutController(propagation_phase=Gtk.PropagationPhase.CAPTURE)
    keys.add_shortcut(
        Gtk.Shortcut.new(
            Gtk.ShortcutTrigger.parse_string("<Control>g"), Gtk.CallbackAction.new(shortcut)
        )
    )
    owner.add_controller(keys)
