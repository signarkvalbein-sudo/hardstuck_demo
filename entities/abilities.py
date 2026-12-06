"""Player abilities: Rocket Punch, Seismic Slam, Power Block and Hand Cannon, with their techs.

Each ability is a mixin: a class that only adds methods. `Player` inherits from
both, so the ability code lives here but still works on the player through `self`
(its body, timers and state). The player's state machine calls these methods.
"""
from __future__ import annotations

import math
from typing import TYPE_CHECKING

import config as C
from core.input import Input
from combat.hitbox import new_attack_id
from core.physics import TileGrid, move_and_collide, slope_info, slope_surface
from entities.states import CAN_SHOOT, State

if TYPE_CHECKING:
    from entities.player import Player


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def _slam_fall_time(height: float) -> float:
    """Time to drop `height` px from rest with SLAM_FALL_GRAVITY, capped at SLAM_FALL_SPEED."""
    g, cap = C.SLAM_FALL_GRAVITY, C.SLAM_FALL_SPEED
    accel_distance = cap * cap / (2.0 * g)
    if height <= accel_distance:
        return math.sqrt(2.0 * height / g)
    return cap / g + (height - accel_distance) / cap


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
        # Charging out of a slide keeps the slide going until it runs out.
        self.charge_sliding = self.state is State.SLIDE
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
        if self.on_ground and self.charge_sliding:
            self.charge_sliding = self._slide_physics(dt, inp)
        elif self.on_ground:
            self.body.vx = direction * slow
        else:
            self.charge_sliding = False     # left the ground: air momentum takes over
            self._air_control(direction, dt, control_speed=slow)
        if direction:
            self.facing = direction     # you can still turn to choose the punch direction
        self._apply_gravity(dt)
        if not inp.held("punch"):
            self._start_flight(inp)

    def _start_flight(self: Player, inp: Input) -> None:
        self.punch_frac = self.charge / C.PUNCH_CHARGE_TIME
        self.punch_tapped = self.charge < C.PUNCH_UNCHARGED_TIME
        # Empowered (from Power Block): faster, further, and it hits a group. Used up by this punch.
        self.punch_empowered = self.empowered.active
        boost_speed = C.EMPOWER_SPEED_MULT if self.punch_empowered else 1.0
        boost_dist = C.EMPOWER_DISTANCE_MULT if self.punch_empowered else 1.0
        self.empowered.clear()
        self.punch_speed = C.PUNCH_DASH_SPEED * boost_speed
        self.punch_left = self.punch_distance(self.charge) * boost_dist
        self.trail_life = _lerp(C.TRAIL_LIFE_TAP, C.TRAIL_LIFE_FULL, self.punch_frac)
        self.body.vx = self.facing * self.punch_speed
        self.body.vy = 0.0
        self.punch_cd.start(C.PUNCH_COOLDOWN)
        self.punch_attack = new_attack_id()
        self._set_state(State.PUNCH_FLIGHT)
        self._emit("punch", *self.feet, direction=self.facing, strength=self.punch_frac)
        # Checked right away so a jump pressed up to JUMP_BUFFER_TIME before the
        # release still cancels. A jump done while charging keeps the buffer
        # alive for this reason too.
        self._try_jump_cancel(inp)

    def _update_flight(self: Player, dt: float, inp: Input) -> None:
        if self._try_jump_cancel(inp):
            return
        self.body.vx = self.facing * self.punch_speed
        self.body.vy = 0.0              # gravity is off during the dash
        trail = C.COLOR_EMPOWER if self.punch_empowered else C.COLOR_TRAIL_PUNCH
        self._add_afterimage(trail, self.trail_life, stretched=True)

    def _move_flight(self: Player, dt: float, room: TileGrid) -> None:
        step = min(self.punch_speed * dt, self.punch_left)
        self.punch_left -= step
        # On the ground the dash hugs it (down slopes too); once airborne it flies straight.
        snap = step + 2.0 if self.on_ground else 0.0
        result = move_and_collide(self.body, self.facing * step, 0.0, room, snap)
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

    def punch_connected(self: Player) -> None:
        """Called by combat when the dash hits an enemy: the punch stops there."""
        self.body.vx = -self.facing * C.PUNCH_HIT_RECOIL
        self.body.vy = 0.0
        self.punch_left = 0.0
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
        if self.impact_cancel.active and inp.jump_buffered:
            self.body.vx = self.facing * self.punch_speed   # an impact frame keeps the cancel alive
            self._try_jump_cancel(inp)
            return
        if self._try_jump(inp):
            return
        self._apply_gravity(dt)
        if not self.end_timer.active:
            self._set_state(State.IDLE if self.on_ground else State.AIR)


