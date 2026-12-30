"""Gallery openings, both cameras and the comfort choices they respect."""

import subprocess
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import patch

from wayland_checks.helpers import resize


def illustrated_controls(app, studio, options, until):
    from openings import SCENES, camera_view

    window = studio["Studio"](app, options)

    def capture(kind):
        with patch.object(window, "pick") as pick:
            window.save(kind)
            window.get_visible_dialog().save.emit("clicked")
            until(lambda: window.get_visible_dialog() is None)
            return pick.call_args.args[1]

    window.present()
    until(lambda: window.is_active() and window.get_width() > 0)
    try:
        window.lookup_action("explore").activate(None)
        dialog = window.get_visible_dialog()
        assert len(dialog.choices) == len(SCENES)
        until(dialog.choices[0].is_focus, timeout=4)
        dialog.close()
        until(lambda: window.get_visible_dialog() is None)
        assert window.opening is None and window.scene() == studio["Scene"]()
        for index, item in enumerate(SCENES):
            window.browse.emit("clicked")
            dialog = window.get_visible_dialog()
            until(dialog.choices[max(0, index - 1)].is_focus, timeout=4)
            dialog.choices[index].activate()
            until(lambda: window.get_visible_dialog() is None)
            assert window.scene() == item.scene, item.title
            assert window.opening == item and window.process is None
            assert window.poster.get_child().get_alternative_text() == item.subject
            assert window.poster_title.get_text() == item.title
            assert window.poster_caption.get_visible()
            assert window.still_time(window.scene()) == item.second
        assert capture("still").offset == window.opening.second
        clip = capture("clip")
        assert clip.offset == window.opening.second - 6 and clip.seconds == 12
        window.set_speed(37)
        assert capture("still").offset == window.opening.second
        clip = capture("clip")
        assert clip.seconds == 12 and clip.offset == 57.8
        window.apply_opening(replace(SCENES[0].scene, speed=50))
        assert window.scene().speed == 37 and window.opening == SCENES[0]
        assert capture("clip").offset == 17.3
        window.apply_opening(SCENES[-1].scene, SCENES[-1])
        assert window.scene().spectacles == "Occasional"
        window.set_speed(100)
        window.fixed.set_active(True)
        window.spectacles.set_selected(1)
        for item in (SCENES[0], SCENES[-1]):
            window.apply_opening(item.scene, item)
            assert window.scene().fixed and window.scene().spectacles == "None"
        window.fixed.set_active(False)
        window.apply_opening(SCENES[1].scene, SCENES[1])
        assert not window.scene().fixed
        window.pace.set_selected(1)
        window.dim.set_active(True)
        window.set_highlights(61)
        window.audio.set_active(True)
        window.browse.emit("clicked")
        dialog = window.get_visible_dialog()
        dialog.choices[-1].activate()
        until(lambda: window.get_visible_dialog() is None)
        scene = window.scene()
        assert scene.dim and scene.audio and scene.fixed and scene.gentle
        assert scene.highlights == 61
        assert scene.spectacles == "None" and window.process is None
        clip = capture("clip")
        assert clip.offset < window.opening.second < clip.offset + 0.48 * clip.seconds
        window.set_speed(25)
        assert capture("clip").offset == window.opening.second - 1.5
        window.seed.set_value(314)
        assert window.opening is None and window.still_time(window.scene()) == 0
        assert not window.poster_caption.get_visible()
        window.apply_opening(SCENES[1].scene)
        assert window.opening == camera_view(SCENES[1], True)
        assert window.still_time(window.scene()) == 6.2
        assert window.scene().gentle and window.scene().highlights == 61
        assert window.scene().speed == 25
        print("Local scenes load without playback and keep comfort and sound choices")
    finally:
        window.destroy()


