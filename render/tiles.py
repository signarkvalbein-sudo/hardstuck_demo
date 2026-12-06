"""The play layer: floors, walls, slopes and stairs in the ink style, drawn once per room.

Rules from the art direction:
- Everything you can touch is here, crisp and high contrast: a near-black fill,
  a 3 px ink line on every edge that faces the air, and a pale rim on top of
  everything you can stand on. Nothing in the other bands gets that rim, so
  decoration never looks like a platform.
- Outer corners are rounded and the stone has a few faint blobs, so it reads as
  rock instead of a grid of squares.

The finished picture uses a colour key (KEY): pixels of that exact colour are
skipped when blitting, which is how the background shows through the air.
"""
from __future__ import annotations

import random

import pygame

import config as C
from render.palettes import Palette, mix
from world.room import SLOPES, STAIRS

KEY = (255, 0, 255)         # "transparent" colour of the play layer; never used in the art
CORNER = 7                  # px radius of rounded outer corners


def render_play_layer(room, pal: Palette, seed: int = C.BG_SEED) -> pygame.Surface:
    """Draw every solid tile, slope and sign of a room into one keyed surface.
    Breakable walls are left out: render/props.py draws them, so they can disappear."""
    surf = pygame.Surface((room.pixel_w, room.pixel_h)).convert()
    surf.fill(KEY)
    surf.set_colorkey(KEY)
    rng = random.Random(seed + 2)
    for r in range(room.rows):
        for c in range(room.cols):
            if room.drawn_solid(c, r):
                _solid_tile(surf, room, pal, c, r, rng)
            elif room.slope_at(c, r) is not None:
                _slope_tile(surf, room, pal, c, r)
    _draw_labels(surf, room, pal)
    return surf


def _open(room, c: int, r: int) -> bool:
    """Air: not solid and not a slope (outside the room counts as solid, except below it)."""
    if r >= room.rows:
        return False
    return not room.drawn_solid(c, r) and room.slope_at(c, r) is None


def _solid_tile(surf: pygame.Surface, room, pal: Palette, c: int, r: int, rng: random.Random) -> None:
    t, ink = C.TILE, C.TILE_OUTLINE
    x, y = c * t, r * t
    up, down = _open(room, c, r - 1), _open(room, c, r + 1)
    left, right = _open(room, c - 1, r), _open(room, c + 1, r)
    radii = {
        "border_top_left_radius": CORNER if up and left else 0,
        "border_top_right_radius": CORNER if up and right else 0,
        "border_bottom_left_radius": CORNER if down and left else 0,
        "border_bottom_right_radius": CORNER if down and right else 0,
    }
    # Ink first, then the fill inset on the sides that face the air: that leaves the outline.
    pygame.draw.rect(surf, C.COLOR_INK, (x, y, t, t), **radii)
    inner = pygame.Rect(x + (ink if left else 0), y + (ink if up else 0),
                        t - (ink if left else 0) - (ink if right else 0),
                        t - (ink if up else 0) - (ink if down else 0))
    pygame.draw.rect(surf, pal.solid, inner, **{k: max(0, v - ink) for k, v in radii.items()})

    # A few faint stones in the fill (darker than any rim, so they never read as a ledge).
    if rng.random() < 0.45:
        w, h = rng.randint(6, 14), rng.randint(4, 9)
        bx, by = x + rng.randint(4, t - w - 4), y + rng.randint(8 if up else 3, t - h - 3)
        pygame.draw.ellipse(surf, pal.stone, (bx, by, w, h))

    rim = C.TILE_RIM
    if up:
        # Pale rim + a row of small scallops under it: the ornate floor edge.
        x0 = x + (CORNER if left else 0)
        x1 = x + t - (CORNER if right else 0)
        pygame.draw.rect(surf, pal.light, (x0, y + ink, x1 - x0, rim))
        for sx in range(x, x + t, 16):
            arc = pygame.Rect(sx + 1, y + ink + rim - 4, 14, 10)
            if arc.left >= x0 - 2 and arc.right <= x1 + 2:
                pygame.draw.arc(surf, pal.mid, arc, 3.4, 6.0, 2)
    if left:
        pygame.draw.rect(surf, pal.deep, (x + ink, y + (ink + rim if up else 0) + (CORNER if up else 0),
                                          2, t - (CORNER if up else 0) - (CORNER if down else 0) - (ink + rim if up else 0)))
    if right:
        pygame.draw.rect(surf, pal.deep, (x + t - ink - 2, y + (ink + rim if up else 0) + (CORNER if up else 0),
                                          2, t - (CORNER if up else 0) - (CORNER if down else 0) - (ink + rim if up else 0)))
    if down:
        pygame.draw.rect(surf, pal.deep, (x + (CORNER if left else 0), y + t - ink - 2,
                                          t - (CORNER if left else 0) - (CORNER if right else 0), 2))


def _slope_tile(surf: pygame.Surface, room, pal: Palette, c: int, r: int) -> None:
    t, ink = C.TILE, C.TILE_OUTLINE
    x, bottom = c * t, (r + 1) * t
    ch = room.char_at(c, r)
    left, right = SLOPES[ch]
    if ch in STAIRS:
        # Collides like a 45° slope, drawn as four steps.
        step = t // 4
        for i in range(4):
            sx = x + i * step
            h = max(left + (right - left) * i / 4, left + (right - left) * (i + 1) / 4)
            tread = round(bottom - h)
            pygame.draw.rect(surf, C.COLOR_INK, (sx, tread, step, bottom - tread))
            pygame.draw.rect(surf, pal.solid, (sx, tread + ink, step, bottom - tread - ink))
            pygame.draw.rect(surf, pal.light, (sx, tread + ink, step, C.TILE_RIM))
        return
    top_l, top_r = (x, bottom - left), (x + t, bottom - right)
    pygame.draw.polygon(surf, pal.solid, [top_l, top_r, (x + t - 1, bottom), (x, bottom)])
    # Ink on the surface, then the pale rim just under it (the same rule as flat floors).
    for i in range(ink):
        pygame.draw.line(surf, C.COLOR_INK, (top_l[0], top_l[1] + i), (top_r[0], top_r[1] + i), 1)
    for i in range(C.TILE_RIM):
        pygame.draw.line(surf, pal.light, (top_l[0], top_l[1] + ink + i), (top_r[0], top_r[1] + ink + i), 1)


def _draw_labels(surf: pygame.Surface, room, pal: Palette) -> None:
    """The test-room signs, faint so they don't compete with the art (no antialiasing: colour key)."""
    font = pygame.font.Font(None, 22)
    color = mix(pal.mid, pal.rim, 0.5)
    for c, r, text in room.labels:
        surf.blit(font.render(text, False, color), (c * C.TILE, r * C.TILE + 8))
