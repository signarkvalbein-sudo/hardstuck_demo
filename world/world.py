"""The world: the current room and everything in it (player, enemies, pickups, effects).

Stage 6 will add the room graph, transitions and benches here. For now it holds
the single test room.
"""
from __future__ import annotations

import random

import pygame

import config as C
from combat.damage import Crack, DamageNumber, Pellet, fire_cannon, resolve_combat, wall_slam
from combat.impact_frames import ImpactDirector, ImpactEvent, ImpactSequence, Layers, build_sequence
from combat.quake import QuakeWave, floor_at
from core.camera import Camera
from core.input import Input
from core.timers import Countdown, HitStop
from entities.enemies import Enemy, EnemyEvent, Pickup, Projectile, spawn_enemies
from entities.player import Player, PlayerEvent
from entities.states import State
from render.art import draw_player, player_glows, prepare_player_sprites
from render.art_enemies import (draw_crack, draw_enemy, draw_pickup, draw_projectile, enemy_glows,
                                 prepare_enemy_sprites, projectile_glow)
from render.effects import draw_pellet, draw_quake, prepare_effect_sprites, quake_glow
from render.impact_draw import draw_return_bloom
from render.layers import RoomLayers
from render.lighting import Lighting
from render.palettes import palette
from render.particles import AmbientMotes, ParticlePool
from ui.hud import Hud, draw_aim
from world.room import TEST_LABELS, TEST_ROOM, Room


