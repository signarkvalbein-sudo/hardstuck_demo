"""The player's ink sprites: poses, the gauntlet, and drawing them each frame.

The sprite toolkit (Canvas, outlines, cache) is in render/ink.py; enemies are in
art_enemies.py. Only drawing lives here: it reads game objects and never changes them.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING

import pygame

import config as C
from entities.states import State
from render.lighting import Glow
from render.ink import Canvas, cached, lerp_color, silhouette
from render.palettes import Color, scale

if TYPE_CHECKING:
    from entities.player import Player

# --- player poses ---------------------------------------------------------------------------
# Coordinates are px relative to the middle of the feet, facing right (+x = forward, -y = up).
W, H = 64, 84               # sprite canvas
FX, FY = W // 2, H - 6      # where the feet go on the canvas


@dataclass(frozen=True)
class Pose:
    front_foot: tuple[float, float] = (5, 0)
    back_foot: tuple[float, float] = (-5, 0)
    crouch: float = 0           # hips drop this much
    lean: float = 0             # shoulders shift forward (negative = lean back)
    fist: tuple[float, float] = (11, -27)
    fist_dir: str = "fwd"       # fwd | up | down
    hand: tuple[float, float] = (-9, -24)   # back hand (Hand Cannon)
    tilt: float = 0             # head shift


def _run(i: int) -> Pose:
    feet = [((9, 0), (-7, -3)), ((3, -4), (-2, 0)), ((-7, -3), (9, 0)), ((-2, 0), (3, -4))][i]
    return Pose(feet[0], feet[1], lean=3, fist=(19, -24 + (i % 2)), fist_dir="down", hand=(-10, -23 + (i % 2)))


POSES: dict[str, Pose] = {
    # Resting: the gauntlet hangs at the front side, fist down (knuckles near the knee).
    "idle0": Pose(fist=(18, -24), fist_dir="down"),
    "idle1": Pose(crouch=1, fist=(18, -23), fist_dir="down"),
    **{f"run{i}": _run(i) for i in range(4)},
    "rise": Pose((5, -7), (-5, -3), lean=1, fist=(18, -28), fist_dir="down", hand=(-10, -28)),
    "fall": Pose((4, 0), (-6, -4), fist=(17, -29), fist_dir="down", hand=(-11, -30)),
    # Charging: the fist is cocked back behind the body, knuckles forward.
    **{f"charge{i}": Pose((8, 0), (-8, 0), crouch=3, lean=-3, fist=(-12 - 3 * i, -30), hand=(-12, -26))
       for i in range(4)},
    "dash": Pose((-2, -4), (-13, -6), lean=7, fist=(27, -37), hand=(-12, -28)),
    "punch_end": Pose((6, 0), (-6, 0), lean=3, fist=(23, -33)),
    "slam_rise": Pose((4, -8), (-4, -6), fist=(8, -64), fist_dir="up", hand=(-11, -32)),
    "slam_fall": Pose((3, 0), (-3, -1), fist=(12, -12), fist_dir="down", hand=(-10, -36)),
    "land": Pose((10, 0), (-10, 0), crouch=6, lean=2, fist=(20, -20), fist_dir="down"),
    "slide": Pose((11, -1), (-8, 0), crouch=5, lean=4, fist=(21, -14), hand=(-12, -22)),
    # Guard: gauntlet raised in front of the face.
    "block": Pose((7, 0), (-7, 0), crouch=2, lean=1, fist=(14, -50), fist_dir="up"),
    "hurt": Pose((2, -2), (-8, 0), lean=-5, fist=(12, -24), fist_dir="down", hand=(-13, -30), tilt=-2),
    # Melee swipe: the gauntlet thrown out sideways, up or down.
    "swipe_side": Pose((8, 0), (-7, 0), crouch=1, lean=4, fist=(25, -30), hand=(-11, -25)),
    "swipe_up": Pose((5, 0), (-5, 0), lean=1, fist=(9, -60), fist_dir="up", hand=(-11, -27)),
    "swipe_down": Pose((4, -6), (-5, -3), fist=(10, -6), fist_dir="down", hand=(-11, -32)),
}
SWIPE_STATES = (State.IDLE, State.RUN, State.AIR)


def _pose_name(player: Player) -> str:
    s = player.state
    frame = int(player.time * C.ANIM_FPS)   # characters animate at ANIM_FPS, like drawn frames
    if player.melee_timer.active and s in SWIPE_STATES:
        return f"swipe_{player.melee_dir}"
    if s is State.RUN:
        return f"run{frame % 4}"
    if s is State.AIR:
        return "rise" if player.body.vy < 0 else "fall"
    if s is State.PUNCH_CHARGE:
        return f"charge{min(3, int(player.charge / C.PUNCH_CHARGE_TIME * 4))}"
    return {
        State.PUNCH_FLIGHT: "dash", State.PUNCH_END: "punch_end", State.SLAM_RISE: "slam_rise",
        State.SLAM_FALL: "slam_fall", State.SLAM_LAND: "land", State.SLIDE: "slide",
        State.BLOCK: "block", State.HURT: "hurt", State.METEOR_RISE: "slam_rise",
        State.METEOR_AIM: "slam_fall", State.METEOR_FALL: "slam_fall",
    }.get(s, f"idle{(frame // 5) % 2}")


def _wrist(pose: Pose) -> tuple[float, float]:
    """Where the upper arm meets the back of the gauntlet's forearm."""
    x, y = pose.fist
    return {"fwd": (x - 15, y), "up": (x, y + 15), "down": (x, y - 15)}[pose.fist_dir]


