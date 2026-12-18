import argparse
import hashlib
import json
import os
import stat
import subprocess
from dataclasses import dataclass
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory

SKIES = {
    "Evening": 387022,
    "Last gold": 45694,
    "Sea mist": 871,
    "Moonrise": 8308,
}
LENSES = {"Approach": "lookout", "Close": "profile"}
DUSK = {"Wide": "", "Both eyes": "gaze", "Catchlight": "catchlight"}
MOTION = {"Follow": "", "Fixed": "--locked", "Gentle": "--gentle"}
DISPLAYS = {"Window": "", "Full screen": "--fullscreen", "Span displays": "--span"}
RATES = {"30 fps": "30", "60 fps": "60", "120 fps": "120"}
PREVIEW = "1536x640"
HOLD = "5.65"
RETURNS = {"The return": (267, 25.25), "Moonlight": (25409, 23.65)}
FORMATIONS = {
    "Great Crow": (267 + 8174 / 60 - 15, 15),
    "Stillness": (267 + 67351 / 60 - 12, 12),
    "Awakening": (386529.55, 14),
    "The Answer": (1810528, 133.15),
}
VISITS = RETURNS | FORMATIONS


@dataclass(frozen=True)
class Visit:
    sky: str = "Evening"
    lens: str = "Approach"
    motion: str = "Follow"
    dim: bool = False

    def dusk_camera(self, natural):
        return self.sky == "Awakening" and self.motion == "Follow" and not natural

    def close_view(self, natural):
        if self.sky == "The Answer" and self.motion == "Follow" and not natural:
            return "answer"
        return DUSK.get(self.lens) if self.dusk_camera(natural) else None

    def options(self, clock=False, *, preview=False, natural=False):
        result = []
        if not clock:
            if self.sky in VISITS:
                start, offset = VISITS[self.sky]
                if self.sky == "The Answer" and self.quiet_preview(natural):
                    offset = 18.4
                if self.motion == "Fixed":
                    result.extend(["--cue", "lookout"])
                elif cue := self.close_view(natural):
                    result.extend(["--cue", cue])
                result.extend(
                    ["--moment", "0", "--at", str(start + offset if preview else start)]
                )
            else:
                if preview:
                    result.extend(["--at", HOLD])
                result.extend(
                    ["--cue", LENSES[self.lens], "--moment", str(SKIES[self.sky])]
                )
        if MOTION[self.motion]:
            result.append(MOTION[self.motion])
        if self.dim:
            result.append("--dim")
        return result

    def quiet_preview(self, natural):
        return natural and self.sky in FORMATIONS and self.motion != "Gentle"

    def preview(self, natural=False):
        args = [
            "still",
            "--size",
            PREVIEW,
            *self.options(preview=True, natural=natural),
        ]
        if self.quiet_preview(natural):
            args.append("--natural")
        return args

    def poster(self, natural=False):
        if self.sky in FORMATIONS:
            name = f"{self.sky.lower().replace(' ', '-')}-{self.motion.lower()}"
            if self.quiet_preview(natural):
                name += "-ordinary"
            elif self.dusk_camera(natural) and (cue := self.close_view(natural)):
                name += "-" + cue
        elif self.sky in RETURNS:
            name = f"{RETURNS[self.sky][0]}-{self.motion.lower()}"
        else:
            name = f"{SKIES[self.sky]}-{LENSES[self.lens]}-{self.motion.lower()}"
        return name + ("-dim" if self.dim else "") + ".png"


def names(returns=False, formations=False):
    if formations:
        return [*RETURNS, *SKIES, *FORMATIONS]
    return [*RETURNS, *SKIES] if returns else list(SKIES)


def shortcuts(returns=False, formations=False):
    choices = names(returns, formations)
    return dict(zip("123456789a"[: len(choices)], choices, strict=True))


def visits(returns=False):
    if returns:
        for sky, motion, dim in product(RETURNS, MOTION, (False, True)):
            yield Visit(sky, motion=motion, dim=dim)
    for choice in product(SKIES, LENSES, MOTION, (False, True)):
        yield Visit(*choice)


