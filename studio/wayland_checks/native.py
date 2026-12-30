"""Checks that need the real player and its pack."""

import fcntl
import json
import os
import subprocess
from dataclasses import replace
from unittest.mock import Mock, patch

from audio import SINK
from wayland_checks.helpers import apply_dialog, check_movie, choose, panorama, viewfinder


def stalled_encoder(root, window, picker, settings, until):
    # A child stuck before reading its first frame must die with the player.
    encoder = root / "ffmpeg"
    encoder.write_text("""#!/usr/bin/env python3
import fcntl
from pathlib import Path
import time
with Path.home().joinpath('encoding').open('w') as handle:
    fcntl.flock(handle, fcntl.LOCK_EX)
    Path.home().joinpath('started').touch()
    time.sleep(45)
""")
    encoder.chmod(0o700)
    try:
        choose(window, picker, settings)
        until((root / "started").exists)
        recording = window.process
        assert not window.open_file(root / "Another scene.json")
        assert recording is not None and window.process is recording
        with (root / "encoding").open() as handle:

            def exited():
                try:
                    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    return True
                except BlockingIOError:
                    return False

            assert not exited()
            window.progress.close()
            until(lambda: window.process is None and exited())
    finally:
        encoder.unlink()


def save_turn(app, studio, root, real, until):
    """Use the real time field and Save action. Substitute only the local chooser."""
    from check_capture import pixels, turn_frames
    from openings import SCENES

    window = studio["Studio"](app, real)
    window.present()
    until(lambda: window.is_active() and window.get_width() > 0)

    def type_keys(*args):
        keys = subprocess.Popen(["wtype", "-s", "150", "-d", "25", *args])
        until(lambda: keys.poll() is not None, timeout=5)
        assert keys.returncode == 0

    def save(text, scene, target):
        type_keys("-M", "ctrl", "s", "-m", "ctrl")
        until(lambda: window.get_visible_dialog() is not None)
        dialog = window.get_visible_dialog()
        dialog.offset.grab_focus()
        dialog.offset.select_region(0, -1)
        type_keys(text)
        assert dialog.offset.get_text() == text and dialog.save.get_sensitive()
        picker = Mock()
        picker.save_finish.return_value = studio["Gio"].File.new_for_path(str(target))
        with patch.object(studio["Gtk"], "FileDialog", return_value=picker):
            dialog.save.emit("clicked")
        _, _, finish, request = picker.save.call_args.args
        assert request[1] == studio["Export"](scene, "still", float(text))
        finish(picker, None, request)
        until(lambda: window.process is None, timeout=120)
        assert not window.get_visible_dialog() and window.scene() == scene
        assert not list(root.glob(".fjord-still-*"))

    try:
        window.apply_opening(SCENES[0].scene)
        for count in (2048, 0):
            window.flock.set_selected(studio["FLOCKS"].index(count))
            for fixed in (False, True):
                window.fixed.set_active(fixed)
                scene = replace(SCENES[0].scene, flock=count, fixed=fixed)
                assert window.scene() == scene
                frames = turn_frames(real.player, real.pack, scene)
                for text in ("0", "19.5"):
                    target = root / f"Turn {fixed}-{count}-{text}.png"
                    save(text, scene, target)
                    assert pixels(target) == frames[float(text)], (count, fixed, text)
                print(
                    f"Ctrl+S at 0 and 19.5 s matches continuous flight, flock={count}, fixed={fixed}"
                )
    finally:
        if window.process:
            window.process.force_exit()
            window.process.wait()
        window.destroy()