def _build_body(name: str) -> pygame.Surface:
    """Everything except the gauntlet: a broad, heavy brawler with a small head.

    Hollow Knight values: the body is dark ink, the armour plates and mask are pale,
    so the figure reads like the Knight (pale face, dark body) at any size.
    """
    pose = POSES[name]
    cv = Canvas(W, H)
    hx, hy = FX, FY - 18 + pose.crouch                       # hips
    sx, sy = FX + pose.lean, FY - 44 + pose.crouch * 0.8     # middle of the shoulders
    body, armor, shade = C.COLOR_PLAYER_BODY, C.COLOR_PLAYER_ARMOR, C.COLOR_PLAYER_ARMOR_SHADE
    sash = C.COLOR_PLAYER_SASH
    # Back (left) arm with the Hand Cannon strapped to the forearm.
    hand = (FX + pose.hand[0], FY + pose.hand[1])
    elbow = ((sx - 11 + hand[0]) / 2 - 2, (sy + 4 + hand[1]) / 2 + 2)
    cv.limb(body, [(sx - 11, sy + 4), elbow, hand], 5)
    cv.rect(C.COLOR_CANNON, (elbow[0] + 1, hand[1] - 4, hand[0] - elbow[0] + 6, 7), 2.5)
    cv.circle(body, (hand[0] + 6, hand[1] - 0.5), 1.8, ink=0.8)             # muzzle
    # Sash tails hanging behind (cloth: the one soft shape on a hard body).
    cv.poly(sash, [(hx - 6, hy - 4), (hx - 1, hy), (hx - 13, hy + 17), (hx - 19, hy + 13)])
    cv.poly(sash, [(hx - 9, hy - 2), (hx - 4, hy + 1), (hx - 9, hy + 20), (hx - 14, hy + 19)])
    # Legs: thick, with pale knee guards and heavy boots.
    for foot, dx in ((pose.back_foot, -4), (pose.front_foot, 4)):
        fx, fy = FX + foot[0], FY + foot[1]
        knee = ((hx + dx + fx) / 2 + 3, (hy + fy) / 2)
        cv.limb(body, [(hx + dx, hy), knee, (fx, fy - 3)], 7)
        cv.ellipse(shade, (knee[0] - 3, knee[1] - 4, 7, 7), ink=1)
        cv.rect(body, (fx - 5, fy - 6, 13, 6), 2.5)
    # Torso: a wide V from the shoulders to a narrow waist.
    cv.poly(body, [(sx - 16, sy), (sx + 16, sy), (hx + 9, hy - 3), (hx + 8, hy + 2), (hx - 8, hy + 2), (hx - 9, hy - 3)])
    cv.poly(armor, [(sx - 10, sy + 2), (sx + 13, sy + 2), (sx + 10, sy + 13), (sx - 6, sy + 14)])     # chest plate
    cv.poly(shade, [(sx - 10, sy + 2), (sx - 3, sy + 2), (sx - 1, sy + 14), (sx - 6, sy + 14)], ink=0)
    cv.rect(sash, (hx - 10, hy - 6, 20, 6), 2)                                                        # sash wrap
    cv.ellipse(body, (sx - 20, sy - 4, 12, 11))                                                       # back shoulder
    # Small head on a thick neck: a pale mask with a dark visor slit across the front.
    hcx, hcy = sx + 3 + pose.tilt, sy - 8
    cv.rect(body, (hcx - 5, hcy + 1, 9, 8), 2, ink=0)
    cv.rect(C.COLOR_PLAYER_FACE, (hcx - 6, hcy - 8, 12, 14), 5)
    cv.rect(body, (hcx - 1, hcy - 3, 8, 3.5), 1.5, ink=0)
    # Front (right) upper arm, then the big pale pauldron over that shoulder.
    wx, wy = _wrist(pose)
    cv.limb(body, [(sx + 10, sy + 4), (FX + wx, FY + wy)], 8)
    cv.ellipse(armor, (sx + 4, sy - 5, 17, 14))
    cv.ellipse(shade, (sx + 6, sy + 3, 13, 4), ink=0)
    return cv.finish()


