"""The four depth bands of a room, each pre-rendered once into one picture (or a few pieces).

    far background  depth 0.3   faint shapes dissolving into the fog
    background      depth 0.6   paler, low contrast, fogged in the area colour
    play layer      depth 1.0   crisp tiles with ink edges (render/tiles.py) + lamp props
    foreground      depth 1.3   near-black blurred silhouettes framing the screen

Parallax: a band at depth d is drawn at -camera * d, so far things slide slowly and
near things fast. That difference is what makes a flat 2D scene look deep.

Decoration rules (so it never looks like a platform): background shapes are
vertical, curved or bumpy, low contrast and never get the play layer's pale rim.
"""
from __future__ import annotations

import math
import random
import zlib
from dataclasses import dataclass

import pygame

import config as C
from render.lighting import band_size, cheap_blur
from render.palettes import Palette, mix
from render.tiles import KEY, render_play_layer


@dataclass
class Piece:
    """A separate picture in a band (used for the sparse foreground)."""
    surface: pygame.Surface
    x: float
    y: float


@dataclass
class Lamp:
    x: float        # lantern centre, world coordinates
    y: float
    seed: float     # so lamps don't flicker in sync


class RoomLayers:
    def __init__(self, room, pal: Palette) -> None:
        self.seed = C.BG_SEED + zlib.crc32(room.id.encode())    # every room looks a little different
        rng = random.Random(self.seed)
        w, h = room.pixel_w, room.pixel_h
        self.far = _far_band(pal, w, h, rng)
        self.bg = _bg_band(pal, w, h, rng)
        self.play = render_play_layer(room, pal, self.seed)
        self.lamps = _place_lamps(self.play, room, pal, rng)
        self.fg = _fg_pieces(pal, w, h, rng)

    def draw_back(self, view: pygame.Surface, ox: int, oy: int) -> None:
        view.blit(self.far, (-round(ox * C.DEPTH_FAR), -round(oy * C.DEPTH_FAR)))
        view.blit(self.bg, (-round(ox * C.DEPTH_BG), -round(oy * C.DEPTH_BG)))

    def draw_play(self, view: pygame.Surface, ox: int, oy: int) -> None:
        view.blit(self.play, (-ox, -oy))

    def draw_front(self, view: pygame.Surface, ox: int, oy: int) -> None:
        fx, fy = ox * C.DEPTH_FG, oy * C.DEPTH_FG
        vw, vh = view.get_size()
        for piece in self.fg:
            x, y = piece.x - fx, piece.y - fy
            w, h = piece.surface.get_size()
            if x < vw and x + w > 0 and y < vh and y + h > 0:
                view.blit(piece.surface, (x, y))


def _view_top(depth: float, room_h: int, rng: random.Random) -> float:
    """A band y where the top of the screen can be (somewhere between the room's top and
    bottom view), so hanging decoration is spread over tall rooms too."""
    return rng.uniform(0, max(0, room_h - C.VIEW_H)) * depth


# --- far background --------------------------------------------------------------------
def _far_band(pal: Palette, room_w: int, room_h: int, rng: random.Random) -> pygame.Surface:
    w, h = band_size(C.DEPTH_FAR, room_w, room_h)
    surf = pygame.Surface((w, h)).convert()
    top, bottom = mix(pal.deep, pal.fog, 0.5), mix(pal.fog, pal.rim, 0.35)   # lighter lower down
    for y in range(h):
        pygame.draw.line(surf, mix(top, bottom, min(1.0, y / (h * 0.8))), (0, y), (w, y))
    shape = mix(pal.deep, pal.fog, C.FAR_FOG_MIX)
    x = rng.uniform(-40, 60)
    while x < w:
        kind = rng.random()
        if kind < 0.5:                      # a huge column with a domed top
            cw = rng.randint(40, 90)
            ctop = rng.uniform(h * 0.05, h * 0.45)
            pygame.draw.rect(surf, shape, (x, ctop, cw, h - ctop))
            pygame.draw.ellipse(surf, shape, (x - 6, ctop - cw * 0.4, cw + 12, cw * 0.8))
        elif kind < 0.8:                    # an arch
            aw = rng.randint(140, 240)
            ay = rng.uniform(h * 0.15, h * 0.5)
            pygame.draw.arc(surf, shape, (x, ay, aw, aw * 1.2), 0, math.pi, rng.randint(10, 18))
            pygame.draw.rect(surf, shape, (x, ay + aw * 0.6, 14, h))
            pygame.draw.rect(surf, shape, (x + aw - 14, ay + aw * 0.6, 14, h))
        else:                               # stalactites hanging from the top
            for _ in range(rng.randint(3, 6)):
                sx, sw = x + rng.uniform(0, 120), rng.uniform(10, 26)
                pygame.draw.polygon(surf, shape, [(sx, 0), (sx + sw, 0), (sx + sw / 2, rng.uniform(60, 160))])
        x += rng.randint(*C.FAR_SPACING)
    return cheap_blur(surf, 3).convert()


