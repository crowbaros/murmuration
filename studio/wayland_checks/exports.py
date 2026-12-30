"""Stills and previews rendered from the editors and the files they replace."""

import os
import subprocess
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from wayland_checks.helpers import check_movie, choose, fields_in, resize
from wayland_checks.pictures import inspect_picture


def frame_export(app, studio, options, until):
    """Frame a chosen instant without redirecting playback or the next export."""
    from scene import EPOCH, Framing, capture_time

    window = studio["Studio"](app, options)
    window.present()
    until(lambda: window.is_active() and window.get_width() > 0)
    sizes = studio["PICTURE_SIZES"]
    original = window.scene()

    def choose_camera(dialog, index):
        dialog.camera.grab_focus()
        dialog.camera.popup()
        menu = dialog.camera.get_popover()
        until(menu.get_mapped, 4)
        args = ["-k", "Down"] * index
        keys = subprocess.Popen(["wtype", "-s", "160", "-d", "80", *args, "-k", "Return"])
        until(lambda: keys.poll() is not None and not menu.get_mapped(), 4)
        assert keys.returncode == 0

    def close(dialog, parent=None):
        dialog.close()
        until(lambda: window.get_visible_dialog() == parent)

    def show_frame(dialog):
        keys = subprocess.Popen(["wtype", "-s", "160", "-M", "ctrl", "f", "-m", "ctrl"])
        until(lambda: keys.poll() is not None and window.get_visible_dialog() != dialog)
        assert keys.returncode == 0
        until(lambda: not window.process)
        return window.get_visible_dialog()

    # Keep only the command. A mock retaining the destination would also
    # retain the nested editors and their textures after window teardown.
    launch = window.launch
    commands = []

    def observe(args, *rest, **kwargs):
        commands.append(args)
        return launch(args, *rest, **kwargs)

    try:
        with (
            patch("scene.time", SimpleNamespace(time=lambda: EPOCH + 5376900)) as clock,
            patch.object(window, "launch", observe),
        ):
            window.record()
            dialog = window.get_visible_dialog()
            until(dialog.get_mapped)
            assert not dialog.fixed
            dialog.offset.set_text("20:01")
            assert not dialog.frame.get_enabled()
            dialog.offset.set_text("7:40:16")
            assert dialog.frame.get_enabled() and not window.process
            dialog.offset.grab_focus()
            dialog.offset.set_position(-1)
            finder = show_frame(dialog)
            args = commands[-1]
            assert float(args[args.index("--moment") + 1]) == 5376900
            assert "--locked" in args and "--framing" not in args and "--from-launch" in args
            assert float(args[args.index("--at") + 1]) == capture_time("7:40:16")
            assert "7:40:16" in finder.caption.get_text()
            first = finder.weak_ref()
            clock.time = lambda: EPOCH + 8139200
            chosen = Framing(157, 31, 54)
            finder.set_frame(chosen)
            finder.sizes.set_selected(1)
            until(lambda: not window.process and finder.size == sizes[1])
            args = commands[-1]
            assert float(args[args.index("--moment") + 1]) == 5376900
            finder.apply.emit("clicked")
            until(lambda: window.get_visible_dialog() == dialog)
            assert dialog.sizes.get_selected() == 1 and dialog.fixed and dialog.framing == chosen
            assert dialog.offset.get_text() == "7:40:16"
            assert window.scene() == original and window.picture_size == sizes[0]
            dialog.offset.grab_focus()
            resize(window, until, 320, 360)
            until(lambda: 0 < dialog.get_width() <= 320)
            heading = dialog.heading
            _, natural, *_ = heading.measure(studio["Gtk"].Orientation.HORIZONTAL, -1)
            assert 0 < natural <= heading.get_width(), "Camera hid the held light"
            choose_camera(dialog, 0)
            assert not dialog.fixed
            choose_camera(dialog, 1)
            assert dialog.fixed and dialog.framing == chosen
            choose_camera(dialog, 2)
            until(lambda: not window.process and window.get_visible_dialog() != dialog)
            finder = window.get_visible_dialog()
            assert finder.finder.frame == chosen and finder.size == sizes[1]
            until(lambda: first() is None, timeout=4)
            finder.reset.emit("clicked")
            close(finder, dialog)
            for response in ("stall", "bad"):
                with patch.dict(os.environ, PREVIEW_RESULT=response):
                    dialog.frame.activate(None)
                if response == "stall":
                    window.progress.close()
                until(lambda: window.process is None)
                if response == "bad":
                    error = window.get_visible_dialog()
                    assert error.get_heading() == "Could not finish"
                    close(error, dialog)
                assert window.get_visible_dialog() == dialog
                assert (
                    dialog.fixed and dialog.framing == chosen and dialog.sizes.get_selected() == 1
                )
            editors = (dialog.weak_ref(), finder.weak_ref(), finder.finder.picture.weak_ref())
            with patch.object(window, "pick") as pick:
                dialog.save.emit("clicked")
                request = pick.call_args.args[1]
            assert request.scene == replace(
                original.freeze_light(),
                custom_time=5376900,
                fixed=True,
                framing=chosen,
                weather="Clearing",
            )
            assert request.offset == capture_time("7:40:16")
            assert request.size == sizes[1] and request.seconds == 12
            until(lambda: not window.get_visible_dialog())
            assert window.scene() == original and window.picture_size == sizes[0]
        dialog = finder = heading = None
        until(lambda: all(ref() is None for ref in editors), timeout=4)
        window.save()
        dialog = window.get_visible_dialog()
        until(lambda: dialog.get_mapped() and dialog.get_width() > 0)
        assert not dialog.fixed and not dialog.framing and dialog.sizes.get_selected() == 0
        close(dialog)
        window.pace.set_selected(1)
        window.save()
        dialog = window.get_visible_dialog()
        until(lambda: dialog.get_mapped() and dialog.get_width() > 0)
        assert dialog.fixed and not dialog.mode.get_enabled()
        dialog.mode.activate(studio["GLib"].Variant("s", "moving"))
        assert dialog.fixed and dialog.frame.get_enabled()
        close(dialog)
        print("A late fixed frame stays with one export through resize, cancellation and retry")
    finally:
        if window.process:
            window.process.force_exit()
            window.process.wait()
        window.destroy()


