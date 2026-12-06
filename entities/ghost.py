"""The death ghost: a dark shade that waits where you died, holding the currency you lost.

It drifts towards you, glows (telegraph), then lunges. After a lunge it drifts slowly
for a moment: that is the time to punch it. Beat it and the currency is yours again.
"""
from __future__ import annotations

import math
from typing import TYPE_CHECKING

import config as C
from core.physics import TileGrid
from entities.enemy_base import Enemy, EnemyState

if TYPE_CHECKING:
    from entities.player import Player


class Ghost(Enemy):
    MAX_HP = C.GHOST_HP
    SIZE = C.GHOST_SIZE
    DROP = (0, 0)               # the world pays back the stored currency instead
    FLYING = True
    KNOCKBACK_MULT = 0.6

    def __init__(self, x: float, y: float, currency: int) -> None:
        super().__init__(x, y)
        self.currency = currency
        self.lunge = (0.0, 0.0)

    def _think(self, dt: float, player: Player, room: TileGrid) -> None:
        b = self.body
        px, py = player.center
        cx, cy = self.center
        dx, dy = px - cx, py - cy
        dist = max(1.0, math.hypot(dx, dy))
        s = self.state
        if s is EnemyState.PATROL:
            if dist < C.GHOST_NOTICE:
                speed = C.GHOST_SPEED * self.speed_mult
                b.vx, b.vy = dx / dist * speed, dy / dist * speed
                if dist < C.GHOST_LUNGE_RANGE:
                    self.timer.start(C.GHOST_TELEGRAPH)
                    self.state = EnemyState.TELEGRAPH
            else:                                   # bob in place
                b.vx, b.vy = 0.0, math.sin(self.time * 2.0) * 20.0
            self.facing = 1 if dx > 0 else -1
        elif s is EnemyState.TELEGRAPH:
            b.vx *= max(0.0, 1.0 - 8.0 * dt)
            b.vy *= max(0.0, 1.0 - 8.0 * dt)
            self.facing = 1 if dx > 0 else -1
            if not self.timer.active:
                self.lunge = (dx / dist * C.GHOST_LUNGE_SPEED, dy / dist * C.GHOST_LUNGE_SPEED)
                self.timer.start(C.GHOST_LUNGE_TIME)
                self.state = EnemyState.CHARGE
        elif s is EnemyState.CHARGE:
            b.vx, b.vy = self.lunge
            if not self.timer.active or self.hit_wall:
                self.timer.start(C.GHOST_RECOVER)
                self.state = EnemyState.RECOVER
        elif s is EnemyState.RECOVER:
            b.vx *= max(0.0, 1.0 - 3.0 * dt)
            b.vy *= max(0.0, 1.0 - 3.0 * dt)
            if not self.timer.active:
                self.state = EnemyState.PATROL

    def _after_knockback(self) -> None:
        self.timer.start(C.GHOST_RECOVER)
        self.state = EnemyState.RECOVER

    def update(self, dt: float, player: Player, room: TileGrid) -> None:
        super().update(dt, player, room)
        if self.dead and self.body.y > room.pixel_h:     # never lost to a pit: it floats
            self.dead = False
            self.state = EnemyState.RECOVER
            self.body.y = room.pixel_h - self.body.h - C.TILE * 2
