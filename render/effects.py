"""Attack effects drawn in the play layer: the slam's quake wave and Hand Cannon pellets.

The quake wave is a row of ink-outlined rock shards bursting out of the floor at
the wave's front (tallest just behind the front, sinking back behind it), edged in
the gauntlet's blue-violet energy, with a blue glow and glowing floor cracks left
behind (the cracks are particles, see render/particles.py).
"""
from __future__ import annotations

import math
from typing import TYPE_CHECKING

import pygame

import config as C
from render.ink import Canvas, cached
from render.lighting import Glow
from render.palettes import scale

if TYPE_CHECKING:
    from combat.damage import Pellet
    from combat.quake import QuakeWave

SHARD_HEIGHTS = (8, 14, 20, 27, 34)
SHARD_PROFILE = (0.55, 1.0, 0.8, 0.55, 0.35, 0.15)    # shard height behind the front, front first
SHARD_SPACING = 8


def _build_shard(height: int) -> pygame.Surface:
    """A jagged rock shard, leaning forward (+x), with a glowing blue leading edge."""
    w = 14
    cv = Canvas(w + 4, height + 8)
    base = height + 5
    tip = (w * 0.62 + 2, 3)
    cv.poly(C.COLOR_ROCK, [(2, base), (w * 0.35 + 2, base - height * 0.55), tip, (w + 2, base)])
    cv.limb(C.COLOR_EMPOWER, [tip, (w + 1, base - 1)], 1.2, ink=0)
    cv.limb(C.COLOR_EMPOWER_HOT, [(tip[0] - 1, tip[1] + 3), (tip[0] - 2, tip[1] + height * 0.4)], 0.8, ink=0)
    return cv.finish(2)


def prepare_effect_sprites() -> None:
    for h in SHARD_HEIGHTS:
        cached(("shard", h, 1), lambda: _build_shard(h))
        cached(("shard", h, -1), lambda: pygame.transform.flip(_build_shard(h), True, False))
    for tier in range(len(PELLET_BRIGHTNESS)):
        for degrees in range(0, 360, 5):
            cached(("pellet", tier, degrees), lambda: _build_pellet(tier, degrees))


def draw_quake(surface: pygame.Surface, wave: QuakeWave, ox: int, oy: int) -> None:
    flicker = int(wave.age * C.ANIM_FPS * 2) % 2       # shards jitter between two frames
    for k, profile in enumerate(SHARD_PROFILE):
        size = profile * wave.strength * (0.85 if (k + flicker) % 2 else 1.0)
        level = round(size * (len(SHARD_HEIGHTS) - 1))
        if size < 0.12:
            continue
        shard = cached(("shard", SHARD_HEIGHTS[level], wave.direction),
                       lambda: _build_shard(SHARD_HEIGHTS[level]))
        x = wave.x - wave.direction * k * SHARD_SPACING
        surface.blit(shard, (x - shard.get_width() / 2 - ox, wave.y - shard.get_height() + 4 - oy))


def quake_glow(wave: QuakeWave) -> Glow:
    k = round(0.7 * wave.strength * 6) / 6
    return Glow(wave.x - wave.direction * 6, wave.y - 12, 36, scale(C.COLOR_EMPOWER, k))


# --- pellets ---------------------------------------------------------------------------------
PELLET_BRIGHTNESS = (1.0, 0.7, 0.45)    # dimmer after each damage falloff, so you can see it


def _build_pellet(tier: int, degrees: int) -> pygame.Surface:
    """A short bright streak on black (drawn additively), pointing along +x before rotating."""
    surf = pygame.Surface((24, 24)).convert()
    surf.fill((0, 0, 0))
    k = PELLET_BRIGHTNESS[tier]
    for i, length in enumerate((14, 9, 4)):            # longer and dimmer towards the tail
        pygame.draw.line(surf, scale(C.COLOR_WHITE, k * (0.35 + 0.3 * i)), (12 - length, 12), (12, 12), 2)
    pygame.draw.circle(surf, scale(C.COLOR_WHITE, k), (12, 12), 1.5)
    return pygame.transform.rotate(surf, -degrees)


def draw_pellet(surface: pygame.Surface, pellet: Pellet, ox: int, oy: int) -> None:
    degrees = round(math.degrees(math.atan2(pellet.vy, pellet.vx)) / 5) * 5 % 360
    tier = pellet.tier
    sprite = cached(("pellet", tier, degrees), lambda: _build_pellet(tier, degrees))
    w, h = sprite.get_size()
    surface.blit(sprite, (pellet.x - w / 2 - ox, pellet.y - h / 2 - oy), special_flags=pygame.BLEND_RGB_ADD)