def retake_controls(app, studio, options, root, until, real):
    """A single export owns the waiting player, even with a chooser in front."""
    settings = SimpleNamespace(player=str(real.player or options.player), pack=real.pack)
    window = studio["Studio"](app, settings)
    window.present()
    until(lambda: window.is_active() and window.get_width() > 0)
    original = window.scene()
    picker = Mock()

    def start():
        window.save()
        draft = window.get_visible_dialog()
        until(lambda: draft.get_mapped() and draft.get_width() > 0)
        draft.offset.set_text("0:02:01")
        return draft

    def frame(draft, keep=None):
        with patch.dict(os.environ, RETAKE="yes"):
            draft.frame.activate(None)
        process = window.process
        assert process and (keep is None or keep == process)
        until(lambda: not window.process, timeout=90)
        assert window.held and window.held.process == process
        dialog = window.get_visible_dialog()
        until(lambda: dialog.finder.get_width() > 0)
        dialog.apply.emit("clicked")
        until(lambda: window.get_visible_dialog() == draft)
        return process

    def choose(draft):
        with patch.object(studio["Gtk"], "FileDialog", return_value=picker):
            draft.save.emit("clicked")
        until(lambda: not window.get_visible_dialog())
        assert window.held and window.picking
        parent, cancellation, complete, request = picker.save.call_args.args
        assert parent is window and window.picking == cancellation
        return complete, request

    def released(process):
        until(lambda: process.get_identifier() is None)
        assert process.get_successful()

    try:
        window.light.set_selected(list(studio["LIGHT"]).index("Last light"))
        draft = start()
        first = frame(draft)
        draft.sizes.set_selected(1)
        frame(draft, first)
        draft.offset.set_text("0:02:02")
        draft.preview.emit("clicked")
        assert window.process == first
        until(lambda: not window.process, timeout=90)
        preview = window.get_visible_dialog()
        until(preview.save.get_sensitive)
        image = os.pread(preview.picture.fileno(), os.fstat(preview.picture.fileno()).st_size, 0)
        assert preview.when and preview.moment.mark == "0:02:02"
        assert preview.moment.fixed and preview.moment.framing == draft.framing
        with patch.object(window, "pick") as save:
            preview.when.emit("clicked")
            chooser, request = save.call_args.args
            assert request.scene == preview.moment and request.session is None
            assert chooser.get_initial_name() == "Fjord at 0-02-02.json"
        if real.player:
            from scene import command
            from snapshots import decode

            saved = root / "Preview scene.json"
            window.export_to(request, saved)
            until(lambda: not window.busy() and window.get_visible_dialog() is preview)
            assert preview.note.get_text() == "Saved scene"
            replay = [
                "record",
                "--replay",
                str(saved),
                "--at-mark",
                "--size",
                "1080x1920",
                "--frames",
                "1",
            ]
            rgb = bytearray(
                subprocess.check_output(command(real.player, real.pack, replay), timeout=60)
            )
            del rgb[3::4]  # The player records RGBA. The saved PNG is RGB.
            assert rgb == decode(image)
        assert window.held.process == first
        preview.discard.emit("clicked")
        until(lambda: window.get_visible_dialog() == draft)
        done, request = choose(draft)
        path = root / "Held picture.png"
        picker.save_finish.return_value = studio["Gio"].File.new_for_path(str(path))
        done(picker, None, request)
        assert window.process == first and window.held is None
        until(lambda: not window.process, timeout=90)
        released(first)
        assert path.read_bytes() == image
        window.light.set_selected(list(studio["LIGHT"]).index(original.light))

        draft = start()
        previous = frame(draft)
        draft.offset.set_text("0:02:02")
        frame(draft, previous)
        draft.offset.set_text("0:02.3")
        frame(draft, previous)
        for when in ("0:02:02", "0:00", "0:02.3"):
            draft.offset.set_text(when)
            frame(draft, previous)
        done, request = choose(draft)
        window.picking.cancel()
        done(picker, None, request)
        released(previous)
        assert not window.held and not window.busy()

        if not real.player:
            # A player without rewind must receive no new argument.
            draft = start()
            with patch.dict(os.environ, FORWARD_ONLY="yes"):
                forward = frame(draft)
            draft.offset.set_text("0:02.3")
            frame(draft, forward)
            draft.offset.set_text("0:02:02")
            replacement = frame(draft)
            assert replacement != forward
            released(forward)
            draft.close()
            until(lambda: not window.get_visible_dialog() and window.held is None)
            released(replacement)

            # Older players can reframe a picture but reject a new time.
            draft = start()
            with patch.dict(os.environ, CAMERA_ONLY="yes"):
                original_player = frame(draft)
            frame(draft, original_player)
            draft.offset.set_text("0:02:02")
            replacement = frame(draft)
            assert replacement != original_player
            released(original_player)
            draft.close()
            until(lambda: not window.get_visible_dialog() and window.held is None)
            released(replacement)

        draft = start()
        process = frame(draft)
        if not real.player:
            process.force_exit()
            until(lambda: process.get_identifier() is None)
            replacement = frame(draft)
            assert replacement != process
            process = replacement
        draft.close()
        until(lambda: not window.get_visible_dialog() and window.held is None)
        released(process)
        assert window.scene() == original and not list(root.glob(".fjord-*"))
        print("One flight through resize, earlier and later frames, launch and save")
    finally:
        if window.process:
            window.process.force_exit()
            window.process.wait()
        window.destroy()


