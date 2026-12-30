"""The keyboard guide, spectacle filters and spectacle times."""

import os
import subprocess
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import patch

from wayland_checks.helpers import fields_in, resize, visible_labels


def shortcut_controls(app, studio, options, until):
    from openings import FIGURES, SCENES

    window = studio["Studio"](app, options)
    window.present()
    until(lambda: window.is_active() and window.get_width() > 0)
    opening = SCENES[-1]
    window.apply_opening(opening.scene, opening)
    window.exclude = frozenset({"passage", "awakening"})
    window.update_spectacles("Occasional")
    initial = window.scene()

    def keys(*names):
        args = [item for name in names for item in ("-k", name)]
        proc = subprocess.Popen(["wtype", "-s", "150", "-d", "40", *args])
        until(lambda: proc.poll() is not None, timeout=4)
        assert proc.returncode == 0

    def labels(widget):
        if isinstance(widget, studio["Gtk"].Label):
            yield widget.get_text()
        child = widget.get_first_child()
        while child is not None:
            yield from labels(child)
            child = child.get_next_sibling()

    try:
        keys("F1")
        until(lambda: window.get_visible_dialog(), timeout=4)
        guide = window.get_visible_dialog()
        text = set(labels(guide))
        for shot in FIGURES:
            assert any(shot.title in row for row in text), f"Missing {shot.title} in F1"
        assert "The Passage · skipped" in text and "The Stillness" in text
        assert guide.pages.get_visible_child_name() == "Studio"
        assert {
            "1 / 0",
            "Arrows",
            "Shift + arrows",
            "Ctrl+I",
            "Ctrl+,",
            "Ctrl+T",
            "Ctrl+G",
            "Shift + ↑ / ↓",
            "Move half a frame in a time field",
            "Ctrl+P",
            "Ctrl+Shift+P",
            "Ctrl+Shift+R",
            "Ctrl+M",
            "Mix sound for one recording",
            "Clip preview",
            "M",
            "Mute or unmute clip sound",
            "Enter",
            "Save As with the film focused",
            "P",
            "Pause at the chosen moment",
            "Render the paused frame as a still",
            "Render it from the other camera",
            "Comma (,)",
            "Previous frame while paused",
            "Period (.)",
            "Next frame while paused",
        } <= set(labels(guide.pages.get_visible_child()))
        minimum, *_ = guide.tabs.measure(studio["Gtk"].Orientation.HORIZONTAL, -1)
        assert minimum <= 320, "F1 tabs extend past the right edge on narrow windows"
        keys("Right")
        until(lambda: guide.pages.get_visible_child_name() == "Flight", timeout=4)
        assert {
            "Comma (,)",
            "Previous frame while paused",
            "Period (.)",
            "Next frame while paused",
            "< / >",
            "Step by half a frame while paused",
            "Backspace",
            "First available frame while paused",
            "End",
            "Latest frame while paused",
            "F12",
            "Keep a still or a paused moment",
            "Home",
            "F2",
        } <= set(labels(guide.pages.get_visible_child()))
        keys("Right")
        until(lambda: guide.pages.get_visible_child_name() == "Cues", timeout=4)
        scroller = guide.pages.get_visible_child()
        vertical = scroller.get_vadjustment()
        until(lambda: vertical.get_upper() > vertical.get_page_size(), timeout=4)
        keys("End")
        until(lambda: vertical.get_value() + vertical.get_page_size() >= vertical.get_upper() - 1)
        keys("Home")
        until(lambda: vertical.get_value() == 0, timeout=4)
        keys("Left", "Escape")
        until(lambda: not window.get_visible_dialog(), timeout=4)
        assert window.scene() == initial and window.opening == opening and window.process is None
        print("The F1 guide shows all nine spectacles, local exclusions and every playback key")
    finally:
        window.destroy()