def paired_controls(app, studio, options, until):
    from openings import QUIET, RIDGE, SCENES, WATER, camera_view
    from scene import LIGHT, ROUTES, SPECTACLES

    window = studio["Studio"](app, options)
    window.present()
    until(lambda: window.is_active() and window.get_width() > 0)

    def keys(*actions):
        proc = subprocess.Popen(["wtype", "-s", "165", "-d", "50", *actions])
        until(lambda: proc.poll() is not None, 5)
        assert proc.returncode == 0

    def browse(tab, index):
        window.browse.emit("clicked")
        dialog = window.get_visible_dialog()
        assert dialog.pages.get_visible_child_name() == tab
        until(lambda: dialog.choices[index].is_focus() and dialog.choices[index].get_width(), 4)
        return dialog

    def change(dialog, fixed, index):
        button = dialog.choices[index]
        picture = button.get_child().get_first_child().texture.weak_ref()
        keys("-k", "c")
        until(lambda: dialog.shore.get_active() == fixed and not picture(), 4)
        assert dialog.moving.get_active() != fixed
        assert button.is_focus()

    def select(item):
        keys("-k", "Return")
        until(lambda: not window.get_visible_dialog(), 4)
        assert window.opening == item
        assert window.poster_title.get_text() == item.title
        assert window.poster.get_child().get_alternative_text() == item.subject
        assert window.still_time(window.scene()) == item.second
        assert not window.process and window.scene_mark is None

    try:
        dialog = browse("Flights", 0)
        assert dialog.cameras.get_visible() and dialog.original.get_active()
        change(dialog, True, 0)
        select(camera_view(SCENES[0], True))
        assert window.scene() == camera_view(SCENES[0], True).scene
        dialog = browse("Flights", 0)
        assert dialog.shore.get_active()
        change(dialog, False, 0)
        select(SCENES[0])
        assert not window.scene().fixed

        # Start on a composed fixed view. C should open up the frame and
        # keep this card selected, even though most cards start in flight.
        window.apply_opening(SCENES[3].scene, SCENES[3])
        dialog = browse("Flights", 3)
        assert dialog.original.get_active()
        change(dialog, False, 3)
        select(camera_view(SCENES[3], False))
        assert window.scene() == SCENES[3].scene.other_camera()
        window.fixed.set_active(True)
        assert window.scene() == SCENES[3].scene and window.opening == SCENES[3]
        window.fixed.set_active(False)
        dialog = browse("Flights", 3)
        assert dialog.moving.get_active()
        dialog.original.set_active(True)
        assert dialog.choices[3].is_focus()
        select(SCENES[3])
        dialog = browse("Flights", 3)
        assert dialog.original.get_active()
        keys("-M", "ctrl", "-k", "Page_Up", "-m", "ctrl")
        until(lambda: dialog.pages.get_visible_child_name() == "Quiet", 4)
        until(lambda: dialog.choices[0].is_focus() and dialog.cameras.get_mapped(), 4)
        assert dialog.moving.get_active() and not dialog.original.get_visible()
        keys("-k", "Right")
        until(dialog.choices[1].is_focus, 4)
        change(dialog, True, 1)
        viewport = dialog.pages.get_visible_child().get_child()

        def card_visible():
            card = dialog.choices[1]
            ok, box = card.compute_bounds(viewport)
            return (
                ok
                and card.is_focus()
                and box.get_y() >= -1
                and box.get_y() + box.get_height() <= viewport.get_height() + 1
            )

        # The focused picture moves down a row when the columns collapse.
        for width, height in ((639, 700), (405, 695)):
            resize(window, until, width, height)
            until(card_visible, 4)

        # Scrolling away by hand must not snap the viewport back.
        scroll = viewport.get_vadjustment()
        assert scroll.get_value() > 0
        scroll.set_value(0)
        clock = window.get_frame_clock()
        for _ in range(2):
            frame = clock.get_frame_counter()
            window.queue_draw()
            until(lambda frame=frame: clock.get_frame_counter() > frame, 4)
        assert scroll.get_value() == 0 and not card_visible()
        resize(window, until, 930, 710)
        until(card_visible, 4)
        change(dialog, False, 1)
        keys("-k", "End")
        until(dialog.choices[-1].is_focus, 4)
        change(dialog, True, -1)
        select(camera_view(QUIET[-1], True))
        assert window.scene().spectacles == "None" and window.scene().fixed
        window.watch_from()
        sheet = window.get_visible_dialog()
        assert sheet.offset.seconds == 1180 and sheet.visit() == window.scene()
        sheet.close()
        until(lambda: not window.get_visible_dialog(), 4)
        dialog = browse("Quiet", -1)
        change(dialog, False, -1)
        keys("-M", "ctrl", "-k", "Page_Up", "-m", "ctrl")
        until(lambda: dialog.pages.get_visible_child_name() == "Ridge", 4)
        until(lambda: dialog.choices[0].is_focus() and dialog.cameras.get_mapped(), 4)
        assert dialog.moving.get_active() and not dialog.shore.get_active()
        change(dialog, True, 0)
        change(dialog, False, 0)
        keys("-k", "Right")
        until(dialog.choices[1].is_focus, 4)
        change(dialog, True, 1)
        shore = camera_view(RIDGE[1], True)
        select(shore)
        assert window.scene() == replace(shore.scene, mark=None)
        window.fixed.set_active(False)
        assert window.opening == RIDGE[1] and window.scene().route == "divide"
        assert window.poster_title.get_text() == RIDGE[1].title

        dialog = browse("Ridge", 1)
        # Cross the collection switcher breakpoint and then the sheet
        # boundary, keeping the cursor on the same illustration.
        clock = window.get_frame_clock()
        for width, height in ((930, 710), (639, 700), (572, 600), (380, 600), (320, 360)):
            resize(window, until, width, height)
            frame = clock.get_frame_counter()
            window.queue_draw()
            until(
                lambda frame=frame: (
                    clock.get_frame_counter() > frame and dialog.choices[1].is_focus()
                ),
                4,
            )
        until(lambda: dialog.sections.get_mapped() and dialog.cameras.get_width(), 4)
        assert dialog.sections.get_selected_item().get_string() == "Ridge"
        assert dialog.cameras.get_width() <= window.get_width()
        assert dialog.choices[1].is_focus()
        dialog.sections.set_selected(list(dialog.cards).index("Water"))
        until(
            lambda: (
                dialog.pages.get_visible_child_name() == "Water" and dialog.choices[0].is_focus()
            ),
            4,
        )
        keys("-k", "End")
        until(dialog.choices[-1].is_focus, 4)
        change(dialog, True, -1)
        scroller = dialog.pages.get_visible_child()
        assert scroller.get_hadjustment().get_upper() <= scroller.get_width()
        scroll = scroller.get_vadjustment()
        until(lambda: scroll.get_value() + scroll.get_page_size() >= scroll.get_upper() - 12, 4)
        select(camera_view(WATER[-1], True))
        assert window.scene().fixed and window.scene().route == "falls"

        window.apply_opening(RIDGE[3].scene)
        assert window.opening == camera_view(RIDGE[3], True)
        assert window.scene_mark == "5:12:00"
        window.fixed.set_active(False)
        assert window.opening == RIDGE[3] and window.scene_mark == "5:12:00"
        window.apply_opening(WATER[0].scene)
        assert window.opening == WATER[0] and window.scene_mark == "1:07:00"
        assert window.scene().spectacles == "None"
        window.spectacles.set_selected(0)
        window.apply_opening(WATER[4].scene)
        assert window.opening == WATER[4] and window.scene().route == "crosswind"
        window.pace.set_selected(1)
        assert window.opening == camera_view(WATER[4], True)
        assert window.scene_mark == "0:58:15" and window.scene().route == "crosswind"
        assert window.scene().gentle and window.scene().spectacles == "None"
        window.pace.set_selected(0)
        assert window.opening == WATER[4] and window.scene_mark == "0:58:15"
        assert window.scene().spectacles == "Occasional"
        for width in (740, 520, 320):
            resize(window, until, width, 560)
            assert window.opening == WATER[4] and window.scene_mark == "0:58:15"
        window.spectacles.set_selected(list(SPECTACLES).index("The Eclipse"))
        assert window.scene().route is None and window.scene().cue == "eclipse"
        assert window.opening is None and window.scene_mark is None
        window.pace.set_selected(1)
        window.route.set_selected(list(ROUTES.values()).index("cove"))
        assert window.scene().gentle and window.scene().route == "cove"
        window.pace.set_selected(0)
        assert window.scene().spectacles == "Occasional" and window.scene().route == "cove"
        window.spectacles.set_selected(1)
        assert window.scene().route == "cove" and window.scene().spectacles == "None"
        window.light.set_selected(list(LIGHT).index("Calendar"))
        assert not window.route.get_visible() and window.scene().route is None
        window.light.set_selected(0)
        assert window.route.get_visible() and window.scene().route is None

        window.pace.set_selected(1)
        window.dim.set_active(True)
        window.set_speed(40)
        window.apply_opening(RIDGE[0].scene)
        dialog = browse("Ridge", 0)
        assert dialog.shore.get_active() and not dialog.cameras.is_sensitive()
        keys("-k", "c")
        assert dialog.shore.get_active() and not dialog.moving.get_active()
        select(camera_view(RIDGE[0], True))
        scene = window.scene()
        assert scene.gentle and scene.fixed and scene.dim and scene.speed == 40
        assert scene.route == "divide" and scene.spectacles == "None"
        assert not scene.audio and window.process is None
        print("Both cameras keep the flight, mark, focus, route and comfort choices")
    finally:
        window.destroy()


