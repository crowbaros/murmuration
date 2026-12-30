"""Dialogs that each change one group of settings. The window applies the result."""

import comfort
import gi

gi.require_version("Adw", "1")
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Adw, Gdk, GdkPixbuf, GLib, Gtk
from openings import LIGHT_SAMPLES, SOFTER
from rows import column, combo, group, inset
from scene import (
    FLIGHT_MIX,
    ORIGINAL_MIX,
    SHORE_MIX,
    calendar_text,
    calendar_time,
    coordinates,
    flight_speed,
    highlight_sample,
)
from widgets import integer_scale, weak_callback


class ComfortDialog(Adw.Dialog):
    """Show what a new window would start with before writing anything."""

    def __init__(self, choices, commit):
        super().__init__(title="Comfort", content_width=390)
        try:
            saved = comfort.load()
            can_forget = saved is not None
            note = (
                "New Studio windows already use these settings."
                if saved == choices
                else "Use these settings next time you open Studio."
            )
        except ValueError:
            saved = None
            can_forget = True
            note = "Studio couldn’t read your defaults. Replace or forget them."
        except OSError:
            saved = None
            can_forget = False
            note = "Studio couldn’t read your defaults. Check your configuration folder."
        dialog = self.weak_ref()
        header = Adw.HeaderBar(show_start_title_buttons=False, show_end_title_buttons=False)
        self.cancel = Gtk.Button(label="Close" if saved == choices else "Cancel")
        self.cancel.connect("clicked", lambda *_: dialog().close())
        header.pack_start(self.cancel)
        self.save = Gtk.Button(
            label="Save", css_classes=["suggested-action"], sensitive=saved != choices
        )

        def finish(_, value):
            dialog().close()
            commit(value)

        self.save.connect("clicked", finish, choices)
        header.pack_end(self.save)
        body = column(12)
        body.set_margin_top(8)
        body.set_margin_bottom(16)
        body.append(Gtk.Label(label=note, wrap=True, xalign=0))
        pace = "Gentle" if choices.gentle else "Standard"
        speed = flight_speed(choices.speed, choices.gentle)
        camera = "Fixed camera" if choices.fixed or choices.gentle else "Moving camera"
        events = "None" if choices.natural else "Occasional"
        if choices.gentle:
            events = "Off in Gentle"
        if choices.exclude:
            events += f" · {len(choices.exclude)} skipped"
        light = ["Dim" if choices.dim else "Normal", f"Highlights up to {choices.highlights}%"]
        if choices.soft_light:
            light.append("Softer changes")
        group(
            body,
            "",
            Adw.ActionRow(title="Motion", subtitle=f"{pace} · {speed}% · {camera}"),
            Adw.ActionRow(title="Spectacles", subtitle=events),
            Adw.ActionRow(title="Light", subtitle=" · ".join(light)),
        )
        self.forget = Gtk.Button(label="Forget saved defaults", visible=can_forget)
        self.forget.set_tooltip_text("Keep this window as it is and remove saved defaults")
        self.forget.connect("clicked", finish, None)
        body.append(self.forget)
        view = Adw.ToolbarView()
        view.add_top_bar(header)
        view.set_content(
            Gtk.ScrolledWindow(
                child=inset(body),
                hscrollbar_policy=Gtk.PolicyType.NEVER,
                propagate_natural_height=True,
            )
        )
        self.set_child(view)
        self.set_focus(self.cancel if saved == choices else self.save)