def spectacle_controls(app, studio, options, until):
    from openings import FIGURES, SCENES

    window = studio["Studio"](app, options)
    window.present()
    until(lambda: window.is_active() and window.get_width() > 0)
    names = [item.name for item in FIGURES]

    def edit():
        window.filter_button.emit("clicked")
        dialog = window.get_visible_dialog()
        until(dialog.choices[0].is_focus, timeout=4)
        assert dialog.exclude == window.scene().exclude
        for name, check in zip(names, dialog.checks, strict=True):
            assert check.get_active() == (name not in dialog.exclude)
        return dialog

    def close(button):
        button.emit("clicked")
        until(lambda: window.get_visible_dialog() is None)
        assert window.process is None

    def select(name):
        values = [item.get_string() for item in window.spectacles.get_model()]
        window.spectacles.set_selected(values.index(name))

    def keys(*actions):
        proc = subprocess.Popen(["wtype", "-s", "160", "-d", "40", *actions])
        until(lambda: proc.poll() is not None, timeout=4)
        assert proc.returncode == 0

    try:
        keys("-M", "ctrl", "-k", "k", "-m", "ctrl")
        until(lambda: window.get_visible_dialog() is not None, timeout=4)
        dialog = window.get_visible_dialog()
        until(dialog.choices[0].is_focus, timeout=4)
        keys("-k", "Right", "-k", "Right", "-k", "space")
        until(lambda: dialog.exclude == {"passage"}, timeout=4)
        keys("-k", "Tab")
        until(dialog.choices[3].is_focus, timeout=4)
        keys("-k", "Escape")
        until(lambda: window.get_visible_dialog() is None, timeout=4)
        assert not window.scene().exclude
        keys("-M", "ctrl", "-k", "e", "-m", "ctrl")
        until(lambda: window.get_visible_dialog() is not None, timeout=4)
        gallery = window.get_visible_dialog()
        until(
            lambda: gallery.choices[0].get_width() > 0 and gallery.choices[0].is_focus(), timeout=4
        )
        keys("-k", "Right")
        until(gallery.choices[1].is_focus, timeout=4)
        keys("-k", "Escape")
        until(lambda: window.get_visible_dialog() is None, timeout=4)
        dialog = edit()
        dialog.none.emit("clicked")
        assert dialog.exclude == set(names)
        close(dialog.cancel)
        assert window.scene() == studio["Scene"]()
        for item in FIGURES:
            select(item.title)
            assert window.poster_title.get_text() == item.title
            assert window.poster.get_child().get_alternative_text() == item.subject
            assert window.still_time(window.scene()) == item.second
        dialog = edit()
        dialog.choices[0].activate()
        close(dialog.apply)
        assert window.scene().spectacles == "The Last Bird"
        assert window.scene().exclude == {"great"}
        window.spectacles.set_use_subtitle(True)
        assert window.spectacles.get_subtitle() == "The Last Bird"
        assert "8 of 9" in window.spectacles.get_title()
        window.spectacles.set_use_subtitle(False)
        assert window.spectacles.get_subtitle() == "8 of 9 included"
        dialog = edit()
        dialog.choices[0].activate()
        dialog.choices[-1].activate()
        close(dialog.apply)
        assert window.scene().spectacles == "Occasional"
        assert window.scene().exclude == {"last"}
        select("The Great Crow")
        window.pace.set_selected(1)
        assert window.scene().spectacles == "None"
        window.pace.set_selected(0)
        assert window.scene().spectacles == "The Great Crow"
        window.light.set_selected(list(studio["LIGHT"]).index("Calendar"))
        assert window.scene().spectacles == "Occasional"
        assert window.spectacles.get_model().get_n_items() == 2
        dialog = edit()
        dialog.none.emit("clicked")
        close(dialog.apply)
        assert window.scene().exclude == set(names)
        window.apply_opening(SCENES[-1].scene, SCENES[-1])
        assert window.scene().exclude == set(names)
        window.browse.emit("clicked")
        gallery = window.get_visible_dialog()
        gallery.choices[0].get_parent().set_direction(studio["Gtk"].TextDirection.RTL)
        until(
            lambda: gallery.choices[-1].get_width() > 0 and gallery.choices[-1].is_focus(),
            timeout=4,
        )
        keys("-k", "Right")
        until(gallery.choices[-2].is_focus, timeout=4)
        keys("-k", "Escape")
        until(lambda: window.get_visible_dialog() is None, timeout=4)
        dialog = edit()
        dialog.all.emit("clicked")
        dialog.choices[2].activate()
        close(dialog.apply)
        assert window.opening == SCENES[-1]
        assert window.still_time(window.scene()) == SCENES[-1].second
        assert window.scene().exclude == {"passage"}
        assert window.scene().spectacles == "Occasional"
        window.apply_opening(FIGURES[2].scene)
        assert window.scene().spectacles == "Occasional"
        assert window.scene().light == FIGURES[2].scene.light
        assert window.scene().exclude == {"passage"}
        select("None")
        dialog = edit()
        dialog.all.emit("clicked")
        close(dialog.apply)
        assert not window.scene().exclude and window.scene().spectacles == "None"
        print("Filters keep the selected name, gallery timing and local comfort choices")
    finally:
        window.destroy()