class World:
    def __init__(self, inp: Input) -> None:
        self.input = inp
        self.room = Room(TEST_ROOM, TEST_LABELS)
        self.checkpoint = self.room.start
        self.player = Player(self.checkpoint.x, self.checkpoint.y)
        self.camera = Camera()
        self.particles = ParticlePool()
        # Stage 5 look: one palette per area, four depth bands, faked light, ambient motes.
        self.palette = palette(C.TEST_AREA)
        self.layers = RoomLayers(self.room, self.palette)
        self.lighting = Lighting(self.palette, self.room.pixel_w, self.room.pixel_h)
        self.motes = AmbientMotes(self.palette)
        prepare_player_sprites()
        prepare_enemy_sprites()
        prepare_effect_sprites()
        self.hurt_dim = Countdown()         # a dark vignette flashes briefly when you're hit
        self.time = 0.0
        self.hitstop = HitStop()
        self.hud = Hud()
        self.currency = 0
        self.enemies: list[Enemy] = []
        self.projectiles: list[Projectile] = []
        self.pickups: list[Pickup] = []
        self.damage_numbers: list[DamageNumber] = []
        self.cracks: list[Crack] = []
        self.quakes: list[QuakeWave] = []    # slam waves running along the floor
        self.pellets: list[Pellet] = []      # Hand Cannon pellets in flight
        self.impact: ImpactSequence | None = None       # impact frames playing
        self.last_impact: ImpactSequence | None = None  # for the F1 overlay
        self.impact_director = ImpactDirector()
        self.ticks = 0                       # every fixed step, frozen or not (impact fatigue clock)
        self.debug_empower = False           # F2 test aid: the player stays Empowered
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
        self.quakes.clear()
        self.pellets.clear()

    def respawn(self) -> None:
        """Back to the checkpoint with full masks; enemies come back (until benches in Stage 6)."""
        self.player.respawn(self.checkpoint.x, self.checkpoint.y)
        self.reset_enemies()
        self._snap_camera()

    # --- freezing: hit-stop and impact frames -------------------------------------------
    def frozen(self) -> bool:
        """True while hit-stop or the still beats of an impact sequence hold the world."""
        return self.hitstop.ticks > 0 or (self.impact is not None and self.impact.frozen)

    def tick_frozen(self) -> None:
        """One fixed step while frozen: count down; Input keeps any presses for later.
        (A hit-stop during the return beat pauses the return too.)"""
        self.ticks += 1
        if self.hitstop.ticks > 0:
            self.hitstop.ticks -= 1
        if self.impact is not None and self.impact.frozen:
            self.impact.tick()
            if self.impact.in_return and not self.impact.return_started:
                self.impact.return_started = True
                self.camera.add_shake(C.IMPACT["shake"][self.impact.tier])

    def start_impact(self, event: ImpactEvent) -> None:
        """Ask the director for a tier, capture the frame in layers and start the sequence."""
        plan = self.impact_director.plan(event, self.ticks, self.impact)
        if plan is None:
            return
        self.impact = self.last_impact = build_sequence(event, self._capture_layers(), *plan)
        self.player.impact_cancel.start(C.IMPACT["cancel_window"])

    def _world_time_scale(self) -> float:
        """Advance the return beat; the world (not the player) runs this much slower."""
        seq = self.impact
        if seq is None or not seq.in_return:
            return 1.0
        scale = seq.time_scale()
        seq.tick()
        if seq.done:
            self.impact = None
        return scale

    def _capture_layers(self) -> Layers:
        ox, oy = self.camera.offset
        scene = pygame.Surface((C.VIEW_W, C.VIEW_H)).convert()
        self._draw_scene(scene, ox, oy)
        actors = pygame.Surface((C.VIEW_W, C.VIEW_H), pygame.SRCALPHA)
        for enemy in self.enemies:
            draw_enemy(actors, enemy, ox, oy)
        draw_player(actors, self.player, ox, oy)
        terrain = pygame.Surface((C.VIEW_W, C.VIEW_H), pygame.SRCALPHA)
        self.layers.draw_play(terrain, ox, oy)
        return Layers(scene, actors, terrain)

    # --- update ------------------------------------------------------------------------
    def update(self, dt: float) -> None:
        """One fixed step. `dt` moves the player; `wdt` (slower during an impact's return
        beat) moves everything else."""
        self.ticks += 1
        wdt = dt * self._world_time_scale()
        if self.input.pressed("reset"):
            self.respawn()
        p = self.player
        if self.debug_empower:              # F2 test mode: Empowered, no punch cooldown
            if not p.empowered.active:
                p.empowered.start(C.EMPOWER_TIME)
            p.punch_cd.clear()
        mx, my = self.input.mouse_view
        p.aim = (mx + self.camera.x, my + self.camera.y)   # pointer in world coordinates
        p.update(dt, self.input, self.room)
        self._handle_player_events()

        for enemy in self.enemies:
            enemy.update(wdt, p, self.room)
            while enemy.events:
                self._on_enemy_event(enemy, enemy.events.pop(0))
        for proj in self.projectiles:
            proj.update(wdt, self.room)
        self._update_attacks(wdt)

        resolve_combat(self)
        self._handle_player_events()        # combat can make the player emit "hurt"
        for enemy in self.enemies:          # ...and enemies emit "die"
            while enemy.events:
                self._on_enemy_event(enemy, enemy.events.pop(0))

        for pickup in self.pickups:
            pickup.update(wdt, self.room, p)
            if pickup.collected:
                self.currency += 1
                self.particles.ring(*p.center, 6, 14, 0.12, color=C.COLOR_PICKUP)
        self.pickups = [k for k in self.pickups if not k.collected]
        self.enemies = [e for e in self.enemies if not e.dead]
        self.projectiles = [q for q in self.projectiles if q.alive]
        self.quakes = [w for w in self.quakes if w.alive]
        self.pellets = [b for b in self.pellets if b.alive]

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
        self.particles.update(wdt)
        self.motes.update(wdt)
        self.hurt_dim.tick(dt)
        self.time += wdt
        for item in self.damage_numbers:
            item.life -= wdt
            item.y -= 40 * wdt
        self.damage_numbers = [d for d in self.damage_numbers if d.life > 0]
        for crack in self.cracks:
            crack.life -= wdt
        self.cracks = [c for c in self.cracks if c.life > 0]

    def _update_attacks(self, dt: float) -> None:
        """Move the slam's quake waves (leaving glowing cracks) and the cannon pellets."""
        for wave in self.quakes:
            for x, y, x2, y2 in wave.update(dt, self.room):
                self.particles.crack(x, y, x2, y2)
            self.particles.quake_front(wave.x, wave.y, wave.direction, wave.strength)
        for pellet in self.pellets:
            pellet.update(dt, self)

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
            floor = floor_at(self.room, e.x, e.y)
            if floor is not None:   # the quake wave runs forward along the floor
                self.quakes.append(QuakeWave(e.x, floor, e.direction or p.facing, p.shockwave_attack))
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
            fx.ink(e.x, e.y, 6, -e.direction)
            self.hurt_dim.start(C.HURT_DIM_TIME)
            fx.ring(e.x, e.y, 10, 30, 0.2, color=C.COLOR_OVERHEALTH if e.strength else C.COLOR_WHITE)
            self.camera.add_shake(0.35)

    # --- draw --------------------------------------------------------------------------
    def draw(self, view: pygame.Surface) -> None:
        """The scene, then the aim indicator and HUD. While impact frames play, their
        current beat image replaces the whole picture."""
        seq = self.impact
        if seq is not None:
            seq.prepare()                   # draws at most one beat image per frame
            beat = seq.current()
            if beat is not None and beat.still and beat.image is not None:
                view.blit(beat.image, (0, 0))
                return
        ox, oy = self.camera.offset
        self._draw_scene(view, ox, oy)
        if seq is not None and seq.in_return:
            draw_return_bloom(view, seq.event, seq.tier, seq.return_progress, (ox, oy))
        draw_aim(view, self.player, self.room, self.input.mouse_view, ox, oy)
        self.hud.draw(view, self.player, self.currency)

    def _draw_scene(self, view: pygame.Surface, ox: int, oy: int) -> None:
        """Back to front: far bands, fog and light shafts, the play layer and everything
        on it, the hurt vignette, glows and sparks (added on top), foreground, vignette."""
        self.layers.draw_back(view, ox, oy)
        self.motes.draw(view, ox, oy, front=False)
        self.lighting.draw_fog(view)
        self.lighting.draw_shafts(view, ox, oy)
        self.layers.draw_play(view, ox, oy)
        for crack in self.cracks:
            draw_crack(view, crack, ox, oy)
        for pickup in self.pickups:
            draw_pickup(view, pickup, ox, oy)
        for enemy in self.enemies:
            draw_enemy(view, enemy, ox, oy)
        for proj in self.projectiles:
            draw_projectile(view, proj, ox, oy)
        for wave in self.quakes:
            draw_quake(view, wave, ox, oy)
        draw_player(view, self.player, ox, oy)
        self.particles.draw_solid(view, ox, oy)

        self.lighting.draw_hurt(view, self.hurt_dim.left / C.HURT_DIM_TIME)
        self.lighting.draw_glows(view, self._glows(), ox, oy)
        for pellet in self.pellets:
            draw_pellet(view, pellet, ox, oy)
        self.particles.draw_light(view, ox, oy)
        self.motes.draw(view, ox, oy, front=True)
        self.layers.draw_front(view, ox, oy)
        self.lighting.draw_vignette(view)

    def _glows(self) -> list:
        glows = [self.lighting.lamp_glow(lamp.x, lamp.y, self.time, lamp.seed) for lamp in self.layers.lamps]
        glows += player_glows(self.player)
        for enemy in self.enemies:
            glows += enemy_glows(enemy)
        glows += [projectile_glow(proj) for proj in self.projectiles]
        glows += [quake_glow(wave) for wave in self.quakes]
        return glows