def _build_gauntlet(color: Color, direction: str) -> pygame.Surface:
    """The huge right gauntlet, about the size of the torso.

    Dark forearm, pale armoured fist, dark knuckle block. The glowing parts (forearm
    line, knuckle slits, core) carry the state colour: warm normally, hotter while
    charging, blue-violet when Empowered.
    """
    cv = Canvas(42, 34)
    shell, armor = C.COLOR_GAUNTLET_SHELL, C.COLOR_PLAYER_ARMOR
    cv.rect(shell, (2, 10, 16, 14), 4)                                      # forearm
    cv.rect(color, (4, 15.5, 11, 3), 1.5, ink=0)                            # energy line along it
    cv.rect(C.COLOR_PLAYER_ARMOR_SHADE, (9, 10, 3, 14), 1, ink=0.8)         # forearm band
    cv.rect(armor, (14, 3, 19, 28), 8)                                      # fist
    cv.ellipse(armor, (16, 23, 12, 8))                                      # thumb
    cv.rect(shell, (29, 4, 10, 26), 4)                                      # knuckle block
    for y in (9.5, 15.5, 21.5, 27.5):
        cv.rect(color, (31.5, y - 1.5, 5.5, 3), 1.5, ink=0)                 # glowing knuckle slits
    cv.circle(color, (22, 13), 3.5, ink=1.2)                                # energy core
    surf = cv.finish()
    if direction == "up":
        return pygame.transform.rotate(surf, 90)
    if direction == "down":
        return pygame.transform.rotate(surf, -90)
    return surf


def _flip(surf: pygame.Surface, facing: int) -> pygame.Surface:
    return surf if facing > 0 else pygame.transform.flip(surf, True, False)


def _body_sprite(name: str, facing: int, size: tuple[int, int]) -> pygame.Surface:
    def build() -> pygame.Surface:
        base = _flip(cached(("body", name), lambda: _build_body(name)), facing)
        return base if size == (W, H) else pygame.transform.smoothscale(base, size)
    return cached(("body", name, facing, size), build)


def prepare_player_sprites() -> None:
    """Build every pose and gauntlet colour at startup, so no frame stalls drawing one later."""
    for name in POSES:
        cached(("body", name), lambda: _build_body(name))
    colors = [lerp_color(C.COLOR_GAUNTLET, C.COLOR_GAUNTLET_HOT, i / 6) for i in range(7)]
    colors += [lerp_color(C.COLOR_EMPOWER, C.COLOR_EMPOWER_HOT, i / 3 * 0.6) for i in range(4)]
    colors += [C.COLOR_WHITE, C.COLOR_TECH_SLAM_CANCEL, C.COLOR_TECH_BHOP, C.COLOR_TECH_SLIDE]
    for color in colors:
        for direction in ("fwd", "up", "down"):
            cached(("glove", color, direction), lambda: _build_gauntlet(color, direction))


# --- gauntlet colour (normal / charging / Empowered) ------------------------------------------
def _empowered_visible(player: Player) -> bool:
    """Empowered glows the whole time, but flickers during its last second."""
    left = player.empowered.left
    if left <= 0:
        return False
    return left > C.EMPOWER_FLICKER_TIME or int(left * 14) % 2 == 0


def _charge_frac(player: Player) -> float:
    if player.state is not State.PUNCH_CHARGE:
        return 0.0
    return min(player.charge / C.PUNCH_CHARGE_TIME, 1.0)


def _gauntlet_color(player: Player) -> Color:
    """Warm orange-red normally (hotter while charging), blue-violet when Empowered.
    Quantised to a few steps so each colour is only drawn once."""
    if _empowered_visible(player):
        pulse = round((0.5 + 0.5 * math.sin(player.time * 18)) * 3) / 3
        return lerp_color(C.COLOR_EMPOWER, C.COLOR_EMPOWER_HOT, pulse * 0.6)
    return lerp_color(C.COLOR_GAUNTLET, C.COLOR_GAUNTLET_HOT, round(_charge_frac(player) * 6) / 6)


