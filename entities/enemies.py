"""Regular enemies (walker, flyer), their projectiles and the currency they drop.

Each enemy is a small state machine like the player. The shared part (taking
damage, being knocked back, wall slams, stun) lives in `Enemy`; each kind only
writes its own `_think` for its normal behaviour. Drawing is in render/art.py.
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
from core.physics import Body, TileGrid, move_and_collide, slope_surface, touching_ground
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


ENEMY_KINDS: dict[str, type[Enemy]] = {"w": Walker, "b": Flyer}


def spawn_enemies(spawns: list[tuple[str, float, float]]) -> list[Enemy]:
    """Create enemies from the room's (letter, tile-centre x, tile-bottom y) list."""
    enemies: list[Enemy] = []
    for letter, x, bottom in spawns:
        kind = ENEMY_KINDS[letter]
        w, h = kind.SIZE
        y = bottom - h if not kind.FLYING else bottom - C.TILE / 2 - h / 2
        enemies.append(kind(x - w / 2, y))
    return enemies
