"""What Meteor Strike adds to the picture: the darkened screen and the target circle while
aiming, and the white flash of the landing."""
from __future__ import annotations

import math

import pygame

import config as C
from entities.states import State
from render.lighting import make_glow
from render.palettes import scale

_shade_cache: dict[tuple[int, int, int], pygame.Surface] = {}


def _shade(size: tuple[int, int], color: tuple[int, int, int], alpha: int) -> pygame.Surface:
    key = (*size, alpha + (color[0] << 8))
    surf = _shade_cache.get(key)
    if surf is None:
        if len(_shade_cache) > 12:
            _shade_cache.clear()
        surf = pygame.Surface(size)
        surf.fill(color)
        surf.set_alpha(alpha)
        _shade_cache[key] = surf
    return surf


def draw_meteor_aim(view: pygame.Surface, player, ox: int, oy: int, time: float) -> None:
    """Darken the scene and draw the target circle on the floor under the aim."""
    if player.state not in (State.METEOR_RISE, State.METEOR_AIM):
        return
    k = 1.0 if player.state is State.METEOR_AIM else 1.0 - player.meteor_timer.left / C.METEOR_RISE_TIME
    view.blit(_shade(view.get_size(), (0, 0, 0), round(C.METEOR_AIM_DARKEN * k)), (0, 0))
    x, y = player.meteor_x - ox, player.meteor_floor - oy
    r = C.METEOR_RADIUS
    pulse = 0.5 + 0.5 * math.sin(time * 10)
    glow = make_glow(round(r * 0.9) // 2 * 2, scale(C.COLOR_METEOR, 0.45 + 0.2 * pulse))
    view.blit(glow, (x - glow.get_width() / 2, y - glow.get_height() / 2), special_flags=pygame.BLEND_RGB_ADD)
    ring = pygame.Rect(0, 0, round(2 * r), 26)
    ring.center = (round(x), round(y - 2))
    pygame.draw.ellipse(view, C.COLOR_METEOR, ring, 3)
    inner = ring.inflate(-round(r * (1.1 - 0.3 * pulse)), -10)
    pygame.draw.ellipse(view, C.COLOR_METEOR_HOT, inner, 2)
    pygame.draw.line(view, scale(C.COLOR_METEOR, 0.6), (x, y - 14), (x, y - 90), 2)
    if player.state is State.METEOR_AIM:       # time left: a shrinking arc above the circle
        frac = player.meteor_timer.left / C.METEOR_AIM_TIME
        arc = pygame.Rect(0, 0, 36, 36)
        arc.center = (round(x), round(y - 110))
        pygame.draw.arc(view, C.COLOR_METEOR_HOT, arc, math.pi / 2, math.pi / 2 + 2 * math.pi * frac, 3)


def draw_flash(view: pygame.Surface, left: float) -> None:
    """The landing flash: white, fading out (one flash, well under the 3-per-second limit)."""
    if left <= 0:
        return
    alpha = round(C.METEOR_FLASH_ALPHA * left / C.METEOR_FLASH_TIME)
    view.blit(_shade(view.get_size(), (255, 255, 255), alpha), (0, 0))
