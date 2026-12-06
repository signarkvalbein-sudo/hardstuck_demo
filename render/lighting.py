"""Faked light: soft additive glows, diagonal light shafts, fog, a vignette and the hurt vignette.

There is no lighting engine. Everything is a pre-made picture drawn on top of the
scene, the same trick Hollow Knight uses:

- Additive blending (BLEND_RGB_ADD) adds a picture's colour to what is already on
  screen. Black adds nothing, so a glow is just a dark picture with a bright middle.
  It can only brighten, which is exactly what light does.
- Fog and vignette are see-through (alpha) pictures made once and blitted every frame.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass

import pygame

import config as C
from render.palettes import Color, Palette, mix, scale

_glow_cache: dict[tuple[int, Color], pygame.Surface] = {}


def make_glow(radius: int, color: Color) -> pygame.Surface:
    """A soft radial glow for additive blending (brighter towards the middle). Cached."""
    key = (radius, color)
    surf = _glow_cache.get(key)
    if surf is None:
        surf = pygame.Surface((radius * 2, radius * 2)).convert()
        surf.fill((0, 0, 0))
        for r in range(radius, 0, -2):
            k = (1 - r / radius) ** 2
            pygame.draw.circle(surf, scale(color, k), (radius, radius), r)
        _glow_cache[key] = surf
    return surf


def cheap_blur(surf: pygame.Surface, factor: int) -> pygame.Surface:
    """Shrink then grow again: smoothscale averages pixels, so this blurs. Done once, never per frame."""
    w, h = surf.get_size()
    small = pygame.transform.smoothscale(surf, (max(1, w // factor), max(1, h // factor)))
    return pygame.transform.smoothscale(small, (w, h))


def band_size(depth: float, room_w: int, room_h: int) -> tuple[int, int]:
    """How big a picture at this depth must be to cover the whole room while scrolling.

    A band at depth d scrolls d px for every px the camera moves, so it needs
    view + (room - view) * d pixels.
    """
    return (round(C.VIEW_W + max(0, room_w - C.VIEW_W) * depth),
            round(C.VIEW_H + max(0, room_h - C.VIEW_H) * depth))


@dataclass
class Glow:
    """One light to add this frame (world coordinates)."""
    x: float
    y: float
    radius: int
    color: Color


@dataclass
class _Shaft:
    surface: pygame.Surface
    x: float        # band coordinates at DEPTH_SHAFTS
    y: float


class Lighting:
    def __init__(self, palette: Palette, room_w: int, room_h: int, seed: int = C.BG_SEED) -> None:
        self.palette = palette
        self.fog = _make_fog(palette.fog)
        self.vignette = _make_vignette(C.VIGNETTE_STRENGTH, C.VIGNETTE_START)
        self.hurt_vignette = _make_vignette(C.HURT_VIGNETTE_STRENGTH, C.HURT_VIGNETTE_START)
        self.shafts = _make_shafts(palette, room_w, room_h, seed)
        self._fitted: dict = {}

    # --- drawing, in the order world.draw calls them ------------------------------------
    def _fit(self, picture: pygame.Surface, view: pygame.Surface) -> pygame.Surface:
        """A full-screen picture scaled to the view (bigger while the camera is zoomed out)."""
        size = view.get_size()
        if picture.get_size() == size:
            return picture
        key = (id(picture), size)
        if key not in self._fitted:
            if len(self._fitted) > 6:
                self._fitted.clear()
            self._fitted[key] = pygame.transform.smoothscale(picture, size)
        return self._fitted[key]

    def draw_fog(self, view: pygame.Surface) -> None:
        view.blit(self._fit(self.fog, view), (0, 0))

    def draw_shafts(self, view: pygame.Surface, ox: int, oy: int) -> None:
        sx, sy = ox * C.DEPTH_SHAFTS, oy * C.DEPTH_SHAFTS
        vw, vh = view.get_size()
        for shaft in self.shafts:
            x, y = shaft.x - sx, shaft.y - sy
            w, h = shaft.surface.get_size()
            if x < vw and x + w > 0 and y < vh and y + h > 0:
                view.blit(shaft.surface, (x, y), special_flags=pygame.BLEND_RGB_ADD)

    def draw_hurt(self, view: pygame.Surface, amount: float) -> None:
        """When you're hit: an extra dark vignette that fades out (amount 1 -> 0).
        Glows are drawn after this, so lamps stay bright at the edges."""
        if amount > 0:
            self.hurt_vignette.set_alpha(round(255 * amount))
            view.blit(self.hurt_vignette, (0, 0))

    def draw_glows(self, view: pygame.Surface, glows: list[Glow], ox: int, oy: int) -> None:
        vw, vh = view.get_size()
        for g in glows:
            x, y = g.x - ox - g.radius, g.y - oy - g.radius
            if x < vw and x + 2 * g.radius > 0 and y < vh and y + 2 * g.radius > 0:
                view.blit(make_glow(g.radius, g.color), (x, y), special_flags=pygame.BLEND_RGB_ADD)

    def draw_vignette(self, view: pygame.Surface) -> None:
        view.blit(self._fit(self.vignette, view), (0, 0))

    def lamp_glow(self, x: float, y: float, time: float, seed: float) -> Glow:
        """A lamp's glow, with a slow, small flicker so the light feels alive."""
        wobble = 1.0 + C.LAMP_FLICKER * math.sin(time * 3.1 + seed) * math.sin(time * 1.7 + seed * 2)
        k = C.LAMP_GLOW_STRENGTH * wobble
        return Glow(x, y, C.LAMP_GLOW_RADIUS, scale(self.palette.accent, round(k * 8) / 8))


