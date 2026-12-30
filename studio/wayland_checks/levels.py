"""Flight speed, highlights and sound levels."""

import json
import subprocess
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import patch

from wayland_checks.helpers import apply_dialog, resize


def speed_controls(window, until):
    original = window.scene()
    window.speed_button.emit("clicked")
    dialog = window.get_visible_dialog()
    until(dialog.scale.is_focus)
    for speed in (50, 25, 100, 75):
        dialog.presets[speed].emit("clicked")
        assert dialog.speed == speed and dialog.value.get_text() == f"{speed}%"
    dialog.close()
    until(lambda: window.get_visible_dialog() is None)
    assert window.scene() == original
    window.speed_button.emit("clicked")
    dialog = window.get_visible_dialog()
    until(dialog.scale.is_focus)
    dialog.scale.set_value(64)
    keys = subprocess.Popen(["wtype", "-s", "160", "-d", "65", "-k", "Left", "-k", "Return"])
    until(lambda: window.get_visible_dialog() is None)
    assert keys.wait(timeout=4) == 0
    assert window.scene() == replace(original, speed=63)
    assert "63%" in window.pace.get_subtitle()
    window.pace.set_selected(1)
    assert window.scene().rate == 0.48 and "48%" in window.pace.get_subtitle()
    window.speed_button.emit("clicked")
    dialog = window.get_visible_dialog()
    assert dialog.speed == 63 and "4.8 s" in dialog.example.get_text()
    dialog.presets[25].emit("clicked")
    assert "2.5 s" in dialog.example.get_text()
    apply_dialog(dialog, window, until)
    assert window.scene().rate == 0.25 and "25%" in window.pace.get_subtitle()
    window.pace.set_selected(0)
    assert window.scene() == replace(original, speed=25)
    window.speed_button.emit("clicked")
    dialog = window.get_visible_dialog()
    dialog.presets[100].emit("clicked")
    apply_dialog(dialog, window, until)
    assert window.scene() == original and not window.pace.get_subtitle()
    print("Flight speed cancels, trims by keyboard and works independently of Gentle")


def small_highlights(window, until):
    original = window.scene()
    window.limiter.emit("clicked")
    dialog = window.get_visible_dialog()
    until(lambda: dialog.scale.is_focus() and dialog.scale.get_width() > 0)
    dialog.soften.set_active(True)
    dialog.scale.set_value(61)

    def visible(widget):
        valid, rect = widget.compute_bounds(window)
        return valid and 0 <= rect.get_y() < rect.get_y() + rect.get_height() <= window.get_height()

    # Let the bottom sheet finish sliding into place.
    until(
        lambda: all(
            visible(w) for w in (dialog.picture, dialog.example, dialog.scale, dialog.soften)
        ),
        4,
    )
    assert dialog.picture.get_width() >= 160 and dialog.picture.get_height() >= 90
    dialog.close()
    until(lambda: window.get_visible_dialog() is None)
    assert window.scene() == original


def highlight_controls(window, until):
    def apply(dialog):
        until(dialog.apply.get_mapped)
        dialog.apply.emit("clicked")
        until(lambda: not window.get_visible_dialog())

    original = window.scene()
    window.limiter.emit("clicked")
    dialog = window.get_visible_dialog()
    until(dialog.scale.is_focus)
    assert dialog.limit == 100 and not dialog.reset.get_sensitive()
    assert not dialog.soften.get_active()
    picture = dialog.picture.get_paintable()
    assert picture and picture.get_width() == 320
    dialog.scale.set_value(1)
    assert dialog.picture.get_paintable() != picture and dialog.value.get_text() == "1%"
    dialog.reset.emit("clicked")
    assert dialog.limit == 100
    dialog.show_cue("low-sun")
    low_sun = dialog.rgb
    dialog.soften.set_active(True)
    assert dialog.example.get_selected_item().get_string() == "The Passage"
    for name in ("passage", "eclipse"):
        dialog.show_cue(name)
        soft = dialog.rgb
        dialog.soften.set_active(False)
        assert dialog.rgb != soft and soft != low_sun
        dialog.soften.set_active(True)
        assert dialog.rgb == soft
    dialog.show_cue("low-sun")
    assert dialog.rgb == low_sun
    dialog.scale.set_value(76)
    dialog.close()
    until(lambda: window.get_visible_dialog() is None)
    assert window.scene() == original
    window.limiter.emit("clicked")
    dialog = window.get_visible_dialog()
    dialog.scale.set_value(61)
    dialog.soften.set_active(True)
    apply(dialog)
    assert window.scene().highlights == 61 and not window.scene().dim
    assert window.scene().soft_light
    assert "61%" in window.dim.get_subtitle() and "Softer" in window.dim.get_subtitle()
    window.dim.set_active(True)
    assert window.scene().highlights == 61 and window.scene().soft_light
    window.dim.set_active(False)
    window.limiter.emit("clicked")
    dialog = window.get_visible_dialog()
    assert dialog.limit == 61
    dialog.reset.emit("clicked")
    assert dialog.soften.get_active()
    apply(dialog)
    assert window.scene() == replace(original, soft_light=True)
    assert window.dim.get_subtitle() == "Softer light changes"
    window.limiter.emit("clicked")
    dialog = window.get_visible_dialog()
    dialog.soften.set_active(False)
    apply(dialog)
    assert window.scene() == original and not window.dim.get_subtitle()
    print("Highlight limits, softer spectacle light and Dim light work independently")


