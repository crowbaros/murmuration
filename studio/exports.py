"""Frame a view, set up a still or clip and choose where to save it."""

from dataclasses import replace
from pathlib import Path

import gi

gi.require_version("Adw", "1")
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from captures import Destination, Export
from dialogs import SoundDialog
from gi.repository import Adw, Gdk, Gio, GLib, Gtk
from moments import offer_spectacles
from rows import choice, column, export_weather, group
from scene import PICTURE_SIZES, capture_text, capture_time
from snapshot import CaptureDialog, FlightTime, save_dialog
from viewfinder import FrameDialog
from widgets import size_row, weak_callback


class Exports:
    """Frame a view and take a still or clip from its editor to a file.

    From the window: options, opening, scene_mark, scene(), still_time(),
    open_file(), message(), busy(), launch() and release_shot(). The frame
    editor also uses framing and use_frame().
    Kept on the window: picture_size, and picking while a file chooser is open.
    """

    def frame(self):
        preview = self.scene().viewfinder().freeze_light()
        request = Export(preview, "preview", self.still_time(preview), size=self.picture_size)
        self.render_frame(request)

    def render_frame(self, request, editor=None, *, review=None):
        if self.busy():
            return
        try:
            dest = Destination(request, None, editor, review)
        except OSError as error:
            self.message("Could not prepare the view", str(error))
            return
        try:
            args = request.scene.still(dest.output, request.offset, size=dest.dimensions)
            sky = request.scene.sky_input()
        except ValueError as error:
            dest.folder.cleanup()
            self.message("Check the scene", str(error))
            return
        self.launch(args, dest, sky_input=sky)

    def compose(self, preview):
        picture = Gdk.Texture.new_from_filename(str(preview.output))
        request = preview.request
        if f"{picture.get_width()}x{picture.get_height()}" != request.size.preview:
            raise ValueError("The preview has the wrong picture size.")
        time = capture_text(request.offset)
        caption = f"{request.size.ratio} preview · {request.weather_label} · {time}"
        if isinstance(preview.editor, FrameDialog):
            preview.editor.replace_preview(picture, request.size, caption)
            return

        def resize(size, editor):
            self.render_frame(replace(request, size=size), editor)

        # A frame chosen inside a still or clip belongs only to that export.
        owner = preview.editor or self
        FrameDialog(
            picture, owner.framing, caption, weak_callback(owner.use_frame), request.size, resize
        ).present(self)

    def record(self):
        self.save("clip")

    def save(self, kind="still", start_text=None, *, photo=None, visit=None):
        scene = photo.moment if photo else visit or self.scene()
        start_text = start_text or self.scene_mark
        front, away = export_weather(scene, self.options.player)
        controls = column(0)
        clip = kind == "clip"
        sizes = size_row(self.picture_size)
        if clip:
            start, seconds = scene.clip_timing(self.opening.second if self.opening else None)
        else:
            start = self.still_time(scene)
        offset = FlightTime(start, scene.rate, clip=clip)
        if start_text is not None:
            # Preserve frame stepping even when the mark is a whole second.
            offset.set_text(start_text)
            if clip:
                seconds = 12
        rows = [sizes, offset]
        if clip:
            duration = Adw.SpinRow.new_with_range(1, 30, 1)
            duration.set_title("Clip length (s)")
            duration.set_value(seconds)
            rows.append(duration)
        section = group(controls, "", *rows)
        dialog = CaptureDialog(clip, controls, offset, sizes, scene)
        if clip:
            dialog.place_moment(section, duration)
            if start_text and offset.seconds:
                dialog.placement.target(scene.clip_mark(start_text))
        # Keep the time, length and placement together even when Time away appears.
        section.add(front)
        section.add(away)
        if clip:
            dialog.add_sound(section, scene.mix, SoundDialog)
        editor = dialog.weak_ref()
        session = photo.session if photo else object()
        cleanup = dialog.connect("closed", lambda *_: self.release_shot(session=session))

        def settings():
            if clip:
                duration.update()
            current = editor()
            return Export(
                replace(
                    scene,
                    weather=choice(front),
                    weather_minute=away.selected,
                    fixed=current.fixed,
                    framing=current.framing if current.fixed else None,
                ),
                kind,
                offset.seconds,
                int(duration.get_value()) if clip else 0,
                PICTURE_SIZES[sizes.get_selected()],
                session,
                timecode=offset.get_text().count(":") == 2,
                clip_mix=current.clip_mix if clip else None,
                fps=current.placement.fps if clip else 30,
            )

        def guide_settings():
            request = settings()
            return request.scene, editor().placement.lead if clip else 0

        offer_spectacles(dialog, section, self.options.player, self.options.pack, guide_settings)

        def prepare():
            nonlocal scene
            if self.busy() or offset.seconds is None:
                return None
            held = scene.freeze_light()
            if held is not scene:
                scene = held
                editor().hold_light()
            return settings()

        def frame(*_):
            if request := prepare():
                view = Export(
                    request.scene.viewfinder(),
                    "preview",
                    request.offset,
                    size=request.size,
                    session=session,
                )
                self.render_frame(view, editor())

        def preview(button):
            request = prepare()
            if request is None:
                return
            play = button == editor().play
            view = request
            if clip and button == editor().placement.peek:
                # prepare() commits the duration and may have moved the first frame.
                point = editor().placement
                if not (index := point.frame_index):
                    return
                view = replace(
                    request,
                    offset=capture_time(point.starts["start"]),
                    timecode=point.mark.timecode,
                    preview_frame=index,
                )

            def accepted(target):
                if current := editor():
                    current.disconnect(cleanup)
                    current.force_close()
                try:
                    if clip and not play:
                        self.export_to(request, target)
                    else:
                        self.picture_size = request.size
                finally:
                    self.release_shot(session=session)

            if play:
                movie = replace(request, preview_frame=editor().placement.frame_index)
                self.export_to(movie, None, playback=accepted)
            else:
                # The preview follows the chosen frame. Save As keeps the whole clip.
                self.render_frame(view, review=accepted)

        def save_as(*_):
            if offset.seconds is None:
                return
            request = settings()
            # The file chooser now owns the held shot until save or cancellation.
            editor().disconnect(cleanup)
            editor().close()
            self.pick(save_dialog(kind, request.suffix), request)

        dialog.frame.connect("activate", frame)
        dialog.preview.connect("clicked", preview)
        if clip:
            dialog.placement.peek.connect("clicked", preview)
            dialog.play.connect("clicked", preview)
        dialog.save.connect("clicked", save_as)
        dialog.present(self)

    def pick(self, picker, settings):
        if self.busy():
            return
        self.picking = Gio.Cancellable()
        picker.save(self, self.picking, self.chosen, (self.picking, settings))

    def chosen(self, picker, result, request):
        _, settings = request
        try:
            self.finish_choice(picker, result, request)
        finally:
            if settings and settings.session is not None:
                self.release_shot(session=settings.session)

    def finish_choice(self, picker, result, request):
        cancellation, settings = request
        if cancellation is not self.picking:
            return
        self.picking = None
        if self.busy() or cancellation.is_cancelled():
            return
        try:
            finish = picker.open_finish if settings is None else picker.save_finish
            path = finish(result).get_path()
        except GLib.Error as error:
            if not error.matches(Gtk.dialog_error_quark(), Gtk.DialogError.DISMISSED):
                self.message("Could not choose a file", error.message)
            return
        if settings is None:
            self.open_file(path)
            return
        suffix = settings.suffix
        if not path or Path(path).suffix.lower() != suffix:
            self.message(
                "Choose a local file", f"Use a filename ending in {suffix} on a local disk."
            )
            return
        self.export_to(settings, Path(path))

    def export_to(self, settings, target, *, playback=None):
        try:
            dest = Destination(settings, target, playback=playback)
        except OSError as error:
            self.message(f"Could not save {settings.kind}", str(error))
            return
        try:
            if settings.kind == "scene":
                args = settings.scene.opening()
            elif settings.kind == "clip":
                args = settings.scene.clip(
                    dest.output,
                    settings.offset,
                    settings.seconds,
                    size=dest.dimensions,
                    clip_mix=settings.clip_mix,
                    fps=settings.fps,
                )
            else:
                args = settings.scene.still(dest.output, settings.offset, size=dest.dimensions)
        except ValueError as error:
            dest.folder.cleanup()
            self.message("Check the scene", str(error))
            return
        self.launch(args, dest, sky_input=settings.scene.sky_input())
