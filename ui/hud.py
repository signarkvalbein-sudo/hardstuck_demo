"""The HUD: small and monochrome in the top-left corner.

Stage 3: masks, the overhealth segment and currency. Stage 4 adds the three
cooldown icons and the empowered timer.
"""
from __future__ import annotations

import pygame

import config as C
from combat.damage import Health

MASK_W, MASK_H, MASK_GAP = 14, 18, 6
LEFT, TOP = 16, 14


class Hud:
    def __init__(self) -> None:
        self._font: pygame.font.Font | None = None

    def draw(self, surface: pygame.Surface, health: Health, currency: int) -> None:
        if self._font is None:
            self._font = pygame.font.Font(None, 26)
        x = LEFT
        for i in range(C.PLAYER_MASKS):
            _draw_mask(surface, x, TOP, filled=i < health.masks)
            x += MASK_W + MASK_GAP
        if health.overhealth > 0:
            # Overhealth: a separate bright segment; one mask width = one hit absorbed.
            width = round(health.overhealth / C.MASK_HP * (MASK_W + MASK_GAP))
            bar = pygame.Rect(x, TOP + 3, max(2, width), MASK_H - 6)
            pygame.draw.rect(surface, C.COLOR_OUTLINE, bar.inflate(4, 4), border_radius=4)
            pygame.draw.rect(surface, C.COLOR_OVERHEALTH, bar, border_radius=3)
        _draw_coin(surface, LEFT + 6, TOP + MASK_H + 18)
        text = self._font.render(str(currency), True, C.COLOR_HUD)
        surface.blit(text, (LEFT + 18, TOP + MASK_H + 9))


def _draw_mask(surface: pygame.Surface, x: int, y: int, filled: bool) -> None:
    """A rounded mask with two eye holes; an empty outline once it's lost."""
    rect = pygame.Rect(x, y, MASK_W, MASK_H)
    if filled:
        pygame.draw.rect(surface, C.COLOR_OUTLINE, rect.inflate(4, 4), border_radius=7)
        pygame.draw.rect(surface, C.COLOR_HUD, rect, border_radius=6)
        for dx in (4, MASK_W - 5):
            pygame.draw.ellipse(surface, C.COLOR_OUTLINE, (x + dx - 2, y + 6, 4, 6))
    else:
        pygame.draw.rect(surface, C.COLOR_HUD_EMPTY, rect, 2, border_radius=6)


def _draw_coin(surface: pygame.Surface, cx: int, cy: int) -> None:
    s = 6
    diamond = [(cx, cy - s), (cx + s, cy), (cx, cy + s), (cx - s, cy)]
    pygame.draw.polygon(surface, C.COLOR_PICKUP, diamond)
    pygame.draw.polygon(surface, C.COLOR_OUTLINE, diamond, 1)
