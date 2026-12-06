"""The HUD: small and monochrome in the top-left corner.

Masks (partly broken ones show how much is left), the overhealth segment,
currency, cooldown icons (punch, then slam and block once found) and the Empowered timer.
"""
from __future__ import annotations

import math
from typing import TYPE_CHECKING

import pygame

import config as C
from core.timers import Countdown
from entities.states import State
from render.palettes import scale

if TYPE_CHECKING:
    from entities.player import Player

MASK_W, MASK_H, MASK_GAP = 14, 18, 6
ICON = 20
LEFT, TOP = 16, 14


class Hud:
    def __init__(self) -> None:
        self._font: pygame.font.Font | None = None
        self._small: pygame.font.Font | None = None

    def draw(self, surface: pygame.Surface, player: Player, currency: int) -> None:
        if self._font is None:
            self._font = pygame.font.Font(None, 26)
            self._small = pygame.font.Font(None, 16)
        health = player.health
        x = LEFT
        for i in range(C.PLAYER_MASKS):
            left = max(0.0, min(1.0, health.hp / C.MASK_HP - i))
            _draw_mask(surface, x, TOP, left)
            x += MASK_W + MASK_GAP
        if health.overhealth > 0:
            # Overhealth: a separate bright segment; one mask width = one hit absorbed.
            width = round(health.overhealth / C.MASK_HP * (MASK_W + MASK_GAP))
            bar = pygame.Rect(x, TOP + 3, max(2, width), MASK_H - 6)
            pygame.draw.rect(surface, C.COLOR_OUTLINE, bar.inflate(4, 4), border_radius=4)
            pygame.draw.rect(surface, C.COLOR_OVERHEALTH, bar, border_radius=3)

        y = TOP + MASK_H + 8
        _draw_coin(surface, LEFT + 6, y + 9)
        surface.blit(self._font.render(str(currency), True, C.COLOR_HUD), (LEFT + 18, y))

        y += 26
        icons = [(_glyph_punch, player.punch_cd, C.PUNCH_COOLDOWN, "punch"),
                 (_glyph_slam, player.slam_cd, C.SLAM_COOLDOWN, "slam"),
                 (_glyph_block, player.block_cd, C.BLOCK_COOLDOWN, "block")]
        icons = [icon for icon in icons if icon[3] in player.abilities]
        for i, (glyph, timer, total, name) in enumerate(icons):
            _draw_cooldown_icon(surface, LEFT + i * (ICON + 6), y, glyph, timer, total)
            if name == "block" and player.state is State.BLOCK:   # time left in the block
                frac = player.block_timer.left / C.BLOCK_MAX_TIME
                pygame.draw.rect(surface, C.COLOR_SHIELD, (LEFT + i * (ICON + 6), y + ICON + 2, round(ICON * frac), 2))

        _draw_meteor_meter(surface, LEFT + len(icons) * (ICON + 6), y, player)
        if player.empowered.active:
            self._draw_empowered(surface, player.empowered, y + ICON + 8)

    def _draw_empowered(self, surface: pygame.Surface, timer: Countdown, y: int) -> None:
        """Blue-violet bar that empties over EMPOWER_TIME and blinks in its last second."""
        if timer.left < C.EMPOWER_FLICKER_TIME and int(timer.left * 14) % 2:
            return
        width = 3 * ICON + 12
        frac = timer.left / C.EMPOWER_TIME
        bar = pygame.Rect(LEFT, y, width, 6)
        pygame.draw.rect(surface, C.COLOR_OUTLINE, bar.inflate(4, 4), border_radius=3)
        pygame.draw.rect(surface, C.COLOR_EMPOWER, (bar.x, bar.y, round(width * frac), bar.h), border_radius=2)
        label = self._small.render("EMPOWERED", True, C.COLOR_EMPOWER_HOT)
        surface.blit(label, (LEFT + width + 8, y - 3))


