"""Seasons, weather visits and the private calendar."""

import os
import subprocess
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

from wayland_checks.helpers import check_movie, fields_in, resize, viewfinder


def seasonal_controls(app, studio, options, until):
    from openings import SCENES, SEASONAL, camera_view

    window = studio["Studio"](app, options)
    window.present()
    until(lambda: window.is_active() and window.get_width() > 0)

    def keys(*actions):
        proc = subprocess.Popen(["wtype", "-s", "160", "-d", "40", *actions])
        until(lambda: proc.poll() is not None, timeout=4)
        assert proc.returncode == 0

    def browse(name, index):
        window.browse.emit("clicked")
        dialog = window.get_visible_dialog()
        assert dialog.pages.get_visible_child_name() == name
        until(lambda: dialog.choices[index].get_width() and dialog.choices[index].is_focus(), 4)
        return dialog

    def change_page(dialog, key, name, index):
        keys("-M", "ctrl", "-k", key, "-m", "ctrl")
        until(lambda: dialog.pages.get_visible_child_name() == name, 4)
        until(lambda: dialog.choices[index].is_focus(), 4)

    def close(key):
        keys("-k", key)
        until(lambda: not window.get_visible_dialog(), 4)
        assert window.process is None

    try:
        dialog = browse("Flights", 0)
        change_page(dialog, "Page_Down", "Seasons", 0)
        assert len(dialog.choices) == len(SEASONAL)
        keys("-k", "Right")
        until(dialog.choices[1].is_focus, 4)
        change_page(dialog, "Page_Up", "Flights", 0)
        change_page(dialog, "Page_Down", "Seasons", 1)
        close("Escape")
        assert window.opening is None and window.scene() == studio["Scene"]()
        for index, item in enumerate(SEASONAL):
            if index:
                dialog = browse("Seasons", index - 1)
            else:
                dialog = browse("Flights", 0)
                dialog.pages.set_visible_child_name("Seasons")
                until(dialog.choices[0].is_focus, 4)
            dialog.choices[index].activate()
            until(lambda: not window.get_visible_dialog(), 4)
            assert window.scene() == item.scene and window.opening == item, item.title
            assert window.poster_title.get_text() == item.title
            assert window.poster.get_child().get_alternative_text() == item.subject
            assert window.still_time(window.scene()) == item.second and window.process is None

        for width, columns in ((748, 3), (520, 2)):
            resize(window, until, width, 630)
            dialog = browse("Seasons", -1)
            rows = []
            for card in dialog.choices:
                valid, bounds = card.compute_bounds(card.get_parent())
                assert valid
                rows.append(bounds.get_y())
            assert rows.count(rows[0]) == columns, width
            dialog.close()
            until(lambda: not window.get_visible_dialog(), 4)
        resize(window, until, 320, 360)
        dialog = browse("Seasons", -1)
        scroller = dialog.pages.get_visible_child()
        adjustment = scroller.get_vadjustment()
        until(
            lambda: (
                adjustment.get_value() + adjustment.get_page_size() >= adjustment.get_upper() - 12
            ),
            4,
        )
        assert scroller.get_hadjustment().get_upper() <= scroller.get_width()
        keys("-k", "Up")
        until(dialog.choices[-2].is_focus, 4)
        close("Return")
        assert window.scene() == SEASONAL[-2].scene
        window.pace.set_selected(1)
        window.dim.set_active(True)
        window.set_highlights(63)
        window.set_speed(40)
        window.audio.set_active(True)
        window.apply_opening(SEASONAL[0].scene)
        assert window.opening == camera_view(SEASONAL[0], True)
        assert window.scene().season == "Follow date"
        assert window.scene().speed == 40 and window.scene().highlights == 63
        assert window.scene().gentle and window.scene().fixed and window.scene().dim
        assert window.scene().audio and window.still_time(window.scene()) == SEASONAL[0].second
        dialog = browse("Seasons", 0)
        change_page(dialog, "Page_Up", "Flights", 0)
        close("Return")
        assert window.opening == camera_view(SCENES[0], True)
        assert window.scene().season == "Original"
        assert window.scene().gentle and window.scene().fixed and window.scene().dim
        print("Flights and Seasons keep keyboard focus, capture timing and comfort settings")
    finally:
        window.destroy()


