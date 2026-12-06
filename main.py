"""Hard plat: window, fixed-step game loop and the current scene.

Fixed timestep: the game logic always moves forward in identical 1/120 s steps,
no matter how fast frames are drawn. An "accumulator" collects the real time that
has passed, and we run as many whole steps as fit into it. Jumps and punches then
behave exactly the same on every computer, which matters for timing-based techs.

Run with:  .venv/bin/python main.py
"""
from __future__ import annotations

import gc

import pygame

import config as C
from core.input import Input
from debug import DebugOverlay
from world.world import World

STEP = 1.0 / C.UPDATE_HZ


def create_window() -> None:
    """Open a window at 2x the view size, shrunk if the screen is smaller."""
    desk_w, desk_h = pygame.display.get_desktop_sizes()[0]
    scale = min(C.WINDOW_SCALE, desk_w * 0.92 / C.VIEW_W, desk_h * 0.85 / C.VIEW_H)
    pygame.display.set_mode((int(C.VIEW_W * scale), int(C.VIEW_H * scale)), pygame.RESIZABLE)
    pygame.display.set_caption(C.WINDOW_TITLE)


def view_area() -> pygame.Rect:
    """Where the scaled 960x540 view sits in the window (16:9, centred, black bars)."""
    ww, wh = pygame.display.get_surface().get_size()
    scale = min(ww / C.VIEW_W, wh / C.VIEW_H)
    dest = pygame.Rect(0, 0, max(1, int(C.VIEW_W * scale)), max(1, int(C.VIEW_H * scale)))
    dest.center = (ww // 2, wh // 2)
    return dest


def present(view: pygame.Surface) -> None:
    """Scale the view into the window."""
    window = pygame.display.get_surface()
    dest = view_area()
    if dest.size != window.get_size():
        window.fill((0, 0, 0))
    pygame.transform.scale(view, dest.size, window.subsurface(dest))
    pygame.display.flip()


def main() -> None:
    pygame.init()
    create_window()
    pygame.mouse.set_visible(not C.HIDE_SYSTEM_CURSOR)
    view = pygame.Surface((C.VIEW_W, C.VIEW_H)).convert()
    clock = pygame.time.Clock()
    inp = Input()
    world = World(inp)
    debug = DebugOverlay()
    # Everything built while loading (sprites, layers) lives for the whole game. Freezing it
    # tells Python's garbage collector to stop re-checking those objects, which avoids
    # occasional long pauses in the middle of play.
    gc.collect()
    gc.freeze()

    acc = 0.0
    steps, ups, ups_timer = 0, 0, 0.0
    while True:
        frame_time = min(clock.tick(C.FPS_CAP) / 1000.0, C.MAX_FRAME_TIME)
        acc += frame_time
        inp.poll(view_area())            # read events every frame; presses wait for a step
        if inp.quit_requested or "quit" in inp.frame_pressed:
            break
        if "debug" in inp.frame_pressed:
            debug.toggle()
        if "debug_empower" in inp.frame_pressed:
            world.debug_empower = not world.debug_empower

        while acc >= STEP:
            if world.frozen():
                world.tick_frozen()       # hit-stop or impact frames: Input keeps the presses
            else:
                inp.begin_step(STEP)
                world.update(STEP)
            steps += 1                    # frozen steps still count: the loop kept time
            acc -= STEP

        ups_timer += frame_time
        if ups_timer >= 1.0:
            ups, steps, ups_timer = steps, 0, ups_timer - 1.0

        world.draw(view)
        # get_rawtime: ms the previous frame spent working (updates + drawing), without the
        # wait for the frame cap. A spike here is a visible hitch.
        debug.draw(view, world, clock.get_fps(), ups, clock.get_rawtime())
        present(view)
    pygame.quit()


if __name__ == "__main__":
    main()