class SlamMixin:
    """Seismic Slam: leap along the aimed direction, then drive down into the floor."""

    def slam_launch(self: Player) -> tuple[float, float, int]:
        """Launch velocity (vx, vy) and side for a slam towards the pointer.

        The arc's shape is a blend of the low and high paths in config (apex height
        and landing distance). Working backwards from those: the apex height gives
        the upward speed, and the distance gives the sideways speed. Speed above
        RUN_SPEED in the slam's direction is partly added on top (momentum carry).
        """
        elevation, side = self.slam_direction()
        t = elevation / 90.0
        apex = _lerp(C.SLAM_LOW_APEX, C.SLAM_HIGH_APEX, t)
        distance = _lerp(C.SLAM_LOW_DISTANCE, C.SLAM_HIGH_DISTANCE, t)
        vy = math.sqrt(2.0 * C.SLAM_RISE_GRAVITY * apex)
        rise_time = vy / C.SLAM_RISE_GRAVITY
        vx = distance / (rise_time + C.SLAM_FALL_VX_MULT * _slam_fall_time(apex))
        vx += C.SLAM_MOMENTUM_KEEP * max(0.0, side * self.body.vx - C.RUN_SPEED)
        return side * vx, -vy, side

    def _try_start_slam(self: Player, inp: Input) -> bool:
        if not inp.pressed("slam") or self.slam_cd.active:
            return False
        vx, vy, side = self.slam_launch()
        self.slam_aim = f"{self.slam_direction()[0]:.0f} deg"
        self.facing = side
        self.body.vx, self.body.vy = vx, vy
        self.slam_cd.start(C.SLAM_COOLDOWN)
        self._set_state(State.SLAM_RISE)
        if self.on_ground:
            self._emit("slam_start", *self.feet, direction=side)
        return True

    def _update_slam_rise(self: Player, dt: float, inp: Input) -> None:
        """Rising part of the arc, under SLAM_RISE_GRAVITY. At the apex it turns into the drive down."""
        if self._try_slam_cancel(inp):
            return
        self.body.vy += C.SLAM_RISE_GRAVITY * dt
        if self.body.vy >= 0:
            self.body.vx *= C.SLAM_FALL_VX_MULT
            self.body.vy = 0.0
            self._set_state(State.SLAM_FALL)

    def _try_slam_cancel(self: Player, inp: Input) -> bool:
        """Slam cancel: Punch or Block during the rise; keeps the rise's vx and vy."""
        if inp.pressed("punch") and not self.punch_cd.active:
            self._begin_charge()            # vx and vy are left untouched
            self._record_tech("SLAM CANCEL")
        elif inp.pressed("block") and not self.block_cd.active:
            self._begin_block()
            self._record_tech("SLAM CANCEL (BLOCK)")
        else:
            return False
        self._flash(C.COLOR_TECH_SLAM_CANCEL)
        self._emit("slam_cancel", *self.center, direction=self.facing)
        return True

    def _update_slam_fall(self: Player, dt: float, inp: Input) -> None:
        """Drive down hard after the apex; no cancels."""
        self.body.vy = min(self.body.vy + C.SLAM_FALL_GRAVITY * dt, C.SLAM_FALL_SPEED)

    def predict_slam_path(self: Player, room: TileGrid, max_steps: int = 240) -> list[tuple[float, float]]:
        """Where the feet would go if you slammed now, step by step (for the aim preview).

        Uses the same rules as the real slam and stops at the first solid tile or slope.
        """
        vx, vy, _ = self.slam_launch()
        x, y = self.feet
        rising = True
        dt = 1.0 / C.UPDATE_HZ
        points = [(x, y)]
        for _ in range(max_steps):
            if rising:
                vy += C.SLAM_RISE_GRAVITY * dt
                if vy >= 0:
                    vx *= C.SLAM_FALL_VX_MULT
                    vy, rising = 0.0, False
            else:
                vy = min(vy + C.SLAM_FALL_GRAVITY * dt, C.SLAM_FALL_SPEED)
            x, y = x + vx * dt, y + vy * dt
            points.append((x, y))
            col, row = math.floor(x / C.TILE), math.floor((y - 1) / C.TILE)
            if room.is_solid(col, row):
                break
            surface = slope_surface(room, x, y)
            if surface is not None and y >= surface[0]:
                break
        return points

    def _land_slam(self: Player, inp: Input, room: TileGrid) -> None:
        """Called the step a slam touches the floor: bhop, slope slide or normal landing."""
        x, y = self.feet
        self._emit("slam_land", x, y, direction=self.facing)
        # The shockwave hitbox stays active briefly, whichever way the landing goes.
        self.shockwave_attack = new_attack_id()
        self.shockwave_at = (x, y)
        self.shockwave_timer.start(C.SLAM_HITBOX_TIME)
        if inp.held("jump") or inp.jump_buffered:
            # Bhop slam: a normal-height jump that keeps the slam's sideways speed,
            # and no landing lag.
            inp.consume_jump()
            self.body.vy = -C.JUMP_SPEED  # gravity is applied by AIR next step, like a normal jump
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
        if (self._try_jump(inp) or self._try_start_slam(inp) or self._try_start_punch(inp)
                or self._try_start_block(inp)):
            return
        still_sliding = self._slide_physics(dt, inp)
        self._apply_gravity(dt)
        if not still_sliding:
            self._set_state(State.IDLE)

    def _slide_physics(self: Player, dt: float, inp: Input) -> bool:
        """One step of sliding (also used while charging a punch out of a slide).

        Speeds up downhill, slows on flat ground, A/D steers. Returns False once the
        slide has run out (on flat ground at or below run speed).
        """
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
        self._add_afterimage(C.COLOR_TECH_SLIDE, C.MOMENTUM_TRAIL_LIFE, stretched=False)
        if info is not None and self._step % C.SLIDE_SPARK_EVERY == 0:
            self._emit("slide", *self.feet, direction=self.facing)
        return info is not None or abs(speed) > C.RUN_SPEED


