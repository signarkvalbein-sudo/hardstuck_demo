"""Moving between rooms, falling into pits, dying and waking at a bench.

A mixin for World (like the player's ability mixins): the methods live here but work on
the world through `self`. Every change of room goes through a fade:
    out   the old room fades to black while the world is frozen (input is kept)
    swap  on black: load the new room and place the player (speed is kept)
    in    the new room fades in while you already play
"""
from __future__ import annotations

import math
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Callable

import config as C
from core.audio import sfx
from entities.enemies import spawn_enemies
from entities.ghost import Ghost
from entities.states import State
from render.layers import RoomLayers
from render.lighting import Lighting
from render.palettes import palette
from render.particles import AmbientMotes
from ui.menus import Banner
from world.arena import Arena
from world.props import apply_saved_state
from world.save import Ghost as GhostRecord

if TYPE_CHECKING:
    from world.world import World


@dataclass
class Fade:
    phase: str = ""             # "", "hold" (frozen, no darkening), "out", "in"
    left: float = 0.0
    times: dict[str, float] = field(default_factory=dict)
    action: Callable[[], None] | None = None

    def start(self, out: float, back_in: float, action: Callable[[], None], hold: float = 0.0) -> None:
        self.times = {"hold": hold, "out": out, "in": back_in}
        self.action = action
        self.phase = "hold" if hold > 0 else "out"
        self.left = self.times[self.phase]

    @property
    def blocking(self) -> bool:
        return self.phase in ("hold", "out")

    @property
    def alpha(self) -> float:
        if self.phase == "out":
            return 1.0 - self.left / max(1e-6, self.times["out"])
        if self.phase == "in":
            return self.left / max(1e-6, self.times["in"])
        return 0.0

    def tick(self, dt: float) -> None:
        if not self.phase:
            return
        self.left -= dt
        if self.left > 0:
            return
        if self.phase == "hold":
            self.phase, self.left = "out", self.times["out"]
        elif self.phase == "out":
            if self.action is not None:
                self.action()
            self.phase, self.left = "in", self.times["in"]
        else:
            self.phase = ""


