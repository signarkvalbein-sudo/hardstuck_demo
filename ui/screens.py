"""The title screen, the pause menu and the credits.

Every screen follows the same small protocol as the shop and the map: handle(pressed)
once per frame with the actions pressed that frame, draw(view), and `closed` when it is
done. A screen that leads somewhere sets `result` ("new", "continue", "title", "exit").
Settings and credits open as a `child` on top of the title or pause screen.
"""
from __future__ import annotations

import math
import random
from typing import Callable

import pygame

import config as C
from core.audio import sfx
from core.settings import Settings
from render.lighting import make_glow
from render.palettes import palette, scale
from ui.menus import text
from ui.settings_menu import SettingsMenu

BACK = {"quit", "menu_back"}


class ChoiceList:
    """A vertical list of choices moved with up/down (W/S, arrows, stick, d-pad)."""

    def __init__(self, items: list[str]) -> None:
        self.items = items
        self.choice = 0

    @property
    def current(self) -> str:
        return self.items[self.choice]

    def move(self, pressed: set[str]) -> None:
        step = ("menu_down" in pressed) - ("menu_up" in pressed)
        if step:
            self.choice = (self.choice + step) % len(self.items)
            sfx.play("menu_move")

    def draw(self, view: pygame.Surface, x: float, y: float, gap: int = 38, size: int = 22) -> None:
        for i, name in enumerate(self.items):
            yy = y + i * gap
            on = i == self.choice
            r = text(view, name, size, C.COLOR_MENU_TEXT if on else C.COLOR_MENU_DIM, (x, yy))
            if on:
                for side in (-1, 1):
                    tip = r.left - 18 if side < 0 else r.right + 18
                    pygame.draw.polygon(view, C.COLOR_MENU_TEXT,
                                        [(tip, yy), (tip + side * 9, yy - 5), (tip + side * 9, yy + 5)])


def _ornament(view: pygame.Surface, cx: float, y: float, half: int) -> None:
    """The thin decorative line under titles: a line with a small diamond in the middle."""
    pygame.draw.line(view, C.COLOR_MENU_LINE, (cx - half, y), (cx - 10, y), 1)
    pygame.draw.line(view, C.COLOR_MENU_LINE, (cx + 10, y), (cx + half, y), 1)
    pygame.draw.polygon(view, C.COLOR_MENU_LINE, [(cx, y - 4), (cx + 5, y), (cx, y + 4), (cx - 5, y)], 1)


class TitleScreen:
    def __init__(self, settings: Settings, apply: Callable[[], None], inp, has_save: bool) -> None:
        self.settings, self.apply, self.inp = settings, apply, inp
        self.has_save = has_save
        items = (["Continue"] if has_save else []) + ["New game", "Settings", "Credits", "Quit"]
        self.menu = ChoiceList(items)
        self.child = None
        self.result: str | None = None
        self.closed = False
        self.confirm_new = 0.0               # > 0: "press again to start over" is showing
        self.time = 0.0
        rng = random.Random(7)
        self.motes = [[rng.uniform(0, C.VIEW_W), rng.uniform(0, C.VIEW_H), rng.uniform(4, 16),
                       rng.uniform(0.8, 2.2), rng.uniform(0, 6.3)] for _ in range(C.TITLE_MOTES)]
        pal = palette(1)
        self.bg = pygame.Surface((C.VIEW_W, C.VIEW_H)).convert()
        for y in range(C.VIEW_H):                      # dark at the top, the area hue below
            k = y / C.VIEW_H
            c = [round(a + (b - a) * k * 0.8) for a, b in zip(C.COLOR_INK, pal.shades[1])]
            pygame.draw.line(self.bg, c, (0, y), (C.VIEW_W, y))
        self.glow = make_glow(150, scale(C.COLOR_GAUNTLET, 0.5))
        self.mote_color = pal.shades[4]

    def update(self, dt: float) -> None:
        self.time += dt
        self.confirm_new = max(0.0, self.confirm_new - dt)
        for m in self.motes:
            m[1] -= m[2] * dt
            m[0] += math.sin(self.time * 0.5 + m[4]) * 6 * dt
            if m[1] < -4:
                m[1] = C.VIEW_H + 4

    def handle(self, pressed: set[str]) -> None:
        if self.child is not None:
            self.child.handle(pressed)
            if self.child.closed:
                self.child = None
            return
        self.menu.move(pressed)
        if "confirm" not in pressed:
            return
        sfx.play("menu_confirm")
        choice = self.menu.current
        if choice == "Continue":
            self.result = "continue"
        elif choice == "New game":
            if self.has_save and self.confirm_new <= 0:
                self.confirm_new = C.NEW_GAME_CONFIRM_TIME
            else:
                self.result = "new"
        elif choice == "Settings":
            self.child = SettingsMenu(self.settings, self.apply, self.inp)
        elif choice == "Credits":
            self.child = CreditsScreen()
        else:
            self.result = "quit"

    def draw(self, view: pygame.Surface) -> None:
        view.blit(self.bg, (0, 0))
        pulse = 0.85 + 0.15 * math.sin(self.time * 1.6)
        g = self.glow
        gl = pygame.transform.smoothscale(g, (round(g.get_width() * pulse), round(g.get_height() * pulse)))
        view.blit(gl, gl.get_rect(center=(C.VIEW_W / 2, 150)), special_flags=pygame.BLEND_RGB_ADD)
        for x, y, _, r, _ in self.motes:
            pygame.draw.circle(view, self.mote_color, (round(x), round(y)), round(r))
        if self.child is not None:
            self.child.draw(view)
            return
        cx = C.VIEW_W / 2
        text(view, C.TITLE_NAME, 64, C.COLOR_MENU_TEXT, (cx, 140))
        _ornament(view, cx, 186, 170)
        text(view, C.TITLE_TAGLINE, 18, C.COLOR_MENU_DIM, (cx, 210), italic=True)
        self.menu.draw(view, cx, 290)
        if self.confirm_new > 0:
            text(view, "This replaces your save. Press again to start over.", 16, C.COLOR_DANGER,
                 (cx, 290 + len(self.menu.items) * 38 + 6), italic=True)
        text(view, "W/S choose     SPACE select", 15, C.COLOR_MENU_DIM, (cx, C.VIEW_H - 30))


