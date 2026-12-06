"""The slam's quake wave: a ripple that runs forward along the floor from the landing.

It moves at SLAM_WAVE_SPEED for SLAM_WAVE_DISTANCE, following the floor: it climbs
slopes, stairs and small steps, and dies at a wall or at the edge of a drop. Its
hitbox uses the slam's attack id, so an enemy hit by the landing shockwave is not
hit a second time by the wave.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import pygame

import config as C
from combat.hitbox import Hitbox
from core.physics import TileGrid, slope_surface

SUBSTEP = 4.0       # px per floor check, so the wave never skips over a step or an edge


@dataclass
class QuakeWave:
    x: float            # front of the wave, on the floor
    y: float            # floor height at x
    direction: int      # -1 left, +1 right
    attack_id: int
    travelled: float = 0.0
    age: float = 0.0
    alive: bool = True
    next_crack: float = 0.0

    @property
    def strength(self) -> float:
        """1 while travelling, fading to 0 over the last quarter of its distance."""
        return max(0.0, min(1.0, (C.SLAM_WAVE_DISTANCE - self.travelled) / (C.SLAM_WAVE_DISTANCE * 0.25)))

    def update(self, dt: float, room: TileGrid) -> list[tuple[float, float, float, float]]:
        """Move along the floor. Returns the floor segments passed this step (for the cracks)."""
        self.age += dt
        segments = []
        todo = C.SLAM_WAVE_SPEED * dt
        start = (self.x, self.y)
        while todo > 0 and self.alive:
            step = min(SUBSTEP, todo)
            todo -= step
            nx = self.x + self.direction * step
            floor = floor_at(room, nx, self.y)
            if floor is None:
                self.alive = False
                break
            self.x, self.y = nx, floor
            self.travelled += step
            if self.travelled >= self.next_crack:
                self.next_crack += C.SLAM_WAVE_TRAIL_EVERY
                segments.append((*start, self.x, self.y))
                start = (self.x, self.y)
            if self.travelled >= C.SLAM_WAVE_DISTANCE:
                self.alive = False
        return segments

    def hitbox(self) -> Hitbox:
        w, h = C.SLAM_WAVE_WIDTH, C.SLAM_WAVE_HEIGHT
        rect = pygame.Rect(round(self.x - w / 2), round(self.y - h), w, h)
        return Hitbox(rect, self.attack_id, "quake", C.SLAM_WAVE_DAMAGE,
                      (self.direction * C.SLAM_WAVE_KNOCKBACK, -C.SLAM_WAVE_LIFT),
                      hitstop=C.SLAM_WAVE_HITSTOP, shake=C.SLAM_WAVE_SHAKE)


def floor_at(room: TileGrid, x: float, y: float) -> float | None:
    """The floor height at x near height y, or None if there's a wall or a drop there."""
    reach = C.SLAM_WAVE_STEP
    found = slope_surface(room, x, y)
    if found is not None and abs(found[0] - y) <= reach + 2:
        return found[0]
    col, t = math.floor(x / C.TILE), C.TILE
    row = math.floor((y - 0.5) / t)             # the tile just above the floor line
    if room.is_solid(col, row):
        top = row * t
        if y - top <= reach and not room.is_solid(col, row - 1):
            return float(top)                   # a small step up
        return None                             # a wall
    below = math.floor((y + 0.5) / t)
    for r in (below, below + 1):
        if room.is_solid(col, r) and r * t - y <= reach:
            return float(r * t)                 # flat floor, or a small step down
    return None                                 # the edge of a drop