# --- drawing the player -----------------------------------------------------------------------
def _layout(player: Player) -> tuple[str, Pose, pygame.Rect, float, float]:
    """Pose name, pose, the drawn rect and the squash/stretch factors for this frame."""
    name = _pose_name(player)
    rect = player.pose_rect()
    return name, POSES[name], rect, rect.w / C.PLAYER_W, rect.h / C.PLAYER_H


def _to_screen(rect: pygame.Rect, facing: int, sx: float, sy: float, pt: tuple[float, float],
               ox: int, oy: int) -> tuple[float, float]:
    return rect.centerx + facing * pt[0] * sx - ox, rect.bottom + pt[1] * sy - oy


def draw_player(surface: pygame.Surface, player: Player, ox: int, oy: int) -> None:
    if player.state is State.METEOR_AIM:
        return                              # out of sight: only the target circle shows
    name, pose, rect, sx, sy = _layout(player)
    f = player.facing
    size = (round(W * sx), round(H * sy))
    _draw_afterimages(surface, player, name, ox, oy)
    # Flicker while invulnerable after a hit.
    if player.hurt_flicker.active and int(player.hurt_flicker.left * 20) % 2:
        return
    flash = C.COLOR_WHITE if player.charge_flash.active else (player.flash_color if player.flash.active else None)

    body = _body_sprite(name, f, size)
    pos = (rect.centerx - size[0] / 2 - ox, rect.bottom - FY * sy - oy)
    surface.blit(body if flash is None else cached(("sil", name, f, size, flash), lambda: silhouette(body, flash)), pos)

    glove_color = flash or _gauntlet_color(player)
    glove = cached(("glove", glove_color, pose.fist_dir), lambda: _build_gauntlet(glove_color, pose.fist_dir))
    glove = _flip(glove, f)
    gx, gy = _to_screen(rect, f, sx, sy, pose.fist, ox, oy)
    surface.blit(glove, (gx - glove.get_width() / 2, gy - glove.get_height() / 2))

    if player.state is State.PUNCH_CHARGE:
        _draw_charge_ring(surface, player, ox, oy, _charge_frac(player))
    if player.melee_timer.active:
        _draw_slash(surface, player, ox, oy)
    if player.state is State.BLOCK:
        _draw_shield(surface, player, rect.move(-ox, -oy))


def _draw_afterimages(surface: pygame.Surface, player: Player, name: str, ox: int, oy: int) -> None:
    """Trail: glowing copies of the body shape in the trail colour, added onto the scene."""
    for img in player.afterimages:
        k = max(0.0, img.life / img.max_life)
        level = round(k * 4) / 4 * 0.55
        if level <= 0:
            continue
        sx, sy = img.rect.w / C.PLAYER_W, img.rect.h / C.PLAYER_H
        size = (round(W * sx), round(H * sy))
        color = scale(img.color, level)
        body = _body_sprite(name, player.facing, size)
        ghost = cached(("ghost", name, player.facing, size, color), lambda: silhouette(body, color, additive=True))
        surface.blit(ghost, (img.rect.centerx - size[0] / 2 - ox, img.rect.bottom - FY * sy - oy),
                     special_flags=pygame.BLEND_RGB_ADD)


