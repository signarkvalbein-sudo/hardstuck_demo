"""Hand Cannon: the normal arm's short shotgun burst (pellets are in combat/damage.py)."""
from __future__ import annotations

from typing import TYPE_CHECKING

import config as C
from core.input import Input
from entities.states import CAN_SHOOT

if TYPE_CHECKING:
    from entities.player import Player


class CannonMixin:
    """Hand Cannon: a short shotgun burst from the normal arm. Weak on purpose."""

    def _try_fire_cannon(self: Player, inp: Input) -> None:
        """Fire if possible. Never changes the state, so it works while running or jumping."""
        if self.state not in CAN_SHOOT or not inp.pressed("cannon"):
            return
        if self.cannon_shots <= 0 or self.cannon_interval.active:
            return
        self.cannon_shots -= 1
        self.cannon_interval.start(C.CANNON_FIRE_INTERVAL)
        if not self.cannon_reload.active:
            self.cannon_reload.start(C.CANNON_RELOAD)
        x, y = self.aim_origin
        self._emit("cannon", x, y, direction=self.facing, angle=self.aim_angle())

    def _update_cannon(self: Player, dt: float) -> None:
        """Refill one shot every CANNON_RELOAD seconds until full."""
        self.cannon_reload.tick(dt)
        self.cannon_interval.tick(dt)
        if self.cannon_shots < C.CANNON_SHOTS and not self.cannon_reload.active:
            self.cannon_shots += 1
            if self.cannon_shots < C.CANNON_SHOTS:
                self.cannon_reload.start(C.CANNON_RELOAD)
