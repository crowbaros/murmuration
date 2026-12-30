"""Placing a clip and reviewing the recording."""

import os
import subprocess
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock, patch

from wayland_checks.helpers import check_movie, fields_in, resize, visible_labels


def place_clip_controls(app, studio, options, until):
    """Frame numbers in a clip count playback frames, including in a slow flight."""
    from openings import SCENES
    from scene import capture_time

    Gtk, GLib = studio["Gtk"], studio["GLib"]
    direction = Gtk.Widget.get_default_direction()
    window = studio["Studio"](app, options)

    def preview_key(*, shifted=False):
        modifiers = ["-M", "shift"] if shifted else []
        release = ["-m", "shift"] if shifted else []
        keys = ["-M", "ctrl", *modifiers, "-k", "p", *release, "-m", "ctrl"]
        process = subprocess.Popen(["wtype", "-s", "150", "-d", "40", *keys])
        until(lambda: process.poll() is not None, 5)
        assert process.returncode == 0

    try:
        window.present()
        until(lambda: window.is_active() and window.get_width() > 0)
        window.apply_opening(SCENES[-1].scene, SCENES[-1])
        resize(window, until, 320, 560)
        Gtk.Widget.set_default_direction(Gtk.TextDirection.RTL)
        window.set_speed(48)
        window.save("clip", "19:59.993")
        dialog = window.get_visible_dialog()
        point = dialog.placement
        until(lambda: point.get_mapped() and point.get_width() and dialog.offset.get_width())
        for widget in (point, dialog.offset):
            for label in visible_labels(widget, Gtk):
                assert not label.get_layout().is_ellipsized(), label.get_text()
        assert point.get_subtitle() == "Frame 1 of 360"
        assert not point.peek.get_sensitive()
        for label in visible_labels(point, Gtk):
            assert label.get_layout().get_line_count() == 1, label.get_text()
        assert point.activate_action("clip.place", GLib.Variant("s", "end"))
        assert point.get_subtitle() == "Frame 360 of 360"
        assert dialog.offset.get_text() == "19:54.249"
        assert point.peek.get_sensitive() and "360" in point.peek.get_tooltip_text()
        with patch.object(window, "render_frame") as view:
            point.peek.emit("clicked")
        frame = view.call_args.args[0]
        assert frame.offset == capture_time("19:59.993") and not frame.timecode
        assert frame.preview_frame == 359
        with patch.object(window, "export_to") as play:
            dialog.play.emit("clicked")
            recording, path = play.call_args.args
            assert path is None and recording.preview_frame == frame.preview_frame
            assert recording.offset == capture_time("19:54.249")
        assert dialog.offset.get_text() == "19:54.249"
        dialog.close()
        until(lambda: not window.get_visible_dialog())
        Gtk.Widget.set_default_direction(direction)
        resize(window, until, 320, 360)
        window.set_speed(100)
        source = window.scene()
        window.save("clip", "13:36:10")
        dialog = window.get_visible_dialog()
        point = dialog.placement
        length = fields_in(dialog.controls, studio["Adw"])["Clip length (s)"]
        until(lambda: point.menu.get_mapped() and point.menu.get_width())
        point.menu.grab_focus()
        keys = ["-k", "space", "-k", "Down", "-k", "Return"]
        process = subprocess.Popen(["wtype", "-s", "150", "-d", "100", *keys])
        until(lambda: process.poll() is not None, 5)
        assert process.returncode == 0
        until(lambda: point.get_subtitle() == "Frame 181 of 360", 4)
        assert dialog.offset.get_text() == "13:30:10"
        assert point.peek.get_sensitive() and "181" in point.peek.get_tooltip_text()
        with patch.object(window, "render_frame") as view:
            assert dialog.offset.grab_focus()
            preview_key(shifted=True)
            moment = view.call_args.args[0]
            assert moment.offset == capture_time("13:36:10") and moment.timecode
            assert moment.preview_frame == 180 and moment.seconds == 12
            preview_key()
            start = view.call_args.args[0]
            assert start == replace(moment, offset=capture_time("13:30:10"))
            assert not start.preview_frame and start.session is moment.session
        length.set_text("30")
        length.update()
        assert point.get_subtitle() == "Frame 451 of 900"
        assert dialog.offset.get_text() == "13:21:10"
        dialog.frame_rate.set_selected(1)
        assert point.get_subtitle() == "Frame 901 of 1800"
        assert dialog.offset.get_text() == "13:21:10"
        with patch.object(window, "export_to") as play:
            dialog.play.emit("clicked")
            request = play.call_args.args[0]
            assert request.fps == 60 and request.preview_frame == 900
            assert request.still_at(900).offset == moment.offset
        dialog.offset.set_text("13:36.333")
        dialog.frame_rate.set_selected(0)
        assert dialog.offset.get_text() == "13:36.333"
        assert point.get_subtitle() == "Between frames"
        assert not point.peek.get_sensitive()
        with patch.object(window, "export_to") as play:
            dialog.play.emit("clicked")
            assert play.call_args.args[0].preview_frame is None
        with patch.object(window, "render_frame") as view:
            preview_key(shifted=True)
            view.assert_not_called()
        dialog.offset.set_text("20:00:01")
        assert not dialog.save.get_sensitive() and not dialog.preview.get_sensitive()
        assert point.get_subtitle() == "Choose a start time"
        assert not point.peek.get_sensitive()
        dialog.offset.set_text("0:00")
        assert point.get_subtitle() == "Outside this clip"
        assert not point.peek.get_sensitive()
        length.set_value(1)
        assert dialog.offset.get_text() == "0:00"
        assert point.activate_action("clip.place", GLib.Variant("s", "end"))
        # Re-read the selection after committing a typed duration.
        length.set_text("3")
        with patch.object(window, "render_frame") as view:
            point.peek.emit("clicked")
        last = view.call_args.args[0]
        assert last.offset == moment.offset and last.preview_frame == 89
        assert last.seconds == 3 and last.timecode
        # Save also commits a typed duration before capturing the new offset.
        length.set_text("2")
        with patch.object(window, "pick") as pick:
            dialog.save.emit("clicked")
        request = pick.call_args.args[1]
        assert request.seconds == 2 and request.offset == capture_time("13:34:11")
        assert request.timecode and window.scene() == source and not window.busy()
        print("The marked picture follows the clip length until a manual edit")
    finally:
        Gtk.Widget.set_default_direction(direction)
        window.destroy()


