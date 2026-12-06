"""Player and enemy events turned into what you see: dust, sparks, rings, shake.

Events are small messages ("jump", "wall_hit", "die") that the player and enemies
leave for the world each step. Keeping the reactions here keeps world.py short.
"""
from __future__ import annotations

import random
from typing import TYPE_CHECKING

import config as C
from combat.damage import fire_cannon, wall_slam
from combat.quake import QuakeWave, floor_at
from entities.enemies import Enemy, EnemyEvent, Pickup, Projectile
from entities.ghost import Ghost
from entities.player import PlayerEvent
from world.props import punch_wall

if TYPE_CHECKING:
    from world.world import World


def on_enemy_event(world: World, enemy: Enemy, e: EnemyEvent) -> None:
    fx = world.particles
    if e.kind == "wall_slam":
        wall_slam(world, enemy, e.x, e.y, e.direction)
    elif e.kind == "die":
        if isinstance(enemy, Ghost):
            for _ in range(enemy.currency):
                world.pickups.append(Pickup(e.x, e.y))
            world.save.ghost = None
            world.ghost = None
            fx.ring(e.x, e.y, 10, 70, 0.4, color=C.COLOR_GHOST_GLOW)
            world.show_banner("Your shade is gone. The currency is yours again.", short=True)
            return
        for _ in range(random.randint(*enemy.DROP)):
            world.pickups.append(Pickup(e.x, e.y))
        fx.ring(e.x, e.y, 8, 40, 0.25)
        fx.dust(e.x, e.y, 14, 0, color=C.COLOR_ENEMY_FACE)
    elif e.kind == "shoot":
        world.projectiles.append(Projectile(e.x, e.y, *e.velocity))
        fx.ring(e.x, e.y, 3, 10, 0.1, color=C.COLOR_DANGER)
    elif e.kind == "heavy_smash":
        fx.shockwave(e.x, e.y)
        fx.dust(e.x, e.y, 12, e.direction)
        fx.rocks(e.x, e.y, 10)
        world.camera.add_shake(C.SHAKE_HEAVY_SMASH)


def on_player_event(world: World, e: PlayerEvent) -> None:
    fx = world.particles
    p = world.player
    if e.kind == "jump":
        fx.dust(e.x, e.y, 4)
    elif e.kind == "land" and e.strength > C.LAND_DUST_SPEED:
        fx.dust(e.x, e.y, 6)
    elif e.kind == "full_charge":
        fx.ring(e.x, e.y, 4, 30, 0.2)
        fx.sparks(e.x, e.y, 6, -p.facing)
    elif e.kind == "punch" and p.on_ground:
        fx.dust(e.x, e.y, 5, -e.direction)
    elif e.kind == "wall_hit":
        fx.sparks(e.x, e.y, 14, e.direction)
        fx.ring(e.x, e.y, 6, 26 + 20 * e.strength, 0.18)
        fx.dust(e.x, e.y + 20, 6, -e.direction)
        world.camera.add_shake(C.SHAKE_WALL_PUNCH * (0.5 + 0.5 * e.strength))
        punch_wall(world, e.x, e.y, e.direction)
    elif e.kind == "jump_cancel":
        fx.ring(e.x, e.y, 10, 34, 0.2)
        fx.dust(e.x, e.y + p.body.h / 2, 10, -e.direction)
        if e.strength:  # uncharged boost: a puff in the tech colour too
            fx.dust(e.x, e.y, 5, -e.direction, color=C.COLOR_TRAIL_TECH)
    elif e.kind == "slam_start":
        fx.dust(e.x, e.y, 6, -e.direction)
    elif e.kind == "slam_cancel":
        fx.ring(e.x, e.y, 10, 34, 0.2, color=C.COLOR_TECH_SLAM_CANCEL)
        fx.dust(e.x, e.y, 8, 0, color=C.COLOR_TECH_SLAM_CANCEL)
    elif e.kind == "slam_land":
        fx.shockwave(e.x, e.y)
        floor = floor_at(world.room, e.x, e.y)
        if floor is not None:   # the quake wave runs forward along the floor
            world.quakes.append(QuakeWave(e.x, floor, e.direction or p.facing, p.shockwave_attack))
        fx.dust(e.x, e.y, 10)
        fx.rocks(e.x, e.y, 8)
        world.camera.add_shake(C.SHAKE_SLAM)
    elif e.kind == "bhop":
        fx.ring(e.x, e.y - 6, 8, 40, 0.25, color=C.COLOR_TECH_BHOP)
        fx.dust(e.x, e.y, 10, e.direction, color=C.COLOR_TECH_BHOP)
    elif e.kind == "slide_start":
        fx.sparks(e.x, e.y, 12, e.direction, color=C.COLOR_TECH_SLIDE)
    elif e.kind == "slide":
        fx.sparks(e.x - e.direction * 10, e.y, 2, e.direction, color=C.COLOR_TECH_BHOP)
    elif e.kind == "cannon":
        fire_cannon(world, e.x, e.y, e.angle)
    elif e.kind == "block_start":
        fx.ring(e.x, e.y, 6, 18, 0.12, color=C.COLOR_SHIELD)
    elif e.kind == "block_hit":
        big = e.strength > C.ENEMY_HIT_DAMAGE
        fx.sparks(e.x + e.direction * 12, e.y, 16 if big else 8, -e.direction)
        fx.ring(e.x + e.direction * 12, e.y, 6, 34 if big else 20, 0.15)
        world.camera.add_shake(0.3 if big else 0.12)
    elif e.kind == "empowered":
        fx.ring(e.x, e.y, 12, 70, 0.35, color=C.COLOR_EMPOWER)
        fx.ring(e.x, e.y, 6, 40, 0.25, color=C.COLOR_EMPOWER_HOT)
        fx.sparks(e.x, e.y, 18, -e.direction, color=C.COLOR_EMPOWER_HOT)
        world.camera.add_shake(0.25)
    elif e.kind == "empower_spark":
        fx.sparks(e.x, e.y, 1, random.choice((-1, 1)), color=C.COLOR_EMPOWER_HOT)
    elif e.kind == "hurt":
        fx.sparks(e.x, e.y, 10, -e.direction)
        fx.ink(e.x, e.y, 6, -e.direction)
        world.hurt_dim.start(C.HURT_DIM_TIME)
        fx.ring(e.x, e.y, 10, 30, 0.2, color=C.COLOR_OVERHEALTH if e.strength else C.COLOR_WHITE)
        world.camera.add_shake(0.35)
