"""The shared enemy base: states, events, taking damage, knockback, wall slams, stun.

Each enemy kind (entities/enemies.py) only writes its own `_think` for its normal
behaviour; everything about being hit lives here.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass
from enum import Enum, auto
from typing import TYPE_CHECKING

import pygame

import config as C
from combat.hitbox import HitMemory, hurtbox
from core.physics import Body, TileGrid, move_and_collide, touching_ground
from core.timers import Countdown

if TYPE_CHECKING:
    from entities.player import Player


class EnemyState(Enum):
    PATROL = auto()
    TELEGRAPH = auto()
    CHARGE = auto()
    RECOVER = auto()
    HOVER = auto()
    AIM = auto()
    SMASH = auto()
    KNOCKBACK = auto()
    STUNNED = auto()
    DEAD = auto()


@dataclass
class EnemyEvent:
    kind: str                   # wall_slam, die, shoot
    x: float
    y: float
    direction: int = 0
    velocity: tuple[float, float] = (0.0, 0.0)


class Enemy:
    MAX_HP = 100.0
    SIZE = (32, 32)
    DROP = (1, 1)
    FLYING = False
    KNOCKBACK_MULT = 1.0        # heavier enemies are pushed less

    def __init__(self, x: float, y: float) -> None:
        self.body = Body(x, y, *self.SIZE)
        self.hp = self.MAX_HP
        self.facing = -1
        self.state = EnemyState.PATROL
        self.timer = Countdown()            # time left in the current behaviour state
        self.flash = Countdown()
        self.knock = Countdown()
        self.stun = Countdown()
        self.slow = Countdown()
        self.hit_memory = HitMemory()
        self.on_ground = False
        self.hit_wall = False
        self.dying = False                  # out of HP, finishing its knockback flight
        self.dead = False
        self.time = random.uniform(0, 10)   # so flyers don't all bob in sync
        self.events: list[EnemyEvent] = []

    # --- queries -------------------------------------------------------------------
    @property
    def center(self) -> tuple[float, float]:
        return self.body.cx, self.body.y + self.body.h / 2

    @property
    def hurtbox(self) -> pygame.Rect:
        return hurtbox(self.body)

    @property
    def contact_active(self) -> bool:
        """Touching it hurts, unless it's knocked around, stunned or dying."""
        return not self.dying and self.state not in (EnemyState.KNOCKBACK, EnemyState.STUNNED, EnemyState.DEAD)

    @property
    def speed_mult(self) -> float:
        return C.SLAM_SLOW_MULT if self.slow.active else 1.0

    def _emit(self, kind: str, x: float, y: float, direction: int = 0,
              velocity: tuple[float, float] = (0.0, 0.0)) -> None:
        self.events.append(EnemyEvent(kind, x, y, direction, velocity))

    # --- damage -----------------------------------------------------------------------
    def take_damage(self, damage: float, kvx: float = 0.0, kvy: float = 0.0) -> None:
        if self.dead:
            return
        self.hp -= damage
        self.flash.start(C.ENEMY_FLASH_TIME)
        if self.hp <= 0:
            self.dying = True
        kvx, kvy = kvx * self.KNOCKBACK_MULT, kvy * self.KNOCKBACK_MULT
        if kvx or kvy:
            self.body.vx, self.body.vy = kvx, kvy
            if kvx:
                self.facing = -1 if kvx > 0 else 1   # it faces the hit
            self.knock.start(C.KNOCKBACK_TIME)
            self.state = EnemyState.KNOCKBACK
        elif self.dying:
            self.die()

    def die(self) -> None:
        if not self.dead:
            self.dead = True
            self.state = EnemyState.DEAD
            self._emit("die", *self.center)

    # --- update -----------------------------------------------------------------------
    def update(self, dt: float, player: Player, room: TileGrid) -> None:
        if self.dead:
            return
        self.time += dt
        for t in (self.timer, self.flash, self.knock, self.stun, self.slow):
            t.tick(dt)
        if self.state is EnemyState.KNOCKBACK:
            self._update_knockback(dt, room)
        else:
            if self.state is EnemyState.STUNNED:
                self._update_stunned(dt)
            else:
                self._think(dt, player, room)
            self._move(dt, room)
        if self.body.y > room.pixel_h + C.FALL_RESPAWN_MARGIN:  # type: ignore[attr-defined]
            self.dead = True
            self.state = EnemyState.DEAD

    def _think(self, dt: float, player: Player, room: TileGrid) -> None:
        raise NotImplementedError

    def _after_knockback(self) -> None:
        raise NotImplementedError

    def _move(self, dt: float, room: TileGrid) -> None:
        b = self.body
        snap = abs(b.vx) * dt + 2.0 if (self.on_ground and not self.FLYING and b.vy >= 0) else 0.0
        result = move_and_collide(b, b.vx * dt, b.vy * dt, room, snap)
        self.hit_wall = bool(result.hit_x)
        if result.hit_x:
            b.vx = 0.0
        if result.hit_floor or result.hit_ceiling:
            b.vy = 0.0
        self.on_ground = touching_ground(b, room, snap=b.vy >= 0)

    def _update_knockback(self, dt: float, room: TileGrid) -> None:
        b = self.body
        if not self.FLYING:
            b.vy = min(b.vy + C.GRAVITY * dt, C.MAX_FALL_SPEED)
        # Drag always applies, so knockback distance is predictable (~10 tiles at full charge).
        b.vx -= math.copysign(min(abs(b.vx), C.KNOCKBACK_DRAG * dt), b.vx)
        if self.FLYING:
            b.vy -= math.copysign(min(abs(b.vy), C.KNOCKBACK_DRAG * dt), b.vy)
        speed = b.vx
        result = move_and_collide(b, b.vx * dt, b.vy * dt, room)
        if result.hit_floor or result.hit_ceiling:
            b.vy = 0.0
        self.on_ground = touching_ground(b, room, snap=b.vy >= 0)
        if result.hit_x:
            b.vx = 0.0
            if abs(speed) >= C.WALL_SLAM_MIN_SPEED:
                # Wall slam: report it (damage.py adds the bonus), bounce off, get stunned.
                direction = 1 if speed > 0 else -1
                wall_x = b.x + b.w if direction > 0 else b.x
                self._emit("wall_slam", wall_x, self.center[1], direction)
                b.vx = -direction * C.WALL_SLAM_BOUNCE
                self.stun.start(C.WALL_SLAM_STUN)
                self.state = EnemyState.STUNNED
                return
        if not self.knock.active and (self.on_ground or self.FLYING):
            if self.dying:
                self.die()
            else:
                self._after_knockback()

    def predict_wall_slam(self, room: TileGrid, dt: float = 1.0 / C.UPDATE_HZ,
                          max_time: float = 1.5) -> tuple[float, float, int] | None:
        """Where the current knockback will slam into a wall (x, y, direction), or None.
        Runs the same steps as _update_knockback on a copy of the body, so impact frames
        can show wall cracks at the moment of the hit, before the flight happens."""
        if self.state is not EnemyState.KNOCKBACK:
            return None
        b = Body(self.body.x, self.body.y, self.body.w, self.body.h, self.body.vx, self.body.vy)
        knock = self.knock.left
        for _ in range(int(max_time / dt)):
            knock -= dt
            if not self.FLYING:
                b.vy = min(b.vy + C.GRAVITY * dt, C.MAX_FALL_SPEED)
            b.vx -= math.copysign(min(abs(b.vx), C.KNOCKBACK_DRAG * dt), b.vx)
            if self.FLYING:
                b.vy -= math.copysign(min(abs(b.vy), C.KNOCKBACK_DRAG * dt), b.vy)
            speed = b.vx
            result = move_and_collide(b, b.vx * dt, b.vy * dt, room)
            if result.hit_floor or result.hit_ceiling:
                b.vy = 0.0
            on_ground = touching_ground(b, room, snap=b.vy >= 0)
            if result.hit_x:
                b.vx = 0.0
                if abs(speed) >= C.WALL_SLAM_MIN_SPEED:
                    direction = 1 if speed > 0 else -1
                    return (b.x + b.w if direction > 0 else b.x), b.y + b.h / 2, direction
            if knock <= 1e-9 and (on_ground or self.FLYING):
                return None
        return None

    def _update_stunned(self, dt: float) -> None:
        b = self.body
        if not self.FLYING:
            b.vy = min(b.vy + C.GRAVITY * dt, C.MAX_FALL_SPEED)
        b.vx -= math.copysign(min(abs(b.vx), C.KNOCKBACK_DRAG * dt), b.vx)
        if self.FLYING:
            b.vy *= max(0.0, 1.0 - 6.0 * dt)
        if self.dying:
            self.die()
        elif not self.stun.active:
            self._after_knockback()