def preview_controls(app, studio, options, root, until, real):
    """Review an actual export without touching the live scene."""
    from display_layout import dimensions
    from scene import EPOCH, Framing

    Gtk, Gio = studio["Gtk"], studio["Gio"]
    window = studio["Studio"](
        app, SimpleNamespace(player=str(real.player or options.player), pack=real.pack)
    )
    window.present()
    until(lambda: window.is_active() and window.get_width() > 0)
    size = studio["PICTURE_SIZES"][1]
    picker = Mock()

    def save(dialog, path):
        picker.save_finish.return_value = Gio.File.new_for_path(str(path))
        with patch.object(Gtk, "FileDialog", return_value=picker):
            dialog.save.emit("clicked")
        parent, cancellation, finished = picker.save.call_args.args
        assert parent == window and not cancellation.is_cancelled()
        finished(picker, None)

    try:
        for clip in (False, True):
            if clip:
                window.light.set_selected(list(studio["LIGHT"]).index("Calendar"))
                window.location = 62, -6
                window.fixed.set_active(True)
                window.framing = Framing(137, 28, 73)
            initial = window.scene()
            kind = "clip" if clip else "still"
            target = root / ("Preview.mp4" if clip else "Preview.png")
            target.write_bytes(b"before")
            resize(window, until, 320, 360)
            window.save(kind)
            settings = window.get_visible_dialog()
            controls = settings.controls
            fields = fields_in(controls, studio["Adw"])
            fields["Picture size"].set_selected(1)
            fields["Weather"].set_selected(1)
            offset = settings.offset
            offset.set_text("20:00:00")
            assert offset.seconds == 1200 and not offset.steps[1].get_sensitive()
            offset.steps[-1].emit("clicked")
            assert offset.get_text() == "19:59:29"
            offset.steps[1].emit("clicked")
            assert offset.get_text() == "20:00:00"
            offset.set_text("19:59:29.50")
            offset.steps[1].emit("clicked")
            assert offset.get_text() == "20:00:00"
            offset.set_text("0:00:00.01")
            offset.steps[-1].emit("clicked")
            assert offset.get_text() == "0:00:00"
            offset.set_text("20:00.1")
            assert not settings.save.get_sensitive() and not settings.preview.get_sensitive()
            assert "20:00" in settings.hint.get_text()
            offset.set_text("17:40.3")
            assert settings.save.get_sensitive() and settings.preview.get_sensitive()
            assert offset.seconds == 1060.3
            offset.set_text("0:00")
            assert not offset.steps[-1].get_sensitive()
            until(lambda offset=offset: offset.get_mapped() and offset.get_width() > 0, 4)
            assert offset.grab_focus()
            offset.set_text("0:12")
            with subprocess.Popen(
                ["wtype", "-s", "150", "-M", "shift", "-k", "Up", "-m", "shift"]
            ) as shifted:
                until(
                    lambda offset=offset: (
                        shifted.poll() is not None and offset.get_text() == "0:12:00.50"
                    )
                )
                assert shifted.returncode == 0
            for text, key, expected in (
                ("0:12:00.50", "Up", "0:12:01.50"),
                ("7:40:17", "Down", "7:40:16"),
                ("0:01.4", "Up", "0:01.5"),
            ):
                offset.select_region(0, -1)
                keys = subprocess.Popen(["wtype", "-s", "150", "-d", "25", text, "-k", key])
                until(
                    lambda keys=keys, offset=offset, expected=expected: (
                        keys.poll() is not None and offset.get_text() == expected
                    )
                )
                assert keys.returncode == 0
            assert offset.seconds == 1.5
            if clip:
                fields["Clip length (s)"].set_value(1)
            button = settings.preview
            assert button.get_label() == ("First frame" if clip else "Preview still")

            def preview_visible(button=button, settings=settings):
                ok, bounds = button.compute_bounds(settings)
                if not ok or button.get_width() <= 0:
                    return False
                x, y = bounds.get_center().x, bounds.get_center().y
                if picked := settings.pick(x, y, Gtk.PickFlags.DEFAULT):
                    return picked == button or picked.is_ancestor(button)
                return False

            until(preview_visible, timeout=3)
            heading = settings.heading
            _, natural, *_ = heading.measure(Gtk.Orientation.HORIZONTAL, -1)
            assert 0 < natural <= heading.get_width(), "Camera hid the export format"
            ok, hint = settings.hint.compute_bounds(settings)
            assert ok and 0 < hint.get_height() and hint.get_y() >= 0
            last = fields["Clip length (s)"] if clip else offset
            ok, row = last.compute_bounds(settings)
            assert ok and row.get_y() + row.get_height() <= hint.get_y()
            assert hint.get_y() + hint.get_height() <= button.compute_bounds(settings)[1].get_y()
            with (
                patch("scene.time", SimpleNamespace(time=lambda: EPOCH + 5376900)) as clock,
                patch.object(window, "launch", wraps=window.launch) as launch,
            ):
                if real.player and clip:
                    offset.set_text("20:00")
                    button.emit("clicked")
                    _, pending = launch.call_args.args
                    assert pending.request.offset == 1200

                    def flying():
                        bar = window.progress.get_extra_child()
                        return isinstance(bar, Gtk.ProgressBar) and 0 < bar.get_fraction() < 1

                    until(flying)
                    window.progress.close()
                    until(
                        lambda settings=settings: (
                            window.process is None and window.get_visible_dialog() == settings
                        )
                    )
                    assert offset.get_text() == "20:00" and not pending.output.parent.exists()
                    assert target.read_bytes() == b"before"
                    offset.set_text("0:01.5")
                    print("Cancelled a flight to 20:00 and kept the editor and previous file")
                if not real.player:
                    for response in ("stall", "wrong"):
                        with patch.dict(os.environ, EXPORT_PREVIEW=response):
                            button.emit("clicked")
                        if response == "stall":
                            window.progress.close()
                        until(lambda: window.process is None)
                        if response == "wrong":
                            error = window.get_visible_dialog()
                            assert error.get_heading() == "Could not finish"
                            error.force_close()
                        until(lambda settings=settings: window.get_visible_dialog() == settings)
                        assert offset.get_text() == "0:01.5" and offset.seconds == 1.5
                        assert target.read_bytes() == b"before"
                for back in (True, False):
                    with patch.dict(os.environ, EXPORT_PREVIEW="ok"):
                        button.emit("clicked")
                    args, dest = launch.call_args.args
                    assert args[0] == "still" and dest.output.suffix == ".png"
                    assert dest.request.scene.custom_time == 5376900
                    assert dest.request.scene.weather == "Mist" and dest.request.offset == 1.5
                    assert dest.request.size == size and "--from-launch" in args
                    assert ("--framing" in args) == clip
                    assert launch.call_args.kwargs["sky_input"] == initial.sky_input()
                    assert "--state" not in args and "--audio" not in args
                    assert "62.0" not in args and "-6.0" not in args
                    until(lambda: window.process is None, timeout=90)
                    dialog = window.get_visible_dialog()
                    assert isinstance(dialog, studio["SnapshotDialog"])
                    until(dialog.save.get_sensitive)
                    if not back:
                        inspect_picture(dialog, studio, until, keyboard=not clip)
                    assert not dialog.when and not dialog.moment, "Unchosen clock in preview"
                    assert dialog.discard.get_label() == "Back" and "Mist" in dialog.caption
                    assert dimensions(size.width, size.height) in dialog.caption
                    assert dialog.get_title() == ("First frame" if clip else "Still preview")
                    assert not dest.output.exists()
                    assert os.fstat(dialog.picture.fileno()).st_nlink == 0
                    assert window.scene() == initial
                    image = os.pread(
                        dialog.picture.fileno(), os.fstat(dialog.picture.fileno()).st_size, 0
                    )
                    clock.time = lambda: EPOCH + 8139200
                    if back:
                        first = image
                        # Put the completion on hold until the dialog has closed.
                        with patch.object(dialog, "ready") as ready:
                            dialog.inspect()
                        assert not dialog.save.get_sensitive() and dialog.discard.get_sensitive()
                        dialog.discard.emit("clicked")
                        until(
                            lambda dialog=dialog, settings=settings: (
                                dialog.picture.closed and window.get_visible_dialog() == settings
                            )
                        )
                        until(lambda ready=ready: ready.called)
                        dialog.ready(*ready.call_args.args)
                        assert ready.call_args.args[0].is_closed() and dialog.cancel.is_cancelled()
                        assert dialog.original is None and dialog.preview.texture is None
                        assert target.read_bytes() == b"before"
                        until(preview_visible, timeout=3)
                        assert fields["Picture size"].get_selected() == 1
                        assert fields["Weather"].get_selected() == 1
                        assert offset.get_text() == "0:01.5" and offset.seconds == 1.5
                assert first == image
                count = launch.call_count
                save(dialog, target.with_suffix(".txt"))
                assert dialog.save.get_sensitive() and target.read_bytes() == b"before"
                with patch.dict(os.environ, CLIP_RESULT="done"):
                    save(dialog, target)
                until(
                    lambda dialog=dialog: dialog.picture.closed and window.process is None,
                    timeout=120,
                )
                assert not window.get_visible_dialog() and window.picture_size == size
                assert window.scene() == initial
                if clip:
                    movie, recorded = launch.call_args.args
                    assert movie[0] == "record" and recorded.request == dest.request
                    assert launch.call_count == count + 1
                    assert launch.call_args.kwargs["sky_input"] == initial.sky_input()
                    if real.player:
                        check_movie(target, (size.width, size.height))
                        raw = subprocess.run(
                            studio["command"](
                                real.player,
                                real.pack,
                                ["record", *args[1 : args.index("--output")], "--frames", "1"],
                            ),
                            input=initial.sky_input(),
                            capture_output=True,
                            check=True,
                            timeout=90,
                        ).stdout
                        from check_capture import pixels

                        frame = root / "First frame.png"
                        frame.write_bytes(image)
                        assert raw == pixels(frame)
                    else:
                        assert target.read_bytes() == b"movie"
                else:
                    assert target.read_bytes() == image and launch.call_count == count
                assert not list(root.glob(f".fjord-{kind}-*"))
        print("Export previews keep the opening light, exact PNG, clip frame, privacy and edits")
        print("Inspect detail uses the original pixels and keeps the whole file when saving")
    finally:
        if window.process:
            window.process.force_exit()
            window.process.wait()
        window.destroy()


