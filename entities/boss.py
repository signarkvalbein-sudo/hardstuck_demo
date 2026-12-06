"""The first boss: the Bellwarden, a huge armoured keeper swinging a bell on a pole.

Three telegraphed attacks, each with its own answer:
    Bell Smash   hammer raised (orange glow, danger zone in front), then a big hit:
                 BLOCK it (two blocked smashes = Empowered) or back off out of reach
    Bell Quake   the bell is planted and the whole floor glows, then erupts:
                 SLAM up to one of the high ledges (or stay in the air with techs)
    Charge       crouch, eyes flash, then a run into the far wall: jump over it; it
                 bounces off and STAGGERS, open to a punch back into the wall (wall slam)
At 50 % HP it roars (invulnerable) and phase 2 starts: shorter wind-ups, faster charge,
and the smash also sends a floor wave you have to jump.
It follows a fixed, learnable order: smash, charge, smash, quake.
"""
from __future__ import annotations

import math
from typing import TYPE_CHECKING

import pygame

import config as C
from core.physics import TileGrid
from core.timers import Countdown
from entities.enemy_base import Enemy, EnemyState

if TYPE_CHECKING:
    from entities.player import Player

ORDER = ("smash", "charge", "smash", "quake")
HARMLESS = {"asleep", "stagger", "recover", "roar"}       # touching it doesn't hurt


