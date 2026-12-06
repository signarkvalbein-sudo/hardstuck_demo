"""Flash safety for impact frames (WCAG 2.3.1 and Xbox Accessibility Guideline 118).

A "flash" is a pair of opposite brightness changes (brighter then darker, or the other
way) of at least 10 % relative luminance, where the darker picture is below 80 %. Our
impact frames fill the whole screen, so no more than 3 flashes may happen in any one
second.

The FlashTracker keeps the brightness of every full-screen picture change with the tick
it shows on, across sequences (a second impact right after the first counts together
with it). Before a beat is shown, the sequence asks whether it would push any 1-second
window past the limit; if so it is replaced by a calmer beat.
"""
from __future__ import annotations

from bisect import insort

import pygame

import config as C

IMP = C.IMPACT


def luminance(surface: pygame.Surface) -> float:
    """Relative luminance (0 = black, 1 = white) of a picture's average colour.
    (smoothscale to 1x1 is NOT the average colour; average_color is.)"""
    r, g, b = pygame.transform.average_color(surface)[:3]
    return relative_luminance((r, g, b))


def relative_luminance(color: tuple[float, float, float]) -> float:
    def lin(c: float) -> float:
        c /= 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = color
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def red_share(color: tuple[float, float, float]) -> float:
    """R / (R + G + B): 0.8 or more is a 'saturated red' flash, which must be avoided."""
    return color[0] / max(1e-6, sum(color))


def count_flashes(frames: list[tuple[int, float]], window: int) -> int:
    """The most flashes in any `window` ticks, from (tick, luminance) pictures in time order."""
    changes: list[tuple[int, int]] = []          # (tick, +1 brighter / -1 darker)
    for (_, a), (t, b) in zip(frames, frames[1:]):
        if abs(b - a) < IMP["flash_delta"] or min(a, b) >= IMP["flash_dark_below"]:
            continue
        sign = 1 if b > a else -1
        if changes and changes[-1][1] == sign:
            changes[-1] = (t, sign)              # two steps the same way are one change
        else:
            changes.append((t, sign))
    best = 0
    for i, (t, _) in enumerate(changes):
        n = sum(1 for u, _ in changes[: i + 1] if u > t - window)
        best = max(best, n // 2)                 # a flash is a pair of opposite changes
    return best


class FlashTracker:
    def __init__(self) -> None:
        self.frames: list[tuple[int, float]] = []

    def truncate(self, tick: int) -> None:
        """Forget pictures planned for `tick` or later (a new sequence replaced them)."""
        self.frames = [f for f in self.frames if f[0] < tick]

    def add(self, tick: int, lum: float) -> None:
        insort(self.frames, (tick, lum))
        keep = tick - 3 * C.UPDATE_HZ             # older pictures can't share a window any more
        while len(self.frames) > 2 and self.frames[1][0] < keep:
            self.frames.pop(0)

    def flashes(self, extra: tuple[int, float] | None = None) -> int:
        frames = self.frames
        if extra is not None:
            frames = sorted(frames + [extra])
        return count_flashes(frames, C.UPDATE_HZ)

    def would_exceed(self, tick: int, lum: float) -> bool:
        return self.flashes((tick, lum)) > IMP["max_flashes_per_second"]
