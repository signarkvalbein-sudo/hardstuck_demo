"""Camera: smooth follow with look-ahead, plus screen shake that settles."""
from __future__ import annotations

import math
import random

import config as C


def _approach(current: float, target: float, rate: float, dt: float) -> float:
    """Move a fraction of the way to the target each step (frame-rate independent smoothing)."""
    return current + (target - current) * (1.0 - math.exp(-rate * dt))


class Camera:
    def __init__(self) -> None:
        self.x = 0.0            # top-left corner of the view, in world pixels
        self.y = 0.0
        self.look = 0.0         # current look-ahead, swings smoothly when you turn
        self.trauma = 0.0       # shake amount 0..1; offset grows with trauma^2 so small shakes stay subtle
        self._shake_x = 0.0
        self._shake_y = 0.0
        self.shake_scale = 1.0  # 0 turns screen shake off (settings)

    def _target(self, cx: float, cy: float) -> tuple[float, float]:
        return cx + self.look - C.VIEW_W / 2, cy - C.CAM_AIM_ABOVE - C.VIEW_H / 2

    def _clamp(self, room_w: int, room_h: int) -> None:
        self.x = min(max(self.x, 0.0), max(0.0, room_w - C.VIEW_W))
        self.y = min(max(self.y, 0.0), max(0.0, room_h - C.VIEW_H))

    def snap(self, cx: float, cy: float, facing: int, room_w: int, room_h: int) -> None:
        """Jump straight to the player (used on spawn and respawn)."""
        self.look = facing * C.CAM_LOOKAHEAD
        self.x, self.y = self._target(cx, cy)
        self._clamp(room_w, room_h)

    def add_shake(self, amount: float) -> None:
        self.trauma = min(1.0, self.trauma + amount * self.shake_scale)

    def update(self, dt: float, cx: float, cy: float, facing: int, room_w: int, room_h: int) -> None:
        self.look = _approach(self.look, facing * C.CAM_LOOKAHEAD, C.CAM_LOOKAHEAD_RATE, dt)
        tx, ty = self._target(cx, cy)
        self.x = _approach(self.x, tx, C.CAM_FOLLOW_X, dt)
        self.y = _approach(self.y, ty, C.CAM_FOLLOW_Y, dt)
        self._clamp(room_w, room_h)

        self.trauma = max(0.0, self.trauma - C.SHAKE_DECAY * dt)
        strength = self.trauma ** 2 * C.SHAKE_MAX_OFFSET
        self._shake_x = random.uniform(-1, 1) * strength
        self._shake_y = random.uniform(-1, 1) * strength

    @property
    def offset(self) -> tuple[int, int]:
        """What to subtract from world positions when drawing (includes shake)."""
        return round(self.x + self._shake_x), round(self.y + self._shake_y)
