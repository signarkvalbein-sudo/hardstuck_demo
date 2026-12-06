"""The boss health bar: the name in the menu serif over a long thin bar at the bottom.
Lost health shows as a darker chunk that catches up after a moment."""
from __future__ import annotations

import pygame

import config as C
from ui.menus import text

BAR_W, BAR_H, BOTTOM = 520, 8, 34


class BossBar:
    def __init__(self) -> None:
        self.shown_hp = None            # the trailing "recent damage" part
        self.boss = None

    def draw(self, view: pygame.Surface, boss, dt: float) -> None:
        if boss is not self.boss:
            self.boss, self.shown_hp = boss, boss.hp
        frac = max(0.0, boss.hp / boss.MAX_HP)
        if self.shown_hp > boss.hp:
            self.shown_hp = max(boss.hp, self.shown_hp - boss.MAX_HP * 0.35 * dt)
        trail = max(0.0, self.shown_hp / boss.MAX_HP)
        x = (C.VIEW_W - BAR_W) // 2
        y = C.VIEW_H - BOTTOM
        text(view, C.BOSS_NAME, 18, C.COLOR_MENU_TEXT, (C.VIEW_W / 2, y - 16))
        pygame.draw.rect(view, C.COLOR_INK, (x - 3, y - 3, BAR_W + 6, BAR_H + 6))
        pygame.draw.rect(view, C.COLOR_MENU_LINE, (x - 3, y - 3, BAR_W + 6, BAR_H + 6), 1)
        pygame.draw.rect(view, C.COLOR_BOSS_BAR_LOSS, (x, y, round(BAR_W * trail), BAR_H))
        pygame.draw.rect(view, C.COLOR_BOSS_BAR, (x, y, round(BAR_W * frac), BAR_H))
        mark = x + round(BAR_W * C.BOSS_PHASE2_AT)                 # where phase 2 starts
        pygame.draw.line(view, C.COLOR_INK, (mark, y - 2), (mark, y + BAR_H + 1), 2)
