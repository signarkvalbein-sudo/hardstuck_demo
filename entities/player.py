"""The player: an explicit state machine for movement, using the ability mixins.

A state machine means the player is always in exactly one named state (a value
of the `State` enum in entities/states.py). Each state has its own small update
function, and the player only leaves a state through the transitions written in
that function. That keeps rules like "a jump during the dash cancels it" easy to
find and hard to break by accident.

Every tech is the same idea: cancel an ability early and keep some of its speed.
The ability code (Rocket Punch, Seismic Slam) lives in entities/abilities.py.
"""
from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass

import pygame

import config as C
from combat.damage import Health
from combat.hitbox import hurtbox
from core.input import Input
from core.physics import Body, TileGrid, move_and_collide, touching_ground
from core.timers import Countdown
from entities.abilities import BlockMixin, CannonMixin, PunchMixin, SlamMixin
from entities.states import GROUNDED, State


@dataclass
class PlayerEvent:
    """Something the scene should react to with effects (dust, sparks, shake)."""
    kind: str           # jump, land, full_charge, punch, wall_hit, jump_cancel, slam_*, bhop, slide*, cannon, hurt
    x: float
    y: float
    direction: int = 0
    strength: float = 0.0
    angle: float = 0.0  # radians, screen coordinates (y points down); used by "cannon"


@dataclass
class Afterimage:
    rect: pygame.Rect
    color: tuple[int, int, int]
    life: float
    max_life: float