def pictures(returns=False, formations=False):
    for visit in visits(returns or formations):
        yield visit, False
    if formations:
        for sky, motion, dim in product(FORMATIONS, MOTION, (False, True)):
            visit = Visit(sky, motion=motion, dim=dim)
            yield visit, False
            if visit.quiet_preview(True):
                yield visit, True
        for lens, cue in DUSK.items():
            if cue:
                for dim in (False, True):
                    yield Visit("Awakening", lens, dim=dim), False


def launch(visit, display, rate, natural, *, clock=False, saved=None, replay=None):
    if clock and replay:
        raise ValueError("Choose either the clock or a saved moment")
    args = [
        "--adaptive",
        "--fps",
        RATES[rate],
        *visit.options(clock or replay is not None, natural=natural),
    ]
    if replay:
        args.extend(["--replay", str(replay), "--paused"])
    if DISPLAYS[display]:
        args.append(DISPLAYS[display])
    if natural:
        args.append("--natural")
    if saved:
        args.extend(["--bookmarks", str(saved)])
    return args


def command(folder):
    return [folder / "fjord", "--pack", folder / "Fjord.pack"]


def digest(file):
    with file.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def prepare(folder, returns=False, formations=False):
    target = folder / "views"
    if target.exists():
        raise FileExistsError("Use a fresh directory for the preview pictures")
    cmd = command(folder)
    sources = {p.name: digest(p) for p in (cmd[0], cmd[2])}
    with TemporaryDirectory(dir=folder) as tmp:
        path = Path(tmp) / "views"
        path.mkdir()
        manifest = {}
        for visit, quiet in pictures(returns, formations):
            image = path / visit.poster(quiet)
            args = visit.preview(quiet)
            subprocess.run([*cmd, *args, "--output", image], check=True, timeout=120)
            manifest[image.name] = {"arguments": args, "sha256": digest(image)}
            print(image.name, flush=True)
        if sources != {p.name: digest(p) for p in (cmd[0], cmd[2])}:
            raise ValueError("Player or pack changed during capture")
        data = {"sources": sources, "views": manifest}
        (path / "pictures.json").write_text(json.dumps(data, indent=2) + "\n")
        path.rename(target)


STYLE = b"""
window .stage { background: #0b121a; color: #e0e8ed; }
.stage .heading { font-family: Georgia, serif; font-weight: normal; font-size: 28px; letter-spacing: -0.9px; }
.stage .title { font-size: 11px; letter-spacing: 2.1px; color: #a5bccd; font-weight: 500; }
.stage .help { color: #98abba; font-size: 12px; }
.stage .story { font-family: Georgia, serif; font-size: 16px; color: #c9d6df; }
.stage flowbox, .stage flowboxchild { margin: 0; padding: 0; }
.stage .setting { color: #9eb0bf; font-size: 12px; }
.stage button { min-height: 34px; border-radius: 8px; font-size: 14px; font-weight: 500;
    background: #121e29; box-shadow: none; text-shadow: none; border: 1px solid #2e404f;
    padding: 2px 13px; color: #d4dfe8; }
.stage button:hover { color: #fafafa; background: #22323f; }
.stage button.sky { border: none; border-bottom: 2px solid transparent; border-radius: 0;
    background: none; color: #b2c0ca; font-size: 14px; padding: 3px 4px; }
.stage button.sky:hover { color: #ffffff; }
.stage button.sky:checked { color: #f2d9b3; border-color: #e5b884; background: #15202a; }
.stage button.start { background: #ecd1ac; color: #121d25; font-weight: 650; padding: 3px 20px; }
.stage button.start:hover { background: #ffe3bc; }
.stage button:focus-visible { outline-color: #90dcec; }
.stage checkbutton { color: #c6d1db; font-size: 13px; }
.stage checkbutton check { color: #0a171f; background: #162632; border: 1px solid #6d8290; }
.stage checkbutton check:checked { background: #b0dce3; border-color: #b0dce3; }
.stage .problem { color: #ffd2a8; }
"""