def check_numbered_frames(window, studio, root, until, watch_lifetime, *, stereo=False, fps=30):
    """Read the actual paused picture, independent of GTK's playback clock."""
    Gdk, Gio = studio["Gdk"], studio["Gio"]
    path = root / "Numbered frames.mp4"

    def picture(n):
        # Eight light or dark bars encode the one-based frame number.
        row = b"".join(bytes([240 if n & (1 << i) else 16]) * 40 for i in range(8))
        return row * 180

    raw = f"ffmpeg -v error -nostdin -n -f rawvideo -pix_fmt gray -s 320x180 -r {fps} -i -"
    # Test the decoder clock with and without a second stream. Use digital
    # silence even if the local GStreamer installation lacks a fake sink.
    track = "-f lavfi -i anullsrc=r=48000:cl=stereo:d=2 -c:a aac" if stereo else "-an"
    encode = f"{track} -c:v libx264 -threads 2 -pix_fmt yuv420p"
    subprocess.run(
        [*raw.split(), *encode.split(), path],
        input=b"".join(picture(n) for n in range(1, 2 * fps + 1)),
        check=True,
        timeout=15,
    )
    scene = replace(window.scene(), speed=37, weather="Clearing")
    request = studio["Export"](
        scene,
        "clip",
        offset=1199.63,
        seconds=2,
        preview_frame=fps,
        fps=fps,
        clip_mix=scene.mix if stereo else None,
    )
    stream = Gio.File.new_for_path(str(path)).read(None)
    movie = studio["ClipDialog"](window, path.open("rb"), stream, request, None)
    path.unlink()
    released = watch_lifetime(movie)
    movie.present(window)

    def visible():
        media = movie.media
        if media.get_playing() or media.is_seeking():
            return None
        image = media.get_current_image()
        if not isinstance(image, Gdk.Texture):
            return None
        assert (image.get_width(), image.get_height()) == (320, 180)
        download = Gdk.TextureDownloader.new(image)
        download.set_format(Gdk.MemoryFormat.R8G8B8A8)
        data, stride = download.download_bytes()
        pixels = data.get_data()
        centres = [pixels[90 * stride + x * 4] for x in range(20, 320, 40)]
        assert all(v < 60 or v > 190 for v in centres), centres
        return sum((v > 127) << i for i, v in enumerate(centres))

    def check(expected=None):
        # The texture and the timestamp can arrive on different iterations.
        def matches():
            number = visible()
            return (
                number is not None
                and (expected is None or number == expected)
                and movie.heading.get_tooltip_text() == f"Frame {number} of {2 * fps}"
            )

        try:
            until(matches, 5)
        except AssertionError as error:
            wanted = f"frame {expected}" if expected is not None else "a matching number"
            raise AssertionError(
                f"Expected {wanted}, saw {visible()}, labelled {movie.heading.get_tooltip_text()}"
            ) from error
        return visible()

    try:
        until(lambda: movie.cue.get_mapped() and movie.media.is_seekable(), 5)
        assert movie.media.get_muted() and movie.media.has_audio() == stereo
        if stereo:
            for muted, caption in ((False, "Sound on (M)"), (True, "Muted (M)")):
                press = subprocess.Popen(["wtype", "-s", "120", "-k", "m"])
                until(lambda press=press: press.poll() is not None)
                assert press.returncode == 0
                until(
                    lambda muted=muted, caption=caption: (
                        movie.media.get_muted() == muted and caption in movie.note.get_text()
                    )
                )
        movie.jump()
        check(fps + 1)
        assert movie.still.is_sensitive() and movie.paused_frame.time_label == "20:00:00"
        assert "20:00:00" in movie.note.get_text()
        movie.following.emit("clicked")
        check(fps + 2)
        assert not movie.still.is_sensitive() and movie.paused_frame is None
        with patch.object(window, "render_frame") as render:
            movie.preview_other()
            render.assert_not_called()
        movie.media.seek(392_000)
        index = 11 if fps == 30 else 23
        check(index + 1)
        with patch.object(window, "render_frame") as render:
            movie.still.emit("clicked")
            render.assert_called_once()
            view = render.call_args.args[0]
            assert view.preview_frame == index
            assert view.offset == (7_197_780 + index * 37 * (60 // fps)) / 6000
            assert view.clip_mix is None
            assert view.time_label == ("19:59:22.97" if fps == 30 else "19:59:23.155")
            assert "At" in movie.note.get_text() and view.time_label in movie.note.get_text()
            render.reset_mock()
            assert movie.still.activate_action("frame.other", None)
            render.assert_called_once()
            alternate = render.call_args.args[0]
            assert alternate == replace(view, scene=replace(scene, fixed=not scene.fixed))
            assert alternate.time_label == view.time_label and movie.paused_frame == view
        for _ in range(4):
            movie.following.emit("clicked")
        check(index + 5)
        assert movie.paused_frame.time_label == ("19:59.815" if fps == 30 else "19:59:23.895")
        movie.previous.emit("clicked")
        check(index + 4)
        movie.media.play()
        until(lambda: movie.media.get_timestamp() > 750_000, 5)
        movie.media.pause()
        paused = check()
        movie.previous.emit("clicked")
        check(paused - 1)
        movie.media.play()
        until(movie.media.get_ended, 5)
        movie.previous.emit("clicked")
        check(2 * fps)
        assert not movie.still.is_sensitive()

        # Seeking focuses the picture. Enter must still activate Save As.
        for key in ("Return", "KP_Enter"):
            movie.jump()
            check(fps + 1)
            assert movie.video.is_focus()
            with patch("snapshot.save_dialog") as dialog:
                press = subprocess.Popen(["wtype", "-s", "120", "-k", key])
                until(lambda press=press: press.poll() is not None)
                assert press.returncode == 0
                until(lambda: dialog.return_value.save.called, 3)
                dialog.assert_called_once_with("clip", ".mp4")
                dialog.reset_mock()
            movie.retry()
            check(fps + 1)
    finally:
        movie.discard.emit("clicked")
        until(lambda: window.get_visible_dialog() is None and movie.picture.closed)
        movie = None
        until(released, 5)
    playback = "Stereo" if stereo else "Silent"
    print(f"{playback} {fps} fps frame numbers match after pause, scrub, step, bookmark and end")


def clip_review_controls(app, studio, options, root, until, real):
    """Record once. Opening the chooser and retrying must never encode again."""
    Gtk, Gio = studio["Gtk"], studio["Gio"]
    window = studio["Studio"](
        app, SimpleNamespace(player=str(real.player or options.player), pack=real.pack)
    )
    window.present()
    until(lambda: window.is_active() and window.get_width() > 0)
    window.light.set_selected(list(studio["LIGHT"]).index("Last light"))
    initial = window.scene()
    picker = Mock()

    def cancelled(*_):
        # Storing an exception on the mock can retain the dialog through
        # its traceback until a later garbage collection.
        raise studio["GLib"].Error.new_literal(
            Gtk.dialog_error_quark(), "Cancelled", Gtk.DialogError.DISMISSED
        )

    def choose_path(dialog, path):
        picker.save_finish.side_effect = None
        if path is None:
            picker.save_finish.side_effect = cancelled
        else:
            picker.save_finish.return_value = Gio.File.new_for_path(str(path))
        with patch.object(Gtk, "FileDialog", return_value=picker):
            dialog.save.emit("clicked")
        parent, cancellation, done = picker.save.call_args.args
        assert parent == window and not cancellation.is_cancelled()
        assert not dialog.get_can_close() and not dialog.save.get_sensitive()
        assert not dialog.steps.is_sensitive() and not dialog.cue.is_sensitive()
        assert not dialog.still.is_sensitive()
        assert window.on_close() and not window.closing
        done(picker, None)

    try:
        resize(window, until, 320, 360)
        window.save("clip", "0:03:15")
        editor = window.get_visible_dialog()
        fields = fields_in(editor.controls, studio["Adw"])
        fields["Clip length (s)"].set_value(1)
        editor.offset.set_text("21:00")
        assert not editor.play.get_sensitive()
        editor.offset.set_text("0:03")
        assert editor.play.get_sensitive()
        until(lambda: editor.play.get_mapped() and editor.play.get_width() > 0)

        def actions_fit():
            for button in (editor.preview, editor.play, editor.save):
                ok, bounds = button.compute_bounds(editor)
                assert ok and bounds.get_x() >= 0 and bounds.get_x() + bounds.get_width() <= 320

        actions_fit()
        if not real.player:
            settings = Gtk.Settings.get_default()
            original = settings.props.gtk_font_name
            try:
                settings.props.gtk_font_name = "Sans 14"
                resize(window, until, 840, 680)
                resize(window, until, 320, 360)
                until(lambda: editor.play.get_mapped() and editor.play.get_width() > 0)
                actions_fit()
            finally:
                settings.props.gtk_font_name = original
        held = None
        if real.player:
            editor.placement.peek.emit("clicked")
            until(lambda: isinstance(window.get_visible_dialog(), studio["SnapshotDialog"]), 90)
            frame = window.get_visible_dialog()
            until(lambda: frame.save.get_sensitive())
            assert frame.get_title() == "Frame 16 of 30"
            held = window.held.process
            frame.discard.emit("clicked")
            until(lambda: window.get_visible_dialog() == editor)

        def watch_lifetime(movie):
            refs = [obj.weak_ref() for obj in (movie, movie.media, movie.video, movie.controls)]
            stream = movie.media.get_input_stream()

            def frame(media):
                # The last texture can keep an entire decoder alive after
                # both the stream and the dialog have gone away.
                image = media.get_current_image()
                if isinstance(image, studio["Gdk"].Texture):
                    refs.append(image.weak_ref())

            movie.media.connect("invalidate-contents", frame)
            frame(movie.media)

            def released():
                return stream.is_closed() and all(ref() is None for ref in refs)

            return released

        def review(*, shortcut=False):
            with patch.dict(os.environ, CLIP_RESULT="review"):
                if shortcut:
                    chord = ["-M", "ctrl", "-M", "shift", "-k", "r", "-m", "shift", "-m", "ctrl"]
                    keys = subprocess.Popen(["wtype", "-s", "150", *chord])
                    until(lambda: keys.poll() is not None and window.process is not None)
                    assert keys.returncode == 0
                else:
                    editor.play.emit("clicked")
            assert window.progress.get_heading() == "Recording clip…"
            if held is not None:
                assert window.process == held and window.held is None
            until(lambda: isinstance(window.get_visible_dialog(), studio["ClipDialog"]), 90)
            movie = window.get_visible_dialog()
            assert not window.busy()
            if real.player:
                assert window.held and window.held.clip and window.held.offset == 3
                assert window.held.process == held
            until(lambda: movie.media.is_prepared() or movie.media.get_error())
            return movie

        if not real.player:
            with patch.dict(os.environ, CLIP_RESULT="cancel"):
                editor.play.emit("clicked")
                window.progress.close()
                until(lambda: not window.process and window.get_visible_dialog() == editor)
            for mode, title in (("fail", "Could not record clip"), ("empty", "Could not finish")):
                with patch.dict(os.environ, CLIP_RESULT=mode):
                    editor.play.emit("clicked")
                    until(lambda: not window.process)
                error = window.get_visible_dialog()
                assert error.get_heading() == title
                error.force_close()
                until(lambda: window.get_visible_dialog() == editor)
            assert not list(root.glob(".fjord-clip-*"))

        previous = review()
        assert previous.request.clip_mix is None and not previous.media.has_audio()
        discarded = watch_lifetime(previous)
        playing = real.player and not previous.media.get_error()
        if playing:
            until(lambda: previous.media.get_timestamp() > 0)
        # Returning quickly to the short sheet used to give the covered
        # Picture size row a minimum height above its natural height.
        size = editor.sizes.get_subtitle()
        for width, height in ((840, 680), (320, 360)) * 2:
            resize(window, until, width, height)
        if playing:
            # The chooser may finish while Adwaita is still changing sheets.
            choose_path(previous, None)
            assert previous.save.get_sensitive()
            picker.reset_mock()
        else:
            assert previous.media.get_error() and previous.save.get_sensitive()
            assert not previous.cue.get_visible() and not previous.steps.get_visible()
        previous.discard.emit("clicked")
        until(lambda: window.get_visible_dialog() == editor and previous.picture.closed)
        until(lambda: editor.sizes.get_mapped() and editor.sizes.get_height() > 0)
        assert editor.sizes.get_subtitle() == size and editor.offset.get_text() == "0:03"
        actions_fit()
        previous = None
        until(discarded, 5)
        print("Back released the stream, playback controls and decoded pictures")
        if real.player:
            assert window.held.process == held and window.held.mix
            print("The original flight stayed available after the film closed")

        editor.sound.set_active(True)
        movie = review(shortcut=True)
        assert movie.request.clip_mix == initial.mix
        saved = watch_lifetime(movie)
        assert movie.get_mapped()
        assert movie.media.get_muted()
        if movie.media.get_error():
            assert movie.views.get_visible_child_name() == "error"
            assert not movie.controls.get_visible() and not movie.cue.get_visible()
            assert not movie.steps.get_visible() and not movie.still.get_visible()
            assert movie.save.get_sensitive()
            assert "Muted (M)" not in movie.note.get_text()
            print("The recording is still available when GTK cannot play it")
        if real.require_clip_playback:
            assert not movie.media.get_error(), "GTK could not decode the H.264 clip"
            assert movie.media.has_audio() and "Muted (M)" in movie.note.get_text()
            until(movie.media.is_seekable, 5)
        if real.player and not movie.media.get_error():
            until(lambda: movie.media.get_duration() == 1_000_000, 5)
            until(movie.media.get_ended)
            movie.media.play()
            until(lambda: movie.media.get_playing() and movie.media.get_timestamp() > 0)
            if movie.media.is_seekable():
                until(movie.cue.get_mapped)
                assert movie.cue.get_child().get_label() == "16"
                assert movie.steps.get_mapped()
                assert not movie.previous.is_sensitive() and not movie.following.is_sensitive()
                assert not movie.still.is_sensitive()
                jump = subprocess.Popen(["wtype", "-s", "120", "-k", "p"])
                until(lambda: jump.poll() is not None and not movie.media.get_playing())
                assert jump.returncode == 0
                until(lambda: not movie.media.is_seeking())
                assert 500_000 <= movie.media.get_timestamp() < 533_334
                print("GTK played the MP4 and paused at the selected moment")

                def inspect(n, *actions):
                    keys = [flag for key in actions for flag in ("-k", key)]
                    if keys:
                        press = subprocess.Popen(["wtype", "-s", "80", *keys])
                        until(lambda: press.poll() is not None)
                        assert press.returncode == 0
                    until(
                        lambda: (
                            not movie.media.get_playing()
                            and not movie.media.is_seeking()
                            and movie.media.get_timestamp() * 30 // 1_000_000 == n - 1
                        ),
                        5,
                    )
                    assert movie.heading.get_subtitle() == f"\u2066{n} / 30\u2069"
                    assert movie.heading.get_tooltip_text() == f"Frame {n} of 30"

                inspect(15, "comma")
                assert movie.cue.get_child().get_label() == "16"
                assert movie.still.get_mapped() and movie.still.is_sensitive()
                assert "0:03:14" in movie.note.get_text()
                preview = subprocess.Popen(
                    ["wtype", "-s", "120", "-M", "ctrl", "-k", "p", "-m", "ctrl"]
                )
                until(lambda: preview.poll() is not None)
                assert preview.returncode == 0
                until(lambda: isinstance(window.get_visible_dialog(), studio["SnapshotDialog"]), 90)
                picture = window.get_visible_dialog()
                until(picture.save.get_sensitive)
                assert picture.get_title() == "Frame 15 of 30" and not picture.clip
                assert picture.header.get_title_widget().get_title() == "Still"
                assert picture.header.get_title_widget().get_subtitle() == "\u206615 / 30\u2069"
                assert picture.moment.mark == "0:03:14"
                assert picture.moment.weather == movie.request.scene.weather
                assert picture.when.is_sensitive() and picture.zoom.is_sensitive()
                with patch.object(window, "save_scene") as save:
                    picture.when.emit("clicked")
                    save.assert_called_once_with(picture.moment)
                launch = window.held.process
                assert launch == held and window.held.offset == 104 / 30
                picture.discard.emit("clicked")
                until(lambda: window.get_visible_dialog() == movie and picture.picture.closed)
                inspect(15)
                assert not movie.picture.closed and window.held.process == launch
                # Keep this recording and time while changing only the still's camera.
                assert not movie.request.scene.fixed and movie.frame == 15
                assert isinstance(movie.still, studio["Adw"].SplitButton)
                assert "fixed camera" in movie.still.get_dropdown_tooltip()
                movie.still.popup()
                until(movie.still.get_popover().get_mapped)
                choose = subprocess.Popen(["wtype", "-s", "170", "-k", "Return"])
                until(
                    lambda: (
                        choose.poll() is not None and not movie.still.get_popover().get_mapped()
                    ),
                    5,
                )
                assert choose.returncode == 0
                until(lambda: isinstance(window.get_visible_dialog(), studio["SnapshotDialog"]), 90)
                other = window.get_visible_dialog()
                until(other.save.get_sensitive)
                assert other.moment == replace(picture.moment, fixed=True)
                assert "Fixed camera" in other.caption and "Moving camera" in picture.caption
                assert window.held.process == launch and window.held.offset == 104 / 30
                with patch.object(window, "save_scene") as save:
                    other.when.emit("clicked")
                    save.assert_called_once_with(other.moment)
                other.discard.emit("clicked")
                until(lambda: window.get_visible_dialog() == movie and other.picture.closed)
                inspect(15)
                assert not movie.paused_frame.scene.fixed and not movie.picture.closed
                other = None
                print("The other camera kept the paused frame, film and flock")
                movie.following.emit("clicked")
                inspect(16)
                movie.still.emit("clicked")
                until(lambda: isinstance(window.get_visible_dialog(), studio["SnapshotDialog"]), 90)
                picture = window.get_visible_dialog()
                until(picture.save.get_sensitive)
                assert picture.get_title() == "Frame 16 of 30"
                assert picture.moment.mark == "0:03:15" and window.held.process == launch
                still = root / "Paused frame.PNG"
                data = os.pread(
                    picture.picture.fileno(), os.fstat(picture.picture.fileno()).st_size, 0
                )
                with patch.object(Gtk, "FileDialog", return_value=picker):
                    picker.save_finish.side_effect = None
                    picker.save_finish.return_value = Gio.File.new_for_path(str(still))
                    picture.save.emit("clicked")
                    picker.save.call_args.args[2](picker, None)
                until(lambda: window.get_visible_dialog() == movie and picture.picture.closed)
                assert data.startswith(b"\x89PNG") and still.read_bytes() == data
                assert movie.note.get_text() == "Saved still" and not movie.picture.closed
                picker.reset_mock()
                picture = None
                inspect(16)
                inspect(15, "comma")
                print("A paused clip keeps its place and recording while saving a full PNG")
                inspect(18, "period", "period", "period")
                movie.previous.emit("clicked")
                inspect(17)
                movie.following.emit("clicked")
                inspect(18)
                inspect(16, "p")
                inspect(1, *(["comma"] * 18))
                assert not movie.previous.get_sensitive()
                assert movie.following.get_sensitive()
                inspect(2, "period")
                movie.media.play()
                until(movie.media.get_ended)
                assert movie.heading.get_subtitle() == "End"
                assert not movie.following.get_sensitive() and not movie.still.is_sensitive()
                inspect(30, "comma")
                inspect(29, "comma")
                inspect(30, "period", "period")
                inspect(16, "p")
                print("GTK stepped both ways, stopped at the ends and returned to the mark")
        expected = os.pread(movie.picture.fileno(), os.fstat(movie.picture.fileno()).st_size, 0)
        assert expected and not os.fstat(movie.picture.fileno()).st_nlink
        with patch.object(window, "launch", side_effect=AssertionError("Encoded twice")):
            choose_path(movie, None)
            assert movie.save.get_sensitive() and not movie.picture.closed
            wrong = root / "Keep.png"
            wrong.write_bytes(b"original")
            choose_path(movie, wrong)
            assert movie.save.get_sensitive() and wrong.read_bytes() == b"original"
            directory = root / "Keep.mp4"
            directory.mkdir()
            choose_path(movie, directory)
            until(movie.save.get_sensitive)
            assert directory.is_dir() and not movie.picture.closed
            target = root / "Kept clip.MP4"
            target.write_bytes(b"previous")
            choose_path(movie, target)
            until(lambda: window.get_visible_dialog() is None and movie.picture.closed)
            assert target.read_bytes() == expected and window.held is None
        # Drop the chooser's last bound callback and let the media backend
        # release its Wayland resources before the compositor exits.
        picker.reset_mock()
        movie = None
        until(saved, 5)
        if real.player:
            until(lambda: held.get_identifier() is None)
            check_movie(target, stereo=True)
            print("A muted preview saved its original stereo track without another encode")

            # Play without first preparing a PNG. The player must wait after
            # this direct encode too, then stop when the editor goes away.
            window.pace.set_selected(1)
            window.save("clip", "0:03:15")
            editor = window.get_visible_dialog()
            fields_in(editor.controls, studio["Adw"])["Clip length (s)"].set_value(1)
            assert editor.frame_rate.get_selected() == 0
            editor.frame_rate.set_selected(1)
            editor.offset.set_text("0:03")
            editor.play.emit("clicked")
            direct = window.process
            until(lambda: isinstance(window.get_visible_dialog(), studio["ClipDialog"]), 90)
            movie = window.get_visible_dialog()
            assert window.held.clip and window.held.mix and window.held.process == direct
            assert window.held.sixty and movie.request.fps == 60 and movie.count == 60
            assert movie.request.clip_mix is None
            closed = watch_lifetime(movie)
            until(lambda: movie.media.is_prepared() or movie.media.get_error())
            until(movie.discard.get_mapped)
            assert movie.request.scene.gentle and movie.request.scene.fixed
            assert isinstance(movie.still, Gtk.Button)
            if real.require_clip_playback:
                until(movie.media.is_seekable)
                movie.seek(10)
                until(lambda: movie.still.is_sensitive() and not movie.media.is_seeking())
                with patch.object(window, "render_frame") as render:
                    assert not movie.still.activate_action("frame.other", None)
                    movie.preview_other()
                    render.assert_not_called()
                    movie.still.emit("clicked")
                    render.assert_called_once()
                    assert render.call_args.args[0].scene == movie.request.scene
            movie.discard.emit("clicked")
            until(lambda: window.get_visible_dialog() == editor and movie.picture.closed)
            movie = None
            until(closed, 5)
            assert window.held.process == direct
            editor.force_close()
            until(lambda: not window.held and direct.get_identifier() is None)
            window.pace.set_selected(0)
            print("Gentle kept its fixed camera and released the flock on close")
        if real.require_clip_playback:
            for fps in (30, 60):
                for stereo in (False, True):
                    check_numbered_frames(
                        window, studio, root, until, watch_lifetime, stereo=stereo, fps=fps
                    )
        assert not list(root.glob(".fjord-*"))
        assert window.scene() == initial
        print("The clip survives Back, save errors and replacement without another render")
    finally:
        if window.process:
            window.process.force_exit()
            window.process.wait()
        window.destroy()
