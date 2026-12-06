"""Room props in the ink style: benches, the vendor, ability altars, currency caches and
breakable walls. Sprites are built once (cached); walls are drawn from their tiles.
"""
from __future__ import annotations

import math
import random

import pygame

import config as C
from render.ink import Canvas, cached
from render.lighting import Glow
from render.palettes import Palette, mix, scale
from world.room import Prop, Room, Wall

PAD = 6                     # canvas margin around a prop's box (room for the ink outline)


def _canvas(kind: str) -> Canvas:
    w, h = C.PROP_SIZES[kind]
    return Canvas(w + 2 * PAD, h + 2 * PAD)


def _bench() -> pygame.Surface:
    w, h = C.PROP_SIZES["bench"]
    cv = _canvas("bench")
    wood, x0, y0 = C.COLOR_BENCH_WOOD, PAD, PAD
    for lx in (x0 + 6, x0 + w - 10):                        # legs
        cv.rect(wood, (lx, y0 + 14, 4, h - 14), 1)
    cv.rect(wood, (x0, y0 + 12, w, 5), 2)                    # seat
    cv.rect(wood, (x0 + 4, y0 + 2, w - 8, 4), 2)             # back rail
    for sx in (x0 + 12, x0 + w // 2 - 2, x0 + w - 16):       # back posts
        cv.rect(wood, (sx, y0 + 4, 4, 9), 1, ink=1)
    cv.circle(wood, (x0 + 3, y0 + 4), 4)                     # curled ends
    cv.circle(wood, (x0 + w - 3, y0 + 4), 4)
    return cv.finish()


def _vendor() -> pygame.Surface:
    w, h = C.PROP_SIZES["vendor"]
    cv = _canvas("vendor")
    x0, y0 = PAD, PAD
    cv.poly(C.COLOR_VENDOR_CLOAK, [(x0 + w * 0.5, y0 + 10), (x0 + w - 4, y0 + h), (x0 + 4, y0 + h)])
    cv.ellipse(C.COLOR_VENDOR_CLOAK, (x0 + 8, y0 + 4, w - 16, 26))           # hood
    cv.ellipse(C.COLOR_ENEMY_FACE, (x0 + 13, y0 + 12, w - 26, 14))           # mask
    for ex in (x0 + w * 0.5 - 5, x0 + w * 0.5 + 3):
        cv.circle(C.COLOR_INK, (ex + 1, y0 + 19), 1.6, ink=0)
    cv.limb(C.COLOR_INK, [(x0 + w - 6, y0 + h), (x0 + w - 6, y0 + 2)], 2, ink=0)   # lantern pole
    cv.circle(C.COLOR_LAMP, (x0 + w - 6, y0 + 6), 4)
    return cv.finish()


def _altar(color: tuple[int, int, int], taken: bool) -> pygame.Surface:
    w, h = C.PROP_SIZES["altar"]
    cv = _canvas("altar")
    x0, y0 = PAD, PAD
    stone = C.COLOR_ENEMY_SHELL
    cv.rect(stone, (x0, y0 + h - 8, w, 8), 2)                                # base
    cv.rect(stone, (x0 + 10, y0 + 22, w - 20, h - 30), 2)                    # column
    cv.poly(stone, [(x0 + 4, y0 + 22), (x0 + w - 4, y0 + 22), (x0 + w - 10, y0 + 16), (x0 + 10, y0 + 16)])
    orb = mix(color, C.COLOR_INK, 0.75) if taken else color
    cv.circle(orb, (x0 + w / 2, y0 + 9), 8)
    return cv.finish()


def _cache() -> pygame.Surface:
    w, h = C.PROP_SIZES["cache"]
    cv = _canvas("cache")
    x0, y0 = PAD, PAD
    cv.poly(C.COLOR_ENEMY_SHELL, [(x0, y0 + h), (x0 + 4, y0 + 8), (x0 + w / 2, y0 + 2),
                                  (x0 + w - 4, y0 + 8), (x0 + w, y0 + h)])
    for i, cx in enumerate((x0 + 9, x0 + 15, x0 + 21)):
        top = y0 + (6, 0, 8)[i]
        cv.poly(C.COLOR_PICKUP, [(cx - 3, y0 + 14), (cx, top), (cx + 3, y0 + 14)], ink=1)
    return cv.finish()


def draw_prop(view: pygame.Surface, prop: Prop, room: Room, ox: int, oy: int) -> None:
    if prop.kind == "cache" and prop.used:
        return
    if prop.kind == "altar":
        ability = room.info.altar
        color = C.COLOR_ALTAR.get(ability, C.COLOR_WHITE)
        sprite = cached(("altar", ability, prop.used), lambda: _altar(color, prop.used))
    else:
        build = {"bench": _bench, "vendor": _vendor, "cache": _cache}[prop.kind]
        sprite = cached(("prop", prop.kind), build)
    r = prop.rect
    view.blit(sprite, (r.x - PAD - ox, r.y - PAD - oy))


def prop_glows(props: list[Prop], room: Room, time: float) -> list[Glow]:
    glows = []
    for prop in props:
        r = prop.rect
        if prop.kind == "altar" and not prop.used:
            k = 0.55 + 0.15 * math.sin(time * 2.4)
            color = C.COLOR_ALTAR.get(room.info.altar, C.COLOR_WHITE)
            glows.append(Glow(r.centerx, r.y + 9, 56, scale(color, round(k * 8) / 8)))
        elif prop.kind == "vendor":
            glows.append(Glow(r.right - 6, r.y + 6, 30, scale(C.COLOR_LAMP, 0.4)))
        elif prop.kind == "cache" and not prop.used:
            glows.append(Glow(r.centerx, r.y + 8, 26, scale(C.COLOR_PICKUP, 0.3)))
    return glows


def _wall_picture(wall: Wall, pal: Palette) -> pygame.Surface:
    """A block of stone in the play layer's style, with cracks (C) or glowing bands (X)."""
    r = wall.rect
    surf = pygame.Surface(r.size).convert()
    surf.fill(C.COLOR_INK)
    surf.fill(pal.solid, surf.get_rect().inflate(-2 * C.TILE_OUTLINE, -2 * C.TILE_OUTLINE))
    rng = random.Random(wall.index * 31 + r.x + r.y)
    if wall.kind == "C":
        color = mix(C.COLOR_WALL_CRACK, pal.solid, 0.35)
        for _ in range(max(2, r.h // 28)):
            x, y = rng.uniform(4, r.w - 4), rng.uniform(4, r.h - 4)
            for _ in range(4):
                nx = min(r.w - 3, max(3, x + rng.uniform(-10, 10)))
                ny = min(r.h - 3, max(3, y + rng.uniform(-14, 14)))
                pygame.draw.line(surf, color, (x, y), (nx, ny), 2)
                x, y = nx, ny
    else:
        color = mix(C.COLOR_WALL_REINFORCED, pal.solid, 0.4)
        for y in range(10, r.h - 6, 22):
            pygame.draw.rect(surf, color, (4, y, r.w - 8, 4))
            for x in range(8, r.w - 6, 12):
                pygame.draw.circle(surf, C.COLOR_INK, (x, y + 2), 2)
    return surf


def draw_walls(view: pygame.Surface, room: Room, pal: Palette, ox: int, oy: int) -> None:
    for wall in room.walls:
        if not wall.broken:
            pic = cached(("wall", room.id, wall.index, pal.solid), lambda: _wall_picture(wall, pal))
            view.blit(pic, (wall.rect.x - ox, wall.rect.y - oy))


def draw_gates(view: pygame.Surface, room: Room, ox: int, oy: int) -> None:
    """The arena gate: iron bars, only while it is shut."""
    if not room.gates_locked:
        return
    for c, r in room.gates:
        x, y = c * C.TILE - ox, r * C.TILE - oy
        pygame.draw.rect(view, C.COLOR_INK, (x + 2, y, C.TILE - 4, C.TILE))
        for bx in range(x + 6, x + C.TILE - 4, 8):
            pygame.draw.rect(view, C.COLOR_GATE, (bx, y, 4, C.TILE))
        pygame.draw.rect(view, C.COLOR_GATE, (x + 2, y + C.TILE // 2 - 2, C.TILE - 4, 4))
