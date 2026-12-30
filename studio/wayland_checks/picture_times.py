"""The time, weather and flight kept with an F12 picture."""

import os
import subprocess
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock, patch

from wayland_checks.helpers import check_movie, fields_in, panorama, resize


def picture_time_controls(app, studio, options, real, root, until):
    """Use the submitted frame after changing this visit's weather, camera and pace."""
    from openings import WEATHER
    from scene import Framing, Scene, command

    Gtk, GLib, Gio = studio["Gtk"], studio["GLib"], studio["Gio"]
    settings = SimpleNamespace(player=str(real.player or options.player), pack=real.pack)
    window = studio["Studio"](app, settings)
    window.present()
    until(lambda: window.is_active() and window.get_width() > 0)

    def keys(*actions):
        proc = subprocess.Popen(["wtype", "-s", "160", "-d", "70", *actions])
        until(lambda: proc.poll() is not None, 5)
        assert proc.returncode == 0

    def shortcut(letter):
        keys("-M", "ctrl", "-k", letter, "-m", "ctrl")

    def picture_size(preview):
        # The bottom sheet can briefly grow past its final height while
        # opening, even after the caption has wrapped. Compare settled
        # allocations so a change in the footer still fails the check.
        clock = preview.get_frame_clock()
        frame = clock.get_frame_counter()
        size, changed = None, 0

        def settled():
            nonlocal size, changed
            current = preview.preview.get_width(), preview.preview.get_height()
            now = GLib.get_monotonic_time()
            if current != size:
                size, changed = current, now
            return min(size) > 0 and clock.get_frame_counter() > frame and now - changed >= 200_000

        preview.queue_draw()
        until(settled, 4)
        return size

    def share(target=None, *, owner=None, click=False):
        picker = Mock()
        with patch.object(Gtk, "FileDialog", return_value=picker):
            if click:
                owner.when.emit("clicked")
            else:
                keys("-M", "ctrl", "-M", "shift", "-k", "s", "-m", "shift", "-m", "ctrl")
        picker.set_initial_name.assert_called_once_with("Fjord at 0-09-02.json")
        _, _, complete, request = picker.save.call_args.args
        assert request[1].scene == expected
        if target:
            picker.save_finish.return_value = Gio.File.new_for_path(str(target))
        else:
            picker.save_finish.side_effect = GLib.Error.new_literal(
                Gtk.dialog_error_quark(), "Cancelled", Gtk.DialogError.DISMISSED
            )
        complete(picker, None, request)
        until(lambda: not window.busy() and window.get_visible_dialog() is (owner or photo))

    def play_from_picture():
        # The clip editor borrows the F12 flight. Keep it through a
        # fractional exposure, a return to the mark and Save As.
        shortcut("r")
        cut = window.get_visible_dialog()
        fields_in(cut.controls, studio["Adw"])["Clip length (s)"].set_value(1)
        assert cut.placement.activate_action("clip.place", GLib.Variant("s", "middle"))
        assert cut.offset.get_text() == "0:08:28.25"
        cut.play.emit("clicked")
        assert window.process is visit
        until(lambda: isinstance(window.get_visible_dialog(), studio["ClipDialog"]), 90)
        movie = window.get_visible_dialog()
        until(movie.cue.get_mapped, 5)
        assert window.held.process is visit and window.held.offset == 26825 / 3000
        assert movie.frame == 15
        stream = movie.media.get_input_stream()

        def inspect(index, *, other=False):
            until(lambda: movie.paused_frame and movie.paused_frame.preview_frame == index)
            assert movie.still.is_sensitive()
            if other:
                keys("-M", "ctrl", "-M", "shift", "-k", "p", "-m", "shift", "-m", "ctrl")
            else:
                shortcut("p")
            until(lambda: isinstance(window.get_visible_dialog(), studio["SnapshotDialog"]), 60)
            frame = window.get_visible_dialog()
            until(frame.save.get_sensitive)
            assert window.held.process is visit and not frame.session and not frame.clip
            assert ("Moving camera" if other else "Fixed camera") in frame.caption
            if index == 15:
                assert frame.moment == expected
                assert decode(os.pread(frame.picture.fileno(), 16 << 20, 0)) == decode(png)
            else:
                # Two video frames at 25% advance half a world frame.
                at = (26825 + 17 * 25) / 3000
                assert window.held.offset == at
                assert frame.when and frame.when.get_sensitive()
                assert "At" in movie.caption and "0:09:02.50" in movie.caption
                direct = root / ("Moving.png" if other else "Between marks.png")
                scene = replace(expected, fixed=False, framing=None) if other else expected
                assert frame.moment == replace(scene, mark="0:09:02.50")
                args = scene.still(direct, at, size="1920x1080")
                subprocess.run(
                    command(real.player, real.pack, args),
                    capture_output=True,
                    timeout=60,
                    check=True,
                )
                data = os.pread(frame.picture.fileno(), 16 << 20, 0)
                assert decode(data) == decode(direct.read_bytes())
            frame.discard.emit("clicked")
            until(lambda: window.get_visible_dialog() == movie and frame.picture.closed)

        keys("-k", "p")
        until(lambda: movie.paused_frame and movie.paused_frame.preview_frame == 15)
        keys("-k", "period", "-k", "period")
        inspect(17)
        inspect(17, other=True)
        assert movie.paused_frame.scene == expected and window.held.process is visit
        keys("-k", "p")
        inspect(15)
        saved = root / "From F12.mp4"
        picker = Mock()
        picker.save_finish.return_value = Gio.File.new_for_path(str(saved))
        with patch.object(Gtk, "FileDialog", return_value=picker):
            movie.save.emit("clicked")
            picker.save.call_args.args[2](picker, None)
        until(lambda: window.get_visible_dialog() is photo and movie.picture.closed)
        assert photo.note.get_text() == "Saved clip"
        assert window.held.process is visit and window.held.offset == 272 / 30
        assert os.pread(photo.picture.fileno(), len(png), 0) == png
        check_movie(saved)
        picker.reset_mock()
        movie = None
        until(stream.is_closed, 5)
        print("A slow film kept the F12 picture and flight through an exact half-frame")

    try:
        window.apply_opening(WEATHER[2].scene, WEATHER[2])
        window.display_mode.set_selected(3)
        window.set_speed(37)
        original = window.scene()
        expected = replace(
            original,
            weather_minute=150,
            fixed=True,
            framing=Framing(125, 60, 50),
            dim=True,
            speed=25,
            mark="0:09:02",
        )
        window.watch_from("0:09:03")
        editor = window.get_visible_dialog()
        editor.away.set_minute(150)
        with patch.dict(os.environ, RETURN_PICTURE="marked"):
            editor.begin.emit("clicked")
        visit = window.process
        if real.player:
            from snapshots import decode

            until(lambda: not window.get_visible() and panorama(), 40)
            subprocess.run(["swaymsg", "-q", "focus output HEADLESS-1"], check=True, timeout=4)
            keys("-k", "c", "-k", "Page_Up", "-M", "shift", "-k", "Right", "-m", "shift")
            keys("-k", "d", "-k", "Down", "-k", "comma")
            keys("-k", "F12")
        until(lambda: not window.process and window.get_visible_dialog(), 15)
        photo = window.get_visible_dialog()
        assert isinstance(photo, studio["SnapshotDialog"]) and photo.moment == expected
        until(lambda: photo.when.get_sensitive() and photo.save.is_focus(), 5)
        assert photo.when.get_label() == expected.mark
        assert window.held and window.held.process is visit and window.held.offset == 272 / 30
        assert visit.get_identifier() is not None and not panorama()
        png = os.pread(photo.picture.fileno(), 16 << 20, 0)
        resize(window, until, 320, 360)
        share()
        assert window.scene() == original and photo.save.get_sensitive()
        assert window.held.process is visit, "Cancelling a scene must keep the flock"
        shortcut("s")
        keys("-k", "Escape")
        until(lambda: window.get_visible_dialog() is photo)
        assert window.held.process is visit, "Closing an unused editor must keep the flock"
        if real.player:
            scene = root / "From a picture.json"
            share(scene)
            assert Scene.from_opening(scene.read_bytes()) == replace(expected, display="Window")
            assert photo.note.get_text() == "Saved scene"
            still = root / "From a picture.png"
            replay = [
                "still",
                "--replay",
                str(scene),
                "--at-mark",
                "--size",
                "1920x1080",
                "--output",
                str(still),
            ]
            subprocess.run(command(real.player, real.pack, replay), timeout=60, check=True)
            assert decode(png) == decode(still.read_bytes())
            if real.require_clip_playback:
                play_from_picture()
        for kind, key in (("clip", "r"), ("still", "s")):
            shortcut(key)
            capture = window.get_visible_dialog()
            until(lambda capture=capture: capture.get_mapped() and capture.get_width() > 0)
            assert capture.offset.get_text() == expected.mark and capture.fixed
            assert capture.framing == expected.framing
            if real.player:
                if kind == "clip":
                    fields_in(capture.controls, studio["Adw"])["Clip length (s)"].set_value(1)
                    point = capture.placement
                    assert point.activate_action("clip.place", GLib.Variant("s", "middle"))
                    # Frame 16 is the exact midpoint, even at quarter speed.
                    assert point.get_subtitle() == "Frame 16 of 30"
                    assert capture.offset.get_text() == "0:08:28.25"
                    keys("-M", "ctrl", "-M", "shift", "-k", "p", "-m", "shift", "-m", "ctrl")
                    assert window.process is visit or (window.held and window.held.process is visit)
                else:
                    shortcut("p")
                until(lambda: not window.process, 60)
                preview = window.get_visible_dialog()
                until(preview.save.get_sensitive)
                assert preview.moment == expected and preview.session is None
                if kind == "clip":
                    assert preview.get_title() == "Frame 16 of 30"
                    assert "Frame 16 of 30 at 0:09:02" in preview.caption
                assert preview.when.get_label() == "Save scene…" and preview.when.get_sensitive()
                assert expected.mark in preview.caption and not preview.activate_action(
                    "moment.clip", None
                )
                # The image can finish decoding before the narrow layout takes effect.
                until(
                    lambda preview=preview: (
                        preview.notes.get_width() > 0
                        and preview.notes.get_width() == preview.preview.get_width()
                    )
                )
                before = window.held
                size = picture_size(preview)
                assert preview.when.get_height() <= preview.save.get_height() + 2
                shared = root / f"From {kind} preview.json"
                share(owner=preview)
                share(shared, owner=preview, click=kind == "still")
                assert preview.note.get_text() == "Saved scene"
                assert window.held is before and shared.read_bytes() == scene.read_bytes()
                assert picture_size(preview) == size
                assert decode(os.pread(preview.picture.fileno(), 16 << 20, 0)) == decode(png)
                path = root / ("Look.mp4" if kind == "clip" else "Look.png")
                picker = Mock()
                picker.save_finish.return_value = Gio.File.new_for_path(str(path))
                with patch.object(Gtk, "FileDialog", return_value=picker):
                    preview.save.emit("clicked")
                _, _, complete = picker.save.call_args.args
                with patch.object(window, "export_to", wraps=window.export_to) as render:
                    complete(picker, None)
                if kind == "clip":
                    clip = render.call_args.args[0]
                    assert clip.offset == 26825 / 3000 and not clip.preview_frame
                    assert clip.seconds == 1 and clip.scene == expected
                    assert window.process is visit
                until(lambda: not window.busy() and window.get_visible_dialog() is photo, 90)
                assert photo.note.get_text() == f"Saved {kind}", (kind, photo.note.get_text())
                if kind == "clip":
                    assert visit.get_identifier() is None and not window.held
                    check_movie(path)
                else:
                    assert decode(path.read_bytes()) == decode(png)
                continue
            with patch.object(window, "pick") as pick:
                capture.save.emit("clicked")
                request = pick.call_args.args[1]
            assert request.kind == kind and request.offset == 272 / 30
            assert request.scene == expected
            until(lambda: window.get_visible_dialog() is photo)
        assert window.scene() == original and window.opening is WEATHER[2]
        assert os.pread(photo.picture.fileno(), len(png), 0) == png
        keys("-k", "1")
        until(lambda: photo.preview.centre)
        before = photo.preview.centre
        photo.when.popup()
        until(photo.when.get_popover().get_mapped)
        keys("-k", "Down", "-k", "Return")
        nested = window.get_visible_dialog()
        assert isinstance(nested, studio["CaptureDialog"])
        assert nested.get_title() == "Record a clip" and nested.offset.get_text() == expected.mark
        assert photo.preview.centre == before
        keys("-k", "Escape")
        until(lambda: window.get_visible_dialog() is photo)
        refs = [w.weak_ref() for w in (photo, photo.when, photo.preview)]
        photo.discard.emit("clicked")
        until(lambda: photo.picture.closed and not window.get_visible_dialog())
        until(lambda: visit.get_identifier() is None)
        assert visit.get_successful() and not window.held
        photo = None
        until(lambda: all(ref() is None for ref in refs), 4)
        print("F12 keeps the new frame, framing and weather for a scene, still and clip")

        # Start in motion. Only visits with a live bank need to keep a
        # process waiting for more camera requests after F12.
        def from_playback(count):
            window.flock.set_selected(studio["FLOCKS"].index(count))
            scene = window.scene()
            assert scene == replace(original, flock=count)
            with patch.dict(os.environ, RETURN_PICTURE="in-flight"):
                window.watch()
            launch = window.process
            if real.player:
                until(lambda: not window.get_visible() and panorama(), 40)
                subprocess.run(["swaymsg", "-q", "focus output HEADLESS-1"], check=True, timeout=4)
                keys("-s", "850", "-k", "space", "-s", "250", "-k", "comma")
                keys("-k", "period", "-s", "250", "-k", "F12")
            until(lambda: not window.process and window.get_visible_dialog(), 15)
            picture = window.get_visible_dialog()
            assert isinstance(picture, studio["SnapshotDialog"]) and picture.moment is not None
            until(picture.when.get_sensitive)
            assert picture.moment == replace(scene, mark=picture.moment.mark)
            assert picture.moment.mark != "0:00:00" and not panorama()
            if count:
                assert window.held and window.held.process is launch
            else:
                assert not window.held and launch.get_identifier() is None
            shortcut("r")
            dialog = window.get_visible_dialog()
            assert dialog.offset.get_text() == picture.moment.mark
            if real.player:
                dialog.preview.emit("clicked")
                assert window.process and (window.process is launch) == bool(count)
                until(lambda: not window.process, 60)
                frame = window.get_visible_dialog()
                until(frame.save.get_sensitive)
                assert os.pread(frame.picture.fileno(), 16 << 20, 0) == os.pread(
                    picture.picture.fileno(), 16 << 20, 0
                )
                frame.discard.emit("clicked")
                until(lambda: window.get_visible_dialog() is dialog)
            dialog.close()
            until(lambda: window.get_visible_dialog() is picture)
            picture.discard.emit("clicked")
            until(lambda: picture.picture.closed and not window.get_visible_dialog())
            until(lambda: launch.get_identifier() is None)
            assert launch.get_successful() and not window.held and window.scene() == scene

        from_playback(original.flock)
        from_playback(0)
        print("Watch, pause and F12 keep a clip time with and without a live flock")
    finally:
        if window.process:
            window.process.force_exit()
            window.process.wait()
        window.destroy()


