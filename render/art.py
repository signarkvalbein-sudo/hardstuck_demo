"""Drawing for the player and enemies (placeholder shapes until the Stage 5 art pass).

Only drawing lives here: it reads game objects and never changes them.
"""
from __future__ import annotations

import math
from typing import TYPE_CHECKING

import pygame

import config as C
from entities.enemies import EnemyState, Flyer
from entities.states import State

if TYPE_CHECKING:
    from combat.damage import Crack
    from entities.enemies import Enemy, Pickup, Projectile
    from entities.player import Player

Color = tuple[int, int, int]


def lerp_color(a: Color, b: Color, t: float) -> Color:
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))  # type: ignore[return-value]


def _outlined_rect(surface: pygame.Surface, rect: pygame.Rect, color: Color, radius: int) -> None:
    pygame.draw.rect(surface, C.COLOR_OUTLINE, rect.inflate(4, 4), border_radius=radius + 2)
    pygame.draw.rect(surface, color, rect, border_radius=radius)


def _gauntlet_rect(player: Player, torso: pygame.Rect, frac: float) -> pygame.Rect:
    """Where the big fist sits for each state (always on the facing side unless pulled back)."""
    f = player.facing
    glove = pygame.Rect(0, 0, 24, 22)
    state = player.state
    if state is State.PUNCH_FLIGHT:
        glove.center = (torso.centerx + f * (torso.w // 2 + 10), torso.y + 14)
    elif state is State.PUNCH_CHARGE:
        glove.center = (torso.centerx - f * (4 + 8 * frac), torso.y + 16)    # pulled back
    elif state is State.SLAM_RISE:
        glove.center = (torso.centerx + f * 6, torso.y - 14)                  # raised overhead
    elif state is State.SLAM_FALL:
        glove.center = (torso.centerx + f * 4, torso.bottom - 4)              # driving down
    elif state in (State.SLAM_LAND, State.SLIDE):
        glove.midbottom = (torso.centerx + f * (torso.w // 2 + 6), torso.bottom)  # on the floor
    else:
        glove.center = (torso.centerx + f * (torso.w // 2 - 2), torso.y + 16)
    return glove


def draw_player(surface: pygame.Surface, player: Player, ox: int, oy: int) -> None:
    for img in player.afterimages:
        k = max(0.0, img.life / img.max_life) * 0.55
        pygame.draw.rect(surface, lerp_color(C.COLOR_BG, img.color, k),
                         img.rect.move(-ox, -oy), border_radius=6)
    # Flicker while invulnerable after a hit.
    if player.health.invuln.active and int(player.health.invuln.left * 20) % 2:
        return

    if player.charge_flash.active:
        flash: Color | None = C.COLOR_WHITE
    elif player.flash.active:
        flash = player.flash_color
    else:
        flash = None
    fill = flash or C.COLOR_PLAYER
    body = player.pose_rect().move(-ox, -oy)
    f = player.facing
    torso = pygame.Rect(body.x, body.y + 12, body.w, max(8, body.h - 12))
    head = (body.centerx + f * 2, body.y + 8)

    # Back arm (the Hand Cannon arm, later): thin and plain.
    arm = pygame.Rect(0, 0, 8, min(22, torso.h))
    arm.midtop = (torso.centerx - f * (torso.w // 2), torso.y + 4)
    charging = player.state is State.PUNCH_CHARGE
    frac = min(player.charge / C.PUNCH_CHARGE_TIME, 1.0) if charging else 0.0
    glove = _gauntlet_rect(player, torso, frac)
    glove_color = flash or lerp_color(C.COLOR_GAUNTLET, C.COLOR_GAUNTLET_HOT, frac)

    _outlined_rect(surface, arm, C.COLOR_PLAYER_ARM, 3)
    _outlined_rect(surface, torso, fill, 6)
    pygame.draw.circle(surface, C.COLOR_OUTLINE, head, 9)
    pygame.draw.circle(surface, fill, head, 7)
    _outlined_rect(surface, glove, glove_color, 6)

    if charging:
        _draw_charge_ring(surface, player, ox, oy, frac)


def _draw_charge_ring(surface: pygame.Surface, player: Player, ox: int, oy: int, frac: float) -> None:
    cx, cy = player.center
    center = (round(cx - ox), round(cy - oy))
    r = C.CHARGE_RING_RADIUS
    if frac >= 1.0:
        pygame.draw.circle(surface, C.COLOR_WHITE, center, r, 3)
        if player.charge_flash.active:
            pygame.draw.circle(surface, C.COLOR_WHITE, center, r + 6, 5)
        return
    pygame.draw.circle(surface, lerp_color(C.COLOR_BG, C.COLOR_CHARGE_RING, 0.5), center, r, 2)
    box = pygame.Rect(center[0] - r, center[1] - r, 2 * r, 2 * r)
    color = lerp_color(C.COLOR_CHARGE_RING, C.COLOR_GAUNTLET_HOT, frac)
    # The ring fills clockwise from the top.
    pygame.draw.arc(surface, color, box, math.pi / 2 - frac * 2 * math.pi, math.pi / 2, 4)


# --- enemies ---------------------------------------------------------------------------
def _eye_color(enemy: Enemy) -> Color:
    """Orange = danger. Eyes flash bright while the enemy telegraphs an attack."""
    if enemy.state in (EnemyState.TELEGRAPH, EnemyState.AIM):
        return C.COLOR_DANGER_HOT if int(enemy.time * 16) % 2 else C.COLOR_DANGER
    return C.COLOR_DANGER


def draw_enemy(surface: pygame.Surface, enemy: Enemy, ox: int, oy: int) -> None:
    if enemy.dead:
        return
    if isinstance(enemy, Flyer):
        _draw_flyer(surface, enemy, ox, oy)
    else:
        _draw_walker(surface, enemy, ox, oy)
    if enemy.state is EnemyState.STUNNED:
        cx, top = enemy.body.cx - ox, enemy.body.y - oy - 8
        for i in range(3):
            a = enemy.time * 8 + i * 2.1
            pygame.draw.circle(surface, C.COLOR_STUN, (cx + math.cos(a) * 12, top + math.sin(a) * 4), 2)


def _draw_walker(surface: pygame.Surface, enemy: Enemy, ox: int, oy: int) -> None:
    """Round body, pale face on the facing side, two orange eyes. Crouches to telegraph."""
    b = enemy.body
    w, h = b.w, b.h
    if enemy.state is EnemyState.TELEGRAPH:
        w, h = w * 1.15, h * 0.8
    elif enemy.state is EnemyState.CHARGE:
        w, h = w * 1.1, h * 0.92
    rect = pygame.Rect(0, 0, round(w), round(h))
    rect.midbottom = (round(b.cx - ox), round(b.feet - oy))
    flash = enemy.flash.active
    body_color = C.COLOR_WHITE if flash else C.COLOR_ENEMY_BODY
    pygame.draw.ellipse(surface, C.COLOR_OUTLINE, rect.inflate(6, 6))
    pygame.draw.ellipse(surface, body_color, rect)
    if enemy.slow.active:
        pygame.draw.ellipse(surface, C.COLOR_SLOW, rect.inflate(6, 6), 2)
    f = enemy.facing
    face = pygame.Rect(0, 0, rect.w // 2, rect.h // 2)
    face.center = (rect.centerx + f * rect.w // 5, rect.centery - 2)
    pygame.draw.ellipse(surface, C.COLOR_WHITE if flash else C.COLOR_ENEMY_FACE, face)
    eye = _eye_color(enemy)
    for dx in (-4, 4):
        pygame.draw.circle(surface, eye, (face.centerx + dx + f * 2, face.centery), 2)


def _draw_flyer(surface: pygame.Surface, enemy: Enemy, ox: int, oy: int) -> None:
    """Winged oval with a pale face and one orange eye that charges up before a shot."""
    b = enemy.body
    cx, cy = round(b.cx - ox), round(b.y + b.h / 2 - oy)
    flap = math.sin(enemy.time * 18) * 8
    flash = enemy.flash.active
    body_color = C.COLOR_WHITE if flash else C.COLOR_ENEMY_BODY
    for side in (-1, 1):
        wing = [(cx + side * 6, cy - 2), (cx + side * 26, cy - 10 - flap), (cx + side * 18, cy + 6)]
        pygame.draw.polygon(surface, C.COLOR_OUTLINE, wing)
        pygame.draw.polygon(surface, body_color, [(x, y + 2) for x, y in wing[:2]] + [wing[2]])
    rect = pygame.Rect(0, 0, b.w - 8, b.h)
    rect.center = (cx, cy)
    pygame.draw.ellipse(surface, C.COLOR_OUTLINE, rect.inflate(6, 6))
    pygame.draw.ellipse(surface, body_color, rect)
    if enemy.slow.active:
        pygame.draw.ellipse(surface, C.COLOR_SLOW, rect.inflate(6, 6), 2)
    f = enemy.facing
    face = (cx + f * 5, cy)
    pygame.draw.circle(surface, C.COLOR_WHITE if flash else C.COLOR_ENEMY_FACE, face, 8)
    if enemy.state is EnemyState.AIM:
        k = 1.0 - enemy.timer.left / C.FLYER_AIM_TIME
        pygame.draw.circle(surface, C.COLOR_DANGER, face, round(4 + 8 * k), 2)
        ax, ay = enemy.aim_at                                    # type: ignore[attr-defined]
        pygame.draw.line(surface, lerp_color(C.COLOR_BG, C.COLOR_DANGER, 0.35 + 0.4 * k),
                         face, (ax - ox, ay - oy), 1)
    pygame.draw.circle(surface, _eye_color(enemy), face, 3)


def draw_projectile(surface: pygame.Surface, proj: Projectile, ox: int, oy: int) -> None:
    pos = (round(proj.x - ox), round(proj.y - oy))
    pygame.draw.circle(surface, lerp_color(C.COLOR_BG, C.COLOR_DANGER, 0.35), pos, C.PROJECTILE_RADIUS + 4)
    pygame.draw.circle(surface, C.COLOR_DANGER, pos, C.PROJECTILE_RADIUS)
    pygame.draw.circle(surface, C.COLOR_DANGER_HOT, pos, C.PROJECTILE_RADIUS - 3)


def draw_pickup(surface: pygame.Surface, pickup: Pickup, ox: int, oy: int) -> None:
    b = pickup.body
    cx, cy = b.cx - ox, b.y + b.h / 2 - oy
    s = C.PICKUP_SIZE / 2 + 1
    diamond = [(cx, cy - s), (cx + s, cy), (cx, cy + s), (cx - s, cy)]
    pygame.draw.polygon(surface, C.COLOR_OUTLINE, [(x + (1 if x > cx else -1 if x < cx else 0),
                                                    y + (1 if y > cy else -1 if y < cy else 0)) for x, y in diamond])
    pygame.draw.polygon(surface, C.COLOR_PICKUP, diamond)


def draw_crack(surface: pygame.Surface, crack: Crack, ox: int, oy: int) -> None:
    for line in crack.lines:
        pts = [(x - ox, y - oy) for x, y in line]
        pygame.draw.lines(surface, C.COLOR_CRACK, False, pts, 3)
        pygame.draw.lines(surface, C.COLOR_TILE_EDGE, False, [(x + 1, y + 1) for x, y in pts], 1)


# --- aim indicator -----------------------------------------------------------------------
def draw_aim(surface: pygame.Surface, player: Player, room, mouse_view: tuple[float, float],
             ox: int, oy: int) -> None:
    """Show where you're aiming.

    - dotted slam preview: the arc the slam would follow right now (dim on cooldown)
    - dotted line from the chest towards the pointer, ending at the cannon's range
    - crosshair at the pointer with one pip per cannon shot left
    """
    ready = not player.slam_cd.active
    slam_color = C.COLOR_TECH_SLAM_CANCEL if ready else C.COLOR_AIM_DIM
    path = player.predict_slam_path(room)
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
    while dist <= C.CANNON_RANGE:
        k = 1.0 - 0.6 * dist / C.CANNON_RANGE                               # fades with distance
        pygame.draw.circle(surface, lerp_color(C.COLOR_BG, C.COLOR_AIM, k),
                           (sx + dx * dist - ox, sy + dy * dist - oy), 2)
        dist += C.AIM_DOT_SPACING
    end = (sx + dx * C.CANNON_RANGE - ox, sy + dy * C.CANNON_RANGE - oy)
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
