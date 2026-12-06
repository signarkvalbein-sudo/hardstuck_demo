"""One palette per area: 6 shades of one hue (near-black -> pale), an accent and a fog colour.

The hex values live in config.AREA_PALETTES; this file turns them into named roles,
so the drawing code says "palette.rim" instead of "shade number 4".
"""
from __future__ import annotations

from dataclasses import dataclass

import config as C

Color = tuple[int, int, int]


def hex_color(code: str) -> Color:
    code = code.lstrip("#")
    return int(code[0:2], 16), int(code[2:4], 16), int(code[4:6], 16)


def mix(a: Color, b: Color, t: float) -> Color:
    """Blend a -> b (t = 0 gives a, t = 1 gives b)."""
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))  # type: ignore[return-value]


def scale(color: Color, k: float) -> Color:
    """Darker/brighter version (used for additive glows: black adds nothing)."""
    return tuple(max(0, min(255, round(c * k))) for c in color)  # type: ignore[return-value]


@dataclass(frozen=True)
class Palette:
    name: str
    shades: tuple[Color, ...]   # 6 shades, dark -> light
    accent: Color               # lamps, motes, light shafts
    fog: Color                  # the background dissolves into this

    # Named roles, so the drawing code reads like the art rules in the brief.
    @property
    def solid(self) -> Color:
        """Inside of floors and walls: near-black, so the play layer has full contrast."""
        return self.shades[0]

    @property
    def stone(self) -> Color:
        return self.shades[1]

    @property
    def deep(self) -> Color:
        return self.shades[2]

    @property
    def mid(self) -> Color:
        return self.shades[3]

    @property
    def rim(self) -> Color:
        """Pale edge on surfaces you can stand on."""
        return self.shades[4]

    @property
    def light(self) -> Color:
        return self.shades[5]


def palette(area: int) -> Palette:
    spec = C.AREA_PALETTES[area]
    return Palette(spec["name"], tuple(hex_color(c) for c in spec["shades"]),
                   hex_color(spec["accent"]), hex_color(spec["fog"]))
