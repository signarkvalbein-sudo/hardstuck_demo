"""Ink sprites for enemies, projectiles, pickups and wall cracks (toolkit in art.py).

Each enemy has a different outline so you can tell them apart even as dark
shapes: the walker is round, the flyer is winged, the heavy is big and spiky.
All have a pale face; orange is only used for danger (eyes, telegraphs, shots).
"""
from __future__ import annotations

import math
from typing import TYPE_CHECKING

import pygame

import config as C
from entities.enemies import EnemyState, Flyer, Heavy
from entities.boss import Bellwarden
from entities.ghost import Ghost
from render.art_boss import boss_glows, draw_boss
from render.ink import Canvas, cached, silhouette
from render.lighting import Glow
from render.palettes import Color, mix, scale

if TYPE_CHECKING:
    from combat.damage import Crack
    from entities.enemy_base import Enemy
    from entities.enemies import Pickup, Projectile

BODY, SHELL, FACE = C.COLOR_ENEMY_BODY, C.COLOR_ENEMY_SHELL, C.COLOR_ENEMY_FACE
DANGER_STATES = (EnemyState.TELEGRAPH, EnemyState.AIM, EnemyState.SMASH)


def _eyes_hot(enemy: Enemy) -> bool:
    """Eyes flash bright while the enemy telegraphs an attack."""
    return enemy.state in DANGER_STATES and int(enemy.time * 16) % 2 == 1


def _eye(hot: bool) -> Color:
    return C.COLOR_DANGER_HOT if hot else C.COLOR_DANGER


# --- walker: round ------------------------------------------------------------------------
WALKER_CANVAS, WALKER_FEET = (62, 52), (31, 48)


def _build_walker(frame: str, hot: bool) -> pygame.Surface:
    cv = Canvas(*WALKER_CANVAS)
    crouch = frame == "crouch"
    lean = 4 if frame == "charge" else 0
    step = 2 if frame == "walk1" else -2 if frame == "walk0" else 0
    for i, x in enumerate((20, 30, 40)):
        dx = step if i % 2 else -step
        cv.limb(C.COLOR_ENEMY_LEGS, [(x + lean, 40), (x + dx - lean, 47)], 3, ink=1)
    shell = (6, 20, 48, 26) if crouch else (9, 13, 42, 32)
    cv.ellipse(BODY, (shell[0] + lean, *shell[1:]))
    cv.ellipse(SHELL, (shell[0] + lean + 6, shell[1] + 4, shell[2] - 20, 7), ink=0)    # shell ridge
    face_y = 25 if crouch else 20
    cv.ellipse(FACE, (35 + lean * 1.5, face_y, 17, 18))
    for ex in (41, 47):
        cv.circle(_eye(hot), (ex + lean * 1.5, face_y + 8), 2.2, ink=0.8)
    return cv.finish()


def _walker_frame(enemy: Enemy) -> str:
    if enemy.state is EnemyState.TELEGRAPH:
        return "crouch"
    if enemy.state is EnemyState.CHARGE:
        return "charge"
    return f"walk{int(enemy.time * C.ANIM_FPS) % 2}"


# --- flyer: winged -----------------------------------------------------------------------------
FLYER_CANVAS, FLYER_CENTER = (78, 56), (39, 30)


def _build_flyer(frame: int, hot: bool) -> pygame.Surface:
    cv = Canvas(*FLYER_CANVAS)
    tip_y = (2, 12, 26)[frame]
    for back in (True, False):                                  # back wing, then front wing
        off = -6 if back else 0
        cv.poly(mix(SHELL, BODY, 0.4) if back else SHELL,
                [(36 + off, 24), (12 + off, tip_y), (6 + off, tip_y + 8), (26 + off, 32)])
    cv.poly(BODY, [(20, 30), (8, 34), (22, 36)])                # stinger
    cv.ellipse(BODY, (20, 18, 32, 24))
    cv.circle(FACE, (50, 30), 9)
    cv.circle(_eye(hot), (52, 30), 3.2, ink=0.8)
    return cv.finish()


# --- heavy: big and spiky ---------------------------------------------------------------------------
HEAVY_CANVAS, HEAVY_FEET = (124, 108), (62, 102)


