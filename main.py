"""Hard plat: window, fixed-step game loop and the current scene.

Fixed timestep: the game logic always moves forward in identical 1/120 s steps,
no matter how fast frames are drawn. An "accumulator" collects the real time that
has passed, and we run as many whole steps as fit into it. Jumps and punches then
behave exactly the same on every computer, which matters for timing-based techs.

Scenes: the title screen first, then the game. Esc in the game opens the pause menu.

Run with:  .venv/bin/python main.py        (--new skips the title and starts a new game)
"""
from __future__ import annotations

import gc
import os
import sys

import pygame

import config as C
from core.audio import sfx
from core.input import Input
from core.music import MENU_LEVEL, music
from core.settings import Settings
from debug import DebugOverlay
from ui.menus import prepare_fonts, text
from ui.screens import CreditsScreen, PauseMenu, TitleScreen
from world.save import SaveData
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


def start_game(inp: Input, view: pygame.Surface, new: bool) -> World:
    """Build the world (a second or so the first time: show a word meanwhile)."""
    view.fill(C.COLOR_INK)
    text(view, "...", 30, C.COLOR_MENU_DIM, (C.VIEW_W / 2, C.VIEW_H / 2))
    present(view)
    world = World(inp, SaveData() if new else SaveData.read())
    if new:
        world.show_banner(C.NEW_GAME_TITLE, C.NEW_GAME_LINE)
    # Everything built while loading (sprites, layers) lives for the whole game. Freezing it
    # tells Python's garbage collector to stop re-checking those objects, which avoids
    # occasional long pauses in the middle of play.
    gc.collect()
    gc.freeze()
    return world


def music_track(title: TitleScreen | None, world: World | None) -> str | None:
    """Which track fits the current scene (core/music.py fades between them)."""
    if title is not None or world is None:
        credits = title is not None and isinstance(title.child, CreditsScreen)
        return C.MUSIC_TRACKS["credits" if credits else "title"]
    if world.arena is not None and world.arena.state in ("intro", "fight"):
        return C.MUSIC_TRACKS["boss"]
    return C.MUSIC_TRACKS.get(world.room.info.area)


def main() -> None:
    pygame.init()
    create_window()
    pygame.mouse.set_visible(not C.HIDE_SYSTEM_CURSOR)
    view = pygame.Surface((C.VIEW_W, C.VIEW_H)).convert()
    clock = pygame.time.Clock()
    settings = Settings.read()
    sfx.init()
    music.init()
    prepare_fonts()
    inp = Input(settings.bindings(), settings.pad_bindings())
    debug = DebugOverlay()
    world: World | None = None
    title: TitleScreen | None = None

    def apply_settings() -> None:
        """Settings changed in a menu: use them now and remember them."""
        inp.set_bindings(settings.bindings(), settings.pad_bindings())
        sfx.set_volume(settings.volume)
        music.set_volume(settings.music_volume)
        if world is not None:
            world.camera.shake_scale = 1.0 if settings.screen_shake else 0.0
            world.reduce_flashing = settings.reduce_flashing
        settings.write()

    def open_title() -> TitleScreen:
        return TitleScreen(settings, apply_settings, inp, os.path.exists(C.SAVE_FILE))

    if "--new" in sys.argv:
        world = start_game(inp, view, new=True)
    else:
        title = open_title()
    apply_settings()

    acc = 0.0
    steps, ups, ups_timer = 0, 0, 0.0
    while True:
        frame_time = min(clock.tick(C.FPS_CAP) / 1000.0, C.MAX_FRAME_TIME)
        acc += frame_time
        inp.poll(view_area())            # read events every frame; presses wait for a step
        pressed = inp.frame_pressed
        if inp.quit_requested:
            if world is not None:
                world.write_save()
            break
        if "debug" in pressed:
            debug.toggle()
        music.want(music_track(title, world))
        menu_open = world is not None and world.overlay is not None
        music.update((MENU_LEVEL if menu_open else 1.0) * sfx.duck_factor())

        if title is not None:            # --- title screen -----------------------------------
            title.update(frame_time)
            title.handle(pressed)
            if title.result == "quit":
                break
            if title.result in ("new", "continue"):
                world = start_game(inp, view, new=title.result == "new")
                title = None
                apply_settings()
                acc = 0.0
                continue
            title.draw(view)
            present(view)
            acc = 0.0
            continue

        if world.overlay is not None:    # --- the game -----------------------------------------
            world.overlay.handle(pressed)
            if world.overlay.closed:
                result = getattr(world.overlay, "result", None)
                world.overlay = None
                if result in ("title", "exit"):
                    world.write_save()
                    if result == "exit":
                        break
                    world = None
                    title = open_title()
                    continue
        elif not world.fade.blocking:
            if "quit" in pressed:
                world.overlay = PauseMenu(world, settings, apply_settings)
            if "debug_empower" in pressed:
                world.debug_empower = not world.debug_empower
            if "debug_unlock" in pressed:
                world.unlock_all()
            if "debug_meter" in pressed:
                world.player.meteor_meter = C.METEOR_METER_MAX
            if "debug_test_room" in pressed:
                world.toggle_test_room()
            if "map" in pressed:
                world.open_map()

        while acc >= STEP:
            if world.overlay is not None:
                inp.begin_step(STEP)      # a menu is open: the world waits, presses are dropped
                if hasattr(world.overlay, "update"):
                    world.overlay.update(STEP)
            elif world.frozen():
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
