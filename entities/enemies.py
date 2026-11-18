"""Enemy kinds (walker, flyer, heavy), their projectiles and the currency they drop.

The shared part (taking damage, knockback, wall slams, stun) is in
entities/enemy_base.py; each kind here only writes its own `_think`.
Drawing is in render/art.py.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import TYPE_CHECKING

import pygame

import config as C
from combat.hitbox import new_attack_id
from core.physics import Body, TileGrid, move_and_collide, slope_surface
from core.timers import Countdown
from entities.enemy_base import Enemy, EnemyEvent, EnemyState

if TYPE_CHECKING:
    from entities.player import Player

__all__ = ["Enemy", "EnemyEvent", "EnemyState", "Walker", "Flyer", "Heavy", "Projectile", "Pickup",
           "spawn_enemies"]


class Walker(Enemy):
    """Patrols, notices you, crouches (telegraph), then charges until a wall or ledge."""
    MAX_HP = C.WALKER_HP
    SIZE = C.WALKER_SIZE
    DROP = C.WALKER_DROP

    def _ground_ahead(self, room: TileGrid) -> bool:
        x = self.body.cx + self.facing * (self.body.w / 2 + 4)
        feet = self.body.feet
        col, row = math.floor(x / C.TILE), math.floor((feet + 4) / C.TILE)
        return room.is_solid(col, row) or slope_surface(room, x, feet + 4) is not None

    def _sees(self, player: Player) -> bool:
        dx = player.body.cx - self.body.cx
        dy = player.body.feet - self.body.feet
        return abs(dx) < C.WALKER_NOTICE_X and abs(dy) < C.WALKER_NOTICE_Y

    def _think(self, dt: float, player: Player, room: TileGrid) -> None:
        b = self.body
        b.vy = min(b.vy + C.GRAVITY * dt, C.MAX_FALL_SPEED)
        s = self.state
        if s is EnemyState.PATROL:
            if self.on_ground and (self.hit_wall or not self._ground_ahead(room)):
                self.facing = -self.facing
            b.vx = self.facing * C.WALKER_PATROL_SPEED * self.speed_mult
            if self._sees(player):
                self.facing = 1 if player.body.cx > b.cx else -1
                self.timer.start(C.WALKER_TELEGRAPH)
                self.state = EnemyState.TELEGRAPH
        elif s is EnemyState.TELEGRAPH:
            b.vx = 0.0
            if not self.timer.active:
                self.timer.start(C.WALKER_CHARGE_TIME)
                self.state = EnemyState.CHARGE
        elif s is EnemyState.CHARGE:
            b.vx = self.facing * C.WALKER_CHARGE_SPEED * self.speed_mult
            if not self.timer.active or self.hit_wall or (self.on_ground and not self._ground_ahead(room)):
                b.vx = 0.0
                self.timer.start(C.WALKER_RECOVER)
                self.state = EnemyState.RECOVER
        elif s is EnemyState.RECOVER:
            b.vx = 0.0
            if not self.timer.active:
                self.state = EnemyState.PATROL

    def _after_knockback(self) -> None:
        self.timer.start(C.WALKER_RECOVER)
        self.state = EnemyState.RECOVER


class Flyer(Enemy):
    """Keeps its distance to one side of you and shoots slow projectiles after aiming."""
    MAX_HP = C.FLYER_HP
    SIZE = C.FLYER_SIZE
    DROP = C.FLYER_DROP
    FLYING = True

    def __init__(self, x: float, y: float) -> None:
        super().__init__(x, y)
        self.home = (self.body.cx, self.body.y + self.body.h / 2)
        self.state = EnemyState.HOVER
        self.shot_cd = Countdown(C.FLYER_SHOT_COOLDOWN * random.uniform(0.3, 1.0))
        self.aim_at = (0.0, 0.0)

    def _think(self, dt: float, player: Player, room: TileGrid) -> None:
        self.shot_cd.tick(dt)
        b = self.body
        cx, cy = self.center
        px, py = player.center
        noticed = math.hypot(px - cx, py - cy) < C.FLYER_NOTICE
        if self.state is EnemyState.AIM:
            b.vx *= max(0.0, 1.0 - 8.0 * dt)
            b.vy *= max(0.0, 1.0 - 8.0 * dt)
            self.aim_at = (px, py)
            self.facing = 1 if px > cx else -1
            if not self.timer.active:
                d = math.hypot(px - cx, py - cy) or 1.0
                speed = C.PROJECTILE_SPEED
                self._emit("shoot", cx + self.facing * 10, cy, self.facing,
                           ((px - cx) / d * speed, (py - cy) / d * speed))
                self.shot_cd.start(C.FLYER_SHOT_COOLDOWN)
                self.state = EnemyState.HOVER
            return
        if noticed:
            side = 1 if cx > px else -1
            tx, ty = px + side * C.FLYER_KEEP_DISTANCE, py - C.FLYER_HOVER_ABOVE
            self.facing = -side
        else:
            tx, ty = self.home
        ty += math.sin(self.time * 3.0) * 12.0
        dx, dy = tx - cx, ty - cy
        dist = math.hypot(dx, dy) or 1.0
        speed = min(C.FLYER_SPEED * self.speed_mult, dist * 4.0)
        k = min(1.0, C.FLYER_STEER * dt)
        b.vx += (dx / dist * speed - b.vx) * k
        b.vy += (dy / dist * speed - b.vy) * k
        if noticed and not self.shot_cd.active:
            self.timer.start(C.FLYER_AIM_TIME)
            self.aim_at = (px, py)
            self.state = EnemyState.AIM

    def _after_knockback(self) -> None:
        self.state = EnemyState.HOVER


class Heavy(Enemy):
    """Big and slow. Walks up to you, raises its arm (0.8 s telegraph), then smashes
    the floor in front of it for 100 damage. Block it, dodge it, or get behind it."""
    MAX_HP = C.HEAVY_HP
    SIZE = C.HEAVY_SIZE
    DROP = C.HEAVY_DROP
    KNOCKBACK_MULT = C.HEAVY_KNOCKBACK_MULT

    def __init__(self, x: float, y: float) -> None:
        super().__init__(x, y)
        self.attack_cd = Countdown()
        self.smash_attack = 0

    @property
    def smash_rect(self) -> pygame.Rect | None:
        """The smash hitbox, only while the smash is active."""
        if self.state is not EnemyState.SMASH:
            return None
        b = self.body
        front = b.x + b.w if self.facing > 0 else b.x - C.HEAVY_SMASH_REACH
        return pygame.Rect(round(front), round(b.feet - C.HEAVY_SMASH_HEIGHT),
                           C.HEAVY_SMASH_REACH, C.HEAVY_SMASH_HEIGHT)

    def danger_zone(self) -> pygame.Rect:
        """Where the smash will land (drawn on the floor during the wind-up)."""
        b = self.body
        front = b.x + b.w if self.facing > 0 else b.x - C.HEAVY_SMASH_REACH
        return pygame.Rect(round(front), round(b.feet - 6), C.HEAVY_SMASH_REACH, 6)

    def _think(self, dt: float, player: Player, room: TileGrid) -> None:
        self.attack_cd.tick(dt)
        b = self.body
        b.vy = min(b.vy + C.GRAVITY * dt, C.MAX_FALL_SPEED)
        dx = player.body.cx - b.cx
        dy = player.body.feet - b.feet
        s = self.state
        if s is EnemyState.PATROL:
            noticed = abs(dx) < C.HEAVY_NOTICE_X and abs(dy) < C.HEAVY_NOTICE_Y
            if noticed:
                self.facing = 1 if dx > 0 else -1
            elif self.on_ground and (self.hit_wall or not self._ground_ahead(room)):
                self.facing = -self.facing
            close = abs(dx) - b.w / 2 < C.HEAVY_ATTACK_RANGE and abs(dy) < C.HEAVY_NOTICE_Y
            if noticed and close and not self.attack_cd.active:
                b.vx = 0.0
                self.timer.start(C.HEAVY_WINDUP)
                self.state = EnemyState.TELEGRAPH
                return
            ahead = self._ground_ahead(room)
            b.vx = self.facing * C.HEAVY_WALK_SPEED * self.speed_mult if ahead or not self.on_ground else 0.0
        elif s is EnemyState.TELEGRAPH:
            b.vx = 0.0                      # facing is locked: get behind it to dodge
            if not self.timer.active:
                self.smash_attack = new_attack_id()
                self.timer.start(C.HEAVY_SMASH_TIME)
                self.state = EnemyState.SMASH
                zone = self.danger_zone()
                self._emit("heavy_smash", zone.centerx, b.feet, self.facing)
        elif s is EnemyState.SMASH:
            b.vx = 0.0
            if not self.timer.active:
                self.timer.start(C.HEAVY_RECOVER)
                self.state = EnemyState.RECOVER
        elif s is EnemyState.RECOVER:
            b.vx = 0.0
            if not self.timer.active:
                self.attack_cd.start(C.HEAVY_ATTACK_COOLDOWN)
                self.state = EnemyState.PATROL

    def _ground_ahead(self, room: TileGrid) -> bool:
        x = self.body.cx + self.facing * (self.body.w / 2 + 4)
        feet = self.body.feet
        col, row = math.floor(x / C.TILE), math.floor((feet + 4) / C.TILE)
        return room.is_solid(col, row) or slope_surface(room, x, feet + 4) is not None

    def _after_knockback(self) -> None:
        self.timer.start(C.HEAVY_RECOVER * 0.5)
        self.state = EnemyState.RECOVER


@dataclass
class Projectile:
    x: float
    y: float
    vx: float
    vy: float
    life: float = C.PROJECTILE_LIFE
    alive: bool = True

    @property
    def rect(self) -> pygame.Rect:
        r = C.PROJECTILE_RADIUS
        return pygame.Rect(round(self.x - r), round(self.y - r), 2 * r, 2 * r)

    def update(self, dt: float, room: TileGrid) -> None:
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.life -= dt
        if self.life <= 0 or room.is_solid(math.floor(self.x / C.TILE), math.floor(self.y / C.TILE)):
            self.alive = False


class Pickup:
    """One piece of currency: pops out, bounces, then flies to you when you're close."""

    def __init__(self, x: float, y: float) -> None:
        s = C.PICKUP_SIZE
        self.body = Body(x - s / 2, y - s / 2, s, s,
                         vx=random.uniform(-160, 160), vy=random.uniform(-520, -260))
        self.magnet = False
        self.collected = False

    def update(self, dt: float, room: TileGrid, player: Player) -> None:
        b = self.body
        px, py = player.center
        dx, dy = px - b.cx, py - (b.y + b.h / 2)
        dist = math.hypot(dx, dy)
        if dist < C.PICKUP_COLLECT_RADIUS:
            self.collected = True
            return
        if self.magnet or dist < C.PICKUP_MAGNET_RADIUS:
            self.magnet = True          # once pulled in, it doesn't let go
            step = min(dist, C.PICKUP_MAGNET_SPEED * dt)
            b.x += dx / dist * step
            b.y += dy / dist * step
            return
        b.vy = min(b.vy + C.GRAVITY * dt, C.MAX_FALL_SPEED)
        fall = b.vy
        result = move_and_collide(b, b.vx * dt, b.vy * dt, room)
        if result.hit_x:
            b.vx = -b.vx * C.PICKUP_BOUNCE
        if result.hit_floor:
            b.vy = -fall * C.PICKUP_BOUNCE if fall > 120 else 0.0
            b.vx *= 0.6
        elif result.hit_ceiling:
            b.vy = 0.0


ENEMY_KINDS: dict[str, type[Enemy]] = {"w": Walker, "b": Flyer, "h": Heavy}


def spawn_enemies(spawns: list[tuple[str, float, float]]) -> list[Enemy]:
    """Create enemies from the room's (letter, tile-centre x, tile-bottom y) list."""
    enemies: list[Enemy] = []
    for letter, x, bottom in spawns:
        kind = ENEMY_KINDS[letter]
        w, h = kind.SIZE
        y = bottom - h if not kind.FLYING else bottom - C.TILE / 2 - h / 2
        enemies.append(kind(x - w / 2, y))
    return enemies