class TravelMixin:
    # --- loading a room ------------------------------------------------------------------
    def _load_room(self: World, room_id: str) -> None:
        old_area = self.room.info.area if getattr(self, "room", None) is not None else None
        self.room = self.atlas.room(room_id)
        apply_saved_state(self)
        scene = self._scenes.pop(room_id, None)
        if scene is None:
            pal = palette(self.room.info.area)
            layers = RoomLayers(self.room, pal)
            scene = (pal, layers, Lighting(pal, self.room.pixel_w, self.room.pixel_h, layers.seed),
                     AmbientMotes(pal))
        self._scenes[room_id] = scene
        while len(self._scenes) > C.ROOM_CACHE_SIZE:
            self._scenes.popitem(last=False)
        self.palette, self.layers, self.lighting, self.motes = scene
        self.reset_enemies()
        self.arena = Arena(self) if self.room.boss_spawn is not None else None
        self.impact = None
        self.hitstop.ticks = 0
        self.safe_spot = None
        self.particles.clear()
        if self.room.info.pos is not None:
            self.save.visit(room_id)
            area = self.room.info.area
            if area != old_area:
                self.area_title = Banner(C.AREA_NAMES.get(area, ""), "", C.AREA_TITLE_TIME,
                                         C.AREA_TITLE_TIME, y=C.VIEW_H * 0.36, size=40)

    def reset_enemies(self: World) -> None:
        self.enemies = spawn_enemies(self.room.enemy_spawns)
        self.ghost = None
        g = self.save.ghost
        if g is not None and g.room == self.room.id:
            self.ghost = Ghost(g.x, g.y, g.currency)
            self.enemies.append(self.ghost)
        for items in (self.projectiles, self.pickups, self.cracks, self.quakes, self.pellets):
            items.clear()

    def _snap_camera(self: World) -> None:
        cx, cy = self.player.center
        self.camera.snap(cx, cy, self.player.facing, self.room.pixel_w, self.room.pixel_h)

    # --- leaving a room ----------------------------------------------------------------
    def check_exits(self: World) -> None:
        """Walked or fell out of the room: into the neighbour there, or a pit."""
        p, room = self.player, self.room
        b = p.body
        cx = b.cx
        inside_world = room.info.pos is not None
        ox, oy = self.atlas.origin(room.id)
        target = None
        if inside_world:
            if cx < 0 or cx >= room.pixel_w:
                target = (ox + cx, oy + b.y + b.h / 2)
            elif b.y < 0 and b.vy < 0:
                target = (ox + cx, oy + b.y)
            elif b.y >= room.pixel_h:
                target = (ox + cx, oy + room.pixel_h + 1)
        if target is not None:
            info = self.atlas.room_at(*target, exclude=room.id)
            if info is not None:
                wx, wy, up = ox + b.x, oy + b.y, b.y < 0
                sfx.play("door")
                self.fade.start(C.TRANSITION_FADE_OUT, C.TRANSITION_FADE_IN,
                                lambda: self._arrive(info.id, wx, wy, up))
                return
        if b.y >= room.pixel_h:
            self._fell_in_pit()

    def _arrive(self: World, room_id: str, wx: float, wy: float, up: bool) -> None:
        self._load_room(room_id)
        ox, oy = self.atlas.origin(room_id)
        b = self.player.body
        b.x, b.y = wx - ox, wy - oy
        if up:
            self._boost_up()
        self._snap_camera()

    def _boost_up(self: World) -> None:
        """Entering through the floor: enough upward speed to land beside the hole."""
        p, room = self.player, self.room
        b = p.body
        c0, c1 = math.floor(b.x / C.TILE) - 5, math.floor((b.x + b.w - 1) / C.TILE) + 5
        target = None
        for r in range(room.rows - 1, 1, -1):
            for c in range(max(0, c0), min(room.cols, c1 + 1)):
                if room.is_solid(c, r) and not room.is_solid(c, r - 1) and not room.is_solid(c, r - 2):
                    target = r * C.TILE
                    break
            if target is not None:
                break
        gravity = C.SLAM_RISE_GRAVITY if p.state is State.SLAM_RISE else C.GRAVITY
        speed = C.ARRIVE_UP_SPEED
        if target is not None:
            rise = b.feet - target + C.ARRIVE_UP_MARGIN
            speed = max(speed, math.sqrt(2.0 * gravity * max(0.0, rise)))
        b.vy = min(b.vy, -speed)

    # --- pits, death, benches ------------------------------------------------------------
    def update_safe_spot(self: World) -> None:
        """Remember the last place you stood firmly (both feet on solid tiles)."""
        p, room = self.player, self.room
        if not p.on_ground or p.state not in (State.IDLE, State.RUN):
            return
        b = p.body
        row = math.floor((b.feet + 2) / C.TILE)
        if room.is_solid(math.floor(b.x / C.TILE), row) and room.is_solid(math.floor((b.x + b.w - 1) / C.TILE), row):
            self.safe_spot = (b.x, b.y)

    def _fell_in_pit(self: World) -> None:
        p = self.player
        p.health.take_damage(C.HAZARD_DAMAGE)
        p.body.vx = p.body.vy = 0.0
        if p.health.masks <= 0:
            self.die()
            return
        self.hurt_dim.start(C.HURT_DIM_TIME)
        self.fade.start(C.HAZARD_FADE, C.HAZARD_FADE, self.return_to_safe_spot)

    def return_to_safe_spot(self: World) -> None:
        p, room = self.player, self.room
        spot = self.safe_spot
        if spot is None:
            s = room.nearest_spawn(p.body.cx, min(p.body.y, room.pixel_h - C.TILE)) or room.start
            spot = (s.x, s.y) if s is not None else (C.TILE * 2, C.TILE * 2)
        p.body.x, p.body.y = spot
        p.body.vx = p.body.vy = 0.0
        p.state = State.AIR
        p.health.invuln.start(C.HAZARD_INVULN)
        p.hurt_flicker.start(C.HAZARD_INVULN)
        self._snap_camera()

    def die(self: World) -> None:
        """Out of masks: a short freeze, fade out, wake at the last bench without your currency."""
        if self.fade.phase:
            return
        p, room = self.player, self.room
        self.save.ghost = None                  # dying again before you reach it: that shade is gone
        if self.currency > 0 and room.info.pos is not None:
            x, y = p.body.x, p.body.y
            if y > room.pixel_h - p.body.h and self.safe_spot is not None:
                x, y = self.safe_spot           # died in a pit: the shade waits at the edge
            w, h = C.GHOST_SIZE
            self.save.ghost = GhostRecord(room.id, x + p.body.w / 2 - w / 2, y + p.body.h - h - 8, self.currency)
        self.currency = 0
        sfx.play("die")
        self.camera.add_shake(0.5)
        self.fade.start(C.DEATH_FADE_OUT, C.DEATH_FADE_IN, self._wake_at_bench, hold=C.DEATH_FREEZE)

    def _wake_at_bench(self: World) -> None:
        save = self.save
        room_id = save.bench_room if save.bench_room in self.atlas.infos else C.START_ROOM
        self._load_room(room_id)
        if save.bench_room == room_id:
            x, y = save.bench_x, save.bench_y
        else:
            s = self.room.start or self.room.spawns[0]
            x, y = s.x, s.y
        self.player.respawn(x, y)
        self._snap_camera()
        self.write_save()
        self.show_banner("You wake at the bench.", "Your shade holds what you lost." if save.ghost else "",
                         short=True)


def new_scene_cache() -> OrderedDict:
    return OrderedDict()