def opening_controls(app, studio, real, root, until):
    """An offset belongs only to the requested editor after a successful replay."""
    from openings import ALTERNATES, ORIGINALS, PAIRS, SCENES, camera_view
    from scene import Framing, capture_time, command

    def parse(*args):
        return studio["parse_options"](list(args)).edit

    assert parse("opening.json") is None
    for kind, text in (("still", "0"), ("clip", "20:00"), ("watch", "17:40:09")):
        assert parse("opening.json", f"--{kind}-at", text) == (kind, text)
    for invalid in (
        ("--still-at", "1"),
        ("--watch-at", "1"),
        ("opening.json", "--watch-at", "0:09:30"),
        ("opening.json", "--watch-at", "1", "--clip-at", "2"),
        ("opening.json", "--still-at", "20:00:01"),
        ("opening.json", "--clip-at", "-2"),
        ("opening.json", "--clip-at", "1", "--still-at", "2"),
    ):
        with patch("sys.stderr"):
            try:
                parse(*invalid)
            except SystemExit as error:
                assert error.code == 2
            else:
                raise AssertionError("Invalid editor request")
    if not real.player:
        return
    window = studio["Studio"](app, SimpleNamespace(player=str(real.player), pack=real.pack))
    window.present()
    until(lambda: window.is_active() and window.get_width() > 0)
    source = replace(SCENES[-1].scene, fixed=True, framing=Framing(160, 60, 70), spectacles="None")
    path = root / "Marked scene.json"
    data = subprocess.check_output(command(real.player, real.pack, source.opening()), timeout=30)
    path.write_bytes(data)
    try:
        with patch.object(window, "launch", wraps=window.launch) as launch:
            requests = (
                ("still", "17:40:09"),
                ("clip", "0:00:01"),
                ("still", "0"),
                ("watch", "17:40:09"),
                ("watch", "0:12:00.50"),
                ("still", "0:12:00.50"),
                ("clip", "19:59:29.99"),
            )
            for kind, text in requests:
                edit = parse(str(path), f"--{kind}-at", text)
                assert window.open_file(path, edit=edit)
                until(lambda: not window.busy())
                dialog = window.get_visible_dialog()
                until(lambda dialog=dialog: dialog.get_width() > 0)
                assert dialog.offset.get_text() == text and dialog.offset.seconds == capture_time(
                    text
                )
                if kind == "watch":
                    assert isinstance(dialog, studio["WatchFromDialog"])
                    assert dialog.get_title() == "Watch from" and dialog.begin.get_sensitive()
                else:
                    assert isinstance(dialog, studio["CaptureDialog"])
                    assert dialog.fixed and dialog.framing == source.framing
                    assert dialog.get_title() == (
                        "Save a still" if kind == "still" else "Record a clip"
                    )
                    assert dialog.save.get_sensitive()
                assert window.scene() == source
                dialog.close()
                until(lambda: not window.get_visible_dialog())
            assert [c.args[0][0] for c in launch.call_args_list] == ["scene"] * len(requests)
        invalid = root / "Invalid opening.json"
        invalid.write_bytes(b"{}")
        assert window.open_file(invalid, edit=("watch", "4"))
        until(lambda: not window.busy())
        error = window.get_visible_dialog()
        assert error.get_heading() == "Could not open scene"
        error.force_close()
        until(lambda: not window.get_visible_dialog())
        assert window.open_file(path)
        until(lambda: not window.busy())
        assert not window.get_visible_dialog() and window.scene() == source
        assert path.read_bytes() == data and not window.held
        print("Opening at a timecode only opens the requested editor after a valid replay")

        views = ORIGINALS + ALTERNATES + PAIRS
        for item in views:
            # Reuse one filename. Only the direction and mark should tell
            # the two instants on the Divide or the inlet apart.
            window.spectacles.set_selected(0)
            window.fixed.set_active(False)
            data = subprocess.check_output(
                command(real.player, real.pack, item.scene.opening()), timeout=30
            )
            path.write_bytes(data)
            assert window.open_file(path)
            until(lambda: not window.busy())
            assert window.opening == item and not window.process
            assert window.poster.get_child().get_alternative_text() == item.subject
            assert window.still_time(window.scene()) == item.second
            dialog = window.get_visible_dialog()
            if item.scene.mark:
                assert isinstance(dialog, studio["WatchFromDialog"]), item.name
                assert dialog.offset.get_text() == item.scene.mark
                assert dialog.offset.seconds == item.second
                assert dialog.visit() == replace(item.scene, mark=None)
                dialog.close()
                until(lambda: not window.get_visible_dialog())
            else:
                assert dialog is None and window.scene() == item.scene, item.name
                other = camera_view(item, not item.scene.fixed)
                window.fixed.set_active(other.scene.fixed)
                assert window.opening == other and window.scene() == other.scene, item.name
                assert window.still_time(window.scene()) == item.second
        print(f"All {len(views)} views restore their picture and time without starting playback")
    finally:
        window.destroy()