NOTES = {
    "Evening": "A solitary crow lifts away. Watch for its shape again above the inlet.",
    "Last gold": "A line of sunlight moves over the folded wing.",
    "Sea mist": "Fog slips between the pines and the far shore.",
    "Moonrise": "Look for silver light on the brow and the edge of the bill.",
    "The return": "Watch the ridge. In seventeen seconds a crow folds its wings on the rock.",
    "Moonlight": "The Witness lands in silver light. Wait for the turn into the feathers.",
    "Great Crow": "Watch the gap above the ridge. In fifteen seconds the flock takes the shape of a crow.",
    "Stillness": "In twelve seconds the Witness banks through a flock suspended in midair.",
    "The Answer": "Watch the crow lower its bill. Two minutes later the flock returns the look.",
    "Awakening": "In fourteen seconds the flock looks straight at you. Watch for both eyes to blink.",
}


def saved_folder(returns=False, formations=False):
    state = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
    if not state.is_absolute():
        state = Path.home() / ".local/state"
    collection = "clock" if returns else "lookout"
    return state / "murmuration" / ("live" if formations else collection)


def latest(folder):
    choices = []
    for path in folder.glob("Fjord-*-*.json"):
        try:
            info = path.lstat()
        except OSError:
            continue
        if stat.S_ISREG(info.st_mode) and 0 < info.st_size <= 8192:
            choices.append((info.st_mtime_ns, path))
    return max(choices, default=(0, None))[1]


def verify(folder, returns=False, formations=False):
    path = folder / "views"
    data = json.loads((path / "pictures.json").read_text())
    if data.get("sources") != {
        name: digest(folder / name) for name in ("fjord", "Fjord.pack")
    }:
        raise ValueError("The previews belong to another player or pack")
    for visit, quiet in pictures(returns, formations):
        name = visit.poster(quiet)
        expected = {
            "arguments": visit.preview(quiet),
            "sha256": digest(path / name),
        }
        if data["views"].get(name) != expected:
            raise ValueError(f"Check the preview for {name}")