def _build_heavy(arm: str, hot: bool) -> pygame.Surface:
    cv = Canvas(*HEAVY_CANVAS)
    for x in (44, 70):                                          # stubby legs
        cv.rect(C.COLOR_ENEMY_LEGS, (x, 88, 12, 13), 3)
    for i in range(6):                                          # spikes along the back
        a = math.pi * (0.55 + i * 0.09)
        bx, by = 62 + math.cos(a) * 30, 62 - math.sin(a) * 30
        tx, ty = 62 + math.cos(a) * 46, 62 - math.sin(a) * 46
        cv.poly(BODY, [(bx - 6, by), (tx, ty), (bx + 6, by + 3)])
    cv.ellipse(BODY, (30, 30, 64, 64))
    cv.ellipse(SHELL, (38, 36, 30, 10), ink=0)
    cv.ellipse(FACE, (64, 40, 28, 24))
    for ex in (73, 82):
        cv.circle(_eye(hot), (ex, 52), 2.8, ink=0.8)
    fist = {"rest": (92, 84), "raise0": (90, 44), "raise1": (84, 26), "raise2": (76, 12),
            "raise3": (70, 4), "smash": (110, 90)}[arm]
    cv.limb(BODY, [(80, 60), fist], 10)
    cv.circle(BODY, fist, 11)
    cv.circle(SHELL, (fist[0] + 2, fist[1] - 2), 4, ink=0)
    return cv.finish()


def _heavy_arm(enemy: Heavy) -> str:
    if enemy.state is EnemyState.TELEGRAPH:
        k = 1.0 - enemy.timer.left / C.HEAVY_WINDUP
        return f"raise{min(3, int(k * 4))}"
    if enemy.state in (EnemyState.SMASH, EnemyState.RECOVER):
        return "smash"
    return "rest"


# --- death ghost: a hooded shade with a pale mask -------------------------------------------
GHOST_CANVAS, GHOST_CENTER = (60, 66), (30, 30)


def _build_ghost(frame: int, hot: bool) -> pygame.Surface:
    cv = Canvas(*GHOST_CANVAS)
    sway = (-3, 0, 3)[frame]
    hem = [(10, 44), (16 + sway, 60), (22, 50), (30 + sway, 63), (38, 50), (44 + sway, 60), (50, 44)]
    cv.poly(C.COLOR_GHOST, [(30, 4), (48, 18), (52, 44), *reversed(hem), (8, 44), (12, 18)])
    cv.ellipse(FACE, (19, 16, 22, 24))
    eye = C.COLOR_GHOST_GLOW if not hot else C.COLOR_WHITE
    cv.ellipse(eye, (23, 25, 5, 8), ink=0.8)
    cv.ellipse(eye, (32, 25, 5, 8), ink=0.8)
    return cv.finish()


def prepare_enemy_sprites() -> None:
    """Build every enemy frame at startup (both eye colours), so no frame stalls later."""
    for hot in (False, True):
        for frame in ("walk0", "walk1", "crouch", "charge"):
            cached(("walker", frame, hot), lambda: _build_walker(frame, hot))
        for i in range(3):
            cached(("flyer", i, hot), lambda: _build_flyer(i, hot))
        for arm in ("rest", "raise0", "raise1", "raise2", "raise3", "smash"):
            cached(("heavy", arm, hot), lambda: _build_heavy(arm, hot))
        for i in range(3):
            cached(("ghost", i, hot), lambda: _build_ghost(i, hot))


# --- drawing -------------------------------------------------------------------------------------
def _sprite_and_anchor(enemy: Enemy) -> tuple[pygame.Surface, tuple[float, float], tuple[int, int]]:
    """(sprite facing right, where its anchor is in the world, anchor on the canvas)."""
    hot = _eyes_hot(enemy)
    b = enemy.body
    if isinstance(enemy, Flyer):
        frame = int(enemy.time * C.ANIM_FPS * 1.8) % 3
        return (cached(("flyer", frame, hot), lambda: _build_flyer(frame, hot)),
                (b.cx, b.y + b.h / 2), FLYER_CENTER)
    if isinstance(enemy, Ghost):
        frame = int(enemy.time * 4) % 3
        return (cached(("ghost", frame, hot), lambda: _build_ghost(frame, hot)),
                (b.cx, b.y + b.h / 2), GHOST_CENTER)
    if isinstance(enemy, Heavy):
        arm = _heavy_arm(enemy)
        return cached(("heavy", arm, hot), lambda: _build_heavy(arm, hot)), (b.cx, b.feet), HEAVY_FEET
    frame = _walker_frame(enemy)
    return cached(("walker", frame, hot), lambda: _build_walker(frame, hot)), (b.cx, b.feet), WALKER_FEET