def weather_controls(app, studio, options, until, real):
    from openings import WEATHER, camera_view

    window = studio["Studio"](
        app, SimpleNamespace(player=str(real.player or options.player), pack=real.pack)
    )
    window.present()
    until(lambda: window.is_active() and window.get_width() > 0)
    first, rain, later = WEATHER[:3]

    def keys(*actions):
        player = subprocess.Popen(["wtype", "-s", "160", "-d", "55", *actions])
        until(lambda: player.poll() is not None, 5)
        assert player.returncode == 0

    def guide(row):
        until(lambda: row.get_mapped() and row.get_width() > 0, 4)
        assert row.grab_focus()
        keys("-k", "Return")
        until(lambda: window.get_visible_dialog() is not None, 4)
        dialog = window.get_visible_dialog()
        until(lambda: dialog.scale.is_focus() and dialog.query is None, 5)
        assert dialog.history.samples and window.process is None
        return dialog

    def dismiss(dialog):
        dialog.close()
        until(lambda: window.get_visible_dialog() is not dialog, 4)

    def cancelled():
        with patch.dict(os.environ, FORECAST_FAULT="stall"):
            window.away.emit("activated")
        dialog = window.get_visible_dialog()
        assert dialog.query is not None
        refs = [w.weak_ref() for w in (dialog, dialog.history, dialog.scale)]
        dismiss(dialog)
        assert dialog.query is None
        return refs

    try:
        assert not window.away.get_visible()
        window.browse.emit("clicked")
        gallery = window.get_visible_dialog()
        until(gallery.choices[0].is_focus)
        keys("-M", "ctrl", "-k", "Page_Down", "-k", "Page_Down", "-m", "ctrl")
        until(lambda: gallery.pages.get_visible_child_name() == "Weather", 4)
        until(gallery.choices[0].is_focus, 4)
        assert len(gallery.choices) == len(WEATHER)
        resize(window, until, 320, 360)
        until(lambda: gallery.original.get_mapped() and gallery.shore.get_width(), 4)
        assert gallery.cameras.get_width() <= gallery.get_width()
        keys("-k", "c")
        until(gallery.shore.get_active, 4)
        assert gallery.choices[2].opening == camera_view(later, True)
        assert gallery.choices[0].is_focus()
        gallery.original.set_active(True)
        assert gallery.choices[2].opening == later
        gallery.choices[2].activate()
        until(lambda: window.get_visible_dialog() is None and not gallery.get_mapped())
        assert window.scene() == later.scene and window.away.get_subtitle() == "4 h"
        dialog = guide(window.away)
        assert list(dialog.picks) == ["Start", "Rain", "After rain"]
        assert dialog.condition.get_text() == "After rain"

        def visible(widget):
            valid, area = widget.compute_bounds(window)
            return (
                valid
                and area.get_width() > 0
                and area.get_height() > 0
                and area.get_y() >= 0
                and area.get_y() + area.get_height() <= window.get_height()
            )

        # On a small screen the sheet can still be sliding up when it gets focus.
        rows = (dialog.history, dialog.scale, dialog.shortcuts, dialog.note)
        until(lambda: all(visible(widget) for widget in rows), 4)
        keys("-k", "End", "-k", "Left")
        until(lambda: dialog.value.get_text() == "11 h 59 min")
        keys("-k", "Escape")
        until(lambda: not window.get_visible_dialog())
        assert window.scene() == later.scene and window.opening == later

        window.fixed.set_active(True)
        window.set_speed(37)
        dialog = guide(window.away)
        dialog.picks["Rain"].emit("clicked")
        assert dialog.condition.get_text() == "Heavy rain"
        keys("-k", "Return")
        until(lambda: not window.get_visible_dialog(), 4)
        rain, later = camera_view(rain, True), camera_view(later, True)
        live = replace(rain.scene, speed=37)
        assert window.scene() == live and window.opening == rain
        assert window.still_time(live) == rain.second
        window.away.save(151)
        assert window.opening is None and window.still_time(window.scene()) == 0
        window.away.save(240)
        assert window.opening == later and window.still_time(window.scene()) == later.second
        window.away.save(150)
        assert window.opening == rain and window.scene() == live
        # The fifth row must be visible above the pinned hint and actions
        # even when the compact editor opens directly on a weather cycle.
        window.record()
        clip = window.get_visible_dialog()
        fields = fields_in(clip.controls, studio["Adw"])
        until(lambda: clip.preview.get_mapped() and visible(clip.preview), 4)
        bottom = fields["Clip length (s)"]
        _, area = bottom.compute_bounds(clip)
        _, hint = clip.hint.compute_bounds(clip)
        assert area.get_height() > 0 and area.get_y() + area.get_height() <= hint.get_y(), (
            "Time away pushed the clip length under the footer"
        )
        dismiss(clip)
        # Share, save and record each get an independent time picker.
        resize(window, until, 908, 714)
        for kind in ("scene", "still", "clip"):
            with patch.object(window, "pick") as pick:
                if kind == "scene":
                    window.save_scene()
                else:
                    window.save(kind)
                editor = window.get_visible_dialog()
                rows = fields_in(editor, studio["Adw"])
                away, front = rows["Time away"], rows["Weather"]
                assert away.selected == 150
                front.set_selected(0)
                assert not away.get_visible() and away.selected is None
                front.set_selected(studio["FRONTS"].index("Cycle"))
                nested = guide(away)
                nested.picks["Start"].emit("clicked")
                nested.apply.emit("clicked")
                until(lambda editor=editor: window.get_visible_dialog() is editor, 4)
                assert away.selected == 0
                if kind == "scene":
                    editor.emit("response", "save")
                    editor.force_close()
                else:
                    editor.save.emit("clicked")
                until(lambda: window.get_visible_dialog() is None)
                request = pick.call_args.args[1]
                assert request.scene == replace(first.scene, fixed=True, speed=37)
                assert window.scene() == live
        if real.player:
            window.record()
            editor = window.get_visible_dialog()
            rows = fields_in(editor, studio["Adw"])
            rows["Clip length (s)"].set_value(1)
            editor.offset.set_text("0:01:00")
            editor.preview.emit("clicked")
            until(lambda: not window.process, 90)
            before = window.get_visible_dialog()
            until(before.save.get_sensitive)
            assert "2 h 30 min away" in before.caption
            previous = window.held.process
            before.discard.emit("clicked")
            until(lambda: window.get_visible_dialog() is editor)
            nested = guide(rows["Time away"])
            nested.picks["After rain"].emit("clicked")
            nested.apply.emit("clicked")
            until(lambda: window.get_visible_dialog() is editor)
            editor.preview.emit("clicked")
            until(lambda: not window.process, 90)
            assert window.held.process != previous
            until(lambda: previous.get_identifier() is None)
            record_return(window, studio, until, real, replace(live, weather_minute=240))
            assert window.scene() == live and window.opening == rain
        window.seed.set_value(32)
        dry = guide(window.away)
        assert not dry.history.show_rain and "Cloud" in dry.rain.get_text()
        assert "Rain" not in dry.picks and "Clearest" in dry.picks
        dry.scale.set_value(720)
        dry.history.pick_time(None, dry.history.point(1 / 3), 0)
        assert dry.scale.get_value() == 240
        keys("-k", "Page_Down")
        until(lambda: dry.scale.get_value() == 210)
        dismiss(dry)
        assert window.scene().weather_minute == 150 and window.opening is None
        window.away.save(240)
        assert window.opening is None, "A different seed must not restore the picture"
        if not real.player:
            refs = cancelled()
            until(lambda: all(ref() is None for ref in refs), 4)
            for fault in ("wrong", "stall"):
                with patch.dict(os.environ, FORECAST_FAULT=fault):
                    window.away.emit("activated")
                failed = window.get_visible_dialog()
                until(lambda failed=failed: failed.query is None, 5)
                assert not failed.history.get_visible() and failed.scale.get_sensitive()
                assert "unavailable" in failed.note.get_text()
                dismiss(failed)
        window.weather.set_selected(0)
        assert not window.away.get_visible() and window.scene().weather_minute is None
        assert "--weather-minute" not in window.scene().watch("state")
        print("Weather guide, keyboard, poster, capture, sharing and cancellation passed")
    finally:
        window.destroy()


