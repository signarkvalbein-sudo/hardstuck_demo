"""The world: the current room and everything in it (player, enemies, pickups, effects).

Stage 6 will add the room graph, transitions and benches here. For now it holds
the single test room.
"""
from __future__ import annotations

import random

import pygame

import config as C
from combat.damage import Crack, DamageNumber, fire_cannon, resolve_combat, wall_slam
from core.camera import Camera
from core.input import Input
from core.timers import HitStop
from entities.enemies import Enemy, EnemyEvent, Pickup, Projectile, spawn_enemies
from entities.player import Player, PlayerEvent
from entities.states import State
from render.art import draw_aim, draw_crack, draw_enemy, draw_pickup, draw_player, draw_projectile
from render.particles import ParticlePool
from ui.hud import Hud
from world.room import TEST_LABELS, TEST_ROOM, Room


class World:
    def __init__(self, inp: Input) -> None:
        self.input = inp
        self.room = Room(TEST_ROOM, TEST_LABELS)
        self.checkpoint = self.room.start
        self.player = Player(self.checkpoint.x, self.checkpoint.y)
        self.camera = Camera()
        self.particles = ParticlePool()
        self.hitstop = HitStop()
        self.hud = Hud()
        self.currency = 0
        self.enemies: list[Enemy] = []
        self.projectiles: list[Projectile] = []
        self.pickups: list[Pickup] = []
        self.damage_numbers: list[DamageNumber] = []
        self.cracks: list[Crack] = []
        self.reset_enemies()
        self._snap_camera()

    def _snap_camera(self) -> None:
        cx, cy = self.player.center
        self.camera.snap(cx, cy, self.player.facing, self.room.pixel_w, self.room.pixel_h)

    def reset_enemies(self) -> None:
        self.enemies = spawn_enemies(self.room.enemy_spawns)
        self.projectiles.clear()
        self.pickups.clear()
        self.cracks.clear()

    def respawn(self) -> None:
        """Back to the checkpoint with full masks; enemies come back (until benches in Stage 6)."""
        self.player.respawn(self.checkpoint.x, self.checkpoint.y)
        self.reset_enemies()
        self._snap_camera()

    # --- update ------------------------------------------------------------------------
    def update(self, dt: float) -> None:
        if self.input.pressed("reset"):
            self.respawn()
        p = self.player
        mx, my = self.input.mouse_view
        p.aim = (mx + self.camera.x, my + self.camera.y)   # pointer in world coordinates
        p.update(dt, self.input, self.room)
        self._handle_player_events()

        for enemy in self.enemies:
            enemy.update(dt, p, self.room)
            while enemy.events:
                self._on_enemy_event(enemy, enemy.events.pop(0))
        for proj in self.projectiles:
            proj.update(dt, self.room)

        resolve_combat(self)
        self._handle_player_events()        # combat can make the player emit "hurt"
        for enemy in self.enemies:          # ...and enemies emit "die"
            while enemy.events:
                self._on_enemy_event(enemy, enemy.events.pop(0))

        for pickup in self.pickups:
            pickup.update(dt, self.room, p)
            if pickup.collected:
                self.currency += 1
                self.particles.ring(*p.center, 6, 14, 0.12, color=C.COLOR_PICKUP)
        self.pickups = [k for k in self.pickups if not k.collected]
        self.enemies = [e for e in self.enemies if not e.dead]
        self.projectiles = [q for q in self.projectiles if q.alive]

        if p.state is State.PUNCH_FLIGHT:
            back = p.body.x if p.facing > 0 else p.body.x + p.body.w
            self.particles.streak(back, p.body.y + random.uniform(8, p.body.h - 8),
                                  p.facing, random.uniform(24, 60))
        if p.on_ground:
            self.checkpoint = self.room.checkpoint_for(p.center[0], p.body.y)
        if p.body.y > self.room.pixel_h + C.FALL_RESPAWN_MARGIN or p.health.masks <= 0:
            self.respawn()

        cx, cy = p.center
        self.camera.update(dt, cx, cy, p.facing, self.room.pixel_w, self.room.pixel_h)
        self.particles.update(dt)
        for item in self.damage_numbers:
            item.life -= dt
            item.y -= 40 * dt
        self.damage_numbers = [d for d in self.damage_numbers if d.life > 0]
        for crack in self.cracks:
            crack.life -= dt
        self.cracks = [c for c in self.cracks if c.life > 0]

    def _handle_player_events(self) -> None:
        for event in self.player.events:
            self._on_player_event(event)
        self.player.events.clear()

    def _on_enemy_event(self, enemy: Enemy, e: EnemyEvent) -> None:
        fx = self.particles
        if e.kind == "wall_slam":
            wall_slam(self, enemy, e.x, e.y, e.direction)
        elif e.kind == "die":
            for _ in range(random.randint(*enemy.DROP)):
                self.pickups.append(Pickup(e.x, e.y))
            fx.ring(e.x, e.y, 8, 40, 0.25)
            fx.dust(e.x, e.y, 14, 0, color=C.COLOR_ENEMY_FACE)
        elif e.kind == "shoot":
            self.projectiles.append(Projectile(e.x, e.y, *e.velocity))
            fx.ring(e.x, e.y, 3, 10, 0.1, color=C.COLOR_DANGER)
        elif e.kind == "heavy_smash":
            fx.shockwave(e.x, e.y)
            fx.dust(e.x, e.y, 12, e.direction)
            fx.rocks(e.x, e.y, 10)
            self.camera.add_shake(C.SHAKE_HEAVY_SMASH)

    def _on_player_event(self, e: PlayerEvent) -> None:
        """Turn player events into the visible cues (and the cannon shot)."""
        fx = self.particles
        p = self.player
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
            self.camera.add_shake(C.SHAKE_WALL_PUNCH * (0.5 + 0.5 * e.strength))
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
            fx.dust(e.x, e.y, 10)
            fx.rocks(e.x, e.y, 8)
            self.camera.add_shake(C.SHAKE_SLAM)
        elif e.kind == "bhop":
            fx.ring(e.x, e.y - 6, 8, 40, 0.25, color=C.COLOR_TECH_BHOP)
            fx.dust(e.x, e.y, 10, e.direction, color=C.COLOR_TECH_BHOP)
        elif e.kind == "slide_start":
            fx.sparks(e.x, e.y, 12, e.direction, color=C.COLOR_TECH_SLIDE)
        elif e.kind == "slide":
            fx.sparks(e.x - e.direction * 10, e.y, 2, e.direction, color=C.COLOR_TECH_BHOP)
        elif e.kind == "cannon":
            fire_cannon(self, e.x, e.y, e.angle)
        elif e.kind == "block_start":
            fx.ring(e.x, e.y, 6, 18, 0.12, color=C.COLOR_SHIELD)
        elif e.kind == "block_hit":
            big = e.strength > C.ENEMY_HIT_DAMAGE
            fx.sparks(e.x + e.direction * 12, e.y, 16 if big else 8, -e.direction)
            fx.ring(e.x + e.direction * 12, e.y, 6, 34 if big else 20, 0.15)
            self.camera.add_shake(0.3 if big else 0.12)
        elif e.kind == "empowered":
            fx.ring(e.x, e.y, 12, 70, 0.35, color=C.COLOR_EMPOWER)
            fx.ring(e.x, e.y, 6, 40, 0.25, color=C.COLOR_EMPOWER_HOT)
            fx.sparks(e.x, e.y, 18, -e.direction, color=C.COLOR_EMPOWER_HOT)
            self.camera.add_shake(0.25)
        elif e.kind == "empower_spark":
            fx.sparks(e.x, e.y, 1, random.choice((-1, 1)), color=C.COLOR_EMPOWER_HOT)
        elif e.kind == "hurt":
            fx.sparks(e.x, e.y, 10, -e.direction)
            fx.ring(e.x, e.y, 10, 30, 0.2, color=C.COLOR_OVERHEALTH if e.strength else C.COLOR_WHITE)
            self.camera.add_shake(0.35)

    # --- draw --------------------------------------------------------------------------
    def draw(self, view: pygame.Surface) -> None:
        view.fill(C.COLOR_BG)
        ox, oy = self.camera.offset
        self.room.draw(view, ox, oy)
        for crack in self.cracks:
            draw_crack(view, crack, ox, oy)
        for pickup in self.pickups:
            draw_pickup(view, pickup, ox, oy)
        for enemy in self.enemies:
            draw_enemy(view, enemy, ox, oy)
        for proj in self.projectiles:
            draw_projectile(view, proj, ox, oy)
        draw_player(view, self.player, ox, oy)
        self.particles.draw(view, ox, oy)
        draw_aim(view, self.player, self.room, self.input.mouse_view, ox, oy)
        self.hud.draw(view, self.player, self.currency)