def open_picker(window, studio, root, path, picker, until):
    Gio = studio["Gio"]
    with patch.object(studio["Gtk"], "FileDialog", return_value=picker):
        window.save()
        window.get_visible_dialog().save.emit("clicked")
        until(lambda: window.get_visible_dialog() is None)
        picker.save.assert_called_once()
        directory = Path(picker.set_initial_folder.call_args.args[0].get_path())
        assert directory == root
        _, cancellation, complete, options_for_still = picker.save.call_args.args
        scene, offset = options_for_still[1].scene, options_for_still[1].offset
        assert scene.weather == "Clearing" and offset == 12.6
        window.lookup_action("watch").activate(None)
        assert window.process is None, "A second action took the open picker's place"
        window.watch()
        assert window.process is None, "Playback displaced an open file chooser"
        assert isinstance(cancellation, Gio.Cancellable)
        path.write_bytes(b"old")
        complete(picker, None, options_for_still)
        rendering = window.process
        assert rendering is not None
        window.watch()
        assert window.process == rendering, "A second launch lost the capture process"
        until(lambda: window.process is None)
        assert path.read_bytes() == b"new" and window.progress is None
    print("An open picker and a running capture keep sole ownership of the next file")


def still_outcomes(window, options, root, path, picker, settings, until):
    for outcome in ("cancel", "save", "fail"):
        path.write_bytes(b"old")
        if outcome == "fail":
            options.player = "/usr/bin/false"
        choose(window, picker, settings)
        if outcome == "cancel":
            window.progress.close()
        until(lambda: window.process is None)
        assert path.read_bytes() == (b"new" if outcome == "save" else b"old")
        if outcome == "fail":
            assert window.get_visible_dialog().get_heading() == "The Fjord stopped"
            window.get_visible_dialog().force_close()
    assert not list(root.glob(".fjord-still-*"))
    print("Only a successful render replaces an existing still")


