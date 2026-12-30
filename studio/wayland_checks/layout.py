"""Screen choices and how the window reflows as it changes size."""

import os
import subprocess
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import patch

from wayland_checks.helpers import panorama, resize
from wayland_checks.levels import small_highlights


def screen_controls(app, studio, options, until, real):
    from openings import SCENES

    settings = SimpleNamespace(player=str(real.player or options.player), pack=real.pack)
    window = studio["Studio"](app, settings)
    window.present()
    until(lambda: window.is_active() and window.get_width() > 0)
    left, right = "HEADLESS-1", "HEADLESS-2"

    def sway(action):
        subprocess.run(["swaymsg", "-q", action], check=True, timeout=5)

    def key(name):
        proc = subprocess.Popen(["wtype", "-s", "170", "-k", name])
        until(lambda: proc.poll() is not None, timeout=4)
        assert proc.returncode == 0

    def edit():
        window.screens.emit("clicked")
        dialog = window.get_visible_dialog()
        until(lambda: dialog.diagram.get_width() > 0 and dialog.query is None, timeout=5)
        assert dialog.names == (left, right)
        return dialog

    def close(dialog, button):
        button.emit("clicked")
        until(lambda: window.get_visible_dialog() is None and not dialog.watchers)
        assert dialog.query is None and dialog.pending is None and dialog.deadline is None

    try:
        assert not window.screens.get_visible()
        window.display_mode.set_selected(1)
        assert not window.screens.get_visible()
        window.display_mode.set_selected(2)
        assert window.screens.get_visible()
        dialog = edit()
        assert dialog.diagram.active == [True, True] and dialog.apply.get_sensitive()
        assert not dialog.reset.get_sensitive()
        first, second = dialog.diagram.layout()
        assert first.film == second.film and first.sample == second.sample
        until(dialog.checks[0].is_focus, timeout=4)
        key("space")
        until(lambda: dialog.diagram.active == [False, True], timeout=4)
        box = second.screen
        dialog.diagram.press(None, 1, box.x + box.width / 2, box.y + box.height / 2)
        assert not dialog.apply.get_sensitive()
        assert not any(item.film for item in dialog.diagram.layout())
        dialog.reset.emit("clicked")
        assert dialog.diagram.active == [True, True]
        dialog.checks[1].set_active(False)
        key("Escape")
        until(lambda: window.get_visible_dialog() is None and not dialog.watchers)
        assert window.scene().show_on == ()
        dialog = edit()
        dialog.checks[1].set_active(False)
        close(dialog, dialog.apply)
        assert window.scene().show_on == (left,)
        assert window.display_mode.get_subtitle() == "1 screen"
        window.display_mode.set_selected(0)
        window.apply_opening(SCENES[0].scene, SCENES[0])
        assert window.show_on == (left,) and "--show-on" not in window.scene().watch("state")
        window.display_mode.set_selected(3)
        window.display_mode.set_use_subtitle(True)
        assert window.opening == SCENES[0]
        assert window.display_mode.get_subtitle() == "Mirror"
        window.display_mode.set_use_subtitle(False)
        dialog = edit()
        assert dialog.diagram.mirror and dialog.diagram.active == [True, False]
        scroll = dialog.get_child().get_content().get_vadjustment()
        assert scroll.get_upper() <= scroll.get_page_size(), "Mirror hid a screen row"
        if real.player:
            assert [s.reported for s in dialog.diagram.screens] == [(1920, 1080), (1440, 900)]
        dialog.checks[1].grab_focus()
        until(dialog.checks[1].is_focus, timeout=4)
        sway(f"output {right} transform 90")
        until(
            lambda: dialog.diagram.screens[1].area.width == 720 and dialog.query is None, timeout=6
        )
        assert dialog.checks[1].is_focus(), "rotation moved focus to a different screen"
        if real.player:
            assert dialog.diagram.screens[1].reported == (900, 1440)
        assert dialog.diagram.active == [True, False]
        sway(f"output {right} pos -720 -100")
        until(lambda: dialog.names == (right, left), timeout=5)
        assert dialog.diagram.active == [False, True] and dialog.checks[0].is_focus()
        key("space")
        until(lambda: dialog.diagram.active == [True, True], timeout=4)
        key("space")
        until(lambda: dialog.diagram.active == [False, True], timeout=4)
        sway(f"output {right} pos 1920 0")
        until(lambda: dialog.names == (left, right) and dialog.query is None, timeout=5)
        assert dialog.diagram.active == [True, False] and dialog.checks[1].is_focus()
        dialog.reset.emit("clicked")
        a, b = dialog.diagram.layout()
        if real.player:
            assert [s.reported for s in dialog.diagram.screens] == [(1920, 1080), (900, 1440)]
            assert a.film == a.screen and b.film.height < b.screen.height
        dialog.checks[1].set_active(False)
        sway(f"output {right} disable")
        until(lambda: dialog.names == (left,), timeout=6)
        assert dialog.picked == {left}
        sway(f"output {right} enable transform normal pos 1920 0")
        until(lambda: dialog.names == (left, right), timeout=6)
        assert dialog.diagram.active == [True, False]
        close(dialog, dialog.apply)
        saved = window.scene()
        assert saved.show_on == (left,) and saved.display == "Mirror"
        window.show_on = ("MISSING",)
        window.watch()
        error = window.get_visible_dialog()
        assert error.get_heading() == "No selected screen is connected"
        assert "MISSING" not in error.get_body() and window.process is None
        error.force_close()
        until(lambda: not window.get_visible_dialog())
        window.show_on = saved.show_on
        if real.player:
            window.paused.set_active(True)
            window.watch()
            until(lambda: not window.get_visible() and panorama(), timeout=40)

            def lit(which):
                frame = subprocess.check_output(["grim", "-t", "ppm", "-o", which, "-"], timeout=5)
                return any(frame.split(b"\n", 3)[-1])

            until(lambda: lit(left) and not lit(right), timeout=8)
            sway(f"focus output {right}")
            key("Escape")
            until(lambda: window.get_mapped() and window.process is None, timeout=8)
            assert window.scene() == replace(saved, paused=True)
            assert window.get_visible_dialog() is None
            assert all(name.encode() not in window.diagnostics for name in (left, right))
            print(
                "Native Mirror shows the selected screen and accepts Escape from the black screen"
            )
        dialog = edit()
        dialog.reset.emit("clicked")
        close(dialog, dialog.apply)
        assert not window.show_on

        def measure():
            dialog.measure.emit("clicked")
            until(lambda: dialog.editor and dialog.editor.diagram.get_width() > 0, timeout=4)
            assert window.get_visible_dialog() == dialog.editor
            return dialog.editor

        def place(editor):
            editor.width.grab_focus()
            editor.width.select_region(0, -1)
            typed = subprocess.Popen(["wtype", "-s", "150", "480", "-k", "Tab"])
            until(lambda: typed.poll() is not None and editor.width.get_value() == 480, timeout=4)
            assert typed.returncode == 0
            editor.top.set_value(40)
            assert editor.width.get_subtitle() == "Height · 270 mm"
            tile = editor.diagram.layout()[1].screen
            editor.diagram.press(None, 1, tile.x + tile.width / 2, tile.y + tile.height / 2)
            assert editor.selector.get_selected() == 1
            editor.width.set_value(320)
            editor.left.set_value(479)
            assert not editor.done.get_sensitive() and "overlap" in editor.note.get_text()
            editor.left.set_value(501)
            assert editor.done.get_sensitive()
            editor.left.set_text("500")
            assert editor.width.get_subtitle() == "Height · 200 mm"
            editor.done.emit("clicked")
            until(lambda: not dialog.editor, timeout=4)
            assert window.get_visible_dialog() == dialog and dialog.measurements
            a, b = dialog.diagram.layout()
            assert a.film == b.film
            assert abs((b.screen.x - a.screen.x) / a.screen.width - 500 / 480) < 1e-7
            # The taller measured diagram must leave both rows visible
            # when the window has room for them.
            scroll = dialog.get_child().get_content().get_vadjustment()
            assert scroll.get_upper() <= scroll.get_page_size(), "measurement hid a screen row"

        window.display_mode.set_selected(2)
        with patch.dict(os.environ, SCREEN_QUERY="sizes"):
            dialog = edit()
            until(dialog.measure.get_sensitive, timeout=4)
            editor = measure()
            editor.width.set_value(700)
            key("Escape")
            until(lambda: not dialog.editor, timeout=4)
            assert not dialog.measurements
            place(measure())
            close(dialog, dialog.cancel)
            assert not window.scene().measurements
            dialog = edit()
            place(measure())
            close(dialog, dialog.apply)
            marks = window.scene().measurements
            assert [m.value() for m in marks] == [left + ",0,40,480,270", right + ",500,0,320,200"]
            window.apply_opening(SCENES[-1].scene, SCENES[-1])
            assert window.scene().measurements == marks
            assert window.scene().watch("state").count("--screen-mm") == 2
            assert not any(s in a for s in (left, right) for a in window.scene().opening())
            window.display_mode.set_selected(3)
            dialog = edit()
            assert not dialog.measure.get_visible() and not dialog.automatic.get_visible()
            assert "--screen-mm" not in window.scene().watch("state")
            close(dialog, dialog.apply)
            window.display_mode.set_selected(2)
            dialog = edit()
            editor = measure()
            assert editor.width.get_value() == 480
            sway(f"output {right} pos 1980 0")
            until(lambda: editor.changed_layout and not editor.done.get_sensitive(), timeout=5)
            assert "Screens changed" in editor.note.get_text()
            editor.cancel.emit("clicked")
            until(lambda: not dialog.editor, timeout=4)
            sway(f"output {right} pos 1920 0")
            until(lambda: dialog.logical[1].area.x == 1920 and dialog.query is None, timeout=5)
            assert dialog.measurements == marks
            if real.player:
                # Put a new output first in the desktop order. Leave it
                # dark and check that clicks still reach the numbered row.
                sway("create_output")
                until(lambda: len(dialog.names) == 3, timeout=5)
                extra = next(n for n in dialog.names if n not in (left, right))
                try:
                    sway(f"output {extra} mode 1280x720 pos -1280 0")
                    until(
                        lambda: dialog.names == (extra, left, right) and dialog.query is None,
                        timeout=5,
                    )
                    assert "Desktop layout" in dialog.caption.get_text()
                    dialog.checks[0].set_active(False)
                    assert dialog.diagram.indices == [1, 2]
                    tile = dialog.diagram.layout()[0].screen
                    dialog.diagram.press(None, 1, tile.x + tile.width / 2, tile.y + tile.height / 2)
                    assert dialog.picked == {right}
                    dialog.checks[1].set_active(True)
                    assert dialog.diagram.indices == [1, 2]
                    dialog.reset.emit("clicked")
                finally:
                    sway(f"output {extra} disable")
                until(lambda: dialog.names == (left, right) and dialog.query is None, timeout=6)
                assert dialog.caption.get_text() == "Measured layout"
            dialog.automatic.emit("clicked")
            close(dialog, dialog.apply)
            assert not window.scene().measurements
            assert "--screen-mm" not in window.scene().watch("state")
        print("Measured gaps stay local to Panorama, cancel, reset and follow the connectors")
        if not real.player:
            with patch.dict(os.environ, SCREEN_QUERY="stall"):
                window.screens.emit("clicked")
                dialog = window.get_visible_dialog()
                until(lambda: dialog.query is not None, timeout=4)
                close(dialog, dialog.cancel)
        print(
            "The map follows rotation and hotplug, cancels edits and preserves local display choices"
        )
    finally:
        if window.process:
            window.process.force_exit()
            window.process.wait()
        window.destroy()
        sway(f"output {right} enable transform normal pos 1920 0")


