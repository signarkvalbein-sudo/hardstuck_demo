"""The player: an explicit state machine for movement and the Rocket Punch.

A state machine means the player is always in exactly one named state (a value
of the `State` enum). Each state has its own small update function, and the
player only leaves a state through the transitions written in that function.
That keeps rules like "jump during the charge does nothing" easy to find and
hard to break by accident.

Every tech is the same idea: cancel an ability early and keep some of its speed.
"""
from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass
from enum import Enum, auto

import pygame

import config as C
from core.input import Input
from core.physics import Body, TileGrid, move_and_collide, touching_ground
from core.timers import Countdown


class State(Enum):
    IDLE = auto()
    RUN = auto()
    AIR = auto()
    PUNCH_CHARGE = auto()
    PUNCH_FLIGHT = auto()
    PUNCH_END = auto()


# Which inputs may interrupt each state (also shown in the F1 overlay).
CANCELS: dict[State, str] = {
    State.IDLE: "jump, punch, move",
    State.RUN: "jump, punch, stop",
    State.AIR: "punch, coyote jump",
    State.PUNCH_CHARGE: "release J -> flight (jump is only buffered)",
    State.PUNCH_FLIGHT: "jump -> punch jump cancel",
    State.PUNCH_END: "jump (on ground or coyote)",
}


@dataclass
class PlayerEvent:
    """Something the scene should react to with effects (dust, sparks, shake)."""
    kind: str           # jump, land, full_charge, punch, wall_hit, jump_cancel
    x: float
    y: float
    direction: int = 0
    strength: float = 0.0


