"""The ink-sprite toolkit shared by all character art (player in art.py, enemies in art_enemies.py).

How a sprite is made (once, when the game loads, then cached):
1. Shapes are drawn with flat fills at 2x size ("supersampling").
2. A 3 px dark outline is added around the whole silhouette: the silhouette is
   stamped in ink colour at small offsets all around, underneath the shapes.
3. The result is smoothly scaled down to 1x, which gives soft, clean edges.
"""
from __future__ import annotations

import math
from typing import Callable

import pygame

import config as C
from render.palettes import Color, mix

SS = 2                      # supersampling factor
_cache: dict[tuple, pygame.Surface] = {}


def lerp_color(a: Color, b: Color, t: float) -> Color:
    return mix(a, b, t)


def cached(key: tuple, build: Callable[[], pygame.Surface]) -> pygame.Surface:
    surf = _cache.get(key)
    if surf is None:
        surf = _cache[key] = build()
    return surf


class Canvas:
    """Draw in 1x coordinates onto a 2x surface; `finish()` adds the ink outline and shrinks it."""

    def __init__(self, w: int, h: int) -> None:
        self.w, self.h = w, h
        self.surf = pygame.Surface((w * SS, h * SS), pygame.SRCALPHA)

    def _p(self, pt: tuple[float, float]) -> tuple[float, float]:
        return pt[0] * SS, pt[1] * SS

    def poly(self, color: Color, pts: list[tuple[float, float]], ink: float = 1.5) -> None:
        """Filled polygon with an ink stroke (rounded joins), so overlapping parts stay readable."""
        p = [self._p(q) for q in pts]
        pygame.draw.polygon(self.surf, color, p)
        if ink:
            pygame.draw.polygon(self.surf, C.COLOR_INK, p, round(ink * SS))
            for q in p:
                pygame.draw.circle(self.surf, C.COLOR_INK, q, ink * SS / 2)

    def ellipse(self, color: Color, rect: tuple[float, float, float, float], ink: float = 1.5) -> None:
        r = pygame.Rect(*(v * SS for v in rect))
        if ink:
            pygame.draw.ellipse(self.surf, C.COLOR_INK, r.inflate(ink * 2 * SS, ink * 2 * SS))
        pygame.draw.ellipse(self.surf, color, r)

    def circle(self, color: Color, center: tuple[float, float], radius: float, ink: float = 1.5) -> None:
        if ink:
            pygame.draw.circle(self.surf, C.COLOR_INK, self._p(center), (radius + ink) * SS)
        pygame.draw.circle(self.surf, color, self._p(center), radius * SS)

    def rect(self, color: Color, rect: tuple[float, float, float, float], radius: float, ink: float = 1.5) -> None:
        r = pygame.Rect(*(v * SS for v in rect))
        if ink:
            pygame.draw.rect(self.surf, C.COLOR_INK, r.inflate(ink * 2 * SS, ink * 2 * SS),
                             border_radius=round((radius + ink) * SS))
        pygame.draw.rect(self.surf, color, r, border_radius=round(radius * SS))

    def limb(self, color: Color, pts: list[tuple[float, float]], width: float, ink: float = 1.5) -> None:
        """A thick bent line (leg, arm) with round ends and joints."""
        p = [self._p(q) for q in pts]
        for c, w in ((C.COLOR_INK, width + 2 * ink), (color, width)):
            pygame.draw.lines(self.surf, c, False, p, round(w * SS))
            for q in p:
                pygame.draw.circle(self.surf, c, q, w * SS / 2)

    def finish(self, outline: float = C.INK_OUTLINE) -> pygame.Surface:
        return ink_outline(self.surf, outline * SS, (self.w, self.h))


def ink_outline(src: pygame.Surface, width: float, size: tuple[int, int]) -> pygame.Surface:
    """Put a dark outline of `width` px around everything drawn on src, then shrink to `size`."""
    mask = pygame.mask.from_surface(src, 100)
    stamp = mask.to_surface(setcolor=(*C.COLOR_INK, 255), unsetcolor=(0, 0, 0, 0))
    out = pygame.Surface(src.get_size(), pygame.SRCALPHA)
    for ring in (1.0, 0.66, 0.33):
        for i in range(16):
            a = i * math.pi / 8
            out.blit(stamp, (round(math.cos(a) * width * ring), round(math.sin(a) * width * ring)))
    out.blit(src, (0, 0))
    return pygame.transform.smoothscale(out, size).convert_alpha()


def silhouette(surf: pygame.Surface, color: Color, additive: bool = False) -> pygame.Surface:
    """The sprite's shape in one flat colour (white hit flash, or a glowing afterimage on black)."""
    mask = pygame.mask.from_surface(surf, 60)
    if not additive:
        return mask.to_surface(setcolor=(*color, 255), unsetcolor=(0, 0, 0, 0)).convert_alpha()
    out = pygame.Surface(surf.get_size()).convert()
    out.fill((0, 0, 0))
    out.blit(mask.to_surface(setcolor=(*color, 255), unsetcolor=(0, 0, 0, 0)), (0, 0))
    return out
