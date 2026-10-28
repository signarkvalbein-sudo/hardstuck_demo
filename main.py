"""Hard plat: window, fixed-step game loop and the current scene.

Fixed timestep: the game logic always moves forward in identical 1/120 s steps,
no matter how fast frames are drawn. An "accumulator" collects the real time that
has passed, and we run as many whole steps as fit into it. Jumps and punches then
behave exactly the same on every computer, which matters for timing-based techs.

Run with:  .venv/bin/python main.py
"""
from __future__ import annotations

import random

import pygame

import config as C
from core.camera import Camera
from core.input import Input
from core.timers import HitStop
from debug import DebugOverlay
from entities.player import Player, PlayerEvent
from entities.states import State
from render.art import draw_player
from render.particles import ParticlePool
from world.room import TEST_LABELS, TEST_ROOM, Room

STEP = 1.0 / C.UPDATE_HZ


class PlayScene:
    """The test room: one room, the player, camera and effects."""

    def __init__(self, inp: Input) -> None:
        self.input = inp
        self.room = Room(TEST_ROOM, TEST_LABELS)
        self.checkpoint = self.room.start
        self.player = Player(self.checkpoint.x, self.checkpoint.y)
        self.camera = Camera()
        self.particles = ParticlePool()
        self.hitstop = HitStop()
        self._snap_camera()

    def _snap_camera(self) -> None:
        cx, cy = self.player.center
        self.camera.snap(cx, cy, self.player.facing, self.room.pixel_w, self.room.pixel_h)

    def respawn(self) -> None:
        self.player.respawn(self.checkpoint.x, self.checkpoint.y)
        self._snap_camera()

    def update(self, dt: float) -> None:
        if self.input.pressed("reset"):
            self.respawn()
        p = self.player
        p.update(dt, self.input, self.room)
        for event in p.events:
            self._on_event(event)
        p.events.clear()

        if p.state is State.PUNCH_FLIGHT:
            back = p.body.x if p.facing > 0 else p.body.x + p.body.w
            self.particles.streak(back, p.body.y + random.uniform(8, p.body.h - 8),
                                  p.facing, random.uniform(24, 60))
        if p.on_ground:
            self.checkpoint = self.room.checkpoint_for(p.center[0], p.body.y)
        if p.body.y > self.room.pixel_h + C.FALL_RESPAWN_MARGIN:
            self.respawn()

        cx, cy = p.center
        self.camera.update(dt, cx, cy, p.facing, self.room.pixel_w, self.room.pixel_h)
        self.particles.update(dt)

    def _on_event(self, e: PlayerEvent) -> None:
        """Turn player events into the visible cues."""
        fx = self.particles
        if e.kind == "jump":
            fx.dust(e.x, e.y, 4)
        elif e.kind == "land" and e.strength > C.LAND_DUST_SPEED:
            fx.dust(e.x, e.y, 6)
        elif e.kind == "full_charge":
            fx.ring(e.x, e.y, 4, 30, 0.2)
            fx.sparks(e.x, e.y, 6, -self.player.facing)
        elif e.kind == "punch" and self.player.on_ground:
            fx.dust(e.x, e.y, 5, -e.direction)
        elif e.kind == "wall_hit":
            fx.sparks(e.x, e.y, 14, e.direction)
            fx.ring(e.x, e.y, 6, 26 + 20 * e.strength, 0.18)
            fx.dust(e.x, e.y + 20, 6, -e.direction)
            self.camera.add_shake(C.SHAKE_WALL_PUNCH * (0.5 + 0.5 * e.strength))
        elif e.kind == "jump_cancel":
            fx.ring(e.x, e.y, 10, 34, 0.2)
            fx.dust(e.x, e.y + self.player.body.h / 2, 10, -e.direction)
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

    def draw(self, view: pygame.Surface) -> None:
        view.fill(C.COLOR_BG)
        ox, oy = self.camera.offset
        self.room.draw(view, ox, oy)
        draw_player(view, self.player, ox, oy)
        self.particles.draw(view, ox, oy)


def create_window() -> None:
    """Open a window at 2x the view size, shrunk if the screen is smaller."""
    desk_w, desk_h = pygame.display.get_desktop_sizes()[0]
    scale = min(C.WINDOW_SCALE, desk_w * 0.92 / C.VIEW_W, desk_h * 0.85 / C.VIEW_H)
    pygame.display.set_mode((int(C.VIEW_W * scale), int(C.VIEW_H * scale)), pygame.RESIZABLE)
    pygame.display.set_caption(C.WINDOW_TITLE)


def present(view: pygame.Surface) -> None:
    """Scale the 960x540 view into the window, keeping 16:9 with black bars."""
    window = pygame.display.get_surface()
    ww, wh = window.get_size()
    scale = min(ww / C.VIEW_W, wh / C.VIEW_H)
    size = (max(1, int(C.VIEW_W * scale)), max(1, int(C.VIEW_H * scale)))
    dest = pygame.Rect((0, 0), size)
    dest.center = (ww // 2, wh // 2)
    if size != (ww, wh):
        window.fill((0, 0, 0))
    pygame.transform.scale(view, size, window.subsurface(dest))
    pygame.display.flip()


def main() -> None:
    pygame.init()
    create_window()
    view = pygame.Surface((C.VIEW_W, C.VIEW_H)).convert()
    clock = pygame.time.Clock()
    inp = Input()
    scene = PlayScene(inp)
    debug = DebugOverlay()

    acc = 0.0
    steps, ups, ups_timer = 0, 0, 0.0
    while True:
        frame_time = min(clock.tick(C.FPS_CAP) / 1000.0, C.MAX_FRAME_TIME)
        acc += frame_time
        inp.poll()                       # read events every frame; presses wait for a step
        if inp.quit_requested or "quit" in inp.frame_pressed:
            break
        if "debug" in inp.frame_pressed:
            debug.toggle()

        while acc >= STEP:
            if scene.hitstop.ticks > 0:
                scene.hitstop.ticks -= 1  # freeze the world; Input keeps the presses
            else:
                inp.begin_step(STEP)
                scene.update(STEP)
                steps += 1
            acc -= STEP

        ups_timer += frame_time
        if ups_timer >= 1.0:
            ups, steps, ups_timer = steps, 0, ups_timer - 1.0

        scene.draw(view)
        debug.draw(view, scene, clock.get_fps(), ups)
        present(view)
    pygame.quit()


if __name__ == "__main__":
    main()