def picture_time_failures(app, studio, options, root, until):
    """A bad optional report or failed retake must not lose a good PNG."""
    from openings import WEATHER

    window = studio["Studio"](app, options)
    window.present()
    until(lambda: window.is_active() and window.get_width() > 0)
    window.apply_opening(WEATHER[1].scene, WEATHER[1])

    def returned(mode):
        with patch.dict(os.environ, RETURN_PICTURE=mode):
            window.start_visit(window.scene(), offset=9)
        visit = window.process
        until(lambda: not window.busy() and window.get_visible_dialog(), 5)
        return visit, window.get_visible_dialog()

    def discard(photo):
        until(photo.save.get_sensitive)
        assert os.pread(photo.picture.fileno(), 16 << 20, 0) == (root / "sample.png").read_bytes()
        photo.discard.emit("clicked")
        until(lambda: photo.picture.closed and not window.get_visible_dialog())

    try:
        for mode in ("missing-mark", "bad-mark", "bad-header", "no-hold"):
            visit, dialog = returned(mode)
            until(lambda visit=visit: visit.get_identifier() is None)
            assert visit.get_successful() and window.held is None
            if mode == "bad-header":
                assert dialog.get_heading() == "Could not finish"
                dialog.force_close()
                until(lambda: not window.get_visible_dialog())
            else:
                assert bool(dialog.when) == (mode == "no-hold")
                discard(dialog)
        visit, photo = returned("bad-retake")
        until(photo.when.get_sensitive)
        assert photo.activate_action("moment.still", None)
        editor = window.get_visible_dialog()
        editor.preview.emit("clicked")
        assert window.process is visit
        until(lambda: not window.busy())
        failed = window.get_visible_dialog()
        assert failed.get_heading() == "Could not prepare the view" and window.held is None
        failed.force_close()
        until(lambda: window.get_visible_dialog() is editor)
        editor.close()
        until(lambda: window.get_visible_dialog() is photo)
        discard(photo)
        assert window.opening is WEATHER[1]
        print("F12 releases bad reports, falls back without a hold and survives a failed retake")
    finally:
        if window.process:
            window.process.force_exit()
            window.process.wait()
        window.destroy()
