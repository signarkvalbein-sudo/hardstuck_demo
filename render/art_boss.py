"""The Bellwarden in the ink style, plus its telegraphs (danger zones, floor glow, waves).

One builder draws every pose from a few numbers (crouch, lean, where the bell is), so the
poses stay consistent. Sprites are cached per pose, facing and flash.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass

import pygame

import config as C
from entities.boss import Bellwarden
from render.ink import Canvas, cached, silhouette
from render.lighting import Glow
from render.palettes import scale

CANVAS, FEET = (300, 210), (130, 200)
CLOAK, ARMOR, BELL, FACE = C.COLOR_BOSS_CLOAK, C.COLOR_BOSS_ARMOR, C.COLOR_BOSS_BELL, C.COLOR_ENEMY_FACE


@dataclass(frozen=True)
class BossPose:
    crouch: float = 0.0             # body lowered by this much
    lean: float = 0.0               # upper body shifted forward
    bell: tuple[float, float] = (62.0, -22.0)   # bell centre, relative to the feet
    head: float = 0.0               # head lowered (+) or raised (-)
    stride: float = 0.0


POSES = {
    "idle0": BossPose(), "idle1": BossPose(crouch=2),
    "walk0": BossPose(lean=4, bell=(58, -26), stride=8), "walk1": BossPose(lean=4, bell=(56, -20), stride=-8),
    "raise": BossPose(crouch=-4, lean=-6, bell=(8, -178), head=-4),
    "smash": BossPose(crouch=12, lean=16, bell=(112, -20), head=4),
    "plant": BossPose(crouch=14, lean=6, bell=(40, -18), head=6),
    "crouch": BossPose(crouch=20, lean=16, bell=(-62, -44), head=4, stride=10),
    "charge": BossPose(crouch=12, lean=24, bell=(-74, -56), stride=14),
    "stagger": BossPose(crouch=18, lean=-10, bell=(72, -12), head=14),
    "roar": BossPose(crouch=-6, lean=-12, bell=(-44, -150), head=-10),
}


def _pt(x: float, y: float) -> tuple[float, float]:
    return FEET[0] + x, FEET[1] + y


def _build(name: str, hot: bool) -> pygame.Surface:
    p = POSES[name]
    cv = Canvas(*CANVAS)
    c, ln = p.crouch, p.lean
    hip = (ln * 0.3, -46 + c)
    for side in (-1, 1):                                            # legs
        cv.limb(CLOAK, [_pt(hip[0] + side * 12, hip[1]), _pt(side * 18 + p.stride * side, 0)], 9, ink=2)
    sh_y = -118 + c
    grip = (p.bell[0] * 0.55 + ln * 0.4, (p.bell[1] + sh_y) * 0.55)
    cv.limb(ARMOR, [_pt(ln - 30, sh_y + 6), _pt(ln - 44, sh_y + 46)], 8, ink=2)   # back arm
    cloak = [(ln - 40, sh_y), (ln + 40, sh_y), (54 + ln * 0.2, -34 + c * 0.5), (34, -26 + c * 0.4),
             (18, -36 + c * 0.4), (0, -24 + c * 0.4), (-18, -36 + c * 0.4), (-34, -26 + c * 0.4),
             (-54 + ln * 0.2, -34 + c * 0.5)]
    cv.poly(CLOAK, [_pt(*q) for q in cloak], ink=2)
    for side in (-1, 1):                                            # pauldrons
        cv.ellipse(ARMOR, (*_pt(ln + side * 32 - 18, sh_y - 14), 36, 26), ink=2)
    hy = sh_y - 18 + p.head
    cv.ellipse(ARMOR, (*_pt(ln - 22, hy - 40), 48, 50), ink=2)       # bell-shaped helm
    cv.poly(ARMOR, [_pt(ln - 26, hy + 2), _pt(ln + 30, hy + 2), _pt(ln + 22, hy - 16), _pt(ln - 18, hy - 16)], ink=2)
    cv.ellipse(FACE, (*_pt(ln - 4, hy - 30), 26, 30), ink=1.5)       # pale face plate
    eye = C.COLOR_DANGER_HOT if hot else C.COLOR_DANGER
    cv.rect(eye, (*_pt(ln + 2, hy - 20), 14, 4), 2, ink=0.8)         # eye slit
    bx, by = p.bell
    cv.limb(C.COLOR_INK, [_pt(*grip), _pt(bx, by - 26)], 5, ink=0)   # pole
    cv.limb(ARMOR, [_pt(ln + 28, sh_y + 6), _pt(*grip)], 9, ink=2)   # front arm
    cv.circle(ARMOR, _pt(*grip), 8, ink=1.5)
    cv.poly(BELL, [_pt(bx - 12, by - 28), _pt(bx + 12, by - 28), _pt(bx + 24, by + 12), _pt(bx - 24, by + 12)], ink=2)
    cv.rect(BELL, (*_pt(bx - 28, by + 8), 56, 8), 3, ink=2)
    cv.circle(scale(BELL, 0.6), _pt(bx, by + 18), 6, ink=1.5)
    return cv.finish()


def _pose_name(boss: Bellwarden) -> str:
    frame = int(boss.time * C.ANIM_FPS)
    m = boss.mode
    if m == "walk":
        return f"walk{frame // 2 % 2}"
    if m == "smash_windup":
        return "raise"
    if m == "smash" or (m == "recover" and boss.last_attack == "smash"):
        return "smash"
    if m == "recover" and boss.last_attack == "quake":
        return "plant"
    return {"quake_windup": "plant", "quake": "plant", "charge_windup": "crouch", "charge": "charge",
            "stagger": "stagger", "roar": "roar"}.get(m, f"idle{frame // 6 % 2}")


def prepare_boss_sprites() -> None:
    for name in POSES:
        for hot in (False, True):
            cached(("boss", name, hot), lambda: _build(name, hot))


def draw_boss(view: pygame.Surface, boss: Bellwarden, ox: int, oy: int) -> None:
    if boss.dead:
        return
    _draw_telegraphs(view, boss, ox, oy)
    hot = boss.mode.endswith("windup") and int(boss.time * 14) % 2 == 1
    name = _pose_name(boss)
    sprite = cached(("boss", name, hot), lambda: _build(name, hot))
    if boss.facing < 0:
        sprite = cached(("boss_flip", name, hot), lambda: pygame.transform.flip(sprite, True, False))
    if boss.flash.active:
        sprite = cached(("boss_white", name, hot, boss.facing), lambda: silhouette(sprite, C.COLOR_WHITE))
    fx = FEET[0] if boss.facing > 0 else CANVAS[0] - FEET[0]
    view.blit(sprite, (boss.body.cx - fx - ox, boss.body.feet - FEET[1] - oy))
    if boss.mode == "stagger" or boss.state.name == "STUNNED":
        top = boss.body.y - oy - 24
        for i in range(4):
            a = boss.time * 7 + i * 1.6
            pygame.draw.circle(view, C.COLOR_STUN, (boss.body.cx - ox + math.cos(a) * 26, top + math.sin(a) * 6), 3)


def _draw_telegraphs(view: pygame.Surface, boss: Bellwarden, ox: int, oy: int) -> None:
    blink = int(boss.time * 12) % 2
    color = C.COLOR_DANGER_HOT if blink else C.COLOR_DANGER
    floor = boss.floor_y - oy
    if boss.mode == "smash_windup":
        zone = boss.smash_zone().move(-ox, -oy)
        pygame.draw.rect(view, color, (zone.x, floor - 6, zone.w, 6), 2)
        pygame.draw.rect(view, scale(C.COLOR_DANGER, 0.5), zone, 1)
    elif boss.mode == "quake_windup":
        k = boss.windup_frac
        left, right = boss.left - ox, boss.right - ox
        pygame.draw.line(view, scale(color, 0.4 + 0.6 * k), (left, floor - 2), (right, floor - 2), 3)
    elif boss.mode == "quake":
        rng = random.Random(int(boss.time * 30))
        x = boss.left - ox
        while x < boss.right - ox:
            h = rng.uniform(16, C.BOSS_QUAKE_HEIGHT + 8)
            pygame.draw.polygon(view, C.COLOR_DANGER, [(x, floor), (x + 9, floor - h), (x + 18, floor)])
            pygame.draw.polygon(view, C.COLOR_DANGER_HOT, [(x + 5, floor), (x + 9, floor - h * 0.6), (x + 13, floor)])
            x += 22
    elif boss.mode == "charge_windup":
        x0 = boss.body.cx - ox
        end = (boss.right if boss.facing > 0 else boss.left) - ox
        for x in range(round(x0), round(end), 28 * boss.facing):
            pygame.draw.line(view, color, (x, floor - 3), (x + 14 * boss.facing, floor - 3), 3)
    w, h = C.BOSS_WAVE_SIZE
    for wx, _, _ in boss.waves:
        x = wx - ox
        pygame.draw.polygon(view, C.COLOR_DANGER, [(x - w / 2, floor), (x - 4, floor - h), (x + 4, floor - h * 0.7),
                                                   (x + w / 2, floor)])


def boss_glows(boss: Bellwarden) -> list[Glow]:
    if boss.dead:
        return []
    b = boss.body
    glows = []
    if boss.mode.endswith("windup"):
        k = 0.4 + 0.5 * boss.windup_frac
        p = POSES[_pose_name(boss)]
        bx = b.cx + boss.facing * p.bell[0]
        glows.append(Glow(bx, b.feet + p.bell[1], 70, scale(C.COLOR_DANGER, round(k * 8) / 8)))
    if boss.mode == "quake":
        glows.append(Glow(b.cx, boss.floor_y, 120, scale(C.COLOR_DANGER, 0.6)))
    if boss.mode == "roar":
        glows.append(Glow(b.cx, b.y + 20, 90, scale(C.COLOR_DANGER_HOT, 0.5)))
    return glows
