"""The window's settings and the descriptions beside them."""

import comfort
import gi

gi.require_version("Adw", "1")
gi.require_version("Gtk", "4.0")
from dialogs import CalendarDialog, ComfortDialog, HighlightDialog, SoundDialog, SpeedDialog
from displays import ScreenDialog
from gallery import SpectacleDialog
from gi.repository import Adw, Gtk
from openings import FIGURES
from rows import choice
from scene import (
    MULTI_OUTPUT,
    ORIGINAL_MIX,
    ROUTES,
    SEASONS,
    SPECTACLES,
    available_spectacles,
    calendar_text,
    flight_speed,
)


class Settings:
    """Describe the settings on their rows and open the dialogs that change them.

    From the window: the rows (light, inlet, calendar, season, weather, route,
    spectacles, pace, display_mode, quality, camera, fixed, dim, audio), the
    screens button, overlay, options, opening, gallery_origin, message(),
    busy(), illustrate() and leave_opening().
    Kept on the window: speed, highlights, soft_light, exclude, mix, moment,
    location, framing, picture_size, show_on, measurements, switching_pace,
    comfort_error, keep_fixed, and previous, the Standard choices under Gentle.
    """

    def restore_comfort(self):
        self.comfort_error = None
        try:
            saved = comfort.load()
        except (ValueError, OSError):
            self.comfort_error = Adw.Toast(
                custom_title=Gtk.Label(
                    label="Couldn’t load comfort settings", wrap=True, max_width_chars=16
                ),
                button_label="Review",
                action_name="win.comfort",
                timeout=0,
            )
            self.overlay.add_toast(self.comfort_error)
            return
        if saved:
            self.exclude = saved.exclude
            self.update_spectacles("None" if saved.natural else "Occasional")
            self.fixed.set_active(saved.fixed)
            self.dim.set_active(saved.dim)
            self.set_highlights(saved.highlights, soft_light=saved.soft_light)
            self.set_speed(saved.speed)
            # Gentle temporarily overrides the camera and spectacles.
            self.pace.set_selected(int(saved.gentle))

    def edit_comfort(self):
        gentle = self.pace.get_selected() == 1
        events, fixed = self.standard_direction()
        choices = comfort.Comfort(
            gentle=gentle,
            speed=self.speed,
            fixed=fixed,
            natural=events == "None",
            exclude=self.exclude,
            dim=self.dim.get_active(),
            highlights=self.highlights,
            soft_light=self.soft_light,
        )

        def commit(defaults):
            try:
                if defaults:
                    comfort.save(defaults)
                    title = "Comfort defaults saved"
                else:
                    comfort.forget()
                    title = "Comfort defaults removed"
            except OSError:
                self.message(
                    "Could not change comfort defaults", "Check your Studio configuration folder."
                )
                return
            if self.comfort_error:
                self.comfort_error.dismiss()
                self.comfort_error = None
            self.overlay.add_toast(Adw.Toast(title=title))

        ComfortDialog(choices, commit).present(self)

    def describe_camera(self, *_):
        if self.gallery_origin:
            if not self.switching_pace:
                self.keep_fixed = self.fixed.get_active()
            if self.opening:
                self.illustrate(self.opening)
        view = self.framing if self.fixed.get_active() else None
        self.camera.set_subtitle(f"{view.zoom}% zoom" if view else "")

    def use_frame(self, framing, size):
        self.picture_size = size
        self.framing = framing
        self.fixed.set_active(True)
        if self.pace.get_selected() == 1:
            self.previous = self.previous[0], True
        self.describe_camera()

    def describe_screens(self, *_):
        row = self.display_mode
        mode = choice(row)
        multi = mode in MULTI_OUTPUT
        self.screens.set_visible(multi)
        total = len(self.show_on)
        count = "All screens" if not total else "1 screen" if total == 1 else f"{total} screens"
        if row.get_use_subtitle():
            row.set_title(f"Display · {count}" if multi else "Display")
            row.set_subtitle(mode)
        else:
            row.set_title("Display")
            row.set_subtitle(count if multi else "")

    def edit_screens(self, *_):
        if self.busy() or self.get_visible_dialog():
            return

        def apply(show_on, measurements):
            self.show_on = show_on
            self.measurements = measurements
            self.describe_screens()

        monitors = self.get_display().get_monitors()
        ScreenDialog(
            monitors,
            choice(self.display_mode),
            self.show_on,
            self.measurements,
            self.options.player,
            apply,
        ).present(self)

    def set_speed(self, speed):
        self.speed = speed
        self.describe_speed()

    def describe_speed(self, *_):
        gentle = self.pace.get_selected() == 1
        speed = flight_speed(self.speed, gentle)
        if self.pace.get_use_subtitle():
            self.pace.set_title(f"Motion · {speed}%" if speed < 100 else "Motion")
            self.pace.set_subtitle(choice(self.pace))
        else:
            self.pace.set_title("Motion")
            detail = f"{speed}% speed" if speed < 100 else ""
            self.pace.set_subtitle(f"{speed}% · Fixed view, no spectacles" if gentle else detail)

    def edit_speed(self, *_):
        if self.busy() or self.get_visible_dialog():
            return
        dialog = SpeedDialog(self.speed, self.pace.get_selected() == 1)

        def apply(dialog, response):
            if response == "apply":
                self.set_speed(dialog.speed)

        dialog.connect("response", apply)
        dialog.present(self)

    def set_highlights(self, limit, *, soft_light=None):
        self.highlights = limit
        if soft_light is not None:
            self.soft_light = soft_light
        labels = [f"Highlights up to {limit}%"] if limit < 100 else []
        if self.soft_light:
            labels.append("Softer changes" if labels else "Softer light changes")
        self.dim.set_subtitle(" · ".join(labels))
        if not self.opening:
            self.illustrate(None)

    def edit_highlights(self, *_):
        if self.busy() or self.get_visible_dialog():
            return
        HighlightDialog(
            self.highlights,
            self.soft_light,
            SPECTACLES[choice(self.spectacles)],
            self.set_highlights,
        ).present(self)

    def edit_mix(self, *_):
        if self.busy() or self.get_visible_dialog():
            return
        dialog = SoundDialog(self.mix, self.audio.get_active())

        def apply(dialog, response):
            if response == "apply":
                self.mix = dialog.levels()
                self.audio.set_subtitle(
                    "Water, wind and wings"
                    if self.mix == ORIGINAL_MIX
                    else "Custom mix"
                    if any(self.mix)
                    else "All layers muted"
                )

        dialog.connect("response", apply)
        dialog.present(self)

    def edit_calendar(self, *_):
        if self.busy() or self.get_visible_dialog():
            return
        dialog = CalendarDialog(self.moment, self.location)

        def apply(dialog, response):
            if response == "apply":
                self.leave_opening()
                self.moment, self.location = dialog.moment, dialog.location
                self.describe()

        dialog.connect("response", apply)
        dialog.present(self)

    def change_light(self, *_):
        calendar = choice(self.light) == "Calendar"
        model = self.season.get_model()
        if not calendar:
            self.location = None
            if choice(self.season) == "Follow date":
                self.season.set_selected(0)
            if model.get_n_items() == len(SEASONS):
                model.remove(len(SEASONS) - 1)
        elif model.get_n_items() < len(SEASONS):
            model.append("Follow date")
        if calendar:
            self.route.set_selected(0)
        self.update_spectacles(choice(self.spectacles))
        self.describe()

    def change_direction(self, control):
        # A directed spectacle supplies its own route. Free flight, Occasional
        # and None do not compete with the other row for the player's cue.
        if ROUTES[choice(self.route)]:
            if SPECTACLES[choice(self.spectacles)]:
                other = self.spectacles if control is self.route else self.route
                other.set_selected(0)
            elif (
                control is self.route
                and self.pace.get_selected() == 1
                and SPECTACLES[self.previous[0]]
            ):
                # A new route also replaces a directed spectacle waiting
                # underneath Gentle. Otherwise it would undo the choice.
                self.previous = "Occasional", self.previous[1]
        self.describe()

    def update_spectacles(self, selected):
        choices = available_spectacles(choice(self.light) == "Calendar", self.exclude)
        model = self.spectacles.get_model()
        with self.spectacles.freeze_notify():
            # Keep Occasional and None in place. A new model would announce
            # a selection change and clear the illustrated opening's timing.
            if [item.get_string() for item in model] != choices:
                model.splice(2, model.get_n_items() - 2, choices[2:])
            self.spectacles.set_selected(choices.index(selected) if selected in choices else 0)
        self.describe_spectacles()

    def describe_spectacles(self, *_):
        row = self.spectacles
        included = len(FIGURES) - len(self.exclude)
        count = f"{included} of {len(FIGURES)}"
        if row.get_use_subtitle():
            # On narrow screens the combo row puts the full name below its title.
            row.set_title(f"Spectacles · {count}" if self.exclude else "Spectacles")
            row.set_subtitle(choice(row))
        else:
            row.set_title("Spectacles")
            message = f"{count} included" if included else "All filtered out"
            row.set_subtitle(message if self.exclude else "")

    def edit_spectacles(self):
        def apply(exclude):
            if exclude != self.exclude:
                self.exclude = exclude
                self.update_spectacles(choice(self.spectacles))

        SpectacleDialog(self.exclude, apply).present(self)

    def describe_season(self, *_):
        if self.season.get_use_subtitle():
            self.season.set_subtitle(choice(self.season))
            return
        self.season.set_subtitle(
            {
                "Original": "Snow on the high peaks",
                "Winter": "Frost on the spruce",
                "Spring": "Meltwater in the falls",
                "Summer": "Green on the slopes",
                "Autumn": "Copper on the ledges",
                "Follow date": "Uses the date and place",
            }[choice(self.season)]
        )

    def describe(self, *_):
        directed = SPECTACLES[choice(self.spectacles)]
        self.inlet.set_visible(choice(self.light) == "Custom")
        calendar = choice(self.light) == "Calendar"
        self.route.set_visible(not calendar)
        self.calendar.set_visible(calendar)
        if calendar:
            date = calendar_text(self.moment) + " UTC" if self.moment is not None else "Now"
            place = "Private" if self.location is not None else "The Fjord"
            self.calendar.set_subtitle(f"{date} · {place}")
            self.light.set_subtitle("Daylight, Moon and stars")
        elif self.light.get_selected() == 0:
            route = self.route.get_visible() and ROUTES[choice(self.route)]
            self.light.set_subtitle(
                "Chosen for the spectacle"
                if directed
                else "Chosen for the route"
                if route
                else "Follow the inlet clock"
            )
        else:
            self.light.set_subtitle("Start at a set time")
        self.describe_season()
        self.weather.set_subtitle(
            {
                "Persistent": "Continues between visits",
                "Changing": "Follows the flight’s clock",
                "Cycle": "Choose when to return",
            }.get(choice(self.weather), "Steady for this visit")
        )
        self.quality.set_subtitle(
            (
                "Adaptive • 60 fps, 30 on battery",
                "Adaptive • Up to 60 fps",
                "Adaptive • Up to 30 fps",
            )[self.quality.get_selected()]
        )

    def standard_direction(self):
        if self.pace.get_selected() == 1:
            return self.previous
        return choice(self.spectacles), self.fixed.get_active()

    def change_pace(self, *_):
        gentle = self.pace.get_selected() == 1
        self.switching_pace = True
        try:
            if gentle:
                self.previous = choice(self.spectacles), self.fixed.get_active()
                self.spectacles.set_selected(1)
                self.fixed.set_active(True)
            else:
                self.update_spectacles(self.previous[0])
                self.fixed.set_active(self.previous[1])
        finally:
            self.switching_pace = False
        self.spectacles.set_sensitive(not gentle)
        self.lookup_action("spectacles").set_enabled(not gentle)
        self.fixed.set_sensitive(not gentle)
        self.camera.set_activatable(not gentle)
        self.describe()
        self.describe_speed()