class SpeedDialog(Adw.AlertDialog):
    def __init__(self, speed, gentle):
        super().__init__(
            heading="Flight speed",
            body="Gentle caps speed at 48%." if gentle else "Slow the birds and the sky.",
        )
        self.gentle = gentle
        body = column(8)
        header = Gtk.Box(spacing=8)
        header.append(Gtk.Label(label="Speed limit", xalign=0, hexpand=True))
        self.value = Gtk.Label(css_classes=["numeric", "heading"])
        header.append(self.value)
        body.append(header)
        self.scale = integer_scale("Speed limit", 25)
        body.append(self.scale)
        presets = Gtk.Box(spacing=6, homogeneous=True, css_classes=["presets"])
        self.presets = {}
        dialog = self.weak_ref()
        for percent in (25, 50, 75, 100):
            button = Gtk.Button(label=f"{percent}%")
            button.connect("clicked", lambda _, value: dialog().scale.set_value(value), percent)
            presets.append(button)
            self.presets[percent] = button
        body.append(presets)
        self.example = Gtk.Label(wrap=True, xalign=0, margin_top=4)
        body.append(self.example)
        self.scale.set_value(speed)
        self.scale.connect("value-changed", weak_callback(self.update_speed))
        self.update_speed(self.scale)
        self.set_extra_child(body)
        self.add_response("cancel", "Cancel")
        self.add_response("apply", "Apply")
        self.set_response_appearance("apply", Adw.ResponseAppearance.SUGGESTED)
        self.set_close_response("cancel")
        self.set_default_response("apply")
        self.set_focus(self.scale)

    def update_speed(self, scale):
        self.speed = round(scale.get_value())
        self.value.set_text(f"{self.speed}%")
        scale.update_property([Gtk.AccessibleProperty.VALUE_TEXT], [self.value.get_text()])
        travel = flight_speed(self.speed, self.gentle) / 10
        self.example.set_text(f"A 10 s clip covers {travel:g} s of flight.")


class HighlightDialog(Adw.Dialog):
    def __init__(self, limit, soft_light, cue, apply):
        super().__init__(
            title="Highlights", content_width=380, width_request=288, height_request=240
        )
        toolbar = Adw.ToolbarView()
        bar = Adw.HeaderBar(show_start_title_buttons=False, show_end_title_buttons=False)
        dialog = self.weak_ref()
        self.cancel = Gtk.Button(label="Cancel")
        self.cancel.connect("clicked", lambda *_: dialog().close())
        bar.pack_start(self.cancel)
        self.apply = Gtk.Button(label="Apply", css_classes=["suggested-action"])

        def keep(*_):
            current = dialog()
            apply(current.limit, soft_light=current.soften.get_active())
            current.close()

        self.apply.connect("clicked", keep)
        bar.pack_end(self.apply)
        toolbar.add_top_bar(bar)
        body = column(8)
        body.set_margin_top(6)
        body.set_margin_bottom(14)
        self.picture = Gtk.Picture(
            content_fit=Gtk.ContentFit.COVER,
            overflow=Gtk.Overflow.HIDDEN,
            css_classes=["landscape"],
        )
        self.frame = Gtk.AspectFrame(
            ratio=16 / 9, obey_child=False, child=self.picture, height_request=96
        )
        body.append(self.frame)
        header = Gtk.Box(spacing=8)
        self.example = Gtk.DropDown.new_from_strings([item.title for item in LIGHT_SAMPLES])
        self.example.update_property([Gtk.AccessibleProperty.LABEL], ["Lighting example"])
        self.example.set_tooltip_text("Choose a lighting example")
        self.example.set_hexpand(True)
        self.example.set_halign(Gtk.Align.START)
        default = "passage" if soft_light else "low-sun"
        self.show_cue(cue if cue in SOFTER else default)
        header.append(self.example)
        self.value = Gtk.Label(css_classes=["numeric"])
        header.append(self.value)
        self.reset = Gtk.Button(icon_name="edit-undo-symbolic", tooltip_text="Reset to 100%")
        self.reset.update_property([Gtk.AccessibleProperty.LABEL], ["Reset to 100%"])
        self.reset.connect("clicked", lambda *_: dialog().scale.set_value(100))
        header.append(self.reset)
        body.append(header)
        self.scale = integer_scale("Highlight limit", 1)
        hint = "The limit applies even with Dim light off."
        self.scale.set_tooltip_text(hint)
        self.scale.update_property([Gtk.AccessibleProperty.DESCRIPTION], [hint])
        self.scale.set_value(limit)
        self.scale.connect("value-changed", weak_callback(self.update_limit))
        body.append(self.scale)
        self.soften = Adw.SwitchRow(
            title="Soften light changes",
            subtitle="The Eclipse and The Passage",
            active=soft_light,
        )
        group(body, "", self.soften)
        self.soften.connect("notify::active", weak_callback(self.change_light))
        self.example.connect("notify::selected", weak_callback(self.load_example))
        self.load_example()
        note = Gtk.Label(label=hint, wrap=True, xalign=0, css_classes=["caption"])
        body.append(note)
        compact = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-height: 400sp"))
        compact.add_setter(note, "visible", False)
        compact.add_setter(body, "spacing", 4)
        self.add_breakpoint(compact)
        toolbar.set_content(
            Gtk.ScrolledWindow(
                child=inset(body),
                hscrollbar_policy=Gtk.PolicyType.NEVER,
                propagate_natural_height=True,
            )
        )
        self.set_child(toolbar)
        self.set_default_widget(self.apply)
        self.set_focus(self.scale)

    def show_cue(self, name):
        self.example.set_selected(
            next(i for i, item in enumerate(LIGHT_SAMPLES) if item.name == name)
        )

    def change_light(self, *_):
        if LIGHT_SAMPLES[self.example.get_selected()].name == "low-sun":
            # The ordinary sky has no spectacle to soften.
            self.show_cue("passage")
        else:
            self.load_example()

    def load_example(self, *_):
        # Only local illustrations, even for a private sky or a closed player.
        item = LIGHT_SAMPLES[self.example.get_selected()]
        if self.soften.get_active():
            item = SOFTER.get(item.name, item)
        self.rgb = None
        try:
            image = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(item.picture), 320, 180, False)
            if image.get_n_channels() == 3 and image.get_rowstride() == 960:
                self.rgb = image.get_pixels()
        except GLib.Error:
            pass
        self.frame.set_visible(self.rgb is not None)
        self.picture.set_alternative_text(f"{item.title} with the selected highlight limit")
        self.update_limit(self.scale)

    def update_limit(self, scale):
        self.limit = round(scale.get_value())
        self.value.set_text(f"{self.limit}%")
        scale.update_property([Gtk.AccessibleProperty.VALUE_TEXT], [self.value.get_text()])
        self.reset.set_sensitive(self.limit < 100)
        if self.rgb:
            pixels = GLib.Bytes.new(highlight_sample(self.rgb, self.limit))
            self.picture.set_paintable(
                Gdk.MemoryTexture.new(320, 180, Gdk.MemoryFormat.R8G8B8, pixels, 960)
            )