class Player(PunchMixin, SlamMixin, BlockMixin, CannonMixin):
    def __init__(self, x: float, y: float) -> None:
        self.body = Body(x, y, C.PLAYER_W, C.PLAYER_H)
        self.state = State.AIR
        self.facing = 1
        self.on_ground = False
        self.room: TileGrid | None = None
        self.time = 0.0
        self._step = 0
        self._fall_speed = 0.0          # vy just before the last move (landing dust, slam landing)
        self._dt = 1.0 / C.UPDATE_HZ

        # Rocket Punch
        self.charge = 0.0               # seconds held in PUNCH_CHARGE
        self.punch_frac = 0.0           # charge fraction (0..1) of the current/last punch
        self.punch_left = 0.0           # distance left in the current dash
        self.punch_tapped = False       # the current/last punch was an uncharged tap
        self.punch_cd = Countdown()
        self.end_timer = Countdown()
        self.full_charge_announced = False
        self.charge_sliding = False     # charging out of a slide: the slide keeps going
        self.punch_speed = C.PUNCH_DASH_SPEED
        self.punch_empowered = False    # the current/last punch was Empowered
        self.trail_life = C.TRAIL_LIFE_TAP

        # Seismic Slam
        self.slam_cd = Countdown()
        self.slam_land_timer = Countdown()
        self.slam_aim = "-"
        # World position the mouse points at (set by the world every step).
        # None = no mouse (automated checks): aim straight ahead.
        self.aim: tuple[float, float] | None = None

        # Combat
        self.health = Health()
        self.hurt_timer = Countdown()
        self.hurt_flicker = Countdown()  # flicker after a real hit (not after a blocked one)
        self.punch_attack = 0           # attack id of the current/last punch
        self.shockwave_attack = 0       # attack id of the current/last slam shockwave
        self.shockwave_at = (0.0, 0.0)
        self.shockwave_timer = Countdown()
        self.cannon_shots = C.CANNON_SHOTS
        self.cannon_reload = Countdown()
        self.cannon_interval = Countdown()

        # Power Block + Empowered
        self.block_timer = Countdown()  # time left in the current block
        self.block_cd = Countdown()
        self.block_push = Countdown()   # shoved back by a blocked hit
        self.block_flash = Countdown()  # shield flashes white when it absorbs a hit
        self.absorbed = 0.0             # blocked damage this block, towards EMPOWER_THRESHOLD
        self.empowered = Countdown()

        self.flash = Countdown()        # coloured flash when a tech fires
        self.flash_color = C.COLOR_WHITE
        self.charge_flash = Countdown() # white flash at full charge

        # Feedback and debug
        self.events: list[PlayerEvent] = []
        self.afterimages: deque[Afterimage] = deque(maxlen=48)
        self.history: deque[tuple[float, str]] = deque(maxlen=8)
        self.last_tech = "-"
        self.last_tech_time = -99.0
        self.air_peak_vx = 0.0
        self.last_air_peak_vx = 0.0

        self._handlers = {
            State.IDLE: self._update_grounded,
            State.RUN: self._update_grounded,
            State.AIR: self._update_air,
            State.PUNCH_CHARGE: self._update_charge,
            State.PUNCH_FLIGHT: self._update_flight,
            State.PUNCH_END: self._update_end,
            State.SLAM_RISE: self._update_slam_rise,
            State.SLAM_FALL: self._update_slam_fall,
            State.SLAM_LAND: self._update_slam_land,
            State.SLIDE: self._update_slide,
            State.HURT: self._update_hurt,
            State.BLOCK: self._update_block,
        }
        self._timers = (self.punch_cd, self.end_timer, self.slam_cd,
                        self.slam_land_timer, self.flash, self.charge_flash,
                        self.hurt_timer, self.shockwave_timer, self.block_timer, self.block_cd,
                        self.block_push, self.block_flash, self.empowered, self.hurt_flicker)

    # --- helpers ---------------------------------------------------------------
    @property
    def center(self) -> tuple[float, float]:
        return self.body.cx, self.body.y + self.body.h / 2

    @property
    def feet(self) -> tuple[float, float]:
        return self.body.cx, self.body.feet

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(round(self.body.x), round(self.body.y), self.body.w, self.body.h)

    @property
    def hurtbox(self) -> pygame.Rect:
        return hurtbox(self.body, shrink=2)

    def _set_state(self, new: State) -> None:
        if new is not self.state:
            self.state = new
            self.history.append((self.time, new.name))

    def _emit(self, kind: str, x: float, y: float, direction: int = 0, strength: float = 0.0,
              angle: float = 0.0) -> None:
        self.events.append(PlayerEvent(kind, x, y, direction, strength, angle))

    # --- aiming (mouse pointer) -----------------------------------------------------
    @property
    def aim_origin(self) -> tuple[float, float]:
        """Where shots and the aim line start: chest height, the middle of the body."""
        return self.body.cx, self.body.y + 22

    def aim_angle(self) -> float:
        """Exact angle to the pointer in radians (screen coordinates: +y is down)."""
        if self.aim is None:
            return 0.0 if self.facing > 0 else math.pi
        ox, oy = self.aim_origin
        return math.atan2(self.aim[1] - oy, self.aim[0] - ox)

    def aim_side(self) -> int:
        """+1 if the pointer is to the right, -1 if left (facing if straight above/below)."""
        dx = math.cos(self.aim_angle())
        return (1 if dx > 0 else -1) if abs(dx) > 0.02 else self.facing

    def slam_direction(self) -> tuple[float, int]:
        """(aim height in degrees 0..90, left/right) for a slam.

        0 = aiming at or below horizontal (long low arc), 90 = straight up (high arc).
        Straight up still travels forward: towards the side you face.
        """
        dx, dy = math.cos(self.aim_angle()), math.sin(self.aim_angle())
        side = (1 if dx > 0 else -1) if abs(dx) > 0.02 else self.facing
        elevation = math.degrees(math.atan2(-dy, abs(dx)))
        return max(0.0, min(90.0, elevation)), side

    def _record_tech(self, name: str) -> None:
        self.last_tech = name
        self.last_tech_time = self.time

    def _flash(self, color: tuple[int, int, int]) -> None:
        self.flash.start(C.FLASH_TIME)
        self.flash_color = color

    def respawn(self, x: float, y: float) -> None:
        self.body.x, self.body.y = x, y
        self.body.vx = self.body.vy = 0.0
        self.afterimages.clear()
        self.punch_cd.clear()
        self.slam_cd.clear()
        self.shockwave_timer.clear()
        self.health.refill()
        self.cannon_shots = C.CANNON_SHOTS
        self.block_cd.clear()
        self.empowered.clear()
        self._set_state(State.AIR)

    def take_hit(self, source_x: float, damage: float = C.ENEMY_HIT_DAMAGE) -> None:
        """An attack reached us. Blocked from the front: 25 % damage and a shove, and it
        counts towards Empowered. Otherwise: lose overhealth or masks and get knocked back."""
        if self.health.invuln.active:
            return
        from_front = (source_x - self.body.cx) * self.facing >= 0
        if self.state is State.BLOCK and from_front:
            self._blocked_hit(damage)
            return
        absorbed = self.health.take_damage(damage)
        self.health.invuln.start(C.INVULN_TIME)
        self.hurt_flicker.start(C.INVULN_TIME)
        direction = 1 if self.body.cx >= source_x else -1
        self.body.vx = direction * C.HURT_KNOCKBACK_X
        self.body.vy = C.HURT_KNOCKBACK_Y
        self.hurt_timer.start(C.HURT_TIME)
        self._set_state(State.HURT)
        self._emit("hurt", *self.center, direction=direction, strength=1.0 if absorbed else 0.0)

    def _blocked_hit(self, damage: float) -> None:
        self.health.take_damage(damage * C.BLOCK_DAMAGE_MULT)
        self.health.invuln.start(C.BLOCK_INVULN)
        self.absorbed += damage             # counted before the reduction
        self.body.vx = -self.facing * C.BLOCK_PUSHBACK
        self.block_push.start(C.BLOCK_PUSHBACK_TIME)
        self.block_flash.start(C.FLASH_TIME)
        self._emit("block_hit", *self.gauntlet_point(), direction=self.facing, strength=damage)
        if self.absorbed >= C.EMPOWER_THRESHOLD:
            self.absorbed = 0.0
            self.empowered.start(C.EMPOWER_TIME)
            self._record_tech("EMPOWERED")
            self._emit("empowered", *self.center, direction=self.facing)

    # --- main update ------------------------------------------------------------
    def update(self, dt: float, inp: Input, room: TileGrid) -> None:
        self.room = room
        self._dt = dt
        self.time += dt
        self._step += 1
        for timer in self._timers:
            timer.tick(dt)
        self.health.update(dt)
        self._update_cannon(dt)
        self._try_fire_cannon(inp)
        if self.empowered.active and self._step % C.EMPOWER_SPARK_EVERY == 0:
            self._emit("empower_spark", *self.gauntlet_point())
        self._handlers[self.state](dt, inp)
        self._move(dt, room)
        self._after_move(inp, room)
        for img in self.afterimages:
            img.life -= dt
        while self.afterimages and self.afterimages[0].life <= 0:
            self.afterimages.popleft()

    # --- basic states -----------------------------------------------------------
    def _update_grounded(self, dt: float, inp: Input) -> None:
        """IDLE and RUN. Speed snaps to run speed: the ground is the only place vx is clamped."""
        if (self._try_jump(inp) or self._try_start_punch(inp) or self._try_start_slam(inp)
                or self._try_start_block(inp)):
            return
        direction = inp.axis_x()
        self.body.vx = direction * C.RUN_SPEED
        if direction:
            self.facing = direction
        self._set_state(State.RUN if direction else State.IDLE)
        self._apply_gravity(dt)

    def _update_air(self, dt: float, inp: Input) -> None:
        if (self._try_jump(inp) or self._try_start_punch(inp) or self._try_start_slam(inp)
                or self._try_start_block(inp)):
            return
        self._air_control(inp.axis_x(), dt)
        self._apply_gravity(dt)

    def _update_hurt(self, dt: float, inp: Input) -> None:
        """A short moment without control after a hit, then back to normal."""
        self._apply_gravity(dt)
        if self.on_ground:
            self.body.vx -= math.copysign(min(abs(self.body.vx), C.HURT_FRICTION * dt), self.body.vx)
        if not self.hurt_timer.active:
            self._set_state(State.IDLE if self.on_ground else State.AIR)

    # --- shared movement rules ----------------------------------------------------
    def _try_jump(self, inp: Input, stay_in: State | None = None) -> bool:
        """Jump if one is buffered and we're on the ground (or in coyote time).

        stay_in: the state to remain in (PUNCH_CHARGE keeps charging in the air).
        In that case the buffer is left running, so releasing the punch within
        JUMP_BUFFER_TIME still counts as a punch jump cancel.
        """
        if not inp.jump_buffered or not (self.on_ground or inp.coyote.active):
            return False
        if stay_in is None:
            inp.consume_jump()
        else:
            inp.coyote.clear()
        self._jump_velocity()
        self._set_state(stay_in or State.AIR)
        self._emit("jump", *self.feet)
        return True

    def _jump_velocity(self) -> None:
        """Start a jump: same height whether you tap or hold. Gravity applies on this
        step too, so every jump (normal, coyote, while charging, bhop) is identical."""
        self.body.vy = -C.JUMP_SPEED
        self._apply_gravity(self._dt)

    def _apply_gravity(self, dt: float) -> None:
        self.body.vy = min(self.body.vy + C.GRAVITY * dt, C.MAX_FALL_SPEED)

    def _air_control(self, direction: int, dt: float, control_speed: float = C.RUN_SPEED) -> None:
        """Air momentum: speed above run speed is kept until landing.

        Holding the same way (or nothing) keeps it; holding against it brakes.
        At or below run speed you get instant control at `control_speed`.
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
        self.body.vx = direction * control_speed
        if direction:
            self.facing = direction

    def _move(self, dt: float, room: TileGrid) -> None:
        if self.state is State.PUNCH_FLIGHT:
            self._move_flight(dt, room)
            return
        body = self.body
        # Walking down a slope: pull the feet down as far as we moved sideways (+2 px).
        glued = self.on_ground and body.vy >= 0 and self.state in GROUNDED
        snap = abs(body.vx) * dt + 2.0 if glued else 0.0
        self._fall_speed = body.vy
        result = move_and_collide(body, body.vx * dt, body.vy * dt, room, snap)
        if result.hit_x:
            body.vx = 0.0
        if result.hit_floor or result.hit_ceiling:
            body.vy = 0.0

    def _after_move(self, inp: Input, room: TileGrid) -> None:
        self.on_ground = touching_ground(self.body, room, snap=self.body.vy >= 0)
        if self.on_ground:
            inp.refresh_coyote()
        state = self.state
        landed = self.on_ground and self._fall_speed >= 0
        if state is State.AIR and landed:
            self.body.vy = 0.0
            self._emit("land", *self.feet, strength=self._fall_speed)
            self.last_air_peak_vx, self.air_peak_vx = self.air_peak_vx, 0.0
            self._set_state(State.IDLE)
        elif state in (State.SLAM_RISE, State.SLAM_FALL) and landed:
            self.last_air_peak_vx, self.air_peak_vx = self.air_peak_vx, 0.0
            self._land_slam(inp, room)
        elif state in (State.IDLE, State.RUN, State.SLIDE) and not self.on_ground:
            self._set_state(State.AIR)
        if not self.on_ground:
            self.air_peak_vx = max(self.air_peak_vx, abs(self.body.vx))

    # --- shapes used by effects and drawing ---------------------------------------
    def pose_rect(self) -> pygame.Rect:
        """The drawn body, squashed or stretched by the current state."""
        b = self.body
        sx, sy = 1.0, 1.0
        if self.state is State.PUNCH_FLIGHT:
            sx, sy = C.DASH_STRETCH_X, C.DASH_STRETCH_Y
        elif self.state is State.BLOCK:
            sx, sy = 1.05, 0.94
        elif self.state is State.SLAM_FALL:
            sx, sy = 0.85, 1.15
        elif self.state is State.SLAM_LAND:
            sx, sy = 1.3, 0.75
        elif self.state is State.SLIDE:
            sx, sy = 1.25, 0.72
        w, h = b.w * sx, b.h * sy
        if self.state is State.PUNCH_CHARGE:
            h -= C.CHARGE_CROUCH
        return pygame.Rect(round(b.x + (b.w - w) / 2), round(b.y + b.h - h), round(w), round(h))

    def gauntlet_point(self) -> tuple[float, float]:
        r = self.pose_rect()
        return r.centerx + self.facing * r.w / 2, r.y + 26

    def _add_afterimage(self, color: tuple[int, int, int], life: float, stretched: bool) -> None:
        if self._step % C.AFTERIMAGE_EVERY == 0:
            rect = self.pose_rect() if stretched else self.rect
            self.afterimages.append(Afterimage(rect, color, life, life))
