"""Text on screen outside the HUD: banners, area titles, interact prompts and the vendor's shop.

The style follows the brief: light serif text on black, thin lines, nothing loud.
"""
from __future__ import annotations

from dataclasses import dataclass

import pygame

import config as C

_fonts: dict[tuple[int, bool], pygame.font.Font] = {}


def font(size: int, italic: bool = False) -> pygame.font.Font:
    key = (size, italic)
    if key not in _fonts:
        f = pygame.font.SysFont(C.MENU_FONT, size, italic=italic)
        _fonts[key] = f
    return _fonts[key]


def prepare_fonts() -> None:
    """Load every menu font at startup: the first system-font lookup is slow (a hitch)."""
    for size in (14, 15, 16, 17, 18, 20, 22, 24, 30, 34, 40, 64):
        font(size)
        font(size, italic=True)


def text(view: pygame.Surface, s: str, size: int, color, center: tuple[float, float],
         alpha: int = 255, italic: bool = False) -> pygame.Rect:
    img = font(size, italic).render(s, True, color)
    if alpha < 255:
        img.set_alpha(alpha)
    r = img.get_rect(center=(round(center[0]), round(center[1])))
    view.blit(img, r)
    return r


def _fade(left: float, total: float, edge: float = 0.4) -> float:
    """0..1: fades in over the first `edge` seconds and out over the last."""
    shown = total - left
    return max(0.0, min(1.0, shown / edge, left / edge))


@dataclass
class Banner:
    """A title (and an optional line under it) that fades in and out."""
    title: str
    line: str
    left: float
    total: float
    y: float = C.VIEW_H * 0.28
    size: int = 34

    def update(self, dt: float) -> None:
        self.left -= dt

    @property
    def done(self) -> bool:
        return self.left <= 0

    def draw(self, view: pygame.Surface) -> None:
        a = round(255 * _fade(self.left, self.total))
        if a <= 0:
            return
        r = text(view, self.title, self.size, C.COLOR_MENU_TEXT, (C.VIEW_W / 2, self.y), a)
        line = pygame.Surface((max(r.w + 60, 200), 1), pygame.SRCALPHA)
        line.fill((*C.COLOR_MENU_LINE, a // 2))
        view.blit(line, line.get_rect(center=(C.VIEW_W / 2, r.bottom + 8)))
        if self.line:
            text(view, self.line, 17, C.COLOR_MENU_DIM, (C.VIEW_W / 2, r.bottom + 26), a, italic=True)


def draw_prompt(view: pygame.Surface, label: str, x: float, y: float, key: str = "W") -> None:
    """A small 'W  rest' hint above a prop (x, y already in view coordinates)."""
    if not label:
        return
    text(view, f"{key}   {label}", 16, C.COLOR_MENU_TEXT, (x, y), 220, italic=True)


class ShopMenu:
    """The vendor sells the area maps. Up/down to choose, confirm to buy, Esc to leave."""

    def __init__(self, world) -> None:
        self.world = world
        self.items: list[tuple[str, int, int]] = [
            (f"Map of {C.AREA_NAMES[a]}", price, a) for a, price in sorted(C.MAP_PRICES.items())]
        self.choice = 0
        self.message = "Lost? Every road is on paper, for a price."
        self.closed = False

    def handle(self, pressed: set[str]) -> None:
        count = len(self.items) + 1             # + "Leave"
        if "menu_up" in pressed:
            self.choice = (self.choice - 1) % count
        if "menu_down" in pressed:
            self.choice = (self.choice + 1) % count
        if pressed & {"quit", "map", "menu_back"}:
            self.closed = True
        elif "confirm" in pressed:
            if self.choice == len(self.items):
                self.closed = True
                return
            name, price, area = self.items[self.choice]
            save = self.world.save
            if area in save.maps:
                self.message = "You already have that one."
            elif self.world.currency < price:
                self.message = "Not enough. Come back with more."
            else:
                self.world.currency -= price
                save.maps.append(area)
                self.world.write_save()
                self.message = f"{name}. Press M to look at it."

    def draw(self, view: pygame.Surface) -> None:
        shade = pygame.Surface((C.VIEW_W, C.VIEW_H), pygame.SRCALPHA)
        shade.fill((0, 0, 0, C.MENU_BG_ALPHA))
        view.blit(shade, (0, 0))
        cx = C.VIEW_W / 2
        text(view, "The Cartographer", 34, C.COLOR_MENU_TEXT, (cx, 110))
        pygame.draw.line(view, C.COLOR_MENU_LINE, (cx - 150, 136), (cx + 150, 136), 1)
        text(view, self.message, 17, C.COLOR_MENU_DIM, (cx, 162), italic=True)
        owned = self.world.save.maps
        rows = [(n, f"{p}" if a not in owned else "owned") for n, p, a in self.items] + [("Leave", "")]
        for i, (name, price) in enumerate(rows):
            y = 220 + i * 40
            color = C.COLOR_MENU_TEXT if i == self.choice else C.COLOR_MENU_DIM
            text(view, name, 22, color, (cx - 40, y))
            if price:
                text(view, price, 20, color, (cx + 170, y))
            if i == self.choice:
                pygame.draw.polygon(view, C.COLOR_MENU_TEXT, [(cx - 230, y - 6), (cx - 220, y), (cx - 230, y + 6)])
        text(view, f"{self.world.currency} shards", 20, C.COLOR_MENU_TEXT, (cx, 420))
        text(view, "W/S choose     SPACE buy     ESC leave", 15, C.COLOR_MENU_DIM, (cx, 470))