class SoundDialog(Adw.AlertDialog):
    def __init__(self, levels, enabled, *, clip=False):
        if clip:
            hint = "Preview starts muted."
        elif enabled:
            hint = "Clips start silent. Choose Clip sound when recording."
        else:
            hint = "Turn on Sound in Studio to hear this mix."
        super().__init__(
            heading="Clip sound" if clip else "Sound mix",
            body=hint,
            content_width=378,
        )
        self.sliders = []
        body = column(6)
        controls = Gtk.Grid(column_spacing=4, row_spacing=4)
        body.append(controls)
        for i, (name, level) in enumerate(zip(("Water", "Wind", "Wings"), levels, strict=True)):
            value = Gtk.Label(xalign=1, width_chars=5, css_classes=["numeric"])
            scale = integer_scale(name)
            scale.set_hexpand(True)
            scale.connect("value-changed", self.update_level, value)
            scale.set_value(level)
            self.update_level(scale, value)
            controls.attach(Gtk.Label(label=name, xalign=0), 0, i, 1, 1)
            controls.attach(scale, 1, i, 1, 1)
            controls.attach(value, 2, i, 1, 1)
            self.sliders.append(scale)
        presets = Gtk.Box(spacing=6, css_classes=["presets"])
        self.presets = {}
        for label, mix, tip in [
            ("Shore", SHORE_MIX, "Bring the water forward"),
            ("Flight", FLIGHT_MIX, "Listen for nearby wingbeats"),
            ("Original", ORIGINAL_MIX, "Restore all three levels to 100%"),
        ]:
            button = Gtk.Button(label=label, hexpand=True, tooltip_text=tip)
            button.connect("clicked", weak_callback(self.apply_mix), mix)
            presets.append(button)
            self.presets[label] = button
        body.append(presets)
        self.set_extra_child(body)
        self.add_response("cancel", "Cancel")
        self.add_response("apply", "Use mix" if clip else "Apply")
        self.set_response_appearance("apply", Adw.ResponseAppearance.SUGGESTED)
        self.set_close_response("cancel")
        self.set_default_response("apply")
        if clip:
            for scale in self.sliders:
                scale.connect("value-changed", weak_callback(self.check_clip))
            self.check_clip()

    def check_clip(self, *_):
        self.set_response_enabled("apply", any(self.levels()))

    @staticmethod
    def update_level(scale, label):
        label.set_text(f"{scale.get_value():.0f}%")
        scale.update_property([Gtk.AccessibleProperty.VALUE_TEXT], [label.get_text()])

    def apply_mix(self, _, mix):
        for scale, level in zip(self.sliders, mix, strict=True):
            scale.set_value(level)

    def levels(self):
        return tuple(round(s.get_value()) for s in self.sliders)