def record_return(window, studio, until, real, scene):
    """Compare a retake after changing the minute with a fresh scene replay."""
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        preview = window.get_visible_dialog()
        until(preview.save.get_sensitive)
        assert "4 h away" in preview.caption
        held = window.held.process
        clip = root / "After rain.mp4"
        picker = Mock()
        picker.save_finish.return_value = studio["Gio"].File.new_for_path(str(clip))
        with patch.object(studio["Gtk"], "FileDialog", return_value=picker):
            preview.save.emit("clicked")
        _, _, finish = picker.save.call_args.args
        finish(picker, None)
        assert window.process == held
        until(lambda: window.process is None, 120)
        assert not window.get_visible_dialog() and not window.held
        check_movie(clip)
        native = [real.player]
        if real.pack:
            native.extend(["--pack", real.pack])
        visit = root / "Return.json"
        visit.write_bytes(subprocess.check_output([*native, *scene.opening()], timeout=20))
        replay = root / "Replay.mp4"
        # fmt: off
        subprocess.run(
            [
                *native, "record", "--replay", visit, "--from-launch", "--at", "1",
                "--size", "1920x1080", "--fps", "30", "--frames", "30", "--mp4", replay,
            ],
            timeout=120, check=True,
        )
        report = subprocess.check_output(
            [
                "ffmpeg", "-v", "error", "-xerror", "-i", clip, "-i", replay,
                "-filter_complex", "psnr=stats_file=-", "-f", "null", "-",
            ],
            timeout=30, text=True,
        )
        # fmt: on
        readings = [dict(item.split(":") for item in row.split()) for row in report.splitlines()]
        assert len(readings) == 30 and all(float(r["mse_y"]) < 1 for r in readings)
        print("Changing the weather released the old shot. All 30 new frames matched replay")


