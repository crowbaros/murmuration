"""Rows and containers for the window and its dialogs."""

import gi

gi.require_version("Adw", "1")
gi.require_version("Gtk", "4.0")
from gi.repository import Adw, Gtk
from scene import FRONTS
from weather import TimeAway


def column(spacing):
    return Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=spacing)


def group(parent, title, *rows):
    section = Adw.PreferencesGroup(title=title)
    for row in rows:
        section.add(row)
    parent.append(section)
    return section


def combo(title, choices, selected=0):
    return Adw.ComboRow(title=title, model=Gtk.StringList.new(list(choices)), selected=selected)


def export_weather(scene, player):
    front = scene.weather if scene.weather in FRONTS else "Clearing"
    control = combo("Weather", FRONTS, FRONTS.index(front))
    away = TimeAway(control, player, lambda seed=scene.seed: seed, scene.weather_minute)
    return control, away


def choice(row):
    return row.get_selected_item().get_string()


def on_choice(row, *callbacks):
    # Adw.ComboRow also announces the selection when a breakpoint moves
    # the label into a subtitle. Only an actual choice changes direction.
    previous = choice(row)

    def changed(*_):
        nonlocal previous
        current = choice(row)
        if current != previous:
            previous = current
            for callback in callbacks:
                callback(row)

    row.connect("notify::selected", changed)


def inset(child):
    return Adw.Clamp(
        maximum_size=860,
        tightening_threshold=860,
        child=child,
        margin_start=16,
        margin_end=16,
    )
