"""Hitboxes (what can hit), hurtboxes (what can be hit) and the one-hit rule.

Every attack gets a unique id when it starts. A target remembers the ids that
already hit it, so one punch or one shockwave hits each enemy exactly once even
though its hitbox overlaps the enemy for several steps.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from itertools import count
from typing import TYPE_CHECKING

import pygame

import config as C
from core.physics import Body
from entities.states import State

if TYPE_CHECKING:
    from entities.player import Player

_attack_ids = count(1)


def new_attack_id() -> int:
    return next(_attack_ids)


@dataclass
class Hitbox:
    rect: pygame.Rect
    attack_id: int
    kind: str                   # "punch", "slam", "quake" or "melee"
    damage: float
    knockback: tuple[float, float]
    origin_x: float = 0.0       # radial knockback pushes away from here
    radial: bool = False
    overhealth: bool = True     # The Best Defense: ability hits give overhealth
    stops_attacker: bool = False  # the punch stops at the first enemy it hits
    splash: float = 0.0         # empowered punch: also hits enemies this close to the target
    hitstop: int = C.HITSTOP_HIT    # freeze ticks per enemy hit
    shake: float = C.SHAKE_HIT


class HitMemory:
    """The attack ids that already hit one target."""

    def __init__(self) -> None:
        self._ids: deque[int] = deque(maxlen=32)

    def first_hit(self, attack_id: int) -> bool:
        """True the first time this attack touches the target, False after that."""
        if attack_id in self._ids:
            return False
        self._ids.append(attack_id)
        return True


def hurtbox(body: Body, shrink: int = 0) -> pygame.Rect:
    rect = pygame.Rect(round(body.x), round(body.y), body.w, body.h)
    return rect.inflate(-2 * shrink, -2 * shrink)


def player_hitboxes(player: Player) -> list[Hitbox]:
    """The player's active attack boxes this step (depends on the state)."""
    boxes: list[Hitbox] = []
    b = player.body
    if player.state is State.PUNCH_FLIGHT:
        # The body plus a fist sticking out in front.
        left = b.x - (C.PUNCH_REACH if player.facing < 0 else 0)
        rect = pygame.Rect(round(left), round(b.y + 6), b.w + C.PUNCH_REACH, b.h - 12)
        frac = player.punch_frac
        damage = C.PUNCH_DAMAGE_MIN + (C.PUNCH_DAMAGE_MAX - C.PUNCH_DAMAGE_MIN) * frac
        speed = C.PUNCH_KNOCKBACK_MIN + (C.PUNCH_KNOCKBACK_MAX - C.PUNCH_KNOCKBACK_MIN) * frac
        boxes.append(Hitbox(rect, player.punch_attack, "punch", damage,
                            (player.facing * speed, -C.PUNCH_KNOCKBACK_LIFT), stops_attacker=True,
                            splash=C.EMPOWER_SPLASH_RADIUS if player.punch_empowered else 0.0))
    if player.shockwave_timer.active:
        x, y = player.shockwave_at
        r = C.SLAM_SHOCKWAVE_RADIUS
        rect = pygame.Rect(round(x - r), round(y - C.SLAM_HITBOX_HEIGHT), round(2 * r), C.SLAM_HITBOX_HEIGHT)
        boxes.append(Hitbox(rect, player.shockwave_attack, "slam", C.SLAM_DAMAGE,
                            (C.SLAM_KNOCKBACK, -C.SLAM_KNOCKBACK_LIFT), origin_x=x, radial=True))
    melee = player.melee_hitbox()
    if melee is not None:
        boxes.append(melee)
    return boxes