def calendar_controls(window, studio, until):
    def set_light(name):
        window.light.set_selected(list(studio["LIGHT"]).index(name))

    choices = list(studio["SEASONS"])
    assert [row.get_string() for row in window.season.get_model()] == choices[:-1]
    window.season.set_selected(choices.index("Autumn"))
    set_light("Calendar")
    assert [row.get_string() for row in window.season.get_model()] == choices
    assert window.scene().season == "Autumn"
    window.season.set_selected(choices.index("Follow date"))
    assert window.calendar.get_visible() and not window.inlet.get_visible()
    assert window.scene().spectacles == "Occasional"
    assert window.spectacles.get_model().get_n_items() == 2
    window.calendar.emit("activated")
    dialog = window.get_visible_dialog()
    assert dialog.get_response_enabled("apply") and not dialog.latitude.get_visible()
    dialog.date.set_text("2026-02-29 01:02")
    assert not dialog.get_response_enabled("apply")
    assert "month and day" in dialog.note.get_text() and dialog.note.has_css_class("error")
    dialog.date.set_text("2026-03-04 05:35")
    assert not dialog.note.has_css_class("error")
    dialog.place.set_selected(1)
    assert dialog.latitude.get_visible() and not dialog.get_response_enabled("apply")
    dialog.latitude.set_text("90.01")
    dialog.longitude.set_text("-6")
    assert not dialog.get_response_enabled("apply")
    dialog.latitude.set_text("62")
    assert dialog.get_response_enabled("apply")
    dialog.emit("response", "apply")
    dialog.force_close()
    until(lambda: window.get_visible_dialog() is None)
    private = window.scene()
    assert private.location == (62, -6) and private.custom_time == 5376900
    assert private.season == "Follow date"
    assert window.calendar.get_subtitle() == "2026-03-04 05:35 UTC · Private"
    window.lookup_action("share").activate(None)
    assert "Private" in window.get_visible_dialog().get_body() and not window.picking
    window.get_visible_dialog().force_close()
    until(lambda: window.get_visible_dialog() is None)
    window.edit_calendar()
    dialog = window.get_visible_dialog()
    dialog.date.set_text("")
    dialog.place.set_selected(0)
    dialog.close()
    until(lambda: window.get_visible_dialog() is None)
    assert window.scene() == private
    dialog = viewfinder(window, until)
    dialog.cancel.emit("clicked")
    until(lambda: window.get_visible_dialog() is None)
    assert window.scene() == private
    failed = Mock()
    failed.get_stdin_pipe.return_value.write_all.side_effect = studio["GLib"].Error("Pipe closed")
    with patch.object(studio["Gio"].SubprocessLauncher, "spawnv", return_value=failed):
        window.watch()
    failed.force_exit.assert_called_once()
    failed.wait_async.assert_called_once()
    assert not window.busy() and window.get_visible_dialog() is not None
    window.get_visible_dialog().force_close()
    until(lambda: window.get_visible_dialog() is None)
    window.watch()
    until(lambda: not window.get_visible())
    until(lambda: window.process is None and window.get_mapped())
    assert window.get_visible_dialog() is None
    set_light("Automatic")
    assert window.scene().sky_input() is None
    assert window.scene().season == "Original"
    assert [row.get_string() for row in window.season.get_model()] == choices[:-1]
    window.spectacles.set_selected(3)
    window.pace.set_selected(1)
    set_light("Calendar")
    assert window.scene().location is None
    window.pace.set_selected(0)
    assert window.scene().spectacles == "Occasional"
    set_light("Automatic")
    window.spectacles.set_selected(3)
    assert window.scene().spectacles == "The Eclipse"
    print("Calendar validates UTC and private inputs, cancels edits and clears the position")
