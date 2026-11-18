"""Damage: player health and overhealth, hits, knockback, wall slams, hit-stop, the Hand Cannon.

Hit-stop: on a hit the whole world freezes for a few fixed steps (8, or 14 on a
wall slam). Freezing for ~0.1 s makes a blow feel heavy. The main loop keeps
collecting key presses during the freeze, so nothing you press is lost.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import config as C
from combat.hitbox import Hitbox, new_attack_id, player_hitboxes
from core.timers import Countdown
from entities.states import State

if TYPE_CHECKING:
    from entities.enemy_base import Enemy
    from world.world import World

# The player can't be hurt by touching an enemy while attacking with these.
CONTACT_IMMUNE = {State.PUNCH_FLIGHT, State.SLAM_FALL}


MAX_HP = C.PLAYER_MASKS * C.MASK_HP


@dataclass
class Health:
    """Health in points behind the masks (MASK_HP per mask), plus overhealth.

    Overhealth is used up first. A normal hit (MASK_HP or less) is absorbed
    completely by any overhealth that is left; a bigger hit (the heavy's smash)
    eats the overhealth and the rest goes to the masks.
    """
    hp: float = MAX_HP
    overhealth: float = 0.0
    decay_delay: Countdown = field(default_factory=Countdown)
    invuln: Countdown = field(default_factory=Countdown)

    @property
    def masks(self) -> int:
        """Masks still (at least partly) there."""
        return math.ceil(self.hp / C.MASK_HP - 1e-9)

    @masks.setter
    def masks(self, value: int) -> None:
        self.hp = value * C.MASK_HP

    def update(self, dt: float) -> None:
        self.invuln.tick(dt)
        self.decay_delay.tick(dt)
        if not self.decay_delay.active and self.overhealth > 0:
            self.overhealth = max(0.0, self.overhealth - C.OVERHEALTH_DECAY * dt)

    def gain_overhealth(self, amount: float) -> None:
        self.overhealth = min(C.OVERHEALTH_MAX, self.overhealth + amount)
        self.decay_delay.start(C.OVERHEALTH_DECAY_DELAY)

    def take_damage(self, damage: float) -> bool:
        """Apply damage (after any block reduction). Returns True if overhealth took all of it."""
        if self.overhealth > 0:
            if damage <= C.MASK_HP:
                self.overhealth = max(0.0, self.overhealth - damage)
                return True
            used = min(self.overhealth, damage)
            self.overhealth -= used
            damage -= used
        self.hp = max(0.0, self.hp - damage)
        return False

    def refill(self) -> None:
        self.hp = MAX_HP
        self.overhealth = 0.0
        self.invuln.clear()


@dataclass
class DamageNumber:
    """Floating number shown only in the debug overlay."""
    x: float
    y: float
    value: float
    big: bool = False
    life: float = 0.8


@dataclass
class Crack:
    """Cracks drawn on a wall where an enemy was slammed into it."""
    x: float
    y: float
    direction: int
    lines: list[list[tuple[float, float]]]
    life: float = 2.0


# --- resolving hits -------------------------------------------------------------------
def resolve_combat(world: World) -> None:
    _player_attacks(world)
    _enemy_attacks(world)


def _player_attacks(world: World) -> None:
    player = world.player
    for box in player_hitboxes(player):
        targets = [e for e in world.enemies if not e.dead and not e.dying and box.rect.colliderect(e.hurtbox)]
        # The punch hits the nearest enemy first and stops there.
        targets.sort(key=lambda e: abs(e.body.cx - player.body.cx))
        for enemy in targets:
            if not enemy.hit_memory.first_hit(box.attack_id):
                continue
            kvx, kvy = box.knockback
            if box.radial:
                kvx = math.copysign(kvx, enemy.body.cx - box.origin_x or player.facing)
                enemy.slow.start(C.SLAM_SLOW_TIME)
            contact = box.rect.clip(enemy.hurtbox).center
            hit_enemy(world, enemy, box.damage, kvx, kvy, contact, kvx and (1 if kvx > 0 else -1))
            if box.overhealth:
                player.health.gain_overhealth(C.OVERHEALTH_PER_HIT)
            if box.splash:
                _splash(world, box, enemy, kvx, kvy)
            if box.stops_attacker:
                player.punch_connected()
                break


def _splash(world: World, box: Hitbox, target: Enemy, kvx: float, kvy: float) -> None:
    """Empowered punch: everything within EMPOWER_SPLASH_RADIUS of the target is hit too."""
    area = target.hurtbox.inflate(2 * box.splash, 2 * box.splash)
    cx, cy = target.center
    world.particles.ring(cx, cy, 10, box.splash, 0.25, color=C.COLOR_EMPOWER)
    world.particles.ring(cx, cy, 4, box.splash * 0.6, 0.18, color=C.COLOR_EMPOWER_HOT)
    for other in world.enemies:
        if other is target or other.dead or other.dying or not area.colliderect(other.hurtbox):
            continue
        if other.hit_memory.first_hit(box.attack_id):
            hit_enemy(world, other, box.damage, kvx, kvy, other.center, 1 if kvx > 0 else -1, hitstop=0)
            if box.overhealth:
                world.player.health.gain_overhealth(C.OVERHEALTH_PER_HIT)


def hit_enemy(world: World, enemy: Enemy, damage: float, kvx: float, kvy: float,
              point: tuple[float, float], direction: int, hitstop: int = C.HITSTOP_HIT,
              shake: float = C.SHAKE_HIT, sparks: int = 10) -> None:
    """Damage + knockback + the normal hit cues (white flash, sparks, hit-stop, shake)."""
    enemy.take_damage(damage, kvx, kvy)
    world.damage_numbers.append(DamageNumber(point[0], point[1] - 10, damage))
    world.particles.sparks(point[0], point[1], sparks, direction or 1)
    if hitstop:
        world.hitstop.freeze(hitstop)
    if shake:
        world.camera.add_shake(shake)


def wall_slam(world: World, enemy: Enemy, x: float, y: float, direction: int) -> None:
    """An enemy hit a wall during knockback: bonus damage and much bigger cues."""
    enemy.take_damage(C.WALL_SLAM_DAMAGE)
    world.damage_numbers.append(DamageNumber(x, y - 24, C.WALL_SLAM_DAMAGE, big=True))
    fx = world.particles
    fx.sparks(x, y, 26, direction)
    fx.ring(x, y, 10, 70, 0.3)
    fx.ring(x, y, 4, 40, 0.18)
    fx.dust(x, y + 10, 10, -direction)
    fx.rocks(x, y, 6)
    world.cracks.append(_make_crack(x, y, direction))
    world.hitstop.freeze(C.HITSTOP_WALL_SLAM)
    world.camera.add_shake(C.SHAKE_WALL_SLAM)


def _make_crack(x: float, y: float, direction: int) -> Crack:
    """A few jagged lines spreading over the wall surface from the impact point."""
    lines = []
    for _ in range(6):
        angle = random.uniform(-math.pi / 2, math.pi / 2) + (0 if direction > 0 else math.pi)
        px, py = x, y
        line = [(px, py)]
        for _ in range(3):
            angle += random.uniform(-0.5, 0.5)
            length = random.uniform(6, 14)
            px, py = px + math.cos(angle) * length, py + math.sin(angle) * length
            line.append((px, py))
        lines.append(line)
    return Crack(x, y, direction, lines)


def _enemy_attacks(world: World) -> None:
    """Heavy smashes, projectiles and body contact. Blocking is decided in Player.take_hit."""
    player = world.player
    if player.health.invuln.active:
        return
    body = player.hurtbox
    for enemy in world.enemies:
        smash = getattr(enemy, "smash_rect", None)
        if smash is not None and not enemy.dead and smash.colliderect(body):
            player.take_hit(enemy.body.cx, C.HEAVY_SMASH_DAMAGE)
            return
    for proj in world.projectiles:
        if proj.alive and proj.rect.colliderect(body):
            proj.alive = False
            player.take_hit(proj.x, C.ENEMY_HIT_DAMAGE)
            return
    if player.state in CONTACT_IMMUNE:
        return
    for enemy in world.enemies:
        if enemy.dead or not enemy.contact_active:
            continue
        if enemy.hurtbox.inflate(-2 * C.CONTACT_SHRINK, -2 * C.CONTACT_SHRINK).colliderect(body):
            player.take_hit(enemy.body.cx, C.ENEMY_HIT_DAMAGE)
            return


# --- Hand Cannon ---------------------------------------------------------------------
def fire_cannon(world: World, x: float, y: float, angle: float) -> None:
    """Hitscan pellets towards `angle` (radians, +y down): each travels instantly until it
    hits an enemy, a wall or its range."""
    fx = world.particles
    fx.ring(x, y, 2, 8, 0.05)                       # muzzle flash
    for i in range(C.CANNON_PELLETS):
        spread = -C.CANNON_SPREAD + 2 * C.CANNON_SPREAD * i / max(1, C.CANNON_PELLETS - 1)
        rad = angle + math.radians(spread + random.uniform(-1.5, 1.5))
        dx, dy = math.cos(rad), math.sin(rad)
        end_x, end_y, hit = _trace(world, x, y, dx, dy)
        fx.tracer(x, y, end_x, end_y)
        if hit is not None:
            side = 1 if dx >= 0 else -1
            hit_enemy(world, hit, C.CANNON_PELLET_DAMAGE, dx * C.CANNON_KNOCKBACK, dy * C.CANNON_KNOCKBACK,
                      (end_x, end_y), side, hitstop=0, shake=0.0, sparks=3)


def _trace(world: World, x: float, y: float, dx: float, dy: float) -> tuple[float, float, Enemy | None]:
    step = 4.0
    attack = new_attack_id()
    for i in range(1, int(C.CANNON_RANGE / step) + 1):
        px, py = x + dx * step * i, y + dy * step * i
        if world.room.is_solid(math.floor(px / C.TILE), math.floor(py / C.TILE)):
            return px, py, None
        for enemy in world.enemies:
            if not enemy.dead and not enemy.dying and enemy.hurtbox.collidepoint(px, py):
                if enemy.hit_memory.first_hit(attack):
                    return px, py, enemy
    return x + dx * C.CANNON_RANGE, y + dy * C.CANNON_RANGE, None