def matched(root, window, player, pack, until, picker, studio):
    from openings import SEASONAL, camera_view

    # All audio goes to a private byte sink, including on a misconfigured host.
    sink = root / "pw-cat"
    sink.write_text("#!/usr/bin/env python3\n" + SINK)
    sink.chmod(0o700)
    os.environ["PATH"] = str(root) + os.pathsep + os.environ["PATH"]
    window.options.player = str(player)
    window.options.pack = pack
    window.seed.set_value(9801)
    window.flock.set_selected(3)
    window.display_mode.set_selected(2)
    window.audio.set_active(True)
    window.mixer.emit("clicked")
    dialog = window.get_visible_dialog()
    for scale, value in zip(dialog.sliders, (73, 32, 90), strict=True):
        scale.set_value(value)
    apply_dialog(dialog, window, until)
    window.set_highlights(61, soft_light=True)
    window.set_speed(63)
    initial = window.scene()
    assert initial.flock == 8192 and initial.mix == (73, 32, 90)
    window.watch()
    until(lambda: any(p.stat().st_size >= 19200 for p in root.glob("*.pcm")))
    until(panorama)
    assert not window.get_visible()
    subprocess.run(["swaymsg", "-q", '[app_id="murmuration"] focus'], check=True, timeout=4)
    subprocess.run(["wtype", "-s", "150", "-k", "Escape"], check=True, timeout=4)
    until(lambda: window.get_mapped() and window.process is None)
    assert window.scene() == initial and window.get_visible_dialog() is None
    (pcm,) = root.glob("*.pcm")
    assert any(pcm.read_bytes())
    (state,) = (root / "state/murmuration").glob("fjord-9801-*.json")
    saved = state.read_bytes()
    assert json.loads(saved)["clock"]["simulation_steps"] > 0
    print("Native panorama, one audio stream, Escape and persistent weather passed")

    # The standalone preview shares the live weather and panorama. F12 is
    # just a dismissal key here, even if the next Watch starts paused.
    audio_size = pcm.stat().st_size
    window.paused.set_active(True)
    window.motion_wake.activate(None)
    window.lookup_action("idle").activate(None)
    until(lambda: not window.get_visible() and panorama())
    subprocess.run(["swaymsg", "-q", '[app_id="murmuration"] focus'], check=True, timeout=4)
    subprocess.run(["wtype", "-s", "160", "-k", "F12"], check=True, timeout=4)
    until(lambda: window.process is None and window.get_mapped(), timeout=5)
    assert window.get_visible_dialog() is None and window.scene() == replace(initial, paused=True)
    assert list(root.glob("*.pcm")) == [pcm] and pcm.stat().st_size == audio_size
    assert window.diagnostics == b"ready\n"
    window.paused.set_active(False)
    window.motion_wake.activate(None)
    previous = json.loads(saved)["clock"]["simulation_steps"]
    saved = state.read_bytes()
    assert json.loads(saved)["clock"]["simulation_steps"] > previous
    assert window.scene() == initial
    print("Idle preview dismissed by F12 returns without a picture or sound")

    # The saved still is a fresh directed rendering with no changes to state.
    window.weather.set_selected(1)
    path = root / "still.png"
    with patch.object(studio["Gtk"], "FileDialog", return_value=picker):
        window.save()
        window.get_visible_dialog().save.emit("clicked")
        _, _, complete, request = picker.save.call_args.args
        scene, offset = request[1].scene, request[1].offset
        assert scene.weather == "Fair" and scene.spectacles == "The Eclipse"
        assert scene.flock == 8192
        assert offset == 12.6
        complete(picker, None, request)
    # This is an offline render. The 8,192 birds fly every steering tick
    # through the approach even on a slow or busy host.
    until(lambda: window.process is None, timeout=120)
    assert window.get_visible_dialog() is None
    data = path.read_bytes()
    assert data.startswith(bytes.fromhex("89504e470d0a1a0a"))
    assert data[16:24] == bytes.fromhex("0000078000000438")
    reference = root / "reference.png"
    subprocess.run(
        [
            player,
            "still",
            "--pack",
            pack,
            "--size",
            "1920x1080",
            "--flock",
            "8192",
            "--cue",
            "eclipse",
            "--weather",
            "fair",
            "--highlights",
            "61",
            "--soft-light",
            "--at",
            "12.6",
            "--from-launch",
            "--output",
            reference,
        ],
        check=True,
        timeout=120,
    )
    assert reference.read_bytes() == data and state.read_bytes() == saved
    print("Native still matches the direct 1920 × 1080 render and leaves weather alone")

    clip = root / "Flight over water.mp4"
    picker.save_finish.return_value = studio["Gio"].File.new_for_path(str(clip))
    settings = studio["Export"](window.scene(), "clip", 0.5, 1)
    clip.write_bytes(b"old")
    stalled_encoder(root, window, picker, settings, until)
    assert clip.read_bytes() == b"old" and not list(root.glob(".fjord-clip-*"))
    assert window.get_visible_dialog() is None
    print("Cancel stops a blocked native encoder and keeps the previous clip")
    audio_size = pcm.stat().st_size
    choose(window, picker, settings)
    until(lambda: window.process is None, timeout=120)
    assert window.get_visible_dialog() is None and not list(root.glob(".fjord-clip-*"))
    check_movie(clip)
    assert list(root.glob("*.pcm")) == [pcm] and pcm.stat().st_size == audio_size
    assert window.scene() == settings.scene and state.read_bytes() == saved
    print("Native clip has 30 silent BT.709 frames with no changes to weather or sound")

    location = root / "Evening flight.json"
    picker.save_finish.return_value = studio["Gio"].File.new_for_path(str(location))
    picker.open_finish.return_value = picker.save_finish.return_value
    with patch.object(studio["Gtk"], "FileDialog", return_value=picker):
        window.lookup_action("share").activate(None)
        dialog = window.get_visible_dialog()
        dialog.emit("response", "save")
        dialog.force_close()
        _, _, complete, request = picker.save.call_args.args
        assert request[1].kind == "scene"
        complete(picker, None, request)
        until(lambda: window.process is None)
        assert window.get_visible_dialog() is None
        opening = json.loads(location.read_bytes())
        assert opening["moment_s"] == "7632" and opening["cue"] == "eclipse"
        assert opening["weather"] == "fair" and opening["flock"] == 8192
        assert opening["highlights"] == 61
        assert opening["soft_light"] is True
        assert opening["speed"] == 63
        assert not opening.keys() & {"state", "audio", "mix", "display", "paused", "agent", "path"}
        window.seed.set_value(1)
        window.flock.set_selected(0)
        window.weather.set_selected(0)
        window.spectacles.set_selected(0)
        window.dim.set_active(True)
        window.set_highlights(82, soft_light=False)
        window.set_speed(75)
        window.audio.set_active(False)
        window.display_mode.set_selected(0)

        def load():
            window.lookup_action("open").activate(None)
            _, _, complete, request = picker.open.call_args.args
            complete(picker, None, request)
            until(lambda: window.process is None)

        load()
        assert window.get_visible_dialog() is None
        chosen = window.scene()
        assert chosen.seed == 9801 and chosen.flock == 8192
        assert chosen.weather == "Fair" and chosen.spectacles == "The Eclipse"
        assert chosen.light == "Moonlight" and chosen.dim
        assert chosen.highlights == 61 and chosen.soft_light
        assert chosen.speed == 63
        assert not chosen.audio and chosen.display == "Window" and not chosen.paused
        assert chosen.mix == initial.mix

        def drop(*items):
            files = studio["Gdk"].FileList.new_from_array(items)
            return window.drop.emit("drop", files, 1.0, 1.0)

        local = studio["Gio"].File.new_for_path(str(location))
        assert not drop(local, local) and window.process is None
        window.open_scene()
        assert not drop(local) and window.process is None
        _, cancellation, complete, request = picker.open.call_args.args
        cancellation.cancel()
        complete(picker, None, request)
        assert not window.busy()
        for invalid in (
            studio["Gio"].File.new_for_uri("https://example.invalid/test.json"),
            studio["Gio"].File.new_for_path(str(root / "still.png")),
        ):
            assert not drop(invalid) and window.process is None
            assert window.get_visible_dialog().get_heading() == "Choose a local file"
            assert not drop(local)
            window.get_visible_dialog().force_close()
            until(lambda: window.get_visible_dialog() is None)
        window.seed.set_value(33)
        assert drop(local) and not drop(local)
        until(lambda: window.process is None)
        assert window.get_mapped() and window.scene() == chosen
        assert window.get_visible_dialog() is None and state.read_bytes() == saved
        print("One dropped scene restores controls without starting a flight")
        window.filter_button.emit("clicked")
        dialog = window.get_visible_dialog()
        dialog.choices[1].activate()  # Locally exclude the directed Eclipse.
        dialog.apply.emit("clicked")
        until(lambda: window.get_visible_dialog() is None)
        location.write_text(json.dumps({**opening, "exclude": ["passage", "last"]}))
        assert drop(local)
        until(lambda: window.process is None)
        assert window.scene().exclude == {"eclipse", "passage", "last"}
        assert window.scene().light == "Moonlight" and window.scene().spectacles == "Occasional"
        choose(window, picker, studio["Export"](window.scene(), "scene"))
        until(lambda: window.process is None)
        filtered = json.loads(location.read_bytes())
        assert filtered["cue"] is None and filtered["moment_s"] == "7632"
        assert filtered["exclude"] == ["eclipse", "passage", "last"]
        print("Dropped and local exclusions combine without changing the chosen light")
        window.pace.set_selected(1)
        window.set_highlights(37)
        window.set_speed(33)
        load()
        assert window.scene().gentle and window.scene().fixed
        assert window.scene().speed == 33
        assert window.scene().highlights == 37
        assert window.scene().spectacles == "None"
        assert window.scene().exclude == {"eclipse", "passage", "last"}
        assert not window.lookup_action("spectacles").get_enabled()
        before = window.scene()
        for contents in (json.dumps({**opening, "pack": "other"}), "a" * 8193):
            location.write_text(contents)
            load()
            assert window.get_visible_dialog().get_heading() == "Could not open scene"
            assert window.scene() == before
            window.get_visible_dialog().force_close()
            until(lambda: window.get_visible_dialog() is None)
        assert state.read_bytes() == saved and not list(root.glob(".fjord-scene-*"))
    print("Scene round trip keeps local comfort and rejects mismatched or oversize files")

    # Capture from a frozen private request after changing the controls.
    # The local pair here is the fictional inlet, so the pictures must match.
    dated = studio["Scene"](
        light="Calendar", custom_time=5376900, season="Follow date", weather="Fair", fixed=True
    )
    private = replace(dated, location=(62, -6))
    window.pace.set_selected(0)
    window.filter_button.emit("clicked")
    dialog = window.get_visible_dialog()
    dialog.all.emit("clicked")
    dialog.apply.emit("clicked")
    until(lambda: window.get_visible_dialog() is None)
    window.dim.set_active(False)
    window.set_highlights(100, soft_light=False)
    window.set_speed(100)
    window.mixer.emit("clicked")
    dialog = window.get_visible_dialog()
    dialog.presets["Original"].emit("clicked")
    apply_dialog(dialog, window, until)
    window.spectacles.set_selected(0)
    window.apply_opening(dated)
    window.location = private.location
    assert window.scene() == private
    calendar_file = root / "Moon.json"
    picker.save_finish.return_value = studio["Gio"].File.new_for_path(str(calendar_file))
    choose(window, picker, studio["Export"](dated, "scene"))
    until(lambda: window.process is None)
    opening = json.loads(calendar_file.read_bytes())
    assert opening["calendar"] is True and opening["moment_s"] == "5376900"
    assert opening["season"] == "calendar"
    assert not opening.keys() & {"location", "observer", "latitude", "longitude"}
    window.launch(["scene", "--replay", str(calendar_file)])
    until(lambda: window.process is None)
    assert window.scene() == dated and window.get_visible_dialog() is None
    picker.save_finish.return_value = studio["Gio"].File.new_for_path(str(path))
    choose(window, picker, studio["Export"](private, "still"))
    until(lambda: window.process is None, timeout=120)
    assert window.get_visible_dialog() is None
    subprocess.run(
        [player, "still", "--pack", pack, "--replay", calendar_file, "--output", reference],
        check=True,
        timeout=120,
    )
    assert path.read_bytes() == reference.read_bytes() and state.read_bytes() == saved
    assert window.scene() == dated
    print("Private sky input matches the fictional coordinates and stays out of scene files")

    window.location = private.location
    dialog = viewfinder(window, until)
    picture = dialog.finder.picture
    assert (picture.get_width(), picture.get_height()) == (960, 540)
    dialog.sizes.set_selected(1)
    until(lambda: window.process is None and dialog.sizes.get_selected() == 1, timeout=120)
    picture = dialog.finder.picture
    assert (picture.get_width(), picture.get_height()) == (540, 960)
    assert not list(root.glob(".fjord-preview-*"))
    for scale, level in zip(dialog.scales, (150, 25, 75), strict=True):
        scale.set_value(level)
    dialog.apply.emit("clicked")
    until(lambda: window.get_visible_dialog() is None)
    assert window.scene().location == private.location
    window.location = None
    framed = window.scene()
    assert "150,25,75" in framed.opening()
    picker.save_finish.return_value = studio["Gio"].File.new_for_path(str(calendar_file))
    choose(window, picker, studio["Export"](framed, "scene"))
    until(lambda: window.process is None)
    assert json.loads(calendar_file.read_bytes())["framing"] == [150, 25, 75]
    window.apply_opening(dated)
    assert window.scene() == dated
    window.launch(["scene", "--replay", str(calendar_file)])
    until(lambda: window.process is None)
    assert window.scene() == framed and state.read_bytes() == saved
    assert list(root.glob("*.pcm")) == [pcm] and pcm.stat().st_size == audio_size
    print("A private preview stays silent and a framed opening restores the camera")

    window.weather.set_selected(1 + studio["FRONTS"].index("Changing"))
    assert "clock" in window.weather.get_subtitle()
    changing = window.scene()
    assert "--state" not in changing.watch("weather")
    with patch.object(studio["Gtk"], "FileDialog", return_value=picker):
        window.save_scene()
        dialog = window.get_visible_dialog()
        dialog.emit("response", "save")
        dialog.force_close()
        _, _, complete, request = picker.save.call_args.args
        assert request[1].scene == changing
        complete(picker, None, request)
        until(lambda: window.process is None)
    assert json.loads(calendar_file.read_bytes())["weather"] == "changing"
    window.weather.set_selected(0)
    window.launch(["scene", "--replay", str(calendar_file)])
    until(lambda: window.process is None)
    assert window.scene() == changing and state.read_bytes() == saved
    print("Changing weather saves and reopens without a checkpoint")

    for item in SEASONAL:
        choose(window, picker, studio["Export"](item.scene, "scene"))
        until(lambda: window.process is None)
        assert window.open_file(calendar_file)
        until(lambda: window.process is None)
        assert window.opening == camera_view(item, True)
        assert window.scene() == replace(item.scene, fixed=True)
        assert window.still_time(window.scene()) == item.second
    assert state.read_bytes() == saved
    print("A renamed seasonal scene restores its picture and timing with Fixed camera on")

    from openings import WEATHER

    for item in WEATHER:
        choose(window, picker, studio["Export"](item.scene, "scene"))
        until(lambda: window.process is None)
        data = json.loads(calendar_file.read_bytes())
        assert data["weather_minute"] == item.scene.weather_minute
        assert window.open_file(calendar_file)
        until(lambda: window.process is None)
        assert window.scene() == replace(item.scene, fixed=True)
        assert window.opening == camera_view(item, True)
        assert window.away.selected == item.scene.weather_minute
    assert state.read_bytes() == saved
    print("The six weather visits reopen a renamed file without changing the live checkpoint")