def open_window(folder, returns=False, formations=False, saved=None):
    import gi

    saved = saved or saved_folder(returns, formations)
    gi.require_version("Gtk", "4.0")
    gi.require_version("Gdk", "4.0")
    from gi.repository import Gdk, Gio, Gtk

    extended = returns or formations
    app = Gtk.Application(flags=Gio.ApplicationFlags.NON_UNIQUE)

    def show(application):
        window = Gtk.ApplicationWindow(
            application=application,
            title="Murmuration · The Fjord"
            if extended
            else "Murmuration · The Witness",
        )
        window.set_default_size(1016, 768)
        style = Gtk.CssProvider()
        style.load_from_data(STYLE)
        Gtk.StyleContext.add_provider_for_display(
            window.get_display(), style, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
        vertical = Gtk.Orientation.VERTICAL

        def column(spacing):
            return Gtk.Box(orientation=vertical, spacing=spacing)

        def label(text, kind):
            item = Gtk.Label(label=text, xalign=0)
            item.add_css_class(kind)
            return item

        def space(row):
            row.append(Gtk.Box(hexpand=True))

        def flow(*cells, row_spacing=12):
            group = Gtk.FlowBox(
                homogeneous=True,
                min_children_per_line=1,
                max_children_per_line=len(cells),
                row_spacing=row_spacing,
                column_spacing=12,
                selection_mode=Gtk.SelectionMode.NONE,
            )
            for cell in cells:
                item = Gtk.FlowBoxChild(focusable=False)
                item.set_child(cell)
                group.append(item)
            return group

        page = column(0)
        page.add_css_class("stage")
        window.set_child(page)
        scroll = Gtk.ScrolledWindow(
            hexpand=True, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER
        )
        page.append(scroll)
        layout = column(13)
        for side in ("top", "bottom", "start", "end"):
            layout.set_property("margin-" + side, 22)
        scroll.set_child(layout)
        head = Gtk.Box(spacing=17)
        head.append(label("The Fjord" if extended else "The Witness", "heading"))
        space(head)
        prior = latest(saved)
        replay = Gtk.Button(label="Last moment")
        replay.set_tooltip_text("Return to the most recent bookmark and wait for Space")
        if prior:
            head.append(replay)
        else:
            credit = label(
                "MURMURATION" if extended else "MURMURATION    /    THE FJORD", "title"
            )
            credit.set_wrap(True)
            credit.set_justify(Gtk.Justification.RIGHT)
            credit.set_xalign(1)
            credit.set_hexpand(True)
            head.append(credit)
        layout.append(head)

        image = Gtk.Picture(can_shrink=True)
        image.set_alternative_text("The Witness perched above the inlet")
        frame = Gtk.AspectFrame(ratio=2.4, obey_child=False)
        frame.set_size_request(-1, 128)
        frame.set_child(image)
        layout.append(frame)
        bindings = shortcuts(returns, formations)
        choices = list(bindings.values())
        per_group = 2 if formations else 3 if returns else len(choices)
        groups = [Gtk.Box(homogeneous=True) for _ in choices[::per_group]]
        layout.append(flow(*groups, row_spacing=0) if extended else groups[0])
        buttons = {}
        for number, (shortcut, name) in enumerate(bindings.items()):
            button = Gtk.ToggleButton(label=name)
            button.add_css_class("sky")
            button.set_tooltip_text(f"{name}  ·  {shortcut.upper()}")
            if buttons:
                button.set_group(next(iter(buttons.values())))
            buttons[name] = button
            groups[number // per_group].append(button)
        next(iter(buttons.values())).set_active(True)
        story = label("", "story")
        story.set_wrap(True)
        layout.append(story)
        camera = Gtk.Box(spacing=12, homogeneous=True)
        screen = Gtk.Box(spacing=12, homogeneous=True)
        layout.append(flow(camera, screen))

        def field(row, title, values, index=0):
            group = column(6)
            group.append(label(title, "setting"))
            control = Gtk.DropDown.new_from_strings(list(values))
            control.set_selected(index)
            control.set_tooltip_text(title)
            control.update_property([Gtk.AccessibleProperty.LABEL], [title])
            control.set_hexpand(True)
            group.append(control)
            row.append(group)
            return control

        lens = field(camera, "Lens", LENSES)
        dusk = Gtk.DropDown.new_from_strings(list(DUSK))
        dusk.set_tooltip_text("Lens for The Awakening")
        dusk.update_property([Gtk.AccessibleProperty.LABEL], ["Lens for The Awakening"])
        lens.get_parent().append(dusk)
        auto = label("", "story")
        auto.set_size_request(-1, 40)
        auto.set_valign(Gtk.Align.START)
        lens.get_parent().append(auto)
        motion = field(camera, "Motion", MOTION)
        display = field(screen, "View", DISPLAYS)
        rate = field(screen, "Limit", RATES, 1)
        comfort = Gtk.Box(spacing=14)
        actions = Gtk.Box(spacing=14)
        layout.append(flow(comfort, actions))
        dim = Gtk.CheckButton(label="Dim light")
        natural = Gtk.CheckButton(label="Ordinary flight")
        natural.set_tooltip_text("Leave out the impossible formations")
        comfort.append(dim)
        comfort.append(natural)
        space(actions)
        live = Gtk.Button(label="Join the clock")
        live.set_tooltip_text("Start in the present weather without directing the crow")
        start = Gtk.Button(label="Watch")
        start.add_css_class("start")
        actions.append(live)
        actions.append(start)
        legend = "H  Keep a moment     ←  →  Travel 30 seconds     0  Return to the clock     Esc  Close"
        hint = label(legend, "help")
        hint.set_wrap(True)
        layout.append(hint)

        def selected(control):
            return control.get_selected_item().get_string()

        def current():
            sky = next(name for name, button in buttons.items() if button.get_active())
            camera = dusk if sky == "Awakening" else lens
            return Visit(sky, selected(camera), selected(motion), dim.get_active())

        def update(*event):
            if not any(button.get_active() for button in buttons.values()):
                return
            view = current()
            choosing = view.dusk_camera(natural.get_active())
            automatic = view.sky in VISITS and not choosing
            lens.set_visible(view.sky not in VISITS)
            dusk.set_visible(choosing)
            auto.set_visible(automatic)
            if automatic:
                auto.set_text(
                    {
                        "Follow": "Automatic",
                        "Fixed": "From shore",
                        "Gentle": "Open water",
                    }[view.motion]
                )
            pic = folder / "views" / view.poster(natural.get_active())
            image.set_filename(str(pic))
            if automatic and view.motion == "Gentle":
                sentence = "A quiet view over the inlet. The camera holds still and the birds stay distant."
            elif view.motion == "Gentle":
                sentence = (
                    "The crow stays on the rock. The water and weather keep moving."
                )
            elif view.sky == "The Answer" and natural.get_active():
                sentence = "The crow lands, looks your way and leaves. Only the wind turns the flock."
            elif view.quiet_preview(natural.get_active()):
                sentence = "Watch the flock follow the wind over the inlet. The birds keep flying throughout."
            elif choosing and view.lens == "Both eyes":
                sentence = "Follow the low brow as the flock turns. Look for hundreds of wings in each eye."
            elif choosing and view.lens == "Catchlight":
                sentence = "Stay with the first glint. The camera eases back as the other eye opens."
            elif view.sky == "Evening" and natural.get_active():
                sentence = "The bird leaves the rock. The flock turns over the water."
            else:
                sentence = NOTES[view.sky]
            image.set_alternative_text(f"{view.sky} over the inlet. {sentence}")
            story.set_text(sentence)
            hint.remove_css_class("problem")
            hint.set_text(legend)

        def play(button):
            options = launch(
                current(),
                selected(display),
                selected(rate),
                natural.get_active(),
                clock=button == live,
                saved=saved,
                replay=prior if button == replay else None,
            )
            try:
                program = command(folder)
                os.execv(program[0], [*program, *options])
            except OSError as error:
                hint.add_css_class("problem")
                hint.set_text(f"The flight could not start. {error.strerror}.")

        def key(controller, keyval, code, modifiers):
            if modifiers & Gtk.accelerator_get_default_mod_mask():
                return False
            shortcut = Gdk.keyval_name(Gdk.keyval_to_lower(keyval))
            if shortcut in bindings:
                buttons[bindings[shortcut]].set_active(True)
                return True
            if keyval == Gdk.KEY_0:
                play(live)
                return True
            if keyval == Gdk.KEY_Escape:
                window.close()
                return True
            return False

        for button in [*buttons.values(), dim, natural]:
            button.connect("toggled", update)
        for control in (lens, dusk, motion):
            control.connect("notify::selected", update)
        for action in (live, start, replay):
            action.connect("clicked", play)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", key)
        window.add_controller(keys)
        window.set_default_widget(start)
        window.set_focus(start)
        update()
        window.present()

    app.connect("activate", show)
    return app.run([])


def main():
    cli = argparse.ArgumentParser(description="Choose a view of The Fjord.")
    cli.add_argument(
        "folder", type=Path, nargs="?", default=Path(__file__).resolve().parent
    )
    cli.add_argument(
        "--returns",
        action="store_true",
        help="Include the two visits on the ordinary clock and keep their bookmarks separately",
    )
    cli.add_argument(
        "--formations",
        action="store_true",
        help="Include all ten visits and keep their bookmarks together",
    )
    cli.add_argument(
        "--bookmarks",
        type=Path,
        metavar="DIRECTORY",
        help="Keep and recall moments in a directory for this edition",
    )
    action = cli.add_mutually_exclusive_group()
    action.add_argument(
        "--check",
        action="store_true",
        help="Check the player, scene and preview digests",
    )
    action.add_argument(
        "--latest",
        action="store_true",
        help="Open the last saved moment and wait for Space",
    )
    action.add_argument(
        "--prepare",
        action="store_true",
        help="Render the lighting and camera previews in a new views directory",
    )
    args = cli.parse_args()
    folder = args.folder.resolve()
    if not all((folder / name).is_file() for name in ("fjord", "Fjord.pack")):
        cli.error("Place the native player and its pack in the chosen directory")
    if args.prepare:
        prepare(folder, args.returns, args.formations)
        return
    saved = args.bookmarks or saved_folder(args.returns, args.formations)
    if args.latest:
        prior = latest(saved)
        if not prior:
            cli.error("No saved moment yet. Press H during a flight to keep one.")
        program = command(folder)
        options = launch(Visit(), "Window", "60 fps", False, saved=saved, replay=prior)
        os.execv(program[0], [*program, *options])
    try:
        verify(folder, args.returns, args.formations)
    except (OSError, ValueError, KeyError, AttributeError) as error:
        cli.error(f"Check the prepared views. {error}")
    if args.check:
        return
    return open_window(folder, args.returns, args.formations, saved)


if __name__ == "__main__":
    raise SystemExit(main())