def clip_sound_controls(app, studio, options, until):
    Gtk = studio["Gtk"]
    window = studio["Studio"](app, options)
    window.present()
    until(lambda: window.is_active() and window.get_width() > 0)
    resize(window, until, 320, 360)

    def reachable(widget):
        ok, area = widget.compute_bounds(window)
        if not ok or area.get_height() <= 0:
            return False
        x = area.get_x() + area.get_width() / 2
        y = area.get_y() + area.get_height() / 2
        hit = Gtk.Widget.pick(window, x, y, Gtk.PickFlags.DEFAULT)
        return hit and (hit == widget or hit.is_ancestor(widget))

    try:
        window.mix = (30, 30, 100)
        window.audio.set_active(True)
        initial = window.scene()
        window.save("clip", "0:19:15")
        editor = window.get_visible_dialog()
        until(lambda: editor.play.get_mapped() and editor.play.get_width() > 0)
        assert editor.clip_mix is None and "Silent" in editor.heading.get_subtitle()

        def sound_fits():
            _, row = editor.mix_button.compute_bounds(editor)
            _, foot = editor.hint.compute_bounds(editor)
            return reachable(editor.mix_button) and row.get_y() + row.get_height() <= foot.get_y()

        until(lambda: reachable(editor.frame_rate) and sound_fits(), 4)
        # Choose a rate on the narrow sheet without also activating the
        # picture size menu or moving the sound controls below the footer.
        editor.sizes.set_selected(4)  # Double wide has the longest label.
        for direction, fps in (("Down", 60), ("Up", 30)):
            assert editor.frame_rate.grab_focus()
            keys = ["-k", "space", "-k", direction, "-k", "Return"]
            select = subprocess.Popen(["wtype", "-s", "150", "-d", "100", *keys])
            until(lambda: select.poll() is not None and editor.placement.fps == fps, 4)
            assert select.returncode == 0 and editor.sizes.get_selected() == 4
            assert editor.frame_rate.get_selected_item().get_string() == f"{fps} fps"
            assert sound_fits()
        editor.sizes.set_selected(0)
        editor.sound.set_active(True)
        assert editor.clip_mix == initial.mix
        editor.mix_button.emit("clicked")
        mixer = window.get_visible_dialog()
        widgets = [*mixer.sliders, *mixer.presets.values()]
        until(lambda: all(reachable(w) for w in widgets), 4)
        for scale in mixer.sliders:
            scale.set_value(0)
        assert not mixer.get_response_enabled("apply")
        mixer.close()
        until(lambda: window.get_visible_dialog() == editor)
        assert editor.clip_mix == initial.mix
        editor.sound.set_active(False)
        assert editor.clip_mix is None
        chord = subprocess.Popen(["wtype", "-s", "120", "-M", "ctrl", "-k", "m", "-m", "ctrl"])
        until(lambda: chord.poll() is not None and window.get_visible_dialog() != editor)
        assert chord.returncode == 0
        mixer = window.get_visible_dialog()
        mixer.presets["Shore"].emit("clicked")
        mixer.emit("response", "apply")
        mixer.force_close()
        until(lambda: window.get_visible_dialog() == editor)
        assert editor.clip_mix == (100, 40, 30) and "Stereo" in editor.heading.get_subtitle()
        editor.hold_light()
        editor.sound.set_active(False)
        assert editor.heading.get_subtitle() == "Silent · Light held"
        assert "Silent" in editor.heading.get_tooltip_text()
        editor.sound.set_active(True)
        assert editor.heading.get_subtitle() == "Stereo · Light held"
        assert "Stereo" in editor.heading.get_tooltip_text()
        with patch.object(window, "pick") as picker:
            editor.save.emit("clicked")
        request = picker.call_args.args[1]
        assert request.clip_mix == (100, 40, 30)
        assert request.still_at(3).clip_mix is None
        report = b"shot-clip\nshot-rewind\nshot-forward\nshot-ready\n"
        old = studio["HeldShot"].reported(request.shot, None, request.offset, report)
        current = studio["HeldShot"].reported(
            request.shot, None, request.offset, b"shot-mix\n" + report
        )
        take = SimpleNamespace(
            request=request,
            output="file.mp4",
            dimensions=request.size.dimensions,
            frame=False,
            playback=True,
        )
        assert old.clip and not old.mix and old.request(take) is None
        assert json.loads(current.request(take)[0])["clip_mix"] == [100, 40, 30]
        recent = studio["HeldShot"].reported(
            request.shot, None, request.offset, b"shot-60\nshot-mix\n" + report
        )
        take.request = replace(request, fps=60)
        assert current.request(take) is None
        assert json.loads(recent.request(take)[0])["fps"] == 60
        take.request = request
        take.frame, take.playback = True, None
        assert "clip_mix" not in json.loads(current.request(take)[0])
        assert old.request(take) == current.request(take)
        # A slow 60 fps exposure halfway between legacy ticks needs the
        # newer clock, even when the request itself is for a still.
        take.request = replace(request, offset=117037 / 6000, kind="still", clip_mix=None)
        assert old.request(take) is None and current.request(take) is None
        at = json.loads(recent.request(take)[0])
        assert at.get("advance_to", at.get("rewind_to")) == "0:19:15.185"
        assert "fps" not in at and "seconds" not in at
        assert window.scene() == initial
        until(lambda: window.get_visible_dialog() is None)
        window.mix = (0, 0, 0)
        window.record()
        editor = window.get_visible_dialog()
        assert editor.clip_mix is None
        editor.sound.set_active(True)
        until(lambda: window.get_visible_dialog() != editor)
        mixer = window.get_visible_dialog()
        assert not mixer.get_response_enabled("apply") and editor.clip_mix is None
        mixer.close()
        until(lambda: window.get_visible_dialog() == editor)
        assert editor.clip_mix is None
        editor.close()
        until(lambda: window.get_visible_dialog() is None)
        print("One clip can use its own mix without changing Watch, stills or the next recording")
    finally:
        window.destroy()


