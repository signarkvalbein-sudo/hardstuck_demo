"""Drawing for the player (placeholder shapes until the Stage 5 art pass).

Only drawing lives here: it reads the player's state and never changes it.
"""
from __future__ import annotations

import math
from typing import TYPE_CHECKING

import pygame

import config as C
from entities.states import State

if TYPE_CHECKING:
    from entities.player import Player

Color = tuple[int, int, int]


def lerp_color(a: Color, b: Color, t: float) -> Color:
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))  # type: ignore[return-value]


def _outlined_rect(surface: pygame.Surface, rect: pygame.Rect, color: Color, radius: int) -> None:
    pygame.draw.rect(surface, C.COLOR_OUTLINE, rect.inflate(4, 4), border_radius=radius + 2)
    pygame.draw.rect(surface, color, rect, border_radius=radius)


def _gauntlet_rect(player: Player, torso: pygame.Rect, frac: float) -> pygame.Rect:
    """Where the big fist sits for each state (always on the facing side unless pulled back)."""
    f = player.facing
    glove = pygame.Rect(0, 0, 24, 22)
    state = player.state
    if state is State.PUNCH_FLIGHT:
        glove.center = (torso.centerx + f * (torso.w // 2 + 10), torso.y + 14)
    elif state is State.PUNCH_CHARGE:
        glove.center = (torso.centerx - f * (4 + 8 * frac), torso.y + 16)    # pulled back
    elif state is State.SLAM_RISE:
        glove.center = (torso.centerx + f * 6, torso.y - 14)                  # raised overhead
    elif state is State.SLAM_FALL:
        glove.center = (torso.centerx + f * 4, torso.bottom - 4)              # driving down
    elif state in (State.SLAM_LAND, State.SLIDE):
        glove.midbottom = (torso.centerx + f * (torso.w // 2 + 6), torso.bottom)  # on the floor
    else:
        glove.center = (torso.centerx + f * (torso.w // 2 - 2), torso.y + 16)
    return glove


def draw_player(surface: pygame.Surface, player: Player, ox: int, oy: int) -> None:
    for img in player.afterimages:
        k = max(0.0, img.life / img.max_life) * 0.55
        pygame.draw.rect(surface, lerp_color(C.COLOR_BG, img.color, k),
                         img.rect.move(-ox, -oy), border_radius=6)

    if player.charge_flash.active:
        flash: Color | None = C.COLOR_WHITE
    elif player.flash.active:
        flash = player.flash_color
    else:
        flash = None
    fill = flash or C.COLOR_PLAYER
    body = player.pose_rect().move(-ox, -oy)
    f = player.facing
    torso = pygame.Rect(body.x, body.y + 12, body.w, max(8, body.h - 12))
    head = (body.centerx + f * 2, body.y + 8)

    # Back arm (the Hand Cannon arm, later): thin and plain.
    arm = pygame.Rect(0, 0, 8, min(22, torso.h))
    arm.midtop = (torso.centerx - f * (torso.w // 2), torso.y + 4)
    charging = player.state is State.PUNCH_CHARGE
    frac = min(player.charge / C.PUNCH_CHARGE_TIME, 1.0) if charging else 0.0
    glove = _gauntlet_rect(player, torso, frac)
    glove_color = flash or lerp_color(C.COLOR_GAUNTLET, C.COLOR_GAUNTLET_HOT, frac)

    _outlined_rect(surface, arm, C.COLOR_PLAYER_ARM, 3)
    _outlined_rect(surface, torso, fill, 6)
    pygame.draw.circle(surface, C.COLOR_OUTLINE, head, 9)
    pygame.draw.circle(surface, fill, head, 7)
    _outlined_rect(surface, glove, glove_color, 6)

    if charging:
        _draw_charge_ring(surface, player, ox, oy, frac)


def _draw_charge_ring(surface: pygame.Surface, player: Player, ox: int, oy: int, frac: float) -> None:
    cx, cy = player.center
    center = (round(cx - ox), round(cy - oy))
    r = C.CHARGE_RING_RADIUS
    if frac >= 1.0:
        pygame.draw.circle(surface, C.COLOR_WHITE, center, r, 3)
        if player.charge_flash.active:
            pygame.draw.circle(surface, C.COLOR_WHITE, center, r + 6, 5)
        return
    pygame.draw.circle(surface, lerp_color(C.COLOR_BG, C.COLOR_CHARGE_RING, 0.5), center, r, 2)
    box = pygame.Rect(center[0] - r, center[1] - r, 2 * r, 2 * r)
    color = lerp_color(C.COLOR_CHARGE_RING, C.COLOR_GAUNTLET_HOT, frac)
    # The ring fills clockwise from the top.
    pygame.draw.arc(surface, color, box, math.pi / 2 - frac * 2 * math.pi, math.pi / 2, 4)