def release_during_resize(app, studio, options, until):
    """Closing a dialog can finish inside the allocation of a shrinking window."""
    glib = studio["GLib"]
    window = studio["Studio"](app, options)
    window.present()
    until(lambda: window.is_active() and window.get_width() > 0)
    try:
        resize(window, until, 908, 714)
        window.record()
        dialog = window.get_visible_dialog()
        until(lambda dialog=dialog: dialog.get_mapped() and dialog.get_width() > 0)
        alive = dialog.weak_ref()
        checked = []

        def unmapped(*_):
            # Check on the way out of this allocation, before a normal idle
            # can release the dialog. It must then go away on its own.
            glib.idle_add(
                lambda: checked.append(alive() is not None), priority=glib.PRIORITY_HIGH_IDLE
            )

        dialog.connect("unmap", unmapped)
        dialog.close()
        del dialog
        resize(window, until, 320, 360)
        until(lambda: checked and alive() is None, timeout=4)
        assert checked == [True], "the closing dialog vanished during allocation"
        assert window.get_visible_dialog() is None
        print("A resize can finish the closing animation and then release the dialog")
    finally:
        window.destroy()


def reflow_controls(app, studio, options, until):
    from openings import SCENES

    window = studio["Studio"](app, options)
    window.present()
    until(lambda: window.is_active() and window.get_width() > 0)
    try:
        opening = SCENES[0]
        window.apply_opening(opening.scene, opening)
        for row in (window.pace, window.spectacles, window.season):
            for narrow in (True, False):
                row.set_use_subtitle(narrow)
                assert window.opening == opening, "a layout change left the gallery opening"
                assert window.scene() == opening.scene
        window.spectacles.set_selected(3)
        assert window.opening is None and window.scene().spectacles == "The Eclipse"
        before = window.scene()
        window.pace.set_selected(1)
        for narrow in (True, False):
            window.pace.set_use_subtitle(narrow)
            assert window.scene().fixed and window.scene().spectacles == "None"
        window.pace.set_selected(0)
        assert window.scene() == before, "resizing during Gentle lost the previous camera or cue"
        window.light.set_selected(list(studio["LIGHT"]).index("Calendar"))
        window.season.set_selected(list(studio["SEASONS"]).index("Follow date"))
        expected = window.scene()
        resize(window, until, 320, 360)
        # A resize can allocate the new window before Adw applies the
        # breakpoint. Wait for the columns to reflow in both directions.
        until(
            lambda: window.poster.get_width() > window.get_width() / 2 and window.get_focus(),
            timeout=4,
        )
        assert window.season.get_subtitle() == "Follow date"
        assert window.scene() == expected
        small_highlights(window, until)
        assert window.season.grab_focus()
        for key, target in (("Home", "Original"), ("End", "Follow date")):
            for press in ("Return", key, "Return"):
                proc = subprocess.Popen(["wtype", "-s", "160", "-k", press])
                until(lambda proc=proc: proc.poll() is not None, timeout=4)
                assert proc.returncode == 0
            until(lambda name=target: window.season.get_subtitle() == name, timeout=4)
            assert window.scene() == replace(expected, season=target)
        resize(window, until, 908, 714)
        until(lambda: 0 < window.poster.get_width() < window.get_width() / 2, timeout=4)
        assert window.scene() == expected
        adjustment = window.overlay.get_child().get_vadjustment()
        assert adjustment.get_upper() <= adjustment.get_page_size(), "Calendar needs to scroll"
        print("Narrow and wide layouts keep the gallery timing and pre-Gentle direction")
    finally:
        window.destroy()