class BlockMixin:
    """Power Block: hold to guard the front (the pointer's side). Blocking 100 damage
    makes the next punch Empowered."""

    def _try_start_block(self: Player, inp: Input) -> bool:
        if not inp.pressed("block") or self.block_cd.active:
            return False
        self._begin_block()
        return True

    def _begin_block(self: Player) -> None:
        self.block_timer.start(C.BLOCK_MAX_TIME)
        self.absorbed = 0.0
        self.facing = self.aim_side()
        self._set_state(State.BLOCK)
        self._emit("block_start", *self.gauntlet_point(), direction=self.facing)

    def _end_block(self: Player) -> None:
        self.block_cd.start(C.BLOCK_COOLDOWN)

    def _update_block(self: Player, dt: float, inp: Input) -> None:
        if not inp.held("block") or not self.block_timer.active:
            self._end_block()
            self._set_state(State.IDLE if self.on_ground else State.AIR)
            return
        if inp.jump_buffered and (self.on_ground or inp.coyote.active):
            self._end_block()
            self._try_jump(inp)
            return
        if inp.pressed("punch") and not self.punch_cd.active:
            self._end_block()               # block -> punch: the Empowered follow-up
            self._begin_charge()
            return
        direction = inp.axis_x()
        slow = C.RUN_SPEED * C.BLOCK_MOVE_MULT
        if self.block_push.active:
            pass                            # being shoved back by a blocked hit
        elif self.on_ground:
            self.body.vx = direction * slow
        else:
            self._air_control(direction, dt, control_speed=slow)
        self.facing = self.aim_side()       # the guarded side follows the pointer
        self._apply_gravity(dt)


class CannonMixin:
    """Hand Cannon: a short shotgun burst from the normal arm. Weak on purpose."""

    def _try_fire_cannon(self: Player, inp: Input) -> None:
        """Fire if possible. Never changes the state, so it works while running or jumping."""
        if self.state not in CAN_SHOOT or not inp.pressed("cannon"):
            return
        if self.cannon_shots <= 0 or self.cannon_interval.active:
            return
        self.cannon_shots -= 1
        self.cannon_interval.start(C.CANNON_FIRE_INTERVAL)
        if not self.cannon_reload.active:
            self.cannon_reload.start(C.CANNON_RELOAD)
        x, y = self.aim_origin
        self._emit("cannon", x, y, direction=self.facing, angle=self.aim_angle())

    def _update_cannon(self: Player, dt: float) -> None:
        """Refill one shot every CANNON_RELOAD seconds until full."""
        self.cannon_reload.tick(dt)
        self.cannon_interval.tick(dt)
        if self.cannon_shots < C.CANNON_SHOTS and not self.cannon_reload.active:
            self.cannon_shots += 1
            if self.cannon_shots < C.CANNON_SHOTS:
                self.cannon_reload.start(C.CANNON_RELOAD)
