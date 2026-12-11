"""The world: the current room and everything in it (player, enemies, pickups, effects).

Rooms come from the atlas (world/atlas.py). Moving between them, pits, death and benches
are in world/travel.py; what props do is in world/props.py; event effects in world/cues.py.
"""
from __future__ import annotations

import math
import random

import pygame

import config as C
from combat.damage import Crack, DamageNumber, Pellet, resolve_combat
from combat.flash_safety import FlashTracker
from combat.impact_frames import ImpactDirector, ImpactSequence
from combat.quake import QuakeWave
from core.audio import sfx
from core.camera import Camera
from core.input import Input
from core.timers import Countdown, HitStop
from entities.enemies import Enemy, Pickup, Projectile
from entities.ghost import Ghost
from entities.player import Player
from entities.states import METEOR_STATES, State
from render.art import draw_player, player_glows, prepare_player_sprites
from render.art_boss import prepare_boss_sprites
from render.art_enemies import (draw_crack, draw_enemy, draw_pickup, draw_projectile, enemy_glows,
                                 prepare_enemy_sprites, projectile_glow)
from render.effects import draw_pellet, draw_quake, prepare_effect_sprites, quake_glow
from render.impact_draw import draw_return_bloom
from render.meteor_draw import draw_flash, draw_meteor_aim
from render.particles import ParticlePool
from render.props import draw_gates, draw_prop, draw_walls, prop_glows
from ui.hud import Hud, draw_aim
from ui.boss_bar import BossBar
from ui.map_screen import MapScreen
from ui.menus import Banner, ShopMenu, draw_prompt, prepare_fonts
from world.atlas import Atlas
from world.cues import charge_sound, on_enemy_event, on_player_event
from world.props import hit_caches, interact, nearby_prop, prompt_for
from world.save import SaveData
from world.arena import Arena
from world.impact_hooks import ImpactMixin
from world.travel import Fade, TravelMixin, new_scene_cache