def sound_controls(window, studio, until):
    original = window.scene()
    window.mixer.emit("clicked")
    dialog = window.get_visible_dialog()
    assert dialog.levels() == studio["ORIGINAL_MIX"]
    dialog.presets["Shore"].emit("clicked")
    assert dialog.levels() == (100, 40, 30)
    dialog.close()
    until(lambda: window.get_visible_dialog() is None)
    assert window.scene() == original
    window.mixer.emit("clicked")
    dialog = window.get_visible_dialog()
    dialog.presets["Flight"].emit("clicked")
    apply_dialog(dialog, window, until)
    assert window.scene().mix == (30, 30, 100) and not window.scene().audio
    assert "--mix" not in window.scene().watch("weather")
    window.audio.set_active(True)
    assert "30,30,100" in window.scene().watch("weather")
    with patch.object(window.overlay, "add_toast") as notify:
        window.watch()
        until(lambda: not window.get_visible())
        until(lambda: window.process is None and window.get_mapped())
        notify.assert_called_once()
        assert "Sound unavailable" in notify.call_args.args[0].get_title()
    assert window.get_visible_dialog() is None and window.scene().audio
    window.mixer.emit("clicked")
    dialog = window.get_visible_dialog()
    assert dialog.levels() == (30, 30, 100)
    for scale in dialog.sliders:
        scale.set_value(0)
    apply_dialog(dialog, window, until)
    assert window.audio.get_subtitle() == "All layers muted" and window.scene().audio
    window.audio.set_active(False)
    window.mixer.emit("clicked")
    dialog = window.get_visible_dialog()
    assert dialog.levels() == (0, 0, 0)
    dialog.presets["Original"].emit("clicked")
    apply_dialog(dialog, window, until)
    assert window.scene() == original
    print("Sound presets, individual levels and Cancel leave playback opt-in")


def flight_controls(window):
    for index, count in enumerate((1024, 2048, 4096, 8192)):
        window.flock.set_selected(index)
        assert window.scene().flock == count
    window.flock.set_selected(1)
    window.spectacles.set_selected(3)
    window.pace.set_selected(1)
    assert window.scene().spectacles == "None" and window.scene().fixed
    window.pace.set_selected(0)
    assert window.scene().spectacles == "The Eclipse" and not window.scene().fixed