# --- background --------------------------------------------------------------------------
def _bg_band(pal: Palette, room_w: int, room_h: int, rng: random.Random) -> pygame.Surface:
    w, h = band_size(C.DEPTH_BG, room_w, room_h)
    surf = pygame.Surface((w, h)).convert()
    surf.fill(KEY)
    surf.set_colorkey(KEY)
    body = mix(pal.deep, pal.fog, C.BG_FOG_MIX)
    detail = mix(pal.mid, pal.fog, 0.55)        # a little lighter: low-contrast ornament
    x = rng.uniform(0, 80)
    while x < w:
        kind = rng.random()
        if kind < 0.45:
            _bg_pillar(surf, x, h, body, detail, rng)
        elif kind < 0.75:
            _bg_chain(surf, x, _view_top(C.DEPTH_BG, room_h, rng), body, rng)
        else:
            _bg_mound(surf, x, h, body, rng)
        x += rng.randint(*C.BG_SPACING)
    return surf


def _bg_pillar(surf: pygame.Surface, x: float, h: int, body, detail, rng: random.Random) -> None:
    """A tall ornamented column that runs off the top of the band (no flat top to stand on)."""
    pw = rng.randint(26, 54)
    pygame.draw.rect(surf, body, (x, 0, pw, h))
    y = rng.uniform(40, 160)
    while y < h:
        bulb = pygame.Rect(0, 0, pw + rng.randint(10, 22), rng.randint(14, 26))
        bulb.center = (round(x + pw / 2), round(y))
        pygame.draw.ellipse(surf, body, bulb)
        y += rng.uniform(90, 200)
    pygame.draw.line(surf, detail, (x + pw * 0.3, 0), (x + pw * 0.3, h), 2)


def _bg_chain(surf: pygame.Surface, x: float, top: float, body, rng: random.Random) -> None:
    """A chain hanging from above the view with an unlit cage at the end."""
    end = top + rng.uniform(60, 220)
    y = 0.0
    while y < end:
        pygame.draw.ellipse(surf, body, (x - 3, y, 7, 11), 2)
        y += 9
    cage = pygame.Rect(0, 0, 18, 26)
    cage.midtop = (round(x), round(end))
    pygame.draw.ellipse(surf, body, cage)
    pygame.draw.polygon(surf, body, [(cage.centerx - 4, cage.bottom - 2), (cage.centerx + 4, cage.bottom - 2),
                                     (cage.centerx, cage.bottom + 10)])


def _bg_mound(surf: pygame.Surface, x: float, h: int, body, rng: random.Random) -> None:
    """Bumpy rubble at the bottom: round tops only, so it can't be mistaken for a ledge."""
    width = rng.randint(120, 240)
    base = h - rng.uniform(0, 40)
    for _ in range(rng.randint(5, 9)):
        r = rng.randint(18, 42)
        pygame.draw.circle(surf, body, (x + rng.uniform(0, width), base - rng.uniform(0, r)), r)
    pygame.draw.rect(surf, body, (x, base - 10, width, h - base + 10))


# --- play-layer props ---------------------------------------------------------------------
def _place_lamps(play: pygame.Surface, room, pal: Palette, rng: random.Random) -> list[Lamp]:
    """Lamp posts on long flat floors with headroom; drawn straight into the play picture."""
    lamps = []
    next_col = rng.randint(*C.LAMP_SPACING) // 2
    for c in range(1, room.cols - 1):
        if c < next_col:
            continue
        for r in range(4, room.rows):
            if room.is_solid(c, r) and _flat_floor(room, c, r):
                lamps.append(_draw_lamp(play, pal, c, r, rng))
                next_col = c + rng.randint(*C.LAMP_SPACING)
                break
    return lamps


def _flat_floor(room, c: int, r: int) -> bool:
    for dc in (-1, 0, 1):
        if not room.is_solid(c + dc, r) or room.char_at(c + dc, r - 1) != ".":
            return False
    return all(room.char_at(c, r - k) == "." for k in range(1, 5))