def comfort_controls(app, studio, options, root, until):
    """Restore before opening a scene and never save a scene as a preference."""
    import comfort
    from openings import FIGURES, SCENES
    from scene import Scene

    path = comfort.location()
    assert path.is_relative_to(root) and not path.exists()

    def start():
        window = studio["Studio"](app, options)
        window.present()
        until(lambda: window.is_active() and window.get_width() > 0)
        return window

    def choose(button, *, saved, changed=True):
        window.lookup_action("comfort").activate(None)
        settings = window.get_visible_dialog()
        until(lambda: settings.get_width() > 0)
        assert settings.forget.get_visible() == saved
        assert settings.save.get_sensitive() == changed
        getattr(settings, button).emit("clicked")
        until(lambda: settings != window.get_visible_dialog())

    window = start()
    try:
        window.apply_opening(SCENES[1].scene)
        window.location = (63.1, -4.2)
        window.audio.set_active(True)
        window.quality.set_selected(2)
        window.display_mode.set_selected(2)
        window.show_on = ("test",)
        window.paused.set_active(True)
        window.set_speed(53)
        window.dim.set_active(True)
        window.set_highlights(68, soft_light=True)
        window.exclude = frozenset({"eclipse", "great"})
        window.update_spectacles("Occasional")
        window.pace.set_selected(1)
        before = window.scene()
        choose("cancel", saved=False)
        assert not path.exists() and window.scene() == before
        choose("save", saved=False)
        assert window.scene() == before
        assert comfort.load() == comfort.Comfort(
            speed=53, gentle=True, dim=True, highlights=68, soft_light=True, exclude=window.exclude
        )
        saved = path.read_bytes()
        window.destroy()
        window = start()
        current = Scene(
            speed=53,
            gentle=True,
            fixed=True,
            spectacles="None",
            exclude=before.exclude,
            dim=True,
            highlights=68,
            soft_light=True,
        )
        assert window.scene() == current
        choose("cancel", saved=True, changed=False)
        # A gallery visit during Gentle must not turn its temporary
        # restrictions into permanent Standard defaults.
        window.apply_opening(SCENES[-1].scene, SCENES[-1])
        assert window.scene().fixed and window.scene().spectacles == "None"
        choose("cancel", saved=True, changed=False)
        window.pace.set_selected(0)
        assert not window.scene().fixed and window.scene().spectacles == "Occasional"
        window.destroy()
        window = start()
        window.pace.set_selected(0)
        assert window.scene() == replace(
            current, fixed=False, gentle=False, spectacles="Occasional"
        )
        window.apply_opening(FIGURES[0].scene)
        scene = window.scene()
        assert scene.spectacles == "Occasional" and scene.exclude == before.exclude
        assert scene.dim and scene.soft_light and scene.speed == 53 and scene.highlights == 68
        window.apply_opening(replace(FIGURES[2].scene, speed=32, highlights=53))
        assert window.scene().speed == 32 and window.scene().highlights == 53
        assert path.read_bytes() == saved
        with patch.object(comfort, "save", side_effect=OSError):
            choose("save", saved=True)
        error = window.get_visible_dialog()
        assert error.get_heading() == "Could not change comfort defaults"
        error.force_close()
        until(lambda: not window.get_visible_dialog())
        assert path.read_bytes() == saved
        window.update_spectacles("None")
        window.fixed.set_active(True)
        choose("save", saved=True)
        window.destroy()
        window = start()
        window.apply_opening(SCENES[-1].scene, SCENES[-1])
        restored = window.scene()
        assert restored.fixed and restored.spectacles == "None" and restored.speed == 32
        assert restored.highlights == 53 and restored.dim and restored.soft_light
        choose("forget", saved=True, changed=False)
        assert not path.exists() and window.scene() == restored
        window.destroy()
        window = start()
        assert window.scene() == Scene() and not path.exists()
        window.destroy()
        path.write_bytes(b"{")
        window = start()
        assert window.comfort_error and window.scene() == Scene()
        resize(window, until, 320, 360)
        warning = window.comfort_error
        assert warning.get_action_name() == "win.comfort"
        message = warning.get_custom_title()
        until(lambda: message.get_mapped() and message.get_width() > 0)
        assert not message.get_layout().is_ellipsized()
        assert message.get_layout().get_pixel_size()[0] <= message.get_width()

        def labels(widget):
            if isinstance(widget, studio["Gtk"].Label) and widget.get_mapped():
                yield widget
            child = widget.get_first_child()
            while child:
                yield from labels(child)
                child = child.get_next_sibling()

        review = next(label for label in labels(window) if label.get_text() == "Review")
        assert not review.get_layout().is_ellipsized()
        button = review.get_ancestor(studio["Gtk"].Button)
        assert button.activate()
        until(lambda: window.get_visible_dialog() is not None)
        window.get_visible_dialog().cancel.emit("clicked")
        until(lambda: window.get_visible_dialog() is None)
        assert path.read_bytes() == b"{"
        choose("forget", saved=True)
        assert window.comfort_error is None and not path.exists()
        window.destroy()
        path.write_bytes(b"{")
        window = start()
        choose("save", saved=True)
        assert window.comfort_error is None and comfort.load() == comfort.Comfort()
        choose("forget", saved=True, changed=False)
        assert not path.exists()
        print("Comfort defaults survived restart and stricter scenes. Forget kept the current view")
    finally:
        window.destroy()
