"""Lay out a sample photograph on Wayland screens in logical coordinates."""

import json
from dataclasses import dataclass, field, replace
from math import isclose
from typing import NamedTuple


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