class World(TravelMixin, ImpactMixin):
    def __init__(self, inp: Input, save: SaveData | None = None) -> None:
        self.input = inp
        self.save = save or SaveData()
        self.atlas = Atlas()
        prepare_player_sprites()
        prepare_enemy_sprites()
        prepare_effect_sprites()
        prepare_boss_sprites()
        prepare_fonts()
        self.player = Player(0, 0)
        self.player.abilities = set(self.save.abilities)
        self.currency = self.save.currency
        self.camera = Camera()
        self.particles = ParticlePool()
        self.hurt_dim = Countdown()         # a dark vignette flashes briefly when you're hit
        self.time = 0.0
        self.hitstop = HitStop()
        self.hud = Hud()
        self.enemies: list[Enemy] = []
        self.ghost: Ghost | None = None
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
        self.fade = Fade()
        self.screen_flash = Countdown()      # Meteor Strike landing
        self.flash_tracker = FlashTracker()  # flash safety across impact sequences (IF-3)
        self.reduce_flashing = False         # settings: calmer impact frames, no white flashes
        self.was_charging = False            # the punch charged last step (charge sound, world/cues.py)
        self.zoom = 1.0                      # < 1: the camera shows more (Meteor Strike aim)
        self._zoom_surf: pygame.Surface | None = None
        self.banner: Banner | None = None
        self.area_title: Banner | None = None
        self.overlay: ShopMenu | MapScreen | None = None   # a menu that pauses the world
        self.safe_spot: tuple[float, float] | None = None
        self.return_to: tuple[str, float, float] | None = None   # where F4 brings you back
        self._scenes = new_scene_cache()
        self.arena: Arena | None = None
        self.boss_bar = BossBar()
        self._still_input = Input()          # what the player "presses" during a cutscene
        self.room = None
        room_id = self.save.room if self.save.room in self.atlas.infos else C.START_ROOM
        self._load_room(room_id)
        if self.save.x is not None and room_id == self.save.room:
            self.player.body.x, self.player.body.y = self.save.x, self.save.y
        else:
            s = self.room.start or self.room.spawns[0]
            self.player.body.x, self.player.body.y = s.x, s.y
        self._snap_camera()

    # --- saving, banners, menus --------------------------------------------------------
    def write_save(self) -> None:
        save, b = self.save, self.player.body
        if self.room.info.pos is not None:
            save.room, save.x, save.y = self.room.id, b.x, b.y
        elif self.return_to is not None:
            save.room, save.x, save.y = self.return_to
        save.currency = self.currency
        save.abilities = sorted(self.player.abilities)
        save.write()

    def show_banner(self, title: str, line: str = "", short: bool = False) -> None:
        t = C.BANNER_TIME * (0.6 if short else 1.0)
        self.banner = Banner(title, line, t, t, size=24 if short else 34)
        self.area_title = None              # never two titles on top of each other

    def open_shop(self) -> None:
        self.overlay = ShopMenu(self)

    def open_map(self) -> None:
        self.overlay = MapScreen(self)

    def unlock_all(self) -> None:
        """F3 test aid: every ability, and the altars count as taken."""
        self.player.abilities = set(C.ALL_ABILITIES)
        self.save.abilities = list(C.ALL_ABILITIES)
        for prop in self.room.props_of("altar"):
            prop.used = True
        self.show_banner("All abilities unlocked (F3)", short=True)

    def toggle_test_room(self) -> None:
        """F4 test aid: the Stage 1-5 test room, and back to where you were."""
        b = self.player.body
        if self.room.info.pos is None and self.return_to is not None:
            room_id, x, y = self.return_to
            self.return_to = None
            self._load_room(room_id)
            b.x, b.y = x, y
        else:
            self.return_to = (self.room.id, b.x, b.y)
            self._load_room(C.TEST_ROOM_ID)
            s = self.room.start or self.room.spawns[0]
            b.x, b.y = s.x, s.y
        b.vx = b.vy = 0.0
        self._snap_camera()

    # --- freezing: hit-stop, impact frames and fades -----------------------------------
    def frozen(self) -> bool:
        """True while hit-stop, the still beats of an impact sequence or a fade-out hold the world."""
        return (self.hitstop.ticks > 0 or (self.impact is not None and self.impact.frozen)
                or self.fade.blocking)

    def tick_frozen(self) -> None:
        """One fixed step while frozen: count down; Input keeps any presses for later.
        (A hit-stop during the return beat pauses the return too.)"""
        self.ticks += 1
        dt = 1.0 / C.UPDATE_HZ
        if self.fade.blocking:
            self.fade.tick(dt)
            return
        if self.hitstop.ticks > 0:
            self.hitstop.ticks -= 1
        if self.impact is not None and self.impact.frozen:
            self.impact.tick()
            if self.impact.in_return and not self.impact.return_started:
                self.impact.return_started = True
                self.camera.add_shake(C.IMPACT["shake"][self.impact.tier])

    # --- update ------------------------------------------------------------------------
    def update(self, dt: float) -> None:
        """One fixed step. `dt` moves the player; `wdt` (slower during an impact's return
        beat) moves everything else."""
        self.ticks += 1
        self.fade.tick(dt)                  # the fade-in runs while you play
        wdt = dt * self._world_time_scale()
        p = self.player
        if self.arena is not None:
            self.arena.update(self, dt)
        inp = self._still_input if self.arena is not None and self.arena.cutscene else self.input
        if inp.pressed("reset"):
            self.return_to_safe_spot()
        prop = nearby_prop(self)
        if prop is not None and self.input.pressed("interact") and p.state in (State.IDLE, State.RUN):
            interact(self, prop)
        if self.debug_empower:              # F2 test mode: Empowered, no punch cooldown
            if not p.empowered.active:
                p.empowered.start(C.EMPOWER_TIME)
            p.punch_cd.clear()
        if self.input.stick_aim is not None:   # controller: the right stick puts the pointer
            sx, sy = self.input.stick_aim
            n = math.hypot(sx, sy)
            cx, cy = p.center
            self.input.mouse_view = (cx - self.camera.x + sx / n * C.PAD_AIM_DISTANCE,
                                     cy - self.camera.y + sy / n * C.PAD_AIM_DISTANCE)
        mx, my = self.input.mouse_view
        p.aim = (mx + self.camera.x, my + self.camera.y)   # pointer in world coordinates
        p.update(dt, inp, self.room)
        self._handle_player_events()

        for enemy in self.enemies:
            enemy.update(wdt, p, self.room)
            self._handle_enemy_events(enemy)
        for proj in self.projectiles:
            proj.update(wdt, self.room)
        self._update_attacks(wdt)

        resolve_combat(self)
        hit_caches(self)
        self._handle_player_events()        # combat can make the player emit "hurt"
        for enemy in self.enemies:          # ...and enemies emit "die"
            self._handle_enemy_events(enemy)

        for pickup in self.pickups:
            pickup.update(wdt, self.room, p)
            if pickup.collected:
                self.currency += 1
                sfx.play("pickup")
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
        self.update_safe_spot()
        meteor = p.state in METEOR_STATES
        if p.health.masks <= 0:
            self.die()
        elif not self.fade.phase and not meteor:
            self.check_exits()

        cx, cy = p.center
        if p.state in (State.METEOR_RISE, State.METEOR_AIM):    # the camera watches the target
            cx, cy = p.meteor_x, p.meteor_floor - p.body.h / 2
        aiming = p.state in (State.METEOR_RISE, State.METEOR_AIM)
        self.zoom += ((C.METEOR_ZOOM if aiming else 1.0) - self.zoom) * min(1.0, C.METEOR_ZOOM_RATE * dt)
        self.screen_flash.tick(dt)
        self.camera.update(dt, cx, cy, p.facing, self.room.pixel_w, self.room.pixel_h)
        self.particles.update(wdt)
        self.motes.update(wdt)
        self.hurt_dim.tick(dt)
        self.time += wdt
        for banner in (self.banner, self.area_title):
            if banner is not None:
                banner.update(dt)
        if self.banner is not None and self.banner.done:
            self.banner = None
        if self.area_title is not None and self.area_title.done:
            self.area_title = None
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
            on_player_event(self, event)
        self.player.events.clear()
        charge_sound(self)

    def _handle_enemy_events(self, enemy: Enemy) -> None:
        while enemy.events:
            on_enemy_event(self, enemy, enemy.events.pop(0))

    # --- draw --------------------------------------------------------------------------
    def draw(self, view: pygame.Surface) -> None:
        """The scene, then prompts, the aim indicator, HUD, banners and the fade. While
        impact frames play, their current beat image replaces the whole picture."""
        if self.overlay is not None and isinstance(self.overlay, MapScreen):
            self.overlay.draw(view)
            return
        seq = self.impact
        if seq is not None:
            seq.prepare()                   # draws at most one beat image per frame
            beat = seq.current()
            if beat is not None and beat.still and beat.image is not None:
                view.blit(beat.image, (0, 0))
                return
        ox, oy = self.camera.offset
        z = round(self.zoom, 2)
        if z < 0.995:                       # zoomed out: draw a bigger picture, then shrink it
            size = (round(C.VIEW_W / z), round(C.VIEW_H / z))
            if self._zoom_surf is None or self._zoom_surf.get_size() != size:
                self._zoom_surf = pygame.Surface(size).convert()
            zx, zy = self._zoomed_offset(size)
            self._draw_scene(self._zoom_surf, zx, zy)
            draw_meteor_aim(self._zoom_surf, self.player, zx, zy, self.time)
            pygame.transform.smoothscale(self._zoom_surf, (C.VIEW_W, C.VIEW_H), view)
        else:
            self._draw_scene(view, ox, oy)
            draw_meteor_aim(view, self.player, ox, oy, self.time)
        draw_flash(view, self.screen_flash.left)
        if seq is not None and seq.in_return:
            draw_return_bloom(view, seq.event, seq.tier, seq.return_progress, (ox, oy))
        prop = nearby_prop(self)
        if prop is not None and self.overlay is None:
            top = min(prop.rect.y, self.player.body.y)       # above the prop and your head
            draw_prompt(view, prompt_for(self, prop), prop.x - ox, top - oy - 16, self.input.key_name("interact"))
        draw_aim(view, self.player, self.room, self.input.mouse_view, ox, oy)
        self.hud.draw(view, self.player, self.currency)
        if self.arena is not None and self.arena.show_bar:
            self.boss_bar.draw(view, self.arena.boss, 1.0 / C.FPS_CAP)
        for banner in (self.area_title, self.banner):
            if banner is not None:
                banner.draw(view)
        if self.fade.alpha > 0:
            shade = pygame.Surface((C.VIEW_W, C.VIEW_H))
            shade.set_alpha(round(255 * min(1.0, self.fade.alpha)))
            view.blit(shade, (0, 0))
        if self.overlay is not None:
            self.overlay.draw(view)

    def _zoomed_offset(self, size: tuple[int, int]) -> tuple[int, int]:
        """Top-left of the bigger zoomed-out view: same centre as the camera, kept in the room."""
        offset = []
        for cam, view, big, room in ((self.camera.x, C.VIEW_W, size[0], self.room.pixel_w),
                                     (self.camera.y, C.VIEW_H, size[1], self.room.pixel_h)):
            o = cam + view / 2 - big / 2
            o = (room - big) / 2 if room <= big else min(max(o, 0.0), room - big)
            offset.append(round(o))
        return offset[0], offset[1]

    def _draw_scene(self, view: pygame.Surface, ox: int, oy: int) -> None:
        """Back to front: far bands, fog and light shafts, the play layer and everything
        on it, the hurt vignette, glows and sparks (added on top), foreground, vignette."""
        self.layers.draw_back(view, ox, oy)
        self.motes.draw(view, ox, oy, front=False)
        self.lighting.draw_fog(view)
        self.lighting.draw_shafts(view, ox, oy)
        self.layers.draw_play(view, ox, oy)
        draw_walls(view, self.room, self.palette, ox, oy)
        draw_gates(view, self.room, ox, oy)
        for prop in self.room.props:
            draw_prop(view, prop, self.room, ox, oy)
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
        glows += prop_glows(self.room.props, self.room, self.time)
        return glows