def player_glows(player: Player) -> list[Glow]:
    """Lights the player adds: the gauntlet glow (grows while charging) and the shield."""
    if player.state is State.METEOR_AIM:
        return []
    name, pose, rect, sx, sy = _layout(player)
    gx, gy = _to_screen(rect, player.facing, sx, sy, pose.fist, 0, 0)
    if _empowered_visible(player):
        glows = [Glow(gx, gy, 44, scale(C.COLOR_EMPOWER, 0.8))]
    else:
        frac = _charge_frac(player)
        radius = round(C.GAUNTLET_GLOW_RADIUS + (C.GAUNTLET_GLOW_CHARGED - C.GAUNTLET_GLOW_RADIUS) * frac)
        k = round((C.GAUNTLET_GLOW_STRENGTH * (1 + frac)) * 8) / 8
        glows = [Glow(gx, gy, radius // 2 * 2, scale(C.COLOR_GAUNTLET, k))]
    if player.state in (State.METEOR_RISE, State.METEOR_FALL):
        glows.append(Glow(rect.centerx, rect.centery, 70, scale(C.COLOR_METEOR, 0.7)))
    if player.state is State.BLOCK:
        glows.append(Glow(rect.centerx + player.facing * (rect.w // 2 + 10), rect.centery, 40,
                          scale(C.COLOR_SHIELD, 0.5 if player.block_flash.active else 0.2)))
    return glows


def _draw_shield(surface: pygame.Surface, player: Player, body: pygame.Rect) -> None:
    """Power Block: a pale see-through shield in front, flashing white when it absorbs a hit,
    plus a meter above the head filling towards Empowered."""
    f = player.facing
    w, h = 22, body.h + 18
    shield = pygame.Surface((w, h), pygame.SRCALPHA)
    hit = player.block_flash.active
    fill = (255, 255, 255, 170) if hit else (*C.COLOR_SHIELD, 60)
    pygame.draw.ellipse(shield, fill, (0, 0, w, h))
    pygame.draw.ellipse(shield, (*C.COLOR_SHIELD, 220), (0, 0, w, h), 2)
    surface.blit(shield, (body.centerx + f * (body.w // 2 + 10) - w // 2, body.y - 10))
    bar = pygame.Rect(0, 0, 36, 5)
    bar.midbottom = (body.centerx, body.y - 22)
    pygame.draw.rect(surface, C.COLOR_INK, bar.inflate(4, 4), border_radius=3)
    pygame.draw.rect(surface, C.COLOR_HUD_EMPTY, bar, border_radius=2)
    filled = min(1.0, player.absorbed / C.EMPOWER_THRESHOLD)
    pygame.draw.rect(surface, C.COLOR_EMPOWER, (bar.x, bar.y, round(bar.w * filled), bar.h), border_radius=2)


def _draw_charge_ring(surface: pygame.Surface, player: Player, ox: int, oy: int, frac: float) -> None:
    cx, cy = player.center
    center = (round(cx - ox), round(cy - oy))
    r = C.CHARGE_RING_RADIUS
    if frac >= 1.0:
        pygame.draw.circle(surface, C.COLOR_WHITE, center, r, 3)
        if player.charge_flash.active:
            pygame.draw.circle(surface, C.COLOR_WHITE, center, r + 6, 5)
        return
    pygame.draw.circle(surface, scale(C.COLOR_CHARGE_RING, 0.5), center, r, 2)
    box = pygame.Rect(center[0] - r, center[1] - r, 2 * r, 2 * r)
    color = lerp_color(C.COLOR_CHARGE_RING, C.COLOR_GAUNTLET_HOT, frac)
    # The ring fills clockwise from the top.
    pygame.draw.arc(surface, color, box, math.pi / 2 - frac * 2 * math.pi, math.pi / 2, 4)


def _draw_slash(surface: pygame.Surface, player: Player, ox: int, oy: int) -> None:
    """The swipe: a pale crescent around the body on the side that hits, thickest in the
    middle. Swipes in a combo alternate which end they start from; the finisher is bigger."""
    hit = player.melee_rect()
    cx, cy = player.center
    base = {"up": -math.pi / 2, "down": math.pi / 2}.get(player.melee_dir, 0.0 if player.facing > 0 else math.pi)
    if player.melee_dir == "up":
        radius = cy - hit.top
    elif player.melee_dir == "down":
        radius = hit.bottom - cy
    else:
        radius = abs((hit.right if player.facing > 0 else hit.left) - cx)
    sweep = math.radians(70 if player.melee_dir == "side" else 50)
    k = 1.0 - player.melee_timer.left / C.MELEE_ACTIVE_TIME          # 0 -> 1 over the swipe
    thick = radius * (0.42 if player.melee_finisher else 0.3) * (1.0 - 0.5 * k)
    flip = -1 if player.melee_combo % 2 else 1
    outer, inner = [], []
    steps = 14
    for i in range(steps + 1):
        u = i / steps
        a = base + flip * sweep * (2 * u - 1)
        t = thick * math.sin(math.pi * u)
        outer.append((cx + math.cos(a) * radius - ox, cy + math.sin(a) * radius - oy))
        inner.append((cx + math.cos(a) * (radius - t) - ox, cy + math.sin(a) * (radius - t) - oy))
    points = outer + inner[::-1]
    pygame.draw.polygon(surface, C.MELEE_SLASH_COLOR, points)
    pygame.draw.lines(surface, C.COLOR_INK, False, inner, 2)