def spectacle_time_controls(app, studio, options, until, real):
    """Ask for a moment in this flight. Only the open editor should change."""
    from openings import SCENES
    from scene import FRONTS, Scene, capture_time

    settings = SimpleNamespace(player=str(real.player or options.player), pack=real.pack)
    window = studio["Studio"](app, settings)
    window.present()
    until(lambda: window.is_active() and window.get_width() > 0)
    action = "Find a spectacle…"
    evening = SCENES[-1]
    moving = [
        ("The Passage", "0:56:29"),
        ("The Feather", "4:03:14"),
        ("The Stillness", "7:36:27"),
        ("The Great Crow", "11:22:12"),
        ("The Last Bird", "13:36:10"),
        ("The Inversion", "19:14:14"),
    ]

    def keys(*args):
        process = subprocess.Popen(["wtype", "-s", "160", "-d", "50", *args])
        until(lambda: process.poll() is not None, 5)
        assert process.returncode == 0

    def fields(dialog):
        return fields_in(dialog.get_child(), studio["Adw"])

    def open_guide(editor, expected):
        held = window.held
        assert action in fields(editor)
        keys("-M", "ctrl", "-k", "g", "-m", "ctrl")
        until(lambda: window.get_visible_dialog() is not editor, 4)
        guide = window.get_visible_dialog()
        assert guide.get_title() == "Find a spectacle"
        until(lambda: guide.query is None and guide.picks and guide.picks[0][0].is_focus(), 6)
        choices = [(row.get_title(), time.get_text()) for row, time, _ in guide.picks]
        assert choices == expected, (choices, expected)
        assert not window.busy() and window.held is held
        until(lambda: all(time.get_width() > 0 for _, time, _ in guide.picks))
        for row, time, _ in guide.picks:
            for label in visible_labels(row, studio["Gtk"]):
                assert not label.get_layout().is_ellipsized(), "Clipped spectacle or time"
        return guide

    def chosen(editor, mark):
        until(
            lambda: (
                window.get_visible_dialog() == editor and editor.offset.get_delegate().is_focus()
            ),
            5,
        )
        assert editor.offset.get_text() == mark
        assert editor.offset.get_selection_bounds() == (0, len(mark))
        assert editor.save.get_sensitive()

    def close(dialog):
        dialog.close()
        until(lambda: window.get_visible_dialog() is None, 4)

    def quick_guide(key):
        # Send both shortcuts on one press of Control. The new editor
        # may not have allocated or focused its entry before G arrives.
        until(lambda: window.get_focus() and window.get_focus().is_ancestor(window.get_content()))
        process = subprocess.Popen(
            ["wtype", "-s", "120", "-M", "ctrl", "-k", key, "-k", "g", "-m", "ctrl"]
        )
        until(lambda: process.poll() is not None, 5)
        assert process.returncode == 0
        until(lambda: hasattr(window.get_visible_dialog(), "picks"), 4)
        guide = window.get_visible_dialog()
        until(lambda: guide.query is None and guide.picks, 6)
        guide.close()
        until(lambda: window.get_visible_dialog() is not guide)
        editor = window.get_visible_dialog()
        assert guide.offset() is editor.offset
        close(editor)

    try:
        resize(window, until, 320, 360)
        assert window.scene() == Scene()
        dated = Scene(light="Calendar", weather="Changing", custom_time=165900)
        for private in (False, True):
            if private:
                window.apply_opening(dated)
                window.location = (0, 0)
            window.watch_from("0:06")
            dialog = window.get_visible_dialog()
            assert action not in fields(dialog)
            keys("-M", "ctrl", "-k", "g", "-m", "ctrl")
            assert window.get_visible_dialog() == dialog and not window.busy()
            close(dialog)

        window.apply_opening(dated)
        window.watch_from("0:01")
        editor = window.get_visible_dialog()
        guide = open_guide(editor, moving)
        assert guide.scene == dated
        guide.close()
        until(lambda: window.get_visible_dialog() is editor)
        close(editor)
        window.apply_opening(evening.scene, evening)
        window.set_speed(37)
        source = window.scene()

        for key in ("t", "s", "r"):
            quick_guide(key)
        print("Ctrl+G works before focus reaches a new time entry")

        window.watch_from("20:00:01")
        dialog = window.get_visible_dialog()
        assert not dialog.save.get_sensitive()
        dialog.front.set_selected(FRONTS.index("Cycle"))
        dialog.away.set_minute(150)
        guide = open_guide(dialog, moving)
        assert guide.scene == replace(source, weather="Cycle", weather_minute=150)
        keys(*["-k", "Down"] * 5)
        assert guide.picks[-1][0].is_focus()
        refs = [w.weak_ref() for w in (guide, guide.approach, guide.picks[-1][0])]
        keys("-k", "Escape")
        until(lambda: window.get_visible_dialog() is dialog)
        assert dialog.offset.get_text() == "20:00:01" and not dialog.save.get_sensitive()
        del guide
        until(lambda: all(ref() is None for ref in refs), 4)

        guide = open_guide(dialog, moving)
        guide.approach.set_active(True)
        assert guide.picks[0][1].get_text() == "0:54:22"
        keys("-k", "Return")
        chosen(dialog, "0:54:22")
        keys("-k", "Up")
        with patch.object(window, "choose_scene_file") as save:
            dialog.save.emit("clicked")
            save.assert_called_once_with(replace(guide.scene, mark="0:54:23"))
        close(dialog)
        assert window.scene() == source and window.opening is evening
        print("Watch from keeps changes local and finds the approach at 37% speed")

        # A closing sheet may still have focus when the next editor opens.
        # Change the camera so a shortcut reaching the old guide is visible.
        resize(window, until, 908, 714)
        window.watch_from("0:01")
        editor = window.get_visible_dialog()
        guide = open_guide(editor, moving)
        keys("-k", "Up", "-k", "space", *["-k", "Down"] * 6, "-k", "Return")
        chosen(editor, "19:12:07")
        close(editor)
        assert not editor.offset.get_selection_bounds()
        del editor, guide
        window.record()
        clip = window.get_visible_dialog()
        clip.mode.change_state(studio["GLib"].Variant("s", "fixed"))
        guide = open_guide(clip, [item for item in moving if item != moving[4]])
        keys("-k", "Escape")
        until(lambda: window.get_visible_dialog() is clip)
        close(clip)
        del clip, guide
        window.save()
        still = window.get_visible_dialog()
        guide = open_guide(still, moving)
        keys(*["-k", "Down"] * 3, "-k", "Return")
        chosen(still, "11:22:12")
        close(still)
        assert not still.offset.get_selection_bounds()
        del still, guide
        print("The spectacle shortcut and text selection follow the active editor")

        resize(window, until, 320, 360)
        window.exclude = frozenset({"plume"})
        window.update_spectacles("Occasional")
        origin = window.scene()
        window.record()
        clip = window.get_visible_dialog()
        fields(clip)["Clip length (s)"].set_value(3)
        clip.mode.change_state(studio["GLib"].Variant("s", "fixed"))
        expected = [moving[i] for i in (0, 2, 3, 5)]
        guide = open_guide(clip, expected)
        assert guide.scene.fixed and guide.lead == 1.5
        guide.approach.set_active(True)
        until(lambda: guide.picks[0][1].get_text() == "0:56:12.35")
        for row, time, _ in guide.picks:
            for label in visible_labels(row, studio["Gtk"]):
                assert not label.get_layout().is_ellipsized(), label.get_text()
        guide.picks[0][0].emit("activated")
        chosen(clip, "0:56:12.35")
        point = clip.placement
        assert point.get_title() == "Moment 0:56:29"
        assert point.get_subtitle() == "Frame 46 of 90"
        clip.frame_rate.set_selected(1)
        assert clip.offset.get_text() == "0:56:12.35"
        assert point.get_subtitle() == "Frame 91 of 180"
        assert clip.frame_rate.get_selected_item().get_string() == "60 fps"
        assert point.activate_action("clip.place", studio["GLib"].Variant("s", "end"))
        assert point.get_subtitle() == "Frame 180 of 180"
        assert clip.offset.get_text() == "0:55:25.885"
        # Editing a start manually releases the placement. The other rate
        # can put a picture between frames without changing the typed start.
        clip.offset.set_text("0:56:28.815")
        assert point.get_subtitle() == "Frame 2 of 180"
        clip.frame_rate.set_selected(0)
        assert point.get_subtitle() == "Between frames"
        assert clip.offset.get_text() == "0:56:28.815" and not point.peek.get_sensitive()
        clip.frame_rate.set_selected(1)
        assert point.get_subtitle() == "Frame 2 of 180" and point.peek.get_sensitive()
        assert point.activate_action("clip.place", studio["GLib"].Variant("s", "middle"))
        clip.frame_rate.set_selected(0)
        assert point.get_subtitle() == "Frame 46 of 90"
        assert point.activate_action("clip.place", studio["GLib"].Variant("s", "approach"))
        fields(clip)["Clip length (s)"].set_value(30)
        assert clip.offset.get_text() == "0:54:22.40"
        assert point.get_subtitle() == "Frame 181 of 900"
        fields(clip)["Clip length (s)"].set_value(3)
        with patch.object(window, "pick") as pick:
            clip.save.emit("clicked")
            request = pick.call_args.args[1]
            assert request.offset == capture_time("0:56:12.35") and request.seconds == 3
            assert request.timecode and request.scene == replace(origin, fixed=True)
        until(lambda: window.get_visible_dialog() is None)
        assert window.scene() == origin

        resize(window, until, 908, 714)
        window.save()
        still = window.get_visible_dialog()
        guide = open_guide(still, [item for item in moving if item != moving[1]])
        assert guide.lead == 0 and not hasattr(guide, "approach")
        keys("-k", "Down", "-k", "Down", "-k", "Return")
        chosen(still, "11:22:12")
        close(still)
        assert window.scene() == origin
        print("The fixed clip skips The Last Bird. A still keeps the exact scheduled frame")

        if real.player:
            from scene import command
            from snapshots import decode

            window.record()
            clip = window.get_visible_dialog()
            held = None
            times = [item for item in moving if item != moving[1]]
            frames = []
            for approach in (False, True, False):
                guide = open_guide(clip, times)
                guide.approach.set_active(approach)
                mark = "0:54:22.40" if approach else "0:56:29"
                keys("-k", "Return")
                chosen(clip, mark)
                clip.preview.emit("clicked")
                if held is None:
                    held = window.process
                assert held and window.process is held
                until(lambda: not window.busy(), 90)
                preview = window.get_visible_dialog()
                until(preview.save.get_sensitive)
                assert window.held.process is held and preview.moment == replace(origin, mark=mark)
                frames.append(decode(os.pread(preview.picture.fileno(), 16 << 20, 0)))
                preview.discard.emit("clicked")
                until(lambda: window.get_visible_dialog() is clip)
            close(clip)
            until(lambda: not window.held and held.get_identifier() is None)
            assert held.get_successful()
            start, stop = map(capture_time, ("0:54:22.40", "0:56:29"))
            args = [
                "record",
                *origin.arguments(),
                "--size",
                "1920x1080",
                "--sample-at",
                f"0,{start},{stop}",
            ]
            rgba = bytearray(
                subprocess.check_output(command(real.player, real.pack, args), timeout=90)
            )
            del rgba[3::4]
            stride = 1920 * 1080 * 3
            assert len(rgba) == 3 * stride
            assert frames[0] == frames[2] == rgba[2 * stride :]
            assert frames[1] == rgba[stride : 2 * stride] and frames[1] != frames[0]
            assert window.scene() == origin
            print("The Passage, its approach and the return match a flight steered from launch")
        else:
            window.watch_from("0:04")
            editor = window.get_visible_dialog()
            row = fields(editor)[action]
            for fault in ("empty", "invalid", "long", "exit", "cancel", "stall"):
                with patch.dict(os.environ, MOMENTS_FAULT=fault):
                    row.emit("activated")
                report = window.get_visible_dialog()
                process = report.query
                assert process is not None
                if fault != "cancel":
                    until(lambda report=report: report.query is None, 7 if fault == "stall" else 3)
                    assert not report.picks
                    notice = "No spectacles" if fault == "empty" else "unavailable"
                    assert notice in report.note.get_text()
                report.close()
                until(lambda: window.get_visible_dialog() is editor)
                until(lambda process=process: process.get_identifier() is None)
                assert not window.busy() and editor.offset.get_text() == "0:04"
            close(editor)
            print("Empty, failed and cancelled guides leave the editable time alone")
    finally:
        if window.process:
            window.process.force_exit()
        window.release_shot()
        window.destroy()
