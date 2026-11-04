"""A small pooled particle system for dust, sparks, rings and speed streaks.

"Pooled" means we create a fixed number of particle objects once and reuse dead
ones, instead of creating new objects every frame (which would make Python's
garbage collector stutter). Stage 5 will add ambient particles on top of this.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass

import pygame

import config as C


@dataclass
class Particle:
    alive: bool = False
    kind: str = "dot"       # dot | ring | streak | spark
    x: float = 0.0
    y: float = 0.0
    vx: float = 0.0
    vy: float = 0.0
    life: float = 0.0
    max_life: float = 1.0
    size: float = 2.0       # dot radius / ring start radius / line width
    length: float = 0.0     # ring growth / streak or spark length
    gravity: float = 0.0
    drag: float = 0.0       # fraction of speed lost per second
    color: tuple[int, int, int] = (255, 255, 255)
    x2: float = 0.0         # tracer end point
    y2: float = 0.0


def _fade(color: tuple[int, int, int], k: float) -> tuple[int, int, int]:
    """Blend towards the background instead of using alpha (cheaper, same look on a flat bg)."""
    return tuple(round(b + (c - b) * k) for c, b in zip(color, C.COLOR_BG))  # type: ignore[return-value]


class ParticlePool:
    def __init__(self, capacity: int = C.MAX_PARTICLES) -> None:
        self._items = [Particle() for _ in range(capacity)]
        self._next = 0

    def emit(self, kind: str, x: float, y: float, **kw: float | tuple[int, int, int]) -> None:
        # Round-robin: if the pool is full, the oldest particle gets reused.
        p = self._items[self._next]
        self._next = (self._next + 1) % len(self._items)
        p.__init__(alive=True, kind=kind, x=x, y=y, **kw)  # type: ignore[misc]
        p.max_life = p.life

    # --- ready-made effects -------------------------------------------------------
    def dust(self, x: float, y: float, count: int, direction: int = 0, color=C.COLOR_DUST) -> None:
        for _ in range(count):
            vx = random.uniform(-120, 120) + direction * random.uniform(40, 160)
            self.emit("dot", x + random.uniform(-8, 8), y - random.uniform(0, 4),
                      vx=vx, vy=random.uniform(-140, -30), life=random.uniform(0.25, 0.45),
                      size=random.uniform(2, 4), gravity=300, drag=3.0, color=color)

    def sparks(self, x: float, y: float, count: int, direction: int, color=C.COLOR_WHITE) -> None:
        """White streaks bursting back out of an impact (direction = the way the hit was going)."""
        for _ in range(count):
            angle = random.uniform(-1.2, 1.2) + (math.pi if direction > 0 else 0.0)
            speed = random.uniform(250, 650)
            self.emit("spark", x, y, vx=math.cos(angle) * speed, vy=math.sin(angle) * speed,
                      life=random.uniform(0.10, 0.22), size=2, length=random.uniform(10, 22),
                      drag=6.0, color=color)

    def shockwave(self, x: float, y: float) -> None:
        """Bright lines racing both ways along the floor out to the slam radius."""
        speed = C.SLAM_SHOCKWAVE_RADIUS / C.SLAM_SHOCKWAVE_TIME
        for direction in (-1, 1):
            for dy, length in ((-2, 26), (-6, 14)):
                self.emit("spark", x, y + dy, vx=direction * speed, life=C.SLAM_SHOCKWAVE_TIME,
                          size=3 if dy == -2 else 2, length=length, color=C.COLOR_SHOCKWAVE)

    def rocks(self, x: float, y: float, count: int) -> None:
        """Chunks of floor thrown up by a slam; they fall back with gravity."""
        for _ in range(count):
            self.emit("dot", x + random.uniform(-20, 20), y - 2,
                      vx=random.uniform(-220, 220), vy=random.uniform(-620, -280),
                      life=random.uniform(0.35, 0.6), size=random.uniform(2.5, 4.5),
                      gravity=1800, drag=0.5, color=C.COLOR_ROCK)

    def ring(self, x: float, y: float, start: float, grow: float, life: float, color=C.COLOR_WHITE) -> None:
        self.emit("ring", x, y, life=life, size=start, length=grow, color=color)

    def tracer(self, x: float, y: float, x2: float, y2: float) -> None:
        """A Hand Cannon pellet line; gone within a few frames."""
        self.emit("tracer", x, y, x2=x2, y2=y2, life=C.CANNON_TRACER_TIME, size=1, color=C.COLOR_WHITE)

    def streak(self, x: float, y: float, direction: int, length: float) -> None:
        """A speed line left behind by the dash; it stays put and fades."""
        self.emit("streak", x, y, vx=direction, life=0.12, size=2, length=length, color=C.COLOR_WHITE)

    # --- update / draw --------------------------------------------------------------
    def update(self, dt: float) -> None:
        for p in self._items:
            if not p.alive:
                continue
            p.life -= dt
            if p.life <= 0:
                p.alive = False
                continue
            if p.kind in ("streak", "tracer"):
                continue
            p.vy += p.gravity * dt
            damp = max(0.0, 1.0 - p.drag * dt)
            p.vx *= damp
            p.vy *= damp
            p.x += p.vx * dt
            p.y += p.vy * dt

    def draw(self, surface: pygame.Surface, ox: int, oy: int) -> None:
        for p in self._items:
            if not p.alive:
                continue
            k = p.life / p.max_life
            color = _fade(p.color, k)
            x, y = p.x - ox, p.y - oy
            if p.kind == "dot":
                pygame.draw.circle(surface, color, (x, y), max(1.0, p.size * (0.4 + 0.6 * k)))
            elif p.kind == "ring":
                radius = p.size + (1.0 - k) * p.length
                pygame.draw.circle(surface, color, (x, y), radius, max(1, round(3 * k)))
            elif p.kind == "streak":
                tail = x - p.vx * p.length * k
                pygame.draw.line(surface, color, (x, y), (tail, y), round(p.size))
            elif p.kind == "tracer":
                pygame.draw.line(surface, color, (x, y), (p.x2 - ox, p.y2 - oy), 1)
            elif p.kind == "spark":
                speed = math.hypot(p.vx, p.vy) or 1.0
                tx, ty = x - p.vx / speed * p.length * k, y - p.vy / speed * p.length * k
                pygame.draw.line(surface, color, (x, y), (tx, ty), round(p.size))
