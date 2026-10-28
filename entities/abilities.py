"""Player abilities: Rocket Punch and Seismic Slam, with their techs.

Each ability is a mixin: a class that only adds methods. `Player` inherits from
both, so the ability code lives here but still works on the player through `self`
(its body, timers and state). The player's state machine calls these methods.
"""
from __future__ import annotations

import math
from typing import TYPE_CHECKING

import config as C
from core.input import Input
from core.physics import TileGrid, move_and_collide, slope_info
from entities.states import State

if TYPE_CHECKING:
    from entities.player import Player


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


class PunchMixin:
    """Rocket Punch: hold J to charge, release to dash horizontally."""

    def punch_distance(self: Player, charge: float) -> float:
        frac = min(charge / C.PUNCH_CHARGE_TIME, 1.0)
        return _lerp(C.PUNCH_MIN_DIST, C.PUNCH_MAX_DIST, frac)

    def _try_start_punch(self: Player, inp: Input) -> bool:
        if not inp.pressed("punch") or self.punch_cd.active:
            return False
        self._begin_charge()
        return True

    def _begin_charge(self: Player) -> None:
        self.charge = 0.0
        self.full_charge_announced = False
        self._set_state(State.PUNCH_CHARGE)

    def _update_charge(self: Player, dt: float, inp: Input) -> None:
        # Jumping is allowed while charging (on the ground or in coyote time); you
        # keep charging in the air. In the air a jump press just waits in the buffer.
        if self._try_jump(inp, stay_in=State.PUNCH_CHARGE):
            return
        self.charge = min(self.charge + dt, C.PUNCH_CHARGE_TIME)
        if self.charge >= C.PUNCH_CHARGE_TIME and not self.full_charge_announced:
            self.full_charge_announced = True
            self.charge_flash.start(C.FULL_CHARGE_FLASH_TIME)
            self._emit("full_charge", *self.gauntlet_point())
        direction = inp.axis_x()
        slow = C.RUN_SPEED * C.PUNCH_CHARGE_MOVE_MULT
        if self.on_ground:
            self.body.vx = direction * slow
        else:
            self._apply_jump_cut(inp)
            self._air_control(direction, dt, control_speed=slow)
        if direction:
            self.facing = direction     # you can still turn to choose the punch direction
        self._apply_gravity(dt)
        if not inp.held("punch"):
            self._start_flight(inp)

    def _start_flight(self: Player, inp: Input) -> None:
        self.punch_frac = self.charge / C.PUNCH_CHARGE_TIME
        self.punch_tapped = self.charge < C.PUNCH_UNCHARGED_TIME
        self.punch_left = self.punch_distance(self.charge)
        self.trail_life = _lerp(C.TRAIL_LIFE_TAP, C.TRAIL_LIFE_FULL, self.punch_frac)
        self.body.vx = self.facing * C.PUNCH_DASH_SPEED
        self.body.vy = 0.0
        self.punch_cd.start(C.PUNCH_COOLDOWN)
        self._set_state(State.PUNCH_FLIGHT)
        self._emit("punch", *self.feet, direction=self.facing, strength=self.punch_frac)
        # Checked right away so a jump pressed up to JUMP_BUFFER_TIME before the
        # release still cancels. A jump done while charging keeps the buffer
        # alive for this reason too.
        self._try_jump_cancel(inp)

    def _update_flight(self: Player, dt: float, inp: Input) -> None:
        if self._try_jump_cancel(inp):
            return
        self.body.vx = self.facing * C.PUNCH_DASH_SPEED
        self.body.vy = 0.0              # gravity is off during the dash
        self._add_afterimage(C.COLOR_TRAIL_PUNCH, self.trail_life, stretched=True)

    def _move_flight(self: Player, dt: float, room: TileGrid) -> None:
        step = min(C.PUNCH_DASH_SPEED * dt, self.punch_left)
        self.punch_left -= step
        result = move_and_collide(self.body, self.facing * step, 0.0, room)
        if result.hit_x:
            self._punch_hit_wall()
        elif self.punch_left <= 0.0:
            self._end_punch()

    def _try_jump_cancel(self: Player, inp: Input) -> bool:
        """Punch jump cancel: only possible in PUNCH_FLIGHT."""
        if not inp.jump_buffered:
            return False
        inp.consume_jump()
        speed = min(abs(self.body.vx), C.CANCEL_VX_CAP)
        self.body.vx = self.facing * speed
        self.body.vy = C.CANCEL_VY
        self.jump_cut_ready = False     # the cancel hop has a fixed height
        self._flash(C.COLOR_TECH_JUMP_CANCEL)
        self._record_tech("UNCHARGED PUNCH BOOST" if self.punch_tapped else "PUNCH JUMP CANCEL")
        self._set_state(State.AIR)
        self._emit("jump_cancel", *self.center, direction=self.facing,
                   strength=1.0 if self.punch_tapped else 0.0)
        return True

    def _end_punch(self: Player) -> None:
        """The dash ran its full distance without a cancel: momentum is NOT kept."""
        self.body.vx = self.facing * C.PUNCH_END_SPEED
        self.body.vy = 0.0
        self.end_timer.start(C.PUNCH_END_TIME)
        self._set_state(State.PUNCH_END)

    def _punch_hit_wall(self: Player) -> None:
        x = self.body.x + (self.body.w if self.facing > 0 else 0)
        self._emit("wall_hit", x, self.center[1], direction=self.facing, strength=self.punch_frac)
        self.body.vx = -self.facing * C.PUNCH_WALL_RECOIL
        self.body.vy = 0.0
        self.end_timer.start(C.PUNCH_END_TIME)
        self._set_state(State.PUNCH_END)

    def _update_end(self: Player, dt: float, inp: Input) -> None:
        if self._try_jump(inp):
            return
        self._apply_gravity(dt)
        if not self.end_timer.active:
            self._set_state(State.IDLE if self.on_ground else State.AIR)