@dataclass
class Afterimage:
    rect: pygame.Rect
    color: tuple[int, int, int]
    life: float
    max_life: float


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def _lerp_color(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    return tuple(round(_lerp(x, y, t)) for x, y in zip(a, b))  # type: ignore[return-value]


class Player:
    def __init__(self, x: float, y: float) -> None:
        self.body = Body(x, y, C.PLAYER_W, C.PLAYER_H)
        self.state = State.AIR
        self.facing = 1
        self.on_ground = False
        self.time = 0.0
        self._step = 0

        # Rocket Punch
        self.charge = 0.0               # seconds held in PUNCH_CHARGE
        self.punch_frac = 0.0           # charge fraction (0..1) of the current/last punch
        self.punch_left = 0.0           # distance left in the current dash
        self.punch_tapped = False       # the current/last punch was an uncharged tap
        self.punch_cd = Countdown()
        self.end_timer = Countdown()
        self.full_charge_announced = False
        self.trail_life = C.TRAIL_LIFE_TAP

        self.jump_cut_ready = False     # releasing jump will still shorten this jump
        self.flash = Countdown()        # white flash on a tech
        self.charge_flash = Countdown() # white flash at full charge

        # Feedback and debug
        self.events: list[PlayerEvent] = []
        self.afterimages: deque[Afterimage] = deque(maxlen=40)
        self.history: deque[tuple[float, str]] = deque(maxlen=8)
        self.last_tech = "-"
        self.last_tech_time = -99.0
        self.air_peak_vx = 0.0
        self.last_air_peak_vx = 0.0
        self._fall_speed = 0.0          # vy just before the last move, for landing dust

        self._handlers = {
            State.IDLE: self._update_grounded,
            State.RUN: self._update_grounded,
            State.AIR: self._update_air,
            State.PUNCH_CHARGE: self._update_charge,
            State.PUNCH_FLIGHT: self._update_flight,
            State.PUNCH_END: self._update_end,
        }

    # --- helpers ---------------------------------------------------------------
    @property
    def center(self) -> tuple[float, float]:
        return self.body.x + self.body.w / 2, self.body.y + self.body.h / 2

    @property
    def feet(self) -> tuple[float, float]:
        return self.body.x + self.body.w / 2, self.body.y + self.body.h

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(round(self.body.x), round(self.body.y), self.body.w, self.body.h)

    def punch_distance(self, charge: float) -> float:
        frac = min(charge / C.PUNCH_CHARGE_TIME, 1.0)
        return _lerp(C.PUNCH_MIN_DIST, C.PUNCH_MAX_DIST, frac)

    def _set_state(self, new: State) -> None:
        if new is not self.state:
            self.state = new
            self.history.append((self.time, new.name))

    def _emit(self, kind: str, x: float, y: float, direction: int = 0, strength: float = 0.0) -> None:
        self.events.append(PlayerEvent(kind, x, y, direction, strength))

    def _record_tech(self, name: str) -> None:
        self.last_tech = name
        self.last_tech_time = self.time

    def respawn(self, x: float, y: float) -> None:
        self.body.x, self.body.y = x, y
        self.body.vx = self.body.vy = 0.0
        self.afterimages.clear()
        self.punch_cd.clear()
        self._set_state(State.AIR)

    # --- main update ------------------------------------------------------------
    def update(self, dt: float, inp: Input, room: TileGrid) -> None:
        self.time += dt
        self._step += 1
        for timer in (self.punch_cd, self.end_timer, self.flash, self.charge_flash):
            timer.tick(dt)
        self._handlers[self.state](dt, inp)
        self._move(dt, room)
        self._after_move(inp, room)
        for img in self.afterimages:
            img.life -= dt
        while self.afterimages and self.afterimages[0].life <= 0:
            self.afterimages.popleft()

    # --- states -----------------------------------------------------------------
    def _update_grounded(self, dt: float, inp: Input) -> None:
        """IDLE and RUN. Speed snaps to run speed: this is the only place vx is clamped."""
        if self._try_jump(inp) or self._try_start_punch(inp):
            return
        direction = inp.axis_x()
        self.body.vx = direction * C.RUN_SPEED
        if direction:
            self.facing = direction
        self._set_state(State.RUN if direction else State.IDLE)
        self._apply_gravity(dt)

    def _update_air(self, dt: float, inp: Input) -> None:
        if self._try_jump(inp) or self._try_start_punch(inp):
            return
        # Variable jump height: letting go of jump while rising cuts the jump once.
        if self.jump_cut_ready and self.body.vy < 0 and not inp.held("jump"):
            self.body.vy *= C.JUMP_CUT_MULT
            self.jump_cut_ready = False
        if self.body.vy >= 0:
            self.jump_cut_ready = False
        self._air_control(inp.axis_x(), dt)
        self._apply_gravity(dt)

    def _update_charge(self, dt: float, inp: Input) -> None:
        # Jump presses here are NOT used; they sit in the jump buffer and count
        # if the flight starts within JUMP_BUFFER_TIME.
        self.charge = min(self.charge + dt, C.PUNCH_CHARGE_TIME)
        if self.charge >= C.PUNCH_CHARGE_TIME and not self.full_charge_announced:
            self.full_charge_announced = True
            self.charge_flash.start(C.FULL_CHARGE_FLASH_TIME)
            self._emit("full_charge", *self._gauntlet_point())
        direction = inp.axis_x()
        if self.on_ground:
            self.body.vx = direction * C.RUN_SPEED * C.PUNCH_CHARGE_MOVE_MULT
        else:
            self._air_control(direction, dt)
        if direction:
            self.facing = direction     # you can still turn to choose the punch direction
        self._apply_gravity(dt)
        if not inp.held("punch"):
            self._start_flight(inp)

    def _update_flight(self, dt: float, inp: Input) -> None:
        if self._try_jump_cancel(inp):
            return
        self.body.vx = self.facing * C.PUNCH_DASH_SPEED
        self.body.vy = 0.0              # gravity is off during the dash
        self._add_afterimage(C.COLOR_TRAIL_PUNCH, self.trail_life, stretched=True)

    def _update_end(self, dt: float, inp: Input) -> None:
        if self._try_jump(inp):
            return
        self._apply_gravity(dt)
        if not self.end_timer.active:
            self._set_state(State.IDLE if self.on_ground else State.AIR)

    # --- transitions ------------------------------------------------------------
    def _try_jump(self, inp: Input) -> bool:
        if not inp.jump_buffered or not (self.on_ground or inp.coyote.active):
            return False
        inp.consume_jump()
        self.body.vy = -C.JUMP_SPEED
        self.jump_cut_ready = True
        self._set_state(State.AIR)
        self._emit("jump", *self.feet)
        return True

    def _try_start_punch(self, inp: Input) -> bool:
        if not inp.pressed("punch") or self.punch_cd.active:
            return False
        self.charge = 0.0
        self.full_charge_announced = False
        self._set_state(State.PUNCH_CHARGE)
        return True

    def _start_flight(self, inp: Input) -> None:
        self.punch_frac = self.charge / C.PUNCH_CHARGE_TIME
        self.punch_tapped = self.charge < C.PUNCH_UNCHARGED_TIME
        self.punch_left = self.punch_distance(self.charge)
        self.trail_life = _lerp(C.TRAIL_LIFE_TAP, C.TRAIL_LIFE_FULL, self.punch_frac)
        self.body.vx = self.facing * C.PUNCH_DASH_SPEED
        self.body.vy = 0.0
        self.punch_cd.start(C.PUNCH_COOLDOWN)
        self._set_state(State.PUNCH_FLIGHT)
        self._emit("punch", *self.feet, direction=self.facing, strength=self.punch_frac)
        # Checked right away so a jump pressed up to JUMP_BUFFER_TIME before
        # the release still cancels (fix #1 from the brief).
        self._try_jump_cancel(inp)

    def _try_jump_cancel(self, inp: Input) -> bool:
        """Punch jump cancel: only possible in PUNCH_FLIGHT."""
        if not inp.jump_buffered:
            return False
        inp.consume_jump()
        speed = min(abs(self.body.vx), C.CANCEL_VX_CAP)
        self.body.vx = self.facing * speed
        self.body.vy = C.CANCEL_VY
        self.jump_cut_ready = False     # the cancel hop has a fixed height
        self.flash.start(C.FLASH_TIME)
        self._record_tech("UNCHARGED PUNCH BOOST" if self.punch_tapped else "PUNCH JUMP CANCEL")
        self._set_state(State.AIR)
        self._emit("jump_cancel", *self.center, direction=self.facing,
                   strength=1.0 if self.punch_tapped else 0.0)
        return True

    def _end_punch(self) -> None:
        """The dash ran its full distance without a cancel: momentum is NOT kept."""
        self.body.vx = self.facing * C.PUNCH_END_SPEED
        self.body.vy = 0.0
        self.end_timer.start(C.PUNCH_END_TIME)
        self._set_state(State.PUNCH_END)

    def _punch_hit_wall(self) -> None:
        x = self.body.x + (self.body.w if self.facing > 0 else 0)
        self._emit("wall_hit", x, self.center[1], direction=self.facing, strength=self.punch_frac)
        self.body.vx = -self.facing * C.PUNCH_WALL_RECOIL
        self.body.vy = 0.0
        self.end_timer.start(C.PUNCH_END_TIME)
        self._set_state(State.PUNCH_END)

    # --- movement rules -----------------------------------------------------------
    def _apply_gravity(self, dt: float) -> None:
        self.body.vy = min(self.body.vy + C.GRAVITY * dt, C.MAX_FALL_SPEED)

    def _air_control(self, direction: int, dt: float) -> None:
        """Air momentum: speed above run speed is kept until landing (fix #2 from the brief).

        Holding the same way (or nothing) keeps it; holding against it brakes.
        At or below run speed you get the normal instant control.
        """
        vx = self.body.vx
        speed = abs(vx)
        if speed > C.RUN_SPEED:
            sign = 1 if vx > 0 else -1
            speed -= (C.AIR_BRAKE if direction == -sign else C.AIR_MOMENTUM_DECAY) * dt
            if speed > C.RUN_SPEED:
                self.body.vx = sign * speed
                self.facing = sign
                self._add_afterimage(C.COLOR_TRAIL_TECH, C.MOMENTUM_TRAIL_LIFE, stretched=False)
                return
        self.body.vx = direction * C.RUN_SPEED
        if direction:
            self.facing = direction

    def _move(self, dt: float, room: TileGrid) -> None:
        body = self.body
        if self.state is State.PUNCH_FLIGHT:
            step = min(C.PUNCH_DASH_SPEED * dt, self.punch_left)
            self.punch_left -= step
            result = move_and_collide(body, self.facing * step, 0.0, room)
            if result.hit_x:
                self._punch_hit_wall()
            elif self.punch_left <= 0.0:
                self._end_punch()
            return
        self._fall_speed = body.vy
        result = move_and_collide(body, body.vx * dt, body.vy * dt, room)
        if result.hit_x:
            body.vx = 0.0
        if result.hit_floor or result.hit_ceiling:
            body.vy = 0.0

    def _after_move(self, inp: Input, room: TileGrid) -> None:
        self.on_ground = touching_ground(self.body, room)
        if self.on_ground:
            inp.refresh_coyote()
        if self.state is State.AIR and self.on_ground and self.body.vy >= 0:
            # The probe looks half a pixel down, so snap the feet onto the tile top.
            self.body.y = math.floor((self.body.y + self.body.h + 0.5) / C.TILE) * C.TILE - self.body.h
            self.body.vy = 0.0
            self._emit("land", *self.feet, strength=self._fall_speed)
            self.last_air_peak_vx, self.air_peak_vx = self.air_peak_vx, 0.0
            self._set_state(State.IDLE)
        elif self.state in (State.IDLE, State.RUN) and not self.on_ground:
            self.jump_cut_ready = False
            self._set_state(State.AIR)
        if not self.on_ground:
            self.air_peak_vx = max(self.air_peak_vx, abs(self.body.vx))

    # --- drawing (no game logic below this line) ---------------------------------
    def _body_rect(self) -> pygame.Rect:
        """The drawn body, squashed or stretched by the current state."""
        b = self.body
        w, h, x, y = float(b.w), float(b.h), b.x, b.y
        if self.state is State.PUNCH_FLIGHT:
            w, h = w * C.DASH_STRETCH_X, h * C.DASH_STRETCH_Y
            x, y = b.x + (b.w - w) / 2, b.y + b.h - h
        elif self.state is State.PUNCH_CHARGE:
            h -= C.CHARGE_CROUCH
            y += C.CHARGE_CROUCH
        return pygame.Rect(round(x), round(y), round(w), round(h))

    def _gauntlet_point(self) -> tuple[float, float]:
        r = self._body_rect()
        return r.centerx + self.facing * r.w / 2, r.y + 26

    def _add_afterimage(self, color: tuple[int, int, int], life: float, stretched: bool) -> None:
        if self._step % C.AFTERIMAGE_EVERY == 0:
            rect = self._body_rect() if stretched else self.rect
            self.afterimages.append(Afterimage(rect, color, life, life))

    def draw(self, surface: pygame.Surface, ox: int, oy: int) -> None:
        for img in self.afterimages:
            k = max(0.0, img.life / img.max_life) * 0.55
            pygame.draw.rect(surface, _lerp_color(C.COLOR_BG, img.color, k),
                             img.rect.move(-ox, -oy), border_radius=6)

        flash = self.flash.active or self.charge_flash.active
        fill = C.COLOR_WHITE if flash else C.COLOR_PLAYER
        body = self._body_rect().move(-ox, -oy)
        f = self.facing
        torso = pygame.Rect(body.x, body.y + 12, body.w, body.h - 12)
        head = (body.centerx + f * 2, body.y + 8)

        # Back arm (the Hand Cannon arm, later): thin and plain.
        arm = pygame.Rect(0, 0, 8, 22)
        arm.midtop = (torso.centerx - f * (torso.w // 2), torso.y + 4)
        # The gauntlet: huge, always on the facing side.
        frac = min(self.charge / C.PUNCH_CHARGE_TIME, 1.0) if self.state is State.PUNCH_CHARGE else 0.0
        glove = pygame.Rect(0, 0, 24, 22)
        if self.state is State.PUNCH_FLIGHT:
            glove.center = (torso.centerx + f * (torso.w // 2 + 10), torso.y + 14)
        elif self.state is State.PUNCH_CHARGE:
            glove.center = (torso.centerx - f * (4 + 8 * frac), torso.y + 16)   # pulled back
        else:
            glove.center = (torso.centerx + f * (torso.w // 2 - 2), torso.y + 16)
        glove_color = C.COLOR_WHITE if flash else _lerp_color(C.COLOR_GAUNTLET, C.COLOR_GAUNTLET_HOT, frac)

        for rect, color, radius in ((arm, C.COLOR_PLAYER_ARM, 3), (torso, fill, 6)):
            pygame.draw.rect(surface, C.COLOR_OUTLINE, rect.inflate(4, 4), border_radius=radius + 2)
            pygame.draw.rect(surface, color, rect, border_radius=radius)
        pygame.draw.circle(surface, C.COLOR_OUTLINE, head, 9)
        pygame.draw.circle(surface, fill, head, 7)
        pygame.draw.rect(surface, C.COLOR_OUTLINE, glove.inflate(4, 4), border_radius=8)
        pygame.draw.rect(surface, glove_color, glove, border_radius=6)

        if self.state is State.PUNCH_CHARGE:
            self._draw_charge_ring(surface, ox, oy, frac)

    def _draw_charge_ring(self, surface: pygame.Surface, ox: int, oy: int, frac: float) -> None:
        cx, cy = self.center
        center = (round(cx - ox), round(cy - oy))
        r = C.CHARGE_RING_RADIUS
        if frac >= 1.0:
            pygame.draw.circle(surface, C.COLOR_WHITE, center, r, 3)
            if self.charge_flash.active:
                pygame.draw.circle(surface, C.COLOR_WHITE, center, r + 6, 5)
            return
        pygame.draw.circle(surface, _lerp_color(C.COLOR_BG, C.COLOR_CHARGE_RING, 0.5), center, r, 2)
        box = pygame.Rect(center[0] - r, center[1] - r, 2 * r, 2 * r)
        color = _lerp_color(C.COLOR_CHARGE_RING, C.COLOR_GAUNTLET_HOT, frac)
        # The ring fills clockwise from the top.
        pygame.draw.arc(surface, color, box, math.pi / 2 - frac * 2 * math.pi, math.pi / 2, 4)
