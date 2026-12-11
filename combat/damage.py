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
from combat.impact_frames import ImpactEvent
from core.audio import sfx
from core.timers import Countdown
from entities.states import METEOR_STATES, State

if TYPE_CHECKING:
    from entities.enemy_base import Enemy
    from world.world import World

# The player can't be hurt by touching an enemy while attacking with these.
CONTACT_IMMUNE = {State.PUNCH_FLIGHT, State.SLAM_FALL} | METEOR_STATES


MAX_HP = C.PLAYER_MASKS * C.MASK_HP
# Which sound a hit makes, by attack kind (anything else: "hit").
HIT_SOUNDS = {"melee": "melee_hit", "punch": "punch_hit"}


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

    def heal(self, amount: float) -> None:
        self.hp = min(MAX_HP, self.hp + amount)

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
    for box in player_hitboxes(player) + [wave.hitbox() for wave in world.quakes]:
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
            hit_enemy(world, enemy, box.damage, kvx, kvy, contact, kvx and (1 if kvx > 0 else -1),
                      hitstop=box.hitstop, shake=box.shake, sparks=6 if box.kind == "melee" else 10,
                      sound=HIT_SOUNDS.get(box.kind, "hit"))
            if box.kind == "melee":
                player.melee_connected()
            if box.overhealth:
                player.health.gain_overhealth(C.OVERHEALTH_PER_HIT)
            if box.splash:
                others = _splash(world, box, enemy, kvx, kvy)
                _raise_impact(world, box, [enemy, *others], contact)
            if box.stops_attacker:
                player.punch_connected()
                break


def _raise_impact(world: World, box: Hitbox, targets: list[Enemy], contact: tuple[float, float]) -> None:
    """An Empowered punch connected: play impact frames (combat/impact_frames.py).
    The knockback has just started, so we look ahead to see if it ends in a wall slam
    (cracks + a higher tier) and whether that slam's bonus damage kills."""
    ox, oy = world.camera.offset
    damage = box.damage
    kill = any(t.dying or t.dead for t in targets)
    wall_point = None
    for target in targets:
        slam = target.predict_wall_slam(world.room)
        if slam is not None:
            wall_point = (slam[0] - ox, slam[1] - oy)
            damage += C.WALL_SLAM_DAMAGE
            kill = kill or target.hp - C.WALL_SLAM_DAMAGE <= 0
            break
    world.start_impact(ImpactEvent(
        "empowered_punch", (contact[0] - ox, contact[1] - oy), (world.player.facing, 0.0), damage,
        targets, wall_slam=wall_point is not None, wall_point=wall_point, kill=kill,
        boss=any(getattr(t, "IS_BOSS", False) for t in targets),
        seed=random.getrandbits(32), camera=(ox, oy)))


def _splash(world: World, box: Hitbox, target: Enemy, kvx: float, kvy: float) -> list[Enemy]:
    """Empowered punch: everything within EMPOWER_SPLASH_RADIUS of the target is hit too.
    Returns the extra enemies it hit."""
    area = target.hurtbox.inflate(2 * box.splash, 2 * box.splash)
    cx, cy = target.center
    world.particles.ring(cx, cy, 10, box.splash, 0.25, color=C.COLOR_EMPOWER)
    world.particles.ring(cx, cy, 4, box.splash * 0.6, 0.18, color=C.COLOR_EMPOWER_HOT)
    hit = []
    for other in world.enemies:
        if other is target or other.dead or other.dying or not area.colliderect(other.hurtbox):
            continue
        if other.hit_memory.first_hit(box.attack_id):
            hit_enemy(world, other, box.damage, kvx, kvy, other.center, 1 if kvx > 0 else -1, hitstop=0,
                      sound="punch_hit")
            hit.append(other)
            if box.overhealth:
                world.player.health.gain_overhealth(C.OVERHEALTH_PER_HIT)
    return hit


def hit_enemy(world: World, enemy: Enemy, damage: float, kvx: float, kvy: float,
              point: tuple[float, float], direction: int, hitstop: int = C.HITSTOP_HIT,
              shake: float = C.SHAKE_HIT, sparks: int = 10, meter: bool = True, sound: str = "hit") -> None:
    """Damage + knockback + the normal hit cues (white flash, sparks, hit-stop, shake).
    Damage dealt fills the Meteor Strike meter (except the meteor's own)."""
    enemy.take_damage(damage, kvx, kvy)
    sfx.play(sound, 0.6 + 0.4 * min(1.0, damage / C.PUNCH_DAMAGE_MAX))
    if meter:
        world.player.add_meter(damage)
    world.damage_numbers.append(DamageNumber(point[0], point[1] - 10, damage))
    world.particles.sparks(point[0], point[1], sparks, direction or 1)
    world.particles.ink(point[0], point[1], 4, direction or 1)
    if hitstop:
        world.hitstop.freeze(hitstop)
    if shake:
        world.camera.add_shake(shake)