def clip_outcomes(window, studio, root, picker, until):
    Gio = studio["Gio"]
    clip = root / "flight.mp4"
    picker.save_finish.return_value = Gio.File.new_for_path(str(clip))
    gate = root / "continue"

    def progress(text):
        child = window.progress and window.progress.get_extra_child()
        return isinstance(child, studio["Gtk"].ProgressBar) and child.get_text() == text

    for outcome in ("save", "cancel", "fail", "empty"):
        clip.write_bytes(b"old")
        gate.unlink(missing_ok=True)
        with patch.object(studio["Gtk"], "FileDialog", return_value=picker):
            window.lookup_action("record").activate(None)
            dialog = window.get_visible_dialog()
            assert dialog.get_title() == "Record a clip"
            dialog.save.emit("clicked")
            _, _, complete, request = picker.save.call_args.args
            assert request[1].kind == "clip" and request[1].suffix == ".mp4"
            assert request[1].scene.weather == "Clearing"
            assert request[1].seconds == 24 and request[1].offset == 0
            with patch.dict(os.environ, CLIP_RESULT=outcome):
                complete(picker, None, request)
        assert isinstance(window.progress.get_extra_child(), studio["Adw"].Spinner)
        if outcome in ("save", "cancel"):
            until(lambda: progress("Flying to the start · 50%"))
            gate.touch()
            if outcome == "cancel":
                until(lambda: progress("Frame 7 of 720"))
                window.progress.close()
            else:
                until(lambda: progress("Finishing clip…"))
        until(lambda: window.process is None)
        assert clip.read_bytes() == (b"movie" if outcome == "save" else b"old")
        if outcome in ("empty", "fail"):
            error = window.get_visible_dialog()
            if outcome == "fail":
                assert error.get_heading() == "Could not record clip"
                assert error.get_body() == "Missing video encoder"
            else:
                assert error.get_heading() == "Could not finish"
                assert "empty file" in error.get_body()
            error.force_close()
        until(lambda: window.get_visible_dialog() is None)
        assert not list(root.glob(".fjord-clip-*"))
    print("Clip progress survives split reads, and only a finished clip replaces the file")


def interrupted_export(window, studio, path, settings):
    failed = Mock()
    failed.wait_finish.side_effect = OSError("Interrupted response")
    window.process = failed
    window.progress = spinner = Mock()
    staging = studio["Destination"](settings, path)
    window.finished(failed, None, ("still", staging, None, None))
    spinner.force_close.assert_called_once()
    assert not Path(staging.folder.name).exists() and not window.progress
    assert window.get_visible_dialog().get_heading() == "Could not finish"
    assert path.read_bytes() == b"old"
    window.get_visible_dialog().force_close()
    print("A communication error releases the progress dialog and staged file")