def draw_enemy(surface: pygame.Surface, enemy: Enemy, ox: int, oy: int) -> None:
    if enemy.dead:
        return
    if isinstance(enemy, Bellwarden):
        draw_boss(surface, enemy, ox, oy)
        return
    if isinstance(enemy, Heavy) and enemy.state is EnemyState.TELEGRAPH:
        zone = enemy.danger_zone().move(-ox, -oy)
        blink = int(enemy.time * 12) % 2
        pygame.draw.rect(surface, C.COLOR_DANGER_HOT if blink else C.COLOR_DANGER, zone, 2)
    sprite, (ax, ay), (cx, cy) = _sprite_and_anchor(enemy)
    if enemy.facing < 0:
        sprite = cached(("flip", id(sprite)), lambda: pygame.transform.flip(sprite, True, False))
        cx = sprite.get_width() - cx
    if enemy.flash.active:
        sprite = cached(("white", id(sprite)), lambda: silhouette(sprite, C.COLOR_WHITE))
    surface.blit(sprite, (ax - cx - ox, ay - cy - oy))
    if enemy.slow.active:
        pygame.draw.ellipse(surface, C.COLOR_SLOW, enemy.hurtbox.move(-ox, -oy).inflate(10, 8), 1)
    if isinstance(enemy, Flyer) and enemy.state is EnemyState.AIM:
        k = 1.0 - enemy.timer.left / C.FLYER_AIM_TIME
        face = (round(ax + enemy.facing * 13 - ox), round(ay - oy))
        pygame.draw.circle(surface, C.COLOR_DANGER, face, round(4 + 8 * k), 2)
        tx, ty = enemy.aim_at                                    # type: ignore[attr-defined]
        pygame.draw.line(surface, scale(C.COLOR_DANGER, 0.35 + 0.4 * k), face, (tx - ox, ty - oy), 1)
    if enemy.state is EnemyState.STUNNED:
        top = enemy.body.y - oy - 8
        for i in range(3):
            a = enemy.time * 8 + i * 2.1
            pygame.draw.circle(surface, C.COLOR_STUN, (enemy.body.cx - ox + math.cos(a) * 12, top + math.sin(a) * 4), 2)


def enemy_glows(enemy: Enemy) -> list[Glow]:
    """Orange danger light: the heavy's raised fist and the flyer's eye while aiming."""
    if isinstance(enemy, Bellwarden):
        return boss_glows(enemy)
    b = enemy.body
    if isinstance(enemy, Heavy) and enemy.state is EnemyState.TELEGRAPH:
        k = 1.0 - enemy.timer.left / C.HEAVY_WINDUP
        return [Glow(b.cx + enemy.facing * 10, b.y - 20 - 10 * k, 20 + 4 * round(4 * k), scale(C.COLOR_DANGER, 0.6))]
    if isinstance(enemy, Flyer) and enemy.state is EnemyState.AIM:
        return [Glow(b.cx + enemy.facing * 13, b.y + b.h / 2, 26, scale(C.COLOR_DANGER, 0.5))]
    if isinstance(enemy, Ghost):
        k = 0.7 if enemy.state is EnemyState.TELEGRAPH else 0.35
        return [Glow(b.cx, b.y + b.h / 2, 44, scale(C.COLOR_GHOST_GLOW, k))]
    return []


def draw_projectile(surface: pygame.Surface, proj: Projectile, ox: int, oy: int) -> None:
    def build() -> pygame.Surface:
        r = C.PROJECTILE_RADIUS
        cv = Canvas(2 * r + 8, 2 * r + 8)
        cv.circle(C.COLOR_DANGER, (r + 4, r + 4), r)
        cv.circle(C.COLOR_DANGER_HOT, (r + 4, r + 4), r - 3, ink=0)
        return cv.finish(1.5)
    orb = cached(("orb",), build)
    surface.blit(orb, (proj.x - orb.get_width() / 2 - ox, proj.y - orb.get_height() / 2 - oy))


def projectile_glow(proj: Projectile) -> Glow:
    return Glow(proj.x, proj.y, 22, scale(C.COLOR_DANGER, 0.45))


def draw_pickup(surface: pygame.Surface, pickup: Pickup, ox: int, oy: int) -> None:
    def build() -> pygame.Surface:
        cv = Canvas(14, 14)
        cv.poly(C.COLOR_PICKUP, [(7, 1.5), (12.5, 7), (7, 12.5), (1.5, 7)], ink=1)
        cv.poly(C.COLOR_WHITE, [(7, 3.5), (9, 6), (7, 7)], ink=0)
        return cv.finish(1.5)
    shard = cached(("shard",), build)
    b = pickup.body
    surface.blit(shard, (b.cx - 7 - ox, b.y + b.h / 2 - 7 - oy))


def draw_crack(surface: pygame.Surface, crack: Crack, ox: int, oy: int) -> None:
    for line in crack.lines:
        pts = [(x - ox, y - oy) for x, y in line]
        pygame.draw.lines(surface, C.COLOR_INK, False, pts, 3)
        pygame.draw.lines(surface, C.COLOR_TILE_EDGE, False, [(x + 1, y + 1) for x, y in pts], 1)