def _draw_lamp(play: pygame.Surface, pal: Palette, c: int, r: int, rng: random.Random) -> Lamp:
    """A thin post with a hook and a hanging lantern (the lantern core is white-hot)."""
    side = rng.choice((-1, 1))
    x, base = c * C.TILE + C.TILE // 2, r * C.TILE
    top = base - C.LAMP_HEIGHT - 14
    pygame.draw.rect(play, C.COLOR_INK, (x - 3, top, 6, base - top))
    pygame.draw.rect(play, pal.deep, (x - 1, top + 2, 2, base - top - 2))
    pygame.draw.ellipse(play, C.COLOR_INK, (x - 7, base - 8, 14, 10))       # foot
    hook = pygame.Rect(0, 0, 24, 18)
    hook.bottomleft = (x - 2, top + 10) if side > 0 else (x - 22, top + 10)
    pygame.draw.arc(play, C.COLOR_INK, hook, 0 if side > 0 else math.pi / 2,
                    math.pi / 2 if side > 0 else math.pi, 4)
    lx, ly = x + side * 16, top + 22
    pygame.draw.line(play, C.COLOR_INK, (lx, top + 2), (lx, ly - 7), 2)
    pygame.draw.ellipse(play, C.COLOR_INK, (lx - 8, ly - 9, 16, 19))
    pygame.draw.ellipse(play, C.COLOR_LAMP, (lx - 5, ly - 6, 10, 13))
    return Lamp(lx, ly, rng.uniform(0, 10))


# --- foreground -----------------------------------------------------------------------------
def _fg_pieces(pal: Palette, room_w: int, room_h: int, rng: random.Random) -> list[Piece]:
    w, h = band_size(C.DEPTH_FG, room_w, room_h)
    color = mix(pal.solid, C.COLOR_INK, 0.6)
    pieces = []
    x = rng.uniform(0, 200)
    while x < w:
        surf = _fg_clump(color, rng)
        pieces.append(Piece(surf, x, h - surf.get_height() + 30))
        x += rng.randint(*C.FG_SPACING)
    x = rng.uniform(300, 900)
    while x < w:
        surf = _fg_vine(color, rng)
        pieces.append(Piece(surf, x, _view_top(C.DEPTH_FG, room_h, rng) - 110))
        x += rng.randint(*C.FG_TALL_EVERY)
    return pieces


def _fg_clump(color, rng: random.Random) -> pygame.Surface:
    """Grass blades and round rocks rising from the bottom edge, blurred."""
    cw, ch = rng.randint(160, 280), rng.randint(110, 170)
    pad = 16
    surf = pygame.Surface((cw + 2 * pad, ch + 2 * pad), pygame.SRCALPHA)
    base = ch + pad
    for _ in range(rng.randint(3, 5)):
        r = rng.randint(16, 34)
        pygame.draw.circle(surf, color, (pad + rng.uniform(r, cw - r), base - r * 0.4), r)
    for _ in range(rng.randint(9, 16)):
        bx = pad + rng.uniform(0, cw)
        tall = rng.uniform(ch * 0.4, ch)
        lean = rng.uniform(-30, 30)
        bw = rng.uniform(5, 11)
        pygame.draw.polygon(surf, color, [(bx - bw, base), (bx + bw, base), (bx + lean, base - tall)])
    return cheap_blur(surf, C.FG_BLUR).convert_alpha()


def _fg_vine(color, rng: random.Random) -> pygame.Surface:
    """A hanging vine with leaves, coming down from above the screen, blurred."""
    length = rng.randint(150, 250)
    pad = 30
    surf = pygame.Surface((90 + 2 * pad, length + 2 * pad), pygame.SRCALPHA)
    cx = 45 + pad
    phase = rng.uniform(0, 6)
    points = [(cx + math.sin(phase + y / 50) * 14, y + pad) for y in range(-pad, length, 6)]
    pygame.draw.lines(surf, color, False, points, 9)
    for i in range(3, len(points), 4):
        px, py = points[i]
        side = 1 if i % 8 < 4 else -1
        leaf = pygame.Rect(0, 0, 26, 12)
        leaf.midleft = (px, py) if side > 0 else (px - 26, py)
        pygame.draw.ellipse(surf, color, leaf)
    pygame.draw.circle(surf, color, points[-1], 9)
    return cheap_blur(surf, C.FG_BLUR).convert_alpha()
