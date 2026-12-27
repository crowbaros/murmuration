"""Lay out a sample photograph on Wayland screens in desktop coordinates or millimetres."""

import json
import re
from dataclasses import dataclass, field, replace
from math import isclose
from typing import NamedTuple


def dimensions(width, height):
    # Keep width first in a right-to-left interface.
    return f"\u2066{width} × {height}\u2069"


class Box(NamedTuple):
    x: float
    y: float
    width: float
    height: float

    def fit(self, width, height, *, cover=False):
        if isclose(self.width * height, self.height * width, rel_tol=1e-12):
            return self
        scale = (max if cover else min)(self.width / width, self.height / height)
        w, h = scale * width, scale * height
        return Box(self.x + (self.width - w) / 2, self.y + (self.height - h) / 2, w, h)

    def contains(self, x, y):
        return self.x <= x < self.x + self.width and self.y <= y < self.y + self.height

    def actual_size(self, size, centre, scale):
        """Place a full-size picture around a source point, aligned to surface pixels."""

        def offset(length, pixels, focus):
            available = round(length * scale)
            gap = available - pixels
            if gap >= 0:
                return (gap // 2) / scale
            return max(gap, min(0, round(available / 2 - focus))) / scale

        w, h = size
        x, y = centre
        return Box(
            self.x + offset(self.width, w, x),
            self.y + offset(self.height, h, y),
            w / scale,
            h / scale,
        )


@dataclass(frozen=True)
class Screen:
    connector: str | None = field(repr=False)
    area: Box
    scale: float
    reported: tuple[int, int] | None = None

    @property
    def pixels(self):
        return self.reported or (
            round(self.area.width * self.scale),
            round(self.area.height * self.scale),
        )


def selectable(names):
    """Match Wayland output names accepted by the player."""
    return (
        isinstance(names, tuple)
        and 1 <= len(names) <= 8
        and all(isinstance(n, str) and re.fullmatch(r"[a-zA-Z0-9_.-]{1,128}", n) for n in names)
        and len(set(names)) == len(names)
    )


@dataclass(frozen=True)
class Measurement:
    connector: str = field(repr=False)
    area: Box = field(repr=False)

    @classmethod
    def place(cls, screen, left, top, width):
        w, h = screen.pixels
        height = max(1, (2 * h * width + w) // (2 * w))
        return cls(screen.connector, Box(left, top, width, height))

    def fits(self, screen):
        x, y = screen.pixels
        u, v = x * self.area.height, y * self.area.width
        return u > 0 and v > 0 and 50 * abs(u - v) <= max(u, v)

    def value(self):
        return ",".join((self.connector, *map(str, self.area)))


def estimate(screens, marks=()):
    """Keep known edges and estimate new ones at 96 logical pixels per inch."""
    known = {m.connector: m for m in marks}
    desk = bounds([s.area for s in screens])

    def mm(pixels):
        return round(pixels * 25.4 / 96)

    def initial(screen):
        old = known.get(screen.connector)
        if old and old.fits(screen):
            return old
        x, y, w, _ = screen.area
        left, top = mm(x - desk.x), mm(y - desk.y)
        width = mm(x + w - desk.x) - left
        return Measurement.place(screen, left, top, max(1, width))

    return tuple(map(initial, screens))


def validate(marks):
    if len(marks) < 2 or not selectable(tuple(m.connector for m in marks)):
        raise ValueError("Measure two to eight named screens.")
    for i, mark in enumerate(marks):
        x, y, w, h = mark.area
        if not (
            all(type(n) is int for n in mark.area)
            and max(abs(x), abs(y)) <= 65536
            and 0 < min(w, h) <= max(w, h) <= 65536
        ):
            raise ValueError("Check the measurements in whole millimetres.")
        for j, other in enumerate(marks[:i]):
            a, b, c, d = other.area
            if x < a + c and a < x + w and y < b + d and b < y + h:
                raise ValueError(f"Screens {j + 1} and {i + 1} overlap. Check Left and Top.")


def measured(screens, marks):
    """Use the same all-or-nothing shape check as the panorama player."""
    if len(screens) < 2 or not selectable(tuple(s.connector for s in screens)):
        return None
    by_name = {m.connector: m for m in marks}
    result = []
    for screen in screens:
        mark = by_name.get(screen.connector)
        if not mark or not mark.fits(screen):
            return None
        result.append(replace(screen, area=mark.area, reported=screen.pixels))
    return result


def for_preview(screens, marks, active):
    """Keep the row numbers when an extra dark screen has no measured position."""
    fitted = measured(screens, marks)
    if fitted:
        return list(range(len(screens))), fitted
    lit = [i for i, on in enumerate(active) if on]
    fitted = measured([screens[i] for i in lit], marks)
    return (lit, fitted) if fitted else None


def with_sizes(screens, data):
    """Use only a complete reply about these screens. A hotplug can race the query."""
    try:
        items = json.loads(data)
        if not isinstance(items, list) or len(items) != len(screens):
            return screens
        sizes = {}
        for item in items:
            w, h = item["pixels"]
            if not all(type(n) is int and 0 < n <= 65536 for n in (w, h)):
                return screens
            sizes[item["connector"]] = (w, h)
        return [replace(s, reported=sizes[s.connector]) for s in screens]
    except (KeyError, TypeError, ValueError, RecursionError):
        return screens


class Tile(NamedTuple):
    screen: Box
    film: Box | None
    sample: Box | None


def bounds(areas):
    left = min(b.x for b in areas)
    top = min(b.y for b in areas)
    return Box(
        left,
        top,
        max(b.x + b.width for b in areas) - left,
        max(b.y + b.height for b in areas) - top,
    )


def arrange(screens, active, mirror, width, height, image):
    """Reserve space for dark screens but exclude them from the composition."""
    if not screens or width <= 0 or height <= 0:
        return []
    desk = bounds([s.area for s in screens])
    frame = Box(0, 0, width, height).fit(desk.width, desk.height)
    scale = frame.width / desk.width

    def place(area):
        return Box(
            frame.x + (area.x - desk.x) * scale,
            frame.y + (area.y - desk.y) * scale,
            area.width * scale,
            area.height * scale,
        )

    panels = [place(s.area) for s in screens]
    lit = [i for i, checked in enumerate(active) if checked]
    if not lit:
        return [Tile(panel, None, None) for panel in panels]
    if mirror:
        # The player chooses the largest pixel area and favours width for ties.
        size = max((screens[i].pixels for i in lit), key=lambda p: (p[0] * p[1], p[0]))
    else:
        panorama = bounds([panels[i] for i in lit])
    result = []
    for i, panel in enumerate(panels):
        if active[i]:
            film = panel.fit(*size) if mirror else panorama
            result.append(Tile(panel, film, film.fit(*image, cover=True)))
        else:
            result.append(Tile(panel, None, None))
    return result
