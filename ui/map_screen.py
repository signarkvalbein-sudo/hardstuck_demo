"""The map (M or Tab): the rooms you have visited, in the areas whose map you bought.

Rooms are drawn as outlines at their real place in the world, with benches marked,
a blinking dot for you and a mark where your shade waits.
"""
from __future__ import annotations

import pygame

import config as C
from render.palettes import palette
from ui.menus import text

MARGIN_X, TOP, BOTTOM = 40, 70, 60


class MapScreen:
    def __init__(self, world) -> None:
        self.world = world
        self.closed = False
        self.time = 0.0
        atlas = world.atlas
        rects = [i.tile_rect for i in atlas.world]
        self.bounds = rects[0].unionall(rects[1:])
        b = self.bounds
        self.scale = min((C.VIEW_W - 2 * MARGIN_X) / b.w, (C.VIEW_H - TOP - BOTTOM) / b.h)
        self.ox = (C.VIEW_W - b.w * self.scale) / 2
        self.oy = TOP + (C.VIEW_H - TOP - BOTTOM - b.h * self.scale) / 2

    def handle(self, pressed: set[str]) -> None:
        if pressed & {"quit", "map", "confirm", "menu_back"}:
            self.closed = True

    def update(self, dt: float) -> None:
        self.time += dt

    def _to_view(self, tx: float, ty: float) -> tuple[float, float]:
        return self.ox + (tx - self.bounds.x) * self.scale, self.oy + (ty - self.bounds.y) * self.scale

    def draw(self, view: pygame.Surface) -> None:
        world, save, atlas = self.world, self.world.save, self.world.atlas
        view.fill((6, 6, 10))
        text(view, "Map", 30, C.COLOR_MENU_TEXT, (C.VIEW_W / 2, 32))
        pygame.draw.line(view, C.COLOR_MENU_LINE, (C.VIEW_W / 2 - 120, 52), (C.VIEW_W / 2 + 120, 52), 1)
        if not save.maps:
            text(view, "You carry no maps. The cartographer at the crossroads sells them.", 18,
                 C.COLOR_MENU_DIM, (C.VIEW_W / 2, C.VIEW_H / 2), italic=True)
        s = self.scale
        for info in atlas.world:
            if info.area not in save.maps or info.id not in save.visited:
                continue
            pal = palette(info.area)
            x, y = self._to_view(*info.pos)
            r = pygame.Rect(round(x), round(y), round(info.cols * s), round(info.rows * s))
            pygame.draw.rect(view, pal.deep, r)
            pygame.draw.rect(view, pal.rim, r, 1)
            for c, row in atlas.benches.get(info.id, []):
                bx, by = self._to_view(info.pos[0] + c + 0.5, info.pos[1] + row + 1)
                pygame.draw.rect(view, C.COLOR_LAMP, (bx - 3, by - 3, 6, 3))
        for area in save.maps:
            b = atlas.area_bounds(area)
            x, y = self._to_view(b.centerx, b.y)
            text(view, C.AREA_NAMES[area], 15, palette(area).rim, (x, y - 10), italic=True)
        info = atlas.infos.get(world.room.id)
        if info is not None and info.pos is not None:
            if save.ghost is not None and save.ghost.room in atlas.infos and atlas.infos[save.ghost.room].pos:
                gpos = atlas.infos[save.ghost.room].pos
                gx, gy = self._to_view(gpos[0] + save.ghost.x / C.TILE, gpos[1] + save.ghost.y / C.TILE)
                pygame.draw.circle(view, C.COLOR_GHOST_GLOW, (round(gx), round(gy)), 4, 1)
            if int(self.time * C.MAP_PLAYER_BLINK * 2) % 2 == 0:
                px, py = world.player.center
                vx, vy = self._to_view(info.pos[0] + px / C.TILE, info.pos[1] + py / C.TILE)
                pygame.draw.circle(view, C.COLOR_WHITE, (round(vx), round(vy)), 3)
            if info.area not in save.maps:
                text(view, f"You have no map of {C.AREA_NAMES[info.area]}.", 17, C.COLOR_MENU_DIM,
                     (C.VIEW_W / 2, C.VIEW_H - 50), italic=True)
        text(view, "M / ESC close", 14, C.COLOR_MENU_DIM, (C.VIEW_W / 2, C.VIEW_H - 22))
