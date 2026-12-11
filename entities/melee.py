"""Melee swipe: a quick gauntlet strike (mouse 5 or F by default).

Like the Hand Cannon it never changes the player's state, so it works while running,
jumping and sliding. The direction comes from the aim:
- side (default): towards the side you aim at; every third swipe in a row is a finisher
  with more damage and knockback
- up: aiming steeply up
- down: aiming steeply down while in the air; a hit bounces you up (a pogo)
"""
from __future__ import annotations

import math
from typing import TYPE_CHECKING

import pygame

import config as C
from combat.hitbox import Hitbox, new_attack_id
from core.input import Input
from entities.states import CAN_SHOOT

if TYPE_CHECKING:
    from entities.player import Player


class MeleeMixin:
    def _try_melee(self: Player, inp: Input) -> None:
        if self.state not in CAN_SHOOT or not inp.pressed("melee") or self.melee_cd.active:
            return
        angle = self.aim_angle()
        dx, dy = math.cos(angle), math.sin(angle)
        elevation = math.degrees(math.atan2(-dy, abs(dx)))
        if elevation > C.MELEE_VERTICAL_ANGLE:
            self.melee_dir = "up"
        elif elevation < -C.MELEE_VERTICAL_ANGLE and not self.on_ground:
            self.melee_dir = "down"
        else:
            self.melee_dir = "side"
            self.facing = self.aim_side()
        in_combo = self.time - self.melee_last < C.MELEE_COMBO_WINDOW
        self.melee_combo = (self.melee_combo + 1) % 3 if in_combo else 0
        self.melee_last = self.time
        self.melee_attack = new_attack_id()
        self.melee_timer.start(C.MELEE_ACTIVE_TIME)
        self.melee_cd.start(C.MELEE_COOLDOWN)
        self.melee_pogoed = False
        self._emit("melee", *self.center, direction=self.facing, strength=self.melee_combo)

    @property
    def melee_finisher(self: Player) -> bool:
        return self.melee_dir == "side" and self.melee_combo == 2

    def melee_rect(self: Player) -> pygame.Rect:
        """Where the current swipe hits (also used to draw the slash)."""
        b = self.body
        if self.melee_dir == "up":
            return pygame.Rect(round(b.cx - C.MELEE_WIDTH_V / 2), round(b.y - C.MELEE_REACH_V),
                               C.MELEE_WIDTH_V, C.MELEE_REACH_V + 12)
        if self.melee_dir == "down":
            return pygame.Rect(round(b.cx - C.MELEE_WIDTH_V / 2), round(b.feet - 12),
                               C.MELEE_WIDTH_V, C.MELEE_REACH_V + 12)
        left = b.x + b.w - 6 if self.facing > 0 else b.x - C.MELEE_REACH + 6
        return pygame.Rect(round(left), round(b.y + b.h / 2 - C.MELEE_HEIGHT / 2), C.MELEE_REACH, C.MELEE_HEIGHT)

    def melee_hitbox(self: Player) -> Hitbox | None:
        if not self.melee_timer.active:
            return None
        if self.melee_dir == "up":
            knockback = (0.0, C.MELEE_UP_KNOCKBACK)
        elif self.melee_dir == "down":
            knockback = (0.0, -C.MELEE_UP_KNOCKBACK * 0.5)
        else:
            kx, ky = C.MELEE_FINISHER_KNOCKBACK if self.melee_finisher else C.MELEE_KNOCKBACK
            knockback = (self.facing * kx, ky)
        damage = C.MELEE_FINISHER_DAMAGE if self.melee_finisher else C.MELEE_DAMAGE
        return Hitbox(self.melee_rect(), self.melee_attack, "melee", damage, knockback, overhealth=False,
                      hitstop=C.MELEE_HITSTOP * (2 if self.melee_finisher else 1), shake=C.MELEE_SHAKE)

    def melee_connected(self: Player) -> None:
        """A swipe hit something: a down swipe bounces you up (once per swipe)."""
        if self.melee_dir == "down" and not self.melee_pogoed:
            self.melee_pogoed = True
            self.body.vy = -C.MELEE_POGO_SPEED
            self._emit("pogo", *self.feet)