def _draw_meteor_meter(surface: pygame.Surface, x: int, y: int, player: Player) -> None:
    """Meteor Strike: a ring that fills with damage dealt; full = a glowing orange disc (press Q)."""
    frac = player.meteor_meter / C.METEOR_METER_MAX
    center = (x + ICON // 2, y + ICON // 2)
    r = ICON // 2
    pygame.draw.circle(surface, C.COLOR_OUTLINE, center, r + 2)
    if frac >= 1.0:
        pulse = 0.75 + 0.25 * math.sin(player.time * 6)
        pygame.draw.circle(surface, scale(C.COLOR_METEOR, pulse), center, r)
        pygame.draw.circle(surface, C.COLOR_METEOR_HOT, center, r // 2)
        return
    pygame.draw.circle(surface, C.COLOR_HUD_EMPTY, center, r, 2)
    if frac > 0:
        box = pygame.Rect(0, 0, 2 * r, 2 * r)
        box.center = center
        pygame.draw.arc(surface, C.COLOR_METEOR, box, math.pi / 2, math.pi / 2 + 2 * math.pi * frac, 3)


def _draw_mask(surface: pygame.Surface, x: int, y: int, left: float) -> None:
    """A rounded mask with two eye holes. A partly broken mask is filled from the bottom
    up to how much of it is left; an empty one is just an outline."""
    rect = pygame.Rect(x, y, MASK_W, MASK_H)
    if left <= 0:
        pygame.draw.rect(surface, C.COLOR_HUD_EMPTY, rect, 2, border_radius=6)
        return
    pygame.draw.rect(surface, C.COLOR_OUTLINE, rect.inflate(4, 4), border_radius=7)
    pygame.draw.rect(surface, C.COLOR_HUD_EMPTY, rect, border_radius=6)
    filled = round(MASK_H * left)
    clip = surface.get_clip()
    surface.set_clip(pygame.Rect(x, y + MASK_H - filled, MASK_W, filled))
    pygame.draw.rect(surface, C.COLOR_HUD, rect, border_radius=6)
    surface.set_clip(clip)
    for dx in (4, MASK_W - 5):
        pygame.draw.ellipse(surface, C.COLOR_OUTLINE, (x + dx - 2, y + 6, 4, 6))


def _draw_cooldown_icon(surface: pygame.Surface, x: int, y: int, glyph, timer: Countdown, total: float) -> None:
    """Bright when ready; while cooling down it is dim and a ring fills back up around it."""
    rect = pygame.Rect(x, y, ICON, ICON)
    ready = not timer.active
    pygame.draw.rect(surface, C.COLOR_OUTLINE, rect.inflate(4, 4), border_radius=5)
    pygame.draw.rect(surface, C.COLOR_HUD_EMPTY, rect, border_radius=4)
    glyph(surface, rect, C.COLOR_HUD if ready else C.COLOR_HUD_DIM)
    if not ready:
        done = 1.0 - timer.left / total
        pygame.draw.arc(surface, C.COLOR_HUD, rect.inflate(4, 4),
                        math.pi / 2 - done * 2 * math.pi, math.pi / 2, 2)


def _glyph_punch(surface: pygame.Surface, r: pygame.Rect, color) -> None:
    fist = pygame.Rect(0, 0, 10, 9)
    fist.center = (r.centerx + 2, r.centery)
    pygame.draw.rect(surface, color, fist, border_radius=3)
    pygame.draw.line(surface, color, (r.x + 3, r.centery), (fist.left, r.centery), 2)


def _glyph_slam(surface: pygame.Surface, r: pygame.Rect, color) -> None:
    cx = r.centerx
    pygame.draw.polygon(surface, color, [(cx - 5, r.y + 6), (cx + 5, r.y + 6), (cx, r.y + 13)])
    pygame.draw.line(surface, color, (r.x + 4, r.bottom - 5), (r.right - 5, r.bottom - 5), 2)


def _glyph_block(surface: pygame.Surface, r: pygame.Rect, color) -> None:
    cx = r.centerx
    pygame.draw.polygon(surface, color, [(cx - 6, r.y + 4), (cx + 6, r.y + 4), (cx + 6, r.y + 10),
                                         (cx, r.bottom - 4), (cx - 6, r.y + 10)])


def _draw_coin(surface: pygame.Surface, cx: int, cy: int) -> None:
    s = 6
    diamond = [(cx, cy - s), (cx + s, cy), (cx, cy + s), (cx - s, cy)]
    pygame.draw.polygon(surface, C.COLOR_PICKUP, diamond)
    pygame.draw.polygon(surface, C.COLOR_OUTLINE, diamond, 1)


# --- aim indicator -----------------------------------------------------------------------
def draw_aim(surface: pygame.Surface, player: Player, room, mouse_view: tuple[float, float],
             ox: int, oy: int) -> None:
    """Show where you're aiming.

    - dotted slam preview: the arc the slam would follow right now (dim on cooldown)
    - dotted line from the chest towards the pointer, ending where pellet damage first drops off
    - crosshair at the pointer with one pip per cannon shot left
    """
    ready = not player.slam_cd.active
    slam_color = C.COLOR_TECH_SLAM_CANCEL if ready else C.COLOR_AIM_DIM
    path = player.predict_slam_path(room) if "slam" in player.abilities else []
    for i in range(0, len(path), C.SLAM_PREVIEW_EVERY):
        x, y = path[i]
        pygame.draw.circle(surface, slam_color, (x - ox, y - oy), 2 if ready else 1)
    if ready and len(path) > 1:
        x, y = path[-1]
        pygame.draw.circle(surface, slam_color, (x - ox, y - oy), 6, 1)      # landing spot

    sx, sy = player.aim_origin
    angle = player.aim_angle()
    dx, dy = math.cos(angle), math.sin(angle)
    dist = C.AIM_LINE_START
    while dist <= C.CANNON_FALLOFF_1:
        k = 1.0 - 0.6 * dist / C.CANNON_FALLOFF_1                               # fades with distance
        pygame.draw.circle(surface, scale(C.COLOR_AIM, k),
                           (sx + dx * dist - ox, sy + dy * dist - oy), 2)
        dist += C.AIM_DOT_SPACING
    end = (sx + dx * C.CANNON_FALLOFF_1 - ox, sy + dy * C.CANNON_FALLOFF_1 - oy)
    pygame.draw.line(surface, C.COLOR_AIM, (end[0] - dy * 6, end[1] + dx * 6),
                     (end[0] + dy * 6, end[1] - dx * 6), 2)                 # range tick

    mx, my = mouse_view
    r = C.CROSSHAIR_RADIUS
    pygame.draw.circle(surface, C.COLOR_OUTLINE, (mx, my), r + 1, 3)
    pygame.draw.circle(surface, C.COLOR_AIM, (mx, my), r, 1)
    for tx, ty in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        pygame.draw.line(surface, C.COLOR_AIM, (mx + tx * (r + 2), my + ty * (r + 2)),
                         (mx + tx * (r + 6), my + ty * (r + 6)), 2)
    for i in range(C.CANNON_SHOTS):
        color = C.COLOR_AIM if i < player.cannon_shots else C.COLOR_AIM_DIM
        pygame.draw.circle(surface, color, (mx - 6 + i * 4, my + r + 9), 1.5)
