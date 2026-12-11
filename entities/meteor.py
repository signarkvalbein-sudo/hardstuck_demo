"""Meteor Strike, the ultimate: leap out of sight, steer a target circle, crash down.

    METEOR_RISE  fly straight up for METEOR_RISE_TIME (through anything; you can't be hit)
    METEOR_AIM   hidden; A/D moves the target circle along the floor below for up to
                 METEOR_AIM_TIME (Q, J or Space drops early); the camera zooms out
    METEOR_FALL  appear above the circle and crash down; the landing is the biggest hit

The meter fills from damage you deal (see combat/damage.py). The blast itself is in
combat/meteor_hits.py, raised by the "meteor_land" event.
"""
from __future__ import annotations

import math
from typing import TYPE_CHECKING

import config as C
from core.input import Input
from core.physics import TileGrid
from entities.states import State

if TYPE_CHECKING:
    from entities.player import Player

STARTS_FROM = {State.IDLE, State.RUN, State.AIR, State.SLIDE, State.PUNCH_END, State.SLAM_LAND}


def find_floor(room: TileGrid, x: float, from_y: float) -> float | None:
    """The first floor below (x, from_y): skip any solid you start in, then fall through air."""
    col = math.floor(x / C.TILE)
    rows = room.rows                        # type: ignore[attr-defined]
    r = max(0, math.floor(from_y / C.TILE))
    while r < rows and room.is_solid(col, r):
        r += 1
    while r < rows and not room.is_solid(col, r) and room.slope_at(col, r) is None:  # type: ignore[attr-defined]
        r += 1
    return r * C.TILE if r < rows else None


class MeteorMixin:
    def add_meter(self: Player, damage: float) -> None:
        if self.state not in (State.METEOR_RISE, State.METEOR_AIM, State.METEOR_FALL):
            self.meteor_meter = min(C.METEOR_METER_MAX, self.meteor_meter + damage)

    @property
    def meteor_ready(self: Player) -> bool:
        return self.meteor_meter >= C.METEOR_METER_MAX

    def _try_start_meteor(self: Player, inp: Input) -> bool:
        if not inp.pressed("meteor") or not self.meteor_ready or self.state not in STARTS_FROM:
            return False
        room = self.room
        floor = find_floor(room, self.body.cx, self.body.feet - C.TILE)
        if floor is None:
            return False
        self.meteor_meter = 0.0
        self.meteor_x, self.meteor_floor = self.body.cx, floor
        self.meteor_from = self.body.feet - 2 * C.TILE   # targets can't be far above where you left
        self.body.vx, self.body.vy = 0.0, -C.METEOR_RISE_SPEED
        self.meteor_timer.start(C.METEOR_RISE_TIME)
        self._set_state(State.METEOR_RISE)
        self._record_tech("METEOR STRIKE")
        self._emit("meteor_rise", *self.feet, direction=self.facing)
        return True

    def _update_meteor_rise(self: Player, dt: float, inp: Input) -> None:
        self.health.invuln.start(0.1)
        self.health.heal(C.METEOR_HEAL_PER_SECOND * dt)
        if not self.meteor_timer.active:
            self.body.vy = 0.0
            self.meteor_timer.start(C.METEOR_AIM_TIME)
            self._set_state(State.METEOR_AIM)

    def _update_meteor_aim(self: Player, dt: float, inp: Input) -> None:
        self.health.invuln.start(0.1)
        self.health.heal(C.METEOR_HEAL_PER_SECOND * dt)       # out of sight: catch your breath
        direction = inp.axis_x()
        if direction:
            self.facing = direction
            x = self.meteor_x + direction * C.METEOR_AIM_SPEED * dt
            x = min(max(x, C.TILE * 1.5), self.room.pixel_w - C.TILE * 1.5)
            floor = find_floor(self.room, x, self.meteor_from)
            if floor is not None:
                self.meteor_x, self.meteor_floor = x, floor
        drop = inp.pressed("meteor") or inp.pressed("punch") or inp.jump_buffered
        if drop or not self.meteor_timer.active:
            inp.consume_jump()
            self._start_meteor_fall()

    def _start_meteor_fall(self: Player) -> None:
        """Appear above the target (lower if there is a ceiling) and crash down."""
        room, b = self.room, self.body
        col = math.floor(self.meteor_x / C.TILE)
        floor_row = round(self.meteor_floor / C.TILE)
        top = floor_row
        while top > 0 and floor_row - top < C.METEOR_DROP_HEIGHT and not room.is_solid(col, top - 1):
            top -= 1
        b.x = self.meteor_x - b.w / 2
        b.y = min(top * C.TILE, self.meteor_floor - b.h)
        b.vx, b.vy = 0.0, C.METEOR_FALL_SPEED
        self._set_state(State.METEOR_FALL)

    def _update_meteor_fall(self: Player, dt: float, inp: Input) -> None:
        self.health.invuln.start(0.1)
        self.body.vy = C.METEOR_FALL_SPEED
        self._add_afterimage(C.COLOR_METEOR, C.TRAIL_LIFE_FULL, stretched=True)

    def _move_meteor(self: Player, dt: float) -> None:
        """Rising and aiming ignore the tiles (you are 'off screen')."""
        self.body.y += self.body.vy * dt

    def _land_meteor(self: Player) -> None:
        x, y = self.feet
        self.body.vx = self.body.vy = 0.0
        self.health.invuln.start(C.METEOR_LAND_TIME)
        self.slam_land_timer.start(C.METEOR_LAND_TIME)
        self._set_state(State.SLAM_LAND)
        self._emit("meteor_land", x, y, direction=self.facing)
