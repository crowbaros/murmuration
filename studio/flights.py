"""Turn the controls into a scene and back, and open, watch or share it."""

from dataclasses import replace
from pathlib import Path

import gi

gi.require_version("Adw", "1")
gi.require_version("Gtk", "4.0")
from captures import Export
from displays import connected
from gallery import SceneDialog
from gi.repository import Adw, Gio, GLib, Gtk
from openings import FIGURES, SOFTER, WEATHER, camera_view, illustration
from rows import choice, column, combo, export_weather, group
from scene import (
    FLOCKS,
    FRONTS,
    LIGHT,
    MULTI_OUTPUT,
    ROUTES,
    SEASONS,
    SPECTACLES,
    Scene,
    capture_text,
    world_time,
)
from snapshot import save_dialog
from watch_from import WatchFromDialog
from widgets import weak_callback


class Flights:
    """Read the controls as a scene, start visits and open or save scene files.

    From the window: the rows and values that make up a Scene, the poster and
    its labels, away, timer, motion_wake, overlay, options, process,
    switching_pace, message(), busy(), launch(), pick(), chosen() and the
    describe and set methods of Settings.
    Kept on the window: opening, gallery_origin, scene_mark, keep_fixed,
    keep_natural and picking. Opening a scene also sets exclude, framing,
    moment and location.
    """

    def current_seed(self):
        self.seed.update()
        return int(self.seed.get_value())

    def scene(self):
        moment = self.moment if self.calendar.get_visible() else None
        if self.inlet.get_visible():
            moment = world_time(self.inlet.get_text())
        return Scene(
            light=choice(self.light),
            custom_time=moment,
            location=self.location,
            season=choice(self.season),
            weather=choice(self.weather),
            weather_minute=self.away.selected,
            seed=self.current_seed(),
            flock=FLOCKS[self.flock.get_selected()],
            spectacles=choice(self.spectacles),
            route=ROUTES[choice(self.route)] if self.route.get_visible() else None,
            exclude=self.exclude,
            gentle=self.pace.get_selected() == 1,
            speed=self.speed,
            fixed=self.fixed.get_active(),
            framing=self.framing if self.fixed.get_active() else None,
            dim=self.dim.get_active(),
            highlights=self.highlights,
            soft_light=self.soft_light,
            paused=self.paused.get_active(),
            audio=self.audio.get_active(),
            mix=self.mix,
            display=choice(self.display_mode),
            show_on=self.show_on,
            measurements=self.measurements,
            quality=choice(self.quality),
        )

    def watch_from(self, start_text=None):
        scene = self.scene()
        mark = start_text or self.scene_mark or capture_text(self.still_time(scene))
        WatchFromDialog(
            scene,
            self.options.player,
            self.options.pack,
            mark,
            weak_callback(self.open_paused),
            weak_callback(self.save_scene),
        ).present(self)

    def open_paused(self, scene, offset):
        try:
            self.start_visit(scene, offset=offset)
        except ValueError as error:
            self.message("Check the scene", str(error))

    def watch(self, *, idle=False):
        self.start_visit(self.scene(), idle=idle)

    def start_visit(self, scene, *, idle=False, offset=None):
        state = Path(GLib.get_user_state_dir()) / "murmuration"
        if scene.display in MULTI_OUTPUT and self.show_on:
            screens = connected(self.get_display().get_monitors())
            if not any(s.connector in self.show_on for s in screens):
                self.message(
                    "No selected screen is connected",
                    "Choose Screens… in Playback to update the selection.",
                )
                return
        if idle:
            args = scene.idle_preview(
                state, wake_on_motion=self.motion_wake.get_state().get_boolean()
            )
        else:
            args = scene.watch(state, offset=offset)
            if minutes := self.timer.get_state().get_int32():
                args.extend(["--stop-after", str(60 * minutes)])
        origin = scene if not idle and scene.can_mark_picture else None
        self.launch(args, sky_input=scene.sky_input(), photo_origin=origin)

    def illustrate(self, opening):
        if opening:
            opening = camera_view(opening, self.fixed.get_active())
        self.opening = opening
        art = self.poster.get_child()
        example = opening
        if not example:
            cue = SPECTACLES[choice(self.spectacles)]
            example = next((item for item in FIGURES if item.name == cue), None)
        self.poster_caption.set_visible(example is not None)
        self.poster_title.set_text(example.title if example else "The Fjord")
        self.poster_title.set_css_classes(["opening-title" if example else "world-title"])
        if example:
            subject = "Original" if opening else "Example"
            self.poster_caption.set_text(f"The Fjord · {subject} at {example.second:g} s")
            picture = SOFTER.get(example.name, example) if self.soft_light else example
            art.set_filename(str(picture.picture))
            art.set_alternative_text(example.subject)
        else:
            art.set_filename(str(Path(__file__).resolve().with_name("fjord.jpg")))
            art.set_alternative_text("A flock forms a great crow over the water at dusk")

    def change_minute(self):
        self.scene_mark = None
        if self.gallery_origin:
            # A custom minute has no illustration. Returning to a pictured
            # minute should recover it, with all local comfort choices intact.
            original = camera_view(self.gallery_origin, None)
            visit = replace(original.scene, weather_minute=self.away.selected)
            self.illustrate(next((item for item in WEATHER if item.scene == visit), None))

    def leave_opening(self, control=None, *_):
        # Gentle can change the spectacle row as well as the camera. Keep
        # the pictured instant when these happen on an ordinary flight.
        if self.switching_pace and self.gallery_origin:
            return
        self.gallery_origin = None
        self.scene_mark = None
        if self.opening or control is self.spectacles:
            self.illustrate(None)

    def still_time(self, scene):
        return self.opening.second if self.opening else scene.still_time()

    def explore(self):
        def choose(opening, keep_fixed):
            # Browsing centres a clip. An imported mark starts a clip at that frame.
            self.apply_opening(replace(opening.scene, mark=None), opening, camera=keep_fixed)

        SceneDialog(
            choose,
            self.opening,
            fixed=self.keep_fixed if self.gallery_origin else self.fixed.get_active(),
            gentle=self.pace.get_selected() == 1,
        ).present(self)

    def apply_opening(self, scene, opening=None, *, camera=None):
        # Leave sound, displays, quality and pause local. Keep stronger
        # comfort choices visible on the controls before the next Watch.
        # While browsing, a scene's own camera and spectacle direction
        # belong to that picture. Carry forward only the user's choices.
        if opening and self.gallery_origin:
            keep_fixed, keep_natural = self.keep_fixed, self.keep_natural
        else:
            events, keep_fixed = self.standard_direction()
            keep_natural = events == "None"
        gentle = self.pace.get_selected() == 1 or scene.gentle
        if not gentle and camera is not None:
            # A fixed composition in Original does not pin the next flight to shore.
            keep_fixed = camera
        fixed = keep_fixed or scene.fixed
        dim = self.dim.get_active() or scene.dim
        spectacle = "None" if keep_natural else scene.spectacles
        # Restore Standard first. Gentle can then override these controls
        # for playback without changing the next Standard flight.
        self.pace.set_selected(0)
        self.exclude |= scene.exclude
        self.seed.set_value(scene.seed)
        self.flock.set_selected(FLOCKS.index(scene.flock))
        self.location = None
        self.moment = scene.custom_time if scene.light == "Calendar" else None
        self.light.set_selected(list(LIGHT).index(scene.light))
        self.season.set_selected(list(SEASONS).index(scene.season))
        self.describe()
        if scene.light == "Custom":
            self.inlet.set_text(str(scene.custom_time))
        self.weather.set_selected(1 + FRONTS.index(scene.weather))
        if scene.weather_minute is not None:
            self.away.set_minute(scene.weather_minute)
        self.update_spectacles(spectacle)
        self.route.set_selected(list(ROUTES.values()).index(scene.route))
        if opening is None:
            # Match the validated settings only. A renamed file still has
            # its illustration and timing. A different seed gets neither.
            opening = illustration(scene)
        # Keep the original crop ready for a return from the moving camera.
        self.framing = camera_view(opening, True).scene.framing if opening else scene.framing
        self.fixed.set_active(fixed)
        self.describe_camera()
        self.dim.set_active(dim)
        self.set_highlights(
            min(self.highlights, scene.highlights), soft_light=self.soft_light or scene.soft_light
        )
        self.set_speed(min(self.speed, scene.speed))
        self.pace.set_selected(int(gentle))
        kept = (
            gentle,
            self.fixed.get_active(),
            dim,
            choice(self.spectacles),
            self.highlights,
            self.soft_light,
            self.exclude,
            self.speed,
        ) != (
            scene.gentle,
            scene.fixed,
            scene.dim,
            scene.spectacles,
            scene.highlights,
            scene.soft_light,
            scene.exclude,
            scene.speed,
        )
        self.scene_mark = scene.mark
        self.gallery_origin = opening
        self.illustrate(opening)
        if opening:
            self.keep_fixed, self.keep_natural = keep_fixed, keep_natural
        if kept or not opening:
            title = "Opened with your comfort settings" if kept else "Scene opened"
            self.overlay.add_toast(Adw.Toast(title=title))

    def drop_scene(self, _, items, x, y):
        files = items.get_files()
        return len(files) == 1 and self.open_file(files[0].get_path())

    def open_file(self, path, *, edit=None):
        if self.busy() or self.get_visible_dialog():
            return False
        if not path or Path(path).suffix.lower() != ".json":
            self.message("Choose a local file", "Use a filename ending in .json on a local disk.")
            return False
        self.launch(["scene", "--replay", str(Path(path).absolute())], edit=edit)
        return self.process is not None

    def open_scene(self):
        if self.busy():
            return
        picker = Gtk.FileDialog(title="Open scene")
        self.picking = Gio.Cancellable()
        picker.open(self, self.picking, self.chosen, (self.picking, None))

    def choose_scene_file(self, scene):
        picker = save_dialog("scene", ".json")
        if scene.mark:
            picker.set_title(f"Save scene at {scene.mark}")
            picker.set_initial_name("Fjord at " + scene.mark.replace(":", "-") + ".json")
        self.pick(picker, Export(scene, "scene"))

    def save_scene(self, scene=None):
        try:
            scene = scene or self.scene()
            scene.check_sharing()
            if scene.mark and not scene.needs_opening_light:
                # Watch from already has all the choices for this scene.
                scene.opening()
                self.choose_scene_file(scene)
                return
        except ValueError as error:
            self.message("Check the scene", str(error))
            return

        controls = column(0)
        dialog = Adw.AlertDialog(
            heading="Save a scene",
            body="Keep this opening as a small JSON file. Sound, displays and weather history stay private.",
            extra_child=controls,
        )
        rows = []
        light = None
        if scene.needs_opening_light:
            # Never put the user's wall clock into a scene implicitly.
            light = combo("Light", [name for name, t in LIGHT.items() if t is not None])
            rows.append(light)
        if scene.mark:
            dialog.set_heading("Choose an opening light")
            dialog.set_body(
                f"Choose a light for the scene at {scene.mark}. Watch will still use the clock."
            )
        else:
            front, away = export_weather(scene, self.options.player)
            rows.extend((front, away))
        group(controls, "", *rows)
        dialog.add_response("cancel", "Cancel")
        dialog.add_response("save", "Save As…")
        dialog.set_response_appearance("save", Adw.ResponseAppearance.SUGGESTED)
        dialog.set_default_response("save")

        def share(_, response):
            if response == "save":
                selected = replace(scene, light=choice(light)) if light else scene
                if not scene.mark:
                    selected = replace(
                        selected, weather=choice(front), weather_minute=away.selected
                    )
                self.choose_scene_file(selected)

        dialog.connect("response", share)
        dialog.present(self)
