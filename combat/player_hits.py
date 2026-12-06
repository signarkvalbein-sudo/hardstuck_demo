"""What happens when an attack reaches the player: blocked from the front, or a real hit.

A mixin (like the ability mixins in entities/abilities.py): the Player class
inherits these methods, so they work on the player's own fields.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

import config as C
from entities.states import State

if TYPE_CHECKING:
    from entities.player import Player


class HurtMixin:
    def take_hit(self: Player, source_x: float, damage: float = C.ENEMY_HIT_DAMAGE) -> None:
        """An attack reached us. Blocked from the front: 25 % damage and a shove, and it
        counts towards Empowered. Otherwise: lose overhealth or masks and get knocked back."""
        if self.health.invuln.active:
            return
        from_front = (source_x - self.body.cx) * self.facing >= 0
        if self.state is State.BLOCK and from_front:
            self._blocked_hit(damage)
            return
        absorbed = self.health.take_damage(damage)
        self.health.invuln.start(C.INVULN_TIME)
        self.hurt_flicker.start(C.INVULN_TIME)
        direction = 1 if self.body.cx >= source_x else -1
        self._emit("hurt", *self.center, direction=direction, strength=1.0 if absorbed else 0.0)
        if self.state is State.BLOCK:       # hit from behind: full damage, but the guard holds
            self.body.vx = direction * C.BLOCK_PUSHBACK
            self.block_push.start(C.BLOCK_PUSHBACK_TIME)
            return
        self.body.vx = direction * C.HURT_KNOCKBACK_X
        self.body.vy = C.HURT_KNOCKBACK_Y
        self.hurt_timer.start(C.HURT_TIME)
        self._set_state(State.HURT)

    def _blocked_hit(self: Player, damage: float) -> None:
        self.health.take_damage(damage * C.BLOCK_DAMAGE_MULT)
        self.health.invuln.start(C.BLOCK_INVULN)
        self.absorbed += damage             # counted before the reduction
        self.body.vx = -self.facing * C.BLOCK_PUSHBACK
        self.block_push.start(C.BLOCK_PUSHBACK_TIME)
        self.block_flash.start(C.FLASH_TIME)
        self._emit("block_hit", *self.gauntlet_point(), direction=self.facing, strength=damage)
        if self.absorbed >= C.EMPOWER_THRESHOLD:
            self.absorbed = 0.0
            self.empowered.start(C.EMPOWER_TIME)
            self._record_tech("EMPOWERED")
            self._emit("empowered", *self.center, direction=self.facing)