# --- pictures made once ------------------------------------------------------------------
def _make_fog(color: Color) -> pygame.Surface:
    """Area-coloured fog that gets thicker lower down (between background and play layer)."""
    fog = pygame.Surface((C.VIEW_W, C.VIEW_H), pygame.SRCALPHA)
    for y in range(C.VIEW_H):
        a = int(C.FOG_MAX_ALPHA * (y / C.VIEW_H))
        pygame.draw.line(fog, (*color, a), (0, y), (C.VIEW_W, y))
    return fog.convert_alpha()


def _make_vignette(strength: int, start: float) -> pygame.Surface:
    """Dark screen edges. Worked out per pixel on a small picture, then smoothly scaled up.

    The darkness follows a smoothstep curve (an S-shape) from `start` out to the corners:
    it eases in from nothing and eases out at full strength, so there is no visible ring.
    """
    w, h = C.VIEW_W // 4, C.VIEW_H // 4
    corner = 1.25                   # distance value at the corners (see below)
    small = pygame.Surface((w, h), pygame.SRCALPHA)
    for y in range(h):
        for x in range(w):
            # Distance from the centre: 0 in the middle, ~0.9 at the middle of each edge, 1.25 in the corners.
            d = math.hypot((x + 0.5) / w * 2 - 1, (y + 0.5) / h * 2 - 1) / math.sqrt(2) * corner
            t = min(1.0, max(0.0, (d - start) / (corner - start)))
            small.set_at((x, y), (0, 0, 0, round(strength * t * t * (3 - 2 * t))))
    return pygame.transform.smoothscale(small, (C.VIEW_W, C.VIEW_H)).convert_alpha()


def _make_shafts(palette: Palette, room_w: int, room_h: int, seed: int) -> list[_Shaft]:
    """Long soft diagonal strips of light, placed across the room at DEPTH_SHAFTS
    (more of them in tall rooms, spread over the height)."""
    rng = random.Random(seed + 1)
    band_w, band_h = band_size(C.DEPTH_SHAFTS, room_w, room_h)
    tall = max(1.0, band_h / C.VIEW_H)
    count = max(1, round(room_w / 1000 * C.SHAFT_COUNT_PER_1000PX * tall ** 0.5))
    color = mix(palette.accent, palette.fog, 0.35)
    shafts = []
    for i in range(count):
        width = rng.randint(*C.SHAFT_WIDTH)
        length = int(C.VIEW_H * rng.uniform(1.1, 1.5))
        strength = C.SHAFT_STRENGTH * rng.uniform(0.6, 1.0)
        surf = _shaft_picture(width, length, scale(color, strength), rng.uniform(0.3, 0.6))
        surf = pygame.transform.rotate(surf, -C.SHAFT_ANGLE * rng.uniform(0.8, 1.2))
        x = (i + rng.uniform(0.1, 0.9)) * band_w / count - surf.get_width() / 2
        # Hang from above the usual view so the shaft fades out towards the floor.
        y = rng.uniform(0, band_h - C.VIEW_H) - surf.get_height() * rng.uniform(0.25, 0.45)
        shafts.append(_Shaft(surf, x, y))
    return shafts


def _shaft_picture(width: int, length: int, color: Color, fade_start: float) -> pygame.Surface:
    """A vertical soft strip on black: bright down the middle, fading at the sides and the bottom."""
    w, h = max(2, width // 4), max(2, length // 4)
    small = pygame.Surface((w, h)).convert()
    for y in range(h):
        along = y / h
        k_len = min(1.0, along / 0.15) * (1.0 if along < fade_start else max(0.0, 1 - (along - fade_start) / (1 - fade_start)))
        for x in range(w):
            across = abs((x + 0.5) / w * 2 - 1)
            k = k_len * (1 - across * across)
            small.set_at((x, y), scale(color, k))
    return pygame.transform.smoothscale(small, (width, length))