def wall_slam(world: World, enemy: Enemy, x: float, y: float, direction: int) -> None:
    """An enemy hit a wall during knockback: bonus damage and much bigger cues."""
    enemy.take_damage(C.WALL_SLAM_DAMAGE)
    sfx.play("wall_slam")
    world.player.add_meter(C.WALL_SLAM_DAMAGE)
    world.damage_numbers.append(DamageNumber(x, y - 24, C.WALL_SLAM_DAMAGE, big=True))
    fx = world.particles
    fx.sparks(x, y, 26, direction)
    fx.ink(x, y, 10, -direction)
    fx.ring(x, y, 10, 70, 0.3)
    fx.ring(x, y, 4, 40, 0.18)
    fx.dust(x, y + 10, 10, -direction)
    fx.rocks(x, y, 6)
    world.cracks.append(make_crack(x, y, direction))
    world.hitstop.freeze(C.HITSTOP_WALL_SLAM)
    world.camera.add_shake(C.SHAKE_WALL_SLAM)


def make_crack(x: float, y: float, direction: int) -> Crack:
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
        for box in getattr(enemy, "attack_boxes", list)():     # the boss: (rect, damage, x[, unblockable])
            if not enemy.dead and box[0].colliderect(body):
                source_x = box[2] if len(box) < 4 or not box[3] else player.body.cx - player.facing * 64
                player.take_hit(source_x, box[1])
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
    """Fire CANNON_PELLETS pellets in a narrow cone towards `angle` (radians, +y down)."""
    world.particles.ring(x, y, 2, 8, 0.05)                  # muzzle flash
    for i in range(C.CANNON_PELLETS):
        spread = -C.CANNON_SPREAD + 2 * C.CANNON_SPREAD * i / max(1, C.CANNON_PELLETS - 1)
        rad = angle + math.radians(spread + random.uniform(-1.5, 1.5))
        world.pellets.append(Pellet(x, y, math.cos(rad) * C.CANNON_PELLET_SPEED,
                                    math.sin(rad) * C.CANNON_PELLET_SPEED, new_attack_id()))


@dataclass
class Pellet:
    """One Hand Cannon pellet: a projectile with no gravity and a constant speed.

    Damage depends on how far it has flown: full up to CANNON_FALLOFF_1, then less up
    to CANNON_FALLOFF_2, then less again until CANNON_MAX_RANGE. It stops at the first
    wall or enemy.
    """
    x: float
    y: float
    vx: float
    vy: float
    attack_id: int
    travelled: float = 0.0
    alive: bool = True

    @property
    def tier(self) -> int:
        """0 = full damage, 1 = after the first falloff, 2 = after the second."""
        if self.travelled <= C.CANNON_FALLOFF_1:
            return 0
        return 1 if self.travelled <= C.CANNON_FALLOFF_2 else 2

    def update(self, dt: float, world: World) -> None:
        speed = math.hypot(self.vx, self.vy)
        dx, dy = self.vx / speed, self.vy / speed
        todo = speed * dt
        while todo > 0 and self.alive:
            step = min(8.0, todo)          # small steps so it can't skip through an enemy or a tile
            todo -= step
            self.x += dx * step
            self.y += dy * step
            self.travelled += step
            if world.room.is_solid(math.floor(self.x / C.TILE), math.floor(self.y / C.TILE)):
                world.particles.ring(self.x, self.y, 1, 5, 0.06)
                self.alive = False
            elif self.travelled >= C.CANNON_MAX_RANGE:
                self.alive = False
            else:
                self._hit_enemies(world, dx, dy)

    def _hit_enemies(self, world: World, dx: float, dy: float) -> None:
        for enemy in world.enemies:
            if enemy.dead or enemy.dying or not enemy.hurtbox.collidepoint(self.x, self.y):
                continue
            if enemy.hit_memory.first_hit(self.attack_id):
                k = C.CANNON_FALLOFF_MULTS[self.tier]
                hit_enemy(world, enemy, C.CANNON_PELLET_DAMAGE * k, dx * C.CANNON_KNOCKBACK * k,
                          dy * C.CANNON_KNOCKBACK * k, (self.x, self.y), 1 if dx >= 0 else -1,
                          hitstop=0, shake=0.0, sparks=3, sound="cannon_hit")
                self.alive = False
                return