class CalendarDialog(Adw.AlertDialog):
    def __init__(self, moment, location):
        super().__init__(heading="Date and place")
        self.original = moment
        self.date = Adw.EntryRow(title="YYYY-MM-DD HH:MM UTC", text=calendar_text(moment))
        self.place = combo("Place", ["The Fjord", "Private"], int(location is not None))
        self.latitude = Adw.EntryRow(title="Latitude · north is positive")
        self.longitude = Adw.EntryRow(title="Longitude · east is positive")
        if location is not None:
            self.latitude.set_text(str(location[0]))
            self.longitude.set_text(str(location[1]))
        for entry in (self.latitude, self.longitude):
            entry.set_input_hints(Gtk.InputHints.PRIVATE | Gtk.InputHints.NO_SPELLCHECK)
        self.note = Gtk.Label(xalign=0, wrap=True, css_classes=["dim-label", "caption"])
        body = column(12)
        group(body, "", self.date)
        dialog = self.weak_ref()
        examples = Gtk.Box(spacing=8)
        for label, date in [("Now", ""), ("March Moon", "2026-03-04 05:35")]:
            button = Gtk.Button(label=label, hexpand=True, css_classes=["pill"])
            button.connect("clicked", lambda _, text=date: dialog().date.set_text(text))
            examples.append(button)
        body.append(examples)
        group(body, "", self.place, self.latitude, self.longitude)
        body.append(self.note)
        self.set_extra_child(body)
        self.add_response("cancel", "Cancel")
        self.add_response("apply", "Apply")
        self.set_response_appearance("apply", Adw.ResponseAppearance.SUGGESTED)
        self.set_default_response("apply")
        self.set_close_response("cancel")
        for entry in (self.date, self.latitude, self.longitude):
            entry.connect("changed", weak_callback(self.validate))
        self.place.connect("notify::selected", weak_callback(self.validate))
        self.validate()

    def validate(self, *_):
        private = self.place.get_selected() == 1
        self.latitude.set_visible(private)
        self.longitude.set_visible(private)
        self.place.set_subtitle("Decimal degrees" if private else "62° N, 6° W")
        self.set_body(
            "Dates use UTC. Your coordinates stay on this device."
            if private
            else "Enter a date in UTC or leave it blank for the current sky."
        )
        try:
            text = self.date.get_text()
            self.moment = (
                self.original if text == calendar_text(self.original) else calendar_time(text)
            )
            self.location = (
                coordinates(self.latitude.get_text(), self.longitude.get_text())
                if private
                else None
            )
        except ValueError as error:
            self.note.set_css_classes(["error", "caption"])
            self.note.set_text(str(error))
            self.set_response_enabled("apply", False)
            return
        self.note.set_css_classes(["dim-label", "caption"])
        self.note.set_text(
            "Leaving Calendar clears your coordinates. Choose The Fjord to share a scene."
            if private
            else "Try March Moon with Fair weather to see the Moon over the fictional inlet."
        )
        self.set_response_enabled("apply", True)