class SlamMixin:
    """Seismic Slam: leap along the aimed direction, then drive down into the floor."""

    def _slam_aim(self: Player, inp: Input) -> tuple[float, int, str]:
        """(angle in degrees, horizontal direction, name) from the held keys."""
        horizontal = inp.axis_x()
        direction = horizontal or self.facing
        if inp.held("up"):
            if horizontal:
                return C.SLAM_ANGLE_UP_FORWARD, direction, "UP-FORWARD"
            return C.SLAM_ANGLE_UP, direction, "UP"
        if inp.held("down"):
            return C.SLAM_ANGLE_DOWN_FORWARD, direction, "DOWN-FORWARD"
        return C.SLAM_ANGLE_FORWARD, direction, "FORWARD"

    def _try_start_slam(self: Player, inp: Input) -> bool:
        if not inp.pressed("slam") or self.slam_cd.active:
            return False
        angle, direction, name = self._slam_aim(inp)
        rad = math.radians(angle)
        self.facing = direction
        self.slam_aim = name
        self.body.vx = math.cos(rad) * C.SLAM_LEAP_SPEED * direction
        self.body.vy = -math.sin(rad) * C.SLAM_LEAP_SPEED
        self.jump_cut_ready = False
        self.slam_timer.start(C.SLAM_RISE_TIME)
        self.slam_cd.start(C.SLAM_COOLDOWN)
        self._set_state(State.SLAM_RISE)
        if self.on_ground:
            self._emit("slam_start", *self.feet, direction=direction)
        return True

    def _update_slam_rise(self: Player, dt: float, inp: Input) -> None:
        if self._try_slam_cancel(inp):
            return
        # Gravity is off: the leap keeps its aimed velocity for SLAM_RISE_TIME.
        if not self.slam_timer.active:
            self.body.vx *= C.SLAM_FALL_VX_MULT
            self.body.vy = C.SLAM_FALL_SPEED
            self._set_state(State.SLAM_FALL)

    def _try_slam_cancel(self: Player, inp: Input) -> bool:
        """Slam cancel: J during the rise starts a punch charge and keeps the rise's vy.

        Block will be able to do this too from Stage 4.
        """
        if not inp.pressed("punch") or self.punch_cd.active:
            return False
        self._flash(C.COLOR_TECH_SLAM_CANCEL)
        self._record_tech("SLAM CANCEL")
        self._emit("slam_cancel", *self.center, direction=self.facing)
        self._begin_charge()            # vx and vy are left untouched
        return True

    def _update_slam_fall(self: Player, dt: float, inp: Input) -> None:
        self.body.vy = C.SLAM_FALL_SPEED  # constant drive downwards, no cancels

    def _land_slam(self: Player, inp: Input, room: TileGrid) -> None:
        """Called the step a slam touches the floor: bhop, slope slide or normal landing."""
        x, y = self.feet
        self._emit("slam_land", x, y, direction=self.facing)
        if inp.held("jump") or inp.jump_buffered:
            # Bhop slam: keep vx, jump straight out, skip the landing lag.
            inp.consume_jump()
            self.body.vy = -C.BHOP_JUMP_SPEED
            self.jump_cut_ready = True
            self._flash(C.COLOR_TECH_BHOP)
            self._record_tech("BHOP SLAM")
            self._emit("bhop", x, y, direction=self.facing)
            self._set_state(State.AIR)
            return
        info = slope_info(self.body, room)
        if info is not None:
            # Slope slam: turn the impact into a fast slide down the slope.
            downhill, _ = info
            self.body.vx = downhill * max(C.SLIDE_START_SPEED, abs(self.body.vx))
            self.body.vy = 0.0
            self.facing = downhill
            self._flash(C.COLOR_TECH_SLIDE)
            self._record_tech("SLOPE SLAM")
            self._emit("slide_start", x, y, direction=downhill)
            self._set_state(State.SLIDE)
            return
        self.body.vx = 0.0
        self.body.vy = 0.0
        self.slam_land_timer.start(C.SLAM_LAND_TIME)
        self._set_state(State.SLAM_LAND)

    def _update_slam_land(self: Player, dt: float, inp: Input) -> None:
        self._apply_gravity(dt)
        if not self.slam_land_timer.active:
            self._set_state(State.IDLE)

    def _update_slide(self: Player, dt: float, inp: Input) -> None:
        """SLIDE: follow the surface fast. Jump keeps the speed; steer with A/D."""
        if self._try_jump(inp) or self._try_start_slam(inp) or self._try_start_punch(inp):
            return
        speed = self.body.vx
        info = slope_info(self.body, self.room)
        if info is not None:
            downhill, steep = info
            speed += downhill * C.SLIDE_GRAVITY * steep / math.hypot(1.0, steep) * dt
        else:
            speed -= math.copysign(min(abs(speed), C.SLIDE_FRICTION * dt), speed)
        speed += inp.axis_x() * C.SLIDE_STEER * dt
        speed = max(-C.SLIDE_MAX_SPEED, min(C.SLIDE_MAX_SPEED, speed))
        self.body.vx = speed
        if speed:
            self.facing = 1 if speed > 0 else -1
        self._apply_gravity(dt)
        self._add_afterimage(C.COLOR_TECH_SLIDE, C.MOMENTUM_TRAIL_LIFE, stretched=False)
        if info is not None and self._step % C.SLIDE_SPARK_EVERY == 0:
            self._emit("slide", *self.feet, direction=self.facing)
        if info is None and abs(speed) <= C.RUN_SPEED:
            self._set_state(State.IDLE)