def next_goal(world) -> str:
    """A one-line nudge towards the boss, from what the save says you have done."""
    have = world.player.abilities
    if C.BOSS_ID in world.save.bosses:
        return f"{C.BOSS_NAME} has fallen. The rest of the dark is yours to explore."
    if "slam" not in have:
        return "A shrine waits in Overgrown Reach, east past the Broken Bridge."
    if "block" not in have:
        return "A second shrine lies deep in the Glass Mines, down the Sinkhole."
    return ("Block 100 damage to become Empowered, then break the sealed wall "
            "in the Dusty Attic, above the Long Hall.")


class PauseMenu:
    def __init__(self, world, settings: Settings, apply: Callable[[], None]) -> None:
        self.world, self.settings, self.apply = world, settings, apply
        self.menu = ChoiceList(["Resume", "Settings", "Save and quit to title", "Quit game"])
        self.child = None
        self.result: str | None = None
        self.closed = False

    def handle(self, pressed: set[str]) -> None:
        if self.child is not None:
            self.child.handle(pressed)
            if self.child.closed:
                self.child = None
            return
        if pressed & BACK:
            self.closed = True
            return
        self.menu.move(pressed)
        if "confirm" not in pressed:
            return
        sfx.play("menu_confirm")
        choice = self.menu.current
        if choice == "Settings":
            self.child = SettingsMenu(self.settings, self.apply, self.world.input)
            return
        self.result = {"Save and quit to title": "title", "Quit game": "exit"}.get(choice)
        self.closed = True

    def draw(self, view: pygame.Surface) -> None:
        shade = pygame.Surface((C.VIEW_W, C.VIEW_H), pygame.SRCALPHA)
        shade.fill((0, 0, 0, C.MENU_BG_ALPHA))
        view.blit(shade, (0, 0))
        if self.child is not None:
            self.child.draw(view)
            return
        cx = C.VIEW_W / 2
        w = self.world
        text(view, "Paused", 34, C.COLOR_MENU_TEXT, (cx, 110))
        _ornament(view, cx, 140, 140)
        area = C.AREA_NAMES.get(w.room.info.area, "")
        text(view, f"{w.room.info.name}{'  ·  ' + area if area else ''}", 17, C.COLOR_MENU_DIM, (cx, 166), italic=True)
        self.menu.draw(view, cx, 230)
        text(view, next_goal(w), 16, C.COLOR_MENU_TEXT, (cx, 410), italic=True)
        text(view, "W/S choose     SPACE select     ESC resume", 15, C.COLOR_MENU_DIM, (cx, C.VIEW_H - 30))


CREDITS = [
    ("Hard plat", 34),
    ("", 10),
    ("Design and playtesting", 15), ("Sjef", 22), ("", 8),
    ("Programming", 15), ("Sjef, with Claude (Anthropic)", 22), ("", 8),
    ("Made with", 15), ("Python and pygame-ce", 22), ("", 8),
    ("Art and sound", 15), ("Generated in code at startup", 22), ("", 14),
    ("Thank you for playing.", 18),
]


class CreditsScreen:
    def __init__(self) -> None:
        self.closed = False

    def handle(self, pressed: set[str]) -> None:
        if pressed & (BACK | {"confirm"}):
            self.closed = True

    def draw(self, view: pygame.Surface) -> None:
        view.fill(C.COLOR_INK)
        cx, y = C.VIEW_W / 2, 90
        for line, size in CREDITS:
            if line:
                color = C.COLOR_MENU_DIM if size == 15 else C.COLOR_MENU_TEXT
                text(view, line, size, color, (cx, y), italic=size == 15)
            y += size + 12
            if line == "Hard plat":
                _ornament(view, cx, y - 14, 120)
        text(view, "SPACE or ESC back", 15, C.COLOR_MENU_DIM, (cx, C.VIEW_H - 30))