class Bellwarden(Enemy):
    MAX_HP = C.BOSS_HP
    SIZE = C.BOSS_SIZE
    DROP = C.BOSS_DROP
    FLYING = False
    IS_BOSS = True              # impact frames: a hit on the boss raises the tier the most

    def __init__(self, x: float, y: float, floor_y: float, left: float, right: float) -> None:
        super().__init__(x, y)
        self.KNOCKBACK_MULT = C.BOSS_KNOCKBACK_MULT
        self.floor_y, self.left, self.right = floor_y, left, right
        self.mode = "asleep"
        self.mode_timer = Countdown()
        self.stagger_left = 0.0
        self.phase = 1
        self.step = 0                       # position in ORDER
        self.last_attack = ""
        self.waves: list[list[float]] = []  # phase 2 floor waves: [x, direction, travelled]
        self.facing = -1

    # --- helpers ---------------------------------------------------------------------
    def _p(self, pair: tuple[float, float]) -> float:
        """The phase 1 or phase 2 value of a tuning pair."""
        return pair[self.phase - 1]

    def _set(self, mode: str, time: float = 0.0) -> None:
        self.mode = mode
        self.mode_timer.start(time)
        self.state = EnemyState.TELEGRAPH if mode.endswith("windup") else EnemyState.PATROL

    def wake(self) -> None:
        self._set("idle", self._p(C.BOSS_IDLE_TIME))

    @property
    def hurtbox(self) -> pygame.Rect:
        box = super().hurtbox
        if self.mode in ("charge", "charge_windup"):     # head down: easier to jump over
            box.y += C.BOSS_CHARGE_DUCK
            box.h -= C.BOSS_CHARGE_DUCK
        return box

    @property
    def contact_active(self) -> bool:
        return super().contact_active and self.mode not in HARMLESS

    @property
    def windup_frac(self) -> float:
        """0 -> 1 through the current wind-up (for the art)."""
        totals = {"smash_windup": C.BOSS_SMASH_WINDUP, "quake_windup": C.BOSS_QUAKE_WINDUP,
                  "charge_windup": C.BOSS_CHARGE_WINDUP}
        if self.mode not in totals:
            return 0.0
        return 1.0 - self.mode_timer.left / max(1e-6, self._p(totals[self.mode]))

    def smash_zone(self) -> pygame.Rect:
        b = self.body
        front = b.x + b.w if self.facing > 0 else b.x - C.BOSS_SMASH_REACH
        return pygame.Rect(round(front), round(b.feet - C.BOSS_SMASH_HEIGHT), C.BOSS_SMASH_REACH, C.BOSS_SMASH_HEIGHT)

    def quake_zone(self) -> pygame.Rect:
        return pygame.Rect(round(self.left), round(self.floor_y - C.BOSS_QUAKE_HEIGHT),
                           round(self.right - self.left), C.BOSS_QUAKE_HEIGHT)

    def attack_boxes(self) -> list[tuple]:
        """(rect, damage, source x[, unblockable]) for everything that hurts right now."""
        boxes: list[tuple] = []
        if self.mode == "smash":
            boxes.append((self.smash_zone(), C.BOSS_SMASH_DAMAGE, self.body.cx))
        elif self.mode == "quake":
            boxes.append((self.quake_zone(), C.BOSS_QUAKE_DAMAGE, self.body.cx, True))
        w, h = C.BOSS_WAVE_SIZE
        for x, _, _ in self.waves:
            boxes.append((pygame.Rect(round(x - w / 2), round(self.floor_y - h), w, h), C.BOSS_WAVE_DAMAGE, x))
        return boxes

    # --- damage ------------------------------------------------------------------------
    def take_damage(self, damage: float, kvx: float = 0.0, kvy: float = 0.0) -> None:
        if self.dead or self.mode in ("asleep", "roar"):
            return
        self.KNOCKBACK_MULT = C.BOSS_STAGGER_KNOCKBACK_MULT if self.mode == "stagger" else C.BOSS_KNOCKBACK_MULT
        super().take_damage(damage, kvx, kvy)
        if (self.phase == 1 and not self.dying and self.hp <= self.MAX_HP * C.BOSS_PHASE2_AT
                and self.state not in (EnemyState.KNOCKBACK, EnemyState.STUNNED)):
            self._start_roar()

    def _start_roar(self) -> None:
        self.phase = 2
        self.waves.clear()
        self.body.vx = 0.0
        self._set("roar", C.BOSS_ROAR_TIME)
        self._emit("boss_roar", *self.center)

    def _after_knockback(self) -> None:
        """Landed after being punched while staggered (maybe after a wall slam)."""
        if self.phase == 1 and self.hp <= self.MAX_HP * C.BOSS_PHASE2_AT:
            self._start_roar()
        elif self.stagger_left > 0:
            self._set("stagger", self.stagger_left)
        else:
            self._set("recover", 0.6)

    # --- behaviour ------------------------------------------------------------------------
    def update(self, dt: float, player: Player, room: TileGrid) -> None:
        if self.mode == "stagger":
            self.stagger_left = self.mode_timer.left
        super().update(dt, player, room)
        self.mode_timer.tick(dt)
        self._move_waves(dt)

    def _think(self, dt: float, player: Player, room: TileGrid) -> None:
        b = self.body
        b.vy = min(b.vy + C.GRAVITY * dt, C.MAX_FALL_SPEED)
        dx = player.body.cx - b.cx
        m = self.mode
        if m in ("asleep", "roar", "recover", "smash", "quake"):
            b.vx = 0.0
            if m != "asleep" and not self.mode_timer.active:
                if m == "smash":
                    self._set("recover", C.BOSS_SMASH_RECOVER)
                elif m == "quake":
                    self._set("recover", C.BOSS_QUAKE_RECOVER)
                else:
                    self._set("idle", self._p(C.BOSS_IDLE_TIME))
        elif m == "idle":
            b.vx = 0.0
            self.facing = 1 if dx > 0 else -1
            if not self.mode_timer.active:
                self._next_attack()
        elif m == "walk":
            self.facing = 1 if dx > 0 else -1
            b.vx = self.facing * self._p(C.BOSS_WALK_SPEED)
            if abs(dx) - b.w / 2 < C.BOSS_SMASH_RANGE:
                b.vx = 0.0
                self._set("smash_windup", self._p(C.BOSS_SMASH_WINDUP))
            elif not self.mode_timer.active:
                self._set("charge_windup", self._p(C.BOSS_CHARGE_WINDUP))   # couldn't reach you
        elif m.endswith("windup"):
            b.vx = 0.0
            if m == "charge_windup":
                self.facing = 1 if dx > 0 else -1
            if not self.mode_timer.active:
                self._unleash(m)
        elif m == "charge":
            b.vx = self.facing * self._p(C.BOSS_CHARGE_SPEED)
            if self.hit_wall:
                wall_x = b.x + b.w if self.facing > 0 else b.x
                self._emit("boss_wall", wall_x, b.y + b.h / 2, self.facing)
                b.vx, b.vy = -self.facing * C.BOSS_CHARGE_BOUNCE, -220.0
                self.stagger_left = self._p(C.BOSS_STAGGER_TIME)
                self._set("stagger", self.stagger_left)
        elif m == "stagger":
            if self.on_ground:
                b.vx -= math.copysign(min(abs(b.vx), C.KNOCKBACK_DRAG * dt), b.vx)
            if not self.mode_timer.active:
                self.stagger_left = 0.0
                self._set("recover", 0.5)

    def _next_attack(self) -> None:
        move = ORDER[self.step % len(ORDER)]
        self.step += 1
        if move == "smash":
            self._set("walk", C.BOSS_WALK_TIME)
        elif move == "charge":
            self._set("charge_windup", self._p(C.BOSS_CHARGE_WINDUP))
        else:
            self._set("quake_windup", self._p(C.BOSS_QUAKE_WINDUP))

    def _unleash(self, windup: str) -> None:
        b = self.body
        self.last_attack = windup.removesuffix("_windup")
        if windup == "smash_windup":
            self._set("smash", C.BOSS_SMASH_TIME)
            zone = self.smash_zone()
            self._emit("boss_smash", zone.centerx, b.feet, self.facing)
            if self.phase == 2:
                self.waves.append([zone.centerx, float(self.facing), 0.0])
        elif windup == "quake_windup":
            self._set("quake", C.BOSS_QUAKE_TIME)
            self._emit("boss_quake", b.cx, b.feet)
        else:
            self._set("charge")
            self._emit("boss_charge", b.cx, b.feet, self.facing)

    def _move_waves(self, dt: float) -> None:
        for wave in self.waves:
            step = C.BOSS_WAVE_SPEED * dt
            wave[0] += wave[1] * step
            wave[2] += step
        self.waves = [w for w in self.waves
                      if w[2] < C.BOSS_WAVE_DISTANCE and self.left < w[0] < self.right]
