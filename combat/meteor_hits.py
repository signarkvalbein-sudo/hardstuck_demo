"""The Meteor Strike landing: damage that falls off from the centre, knockback outwards,
and the biggest freeze, shake and flash in the game."""
from __future__ import annotations

import math
from typing import TYPE_CHECKING

import random

import config as C
from combat.damage import hit_enemy
from combat.impact_frames import ImpactEvent
from combat.hitbox import new_attack_id
from combat.quake import QuakeWave, floor_at

if TYPE_CHECKING:
    from entities.enemy_base import Enemy
    from world.world import World


def meteor_blast(world: World, x: float, y: float) -> list[Enemy]:
    """Hit every enemy within METEOR_RADIUS of the landing point (x, feet y)."""
    player = world.player
    hits: list[Enemy] = []
    for enemy in world.enemies:
        if enemy.dead or enemy.dying:
            continue
        ex, ey = enemy.center
        # Mostly horizontal distance: an enemy standing on the same floor is "close".
        dist = math.hypot(ex - x, max(0.0, abs(ey - (y - 30)) - 40))
        if dist > C.METEOR_RADIUS:
            continue
        k = dist / C.METEOR_RADIUS
        damage = C.METEOR_DAMAGE_CENTER + (C.METEOR_DAMAGE_EDGE - C.METEOR_DAMAGE_CENTER) * k
        direction = (1 if ex >= x else -1) if abs(ex - x) > 2 else player.facing
        hit_enemy(world, enemy, round(damage), direction * C.METEOR_KNOCKBACK, -C.METEOR_LIFT,
                  (ex, ey), direction, hitstop=0, shake=0.0, sparks=16, meter=False)
        player.health.gain_overhealth(C.METEOR_OVERHEALTH)
        hits.append(enemy)

    fx = world.particles
    fx.shockwave(x, y)
    fx.ring(x, y - 20, 20, C.METEOR_RADIUS * 1.3, 0.45, color=C.COLOR_METEOR)
    fx.ring(x, y - 20, 10, C.METEOR_RADIUS * 0.8, 0.3, color=C.COLOR_METEOR_HOT)
    fx.ring(x, y - 20, 6, C.METEOR_RADIUS * 0.5, 0.2)
    fx.dust(x, y, 24)
    fx.rocks(x, y, 18)
    fx.sparks(x, y - 10, 24, 1, color=C.COLOR_METEOR_HOT)
    fx.sparks(x, y - 10, 24, -1, color=C.COLOR_METEOR_HOT)
    floor = floor_at(world.room, x, y)
    if floor is not None:
        attack = new_attack_id()
        for direction in (-1, 1):
            world.quakes.append(QuakeWave(x, floor, direction, attack))
    world.camera.add_shake(C.METEOR_SHAKE)
    if not (hits and _impact(world, x, y, hits)):
        # Nothing hit (or no sequence allowed): the plain landing freeze and flash.
        world.hitstop.freeze(C.METEOR_HITSTOP)
        world.start_screen_flash(C.METEOR_FLASH_TIME)
    return hits


def _impact(world: World, x: float, y: float, hits: list[Enemy]) -> bool:
    """The meteor's impact frames: the landing point, every enemy hit, the biggest damage."""
    ox, oy = world.camera.offset
    top = max(C.METEOR_DAMAGE_CENTER, C.METEOR_DAMAGE_EDGE)
    return world.start_impact(ImpactEvent(
        "meteor", (x - ox, y - 20 - oy), (0.0, 1.0), top, list(hits),
        kill=any(e.dying or e.hp <= 0 for e in hits),
        boss=any(getattr(e, "IS_BOSS", False) for e in hits),
        seed=random.getrandbits(32), camera=(ox, oy)))
