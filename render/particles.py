"""Pooled particles: impact effects plus slow ambient motes on several depths.

"Pooled" means we create a fixed number of particle objects once and reuse dead
ones, instead of creating new objects every frame (which would make Python's
garbage collector stutter).

Two kinds of impact particle:
- light (sparks, rings, streaks, lines): drawn with additive blending, so they are
  the brightest things on screen and fade out by getting darker (black adds nothing);
- solid (dust, rocks, ink blobs): drawn normally and shrink as they die.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass

import pygame

import config as C
from render.lighting import make_glow
from render.palettes import Color, Palette, scale

LIGHT_KINDS = {"ring", "streak", "spark", "line"}


@dataclass
class Particle:
    alive: bool = False
    kind: str = "dot"       # dot | ink | ring | streak | spark | line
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
    color: Color = (255, 255, 255)
    x2: float = 0.0         # line end point
    y2: float = 0.0


class ParticlePool:
    def __init__(self, capacity: int = C.MAX_PARTICLES) -> None:
        self._items = [Particle() for _ in range(capacity)]
        self._next = 0
        self._light: pygame.Surface | None = None    # black canvas for the additive pass
        self._dirty: pygame.Rect | None = None

    def clear(self) -> None:
        """Remove every particle (on a room change)."""
        for p in self._items:
            p.alive = False

    def emit(self, kind: str, x: float, y: float, **kw: float | Color) -> None:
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

    def ink(self, x: float, y: float, count: int, direction: int) -> None:
        """Black ink-like blobs splashing out of a hit (they fall and shrink)."""
        for _ in range(count):
            angle = random.uniform(-1.0, 1.0) - math.pi / 2 + direction * 0.8
            speed = random.uniform(120, 380)
            self.emit("ink", x, y, vx=math.cos(angle) * speed, vy=math.sin(angle) * speed,
                      life=random.uniform(0.3, 0.55), size=random.uniform(2.5, 5.0),
                      gravity=1400, drag=1.5, color=C.COLOR_INK_SPLASH)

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

    def crack(self, x: float, y: float, x2: float, y2: float) -> None:
        """A glowing crack along the floor left behind by the slam's quake wave."""
        jag = random.uniform(-1.5, 1.5)
        self.emit("line", x, y + jag, x2=x2, y2=y2 - jag, life=C.SLAM_WAVE_CRACK_LIFE, size=2,
                  color=C.COLOR_EMPOWER)

    def quake_front(self, x: float, y: float, direction: int, strength: float) -> None:
        """Blue sparks and a few rock chips thrown up at the front of the quake wave."""
        if random.random() < 0.8 * strength:
            angle = -math.pi / 2 + direction * random.uniform(0.1, 0.7)
            speed = random.uniform(180, 420)
            self.emit("spark", x, y - 2, vx=math.cos(angle) * speed, vy=math.sin(angle) * speed,
                      life=random.uniform(0.10, 0.2), size=2, length=random.uniform(6, 14),
                      gravity=900, drag=3.0, color=C.COLOR_EMPOWER_HOT)
        if random.random() < 0.3 * strength:
            self.emit("dot", x + random.uniform(-6, 6), y - 2, vx=direction * random.uniform(20, 120),
                      vy=random.uniform(-380, -180), life=random.uniform(0.25, 0.4),
                      size=random.uniform(1.5, 3.0), gravity=1800, drag=0.5, color=C.COLOR_ROCK)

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
            if p.kind in ("streak", "line"):
                continue
            p.vy += p.gravity * dt
            damp = max(0.0, 1.0 - p.drag * dt)
            p.vx *= damp
            p.vy *= damp
            p.x += p.vx * dt
            p.y += p.vy * dt

    def draw_solid(self, surface: pygame.Surface, ox: int, oy: int) -> None:
        """Dust, rocks and ink: normal drawing, they shrink as they die."""
        for p in self._items:
            if p.alive and p.kind not in LIGHT_KINDS:
                k = p.life / p.max_life
                pygame.draw.circle(surface, p.color, (p.x - ox, p.y - oy), max(1.0, p.size * (0.35 + 0.65 * k)))

    def draw_light(self, surface: pygame.Surface, ox: int, oy: int) -> None:
        """Sparks, rings and streaks: drawn on a black canvas, then added onto the scene."""
        if self._light is None or self._light.get_size() != surface.get_size():
            self._light = pygame.Surface(surface.get_size()).convert()   # bigger while zoomed out
            self._light.fill((0, 0, 0))
            self._dirty = None
        canvas = self._light
        if self._dirty is not None:
            canvas.fill((0, 0, 0), self._dirty)     # only clear what was drawn last frame
        dirty: pygame.Rect | None = None
        for p in self._items:
            if not (p.alive and p.kind in LIGHT_KINDS):
                continue
            rect = _draw_light_particle(canvas, p, ox, oy)
            dirty = rect if dirty is None else dirty.union(rect)
        self._dirty = dirty
        if dirty is not None:
            surface.blit(canvas, dirty, dirty, special_flags=pygame.BLEND_RGB_ADD)


def _draw_light_particle(canvas: pygame.Surface, p: Particle, ox: int, oy: int) -> pygame.Rect:
    k = p.life / p.max_life
    color = scale(p.color, k)       # fading to black = fading out, with additive blending
    x, y = p.x - ox, p.y - oy
    if p.kind == "ring":
        radius = p.size + (1.0 - k) * p.length
        return pygame.draw.circle(canvas, color, (x, y), radius, max(1, round(3 * k)))
    if p.kind == "streak":
        tail = x - p.vx * p.length * k
        return pygame.draw.line(canvas, color, (x, y), (tail, y), round(p.size))
    if p.kind == "line":
        return pygame.draw.line(canvas, color, (x, y), (p.x2 - ox, p.y2 - oy), round(p.size))
    speed = math.hypot(p.vx, p.vy) or 1.0
    tx, ty = x - p.vx / speed * p.length * k, y - p.vy / speed * p.length * k
    return pygame.draw.line(canvas, color, (x, y), (tx, ty), round(p.size))


# --- ambient motes ------------------------------------------------------------------------
@dataclass
class _Mote:
    x: float
    y: float
    vx: float
    vy: float
    phase: float
    level: int          # brightness step (sprites are cached per step)


class AmbientMotes:
    """Slow drifting specks of light in the area's accent colour, on several depths.

    Each mote lives in a screen-sized box that wraps around, shifted by the camera
    times its depth. So the motes always fill the screen and still show parallax.
    """
    LEVELS = 4

    def __init__(self, palette: Palette) -> None:
        self.layers: list[tuple[float, float, list[_Mote]]] = []
        for depth, count, size in C.MOTES:
            motes = [_Mote(random.uniform(0, C.VIEW_W), random.uniform(0, C.VIEW_H),
                           random.uniform(*C.MOTE_SPEED) * random.choice((-1, 1)),
                           -random.uniform(0.3, 1.7) * C.MOTE_RISE,
                           random.uniform(0, 6.3), random.randrange(self.LEVELS))
                     for _ in range(count)]
            self.layers.append((depth, size, motes))
        lo, hi = C.MOTE_BRIGHTNESS
        self.colors = [scale(palette.accent, lo + (hi - lo) * i / (self.LEVELS - 1)) for i in range(self.LEVELS)]
        self.time = 0.0

    def update(self, dt: float) -> None:
        self.time += dt
        for _, _, motes in self.layers:
            for m in motes:
                m.x += (m.vx + math.sin(self.time * 0.7 + m.phase) * 6) * dt
                m.y += m.vy * dt

    def draw(self, view: pygame.Surface, ox: int, oy: int, front: bool) -> None:
        """front=False: the motes behind the play layer; front=True: the ones in front of it."""
        margin = 20
        span_w, span_h = C.VIEW_W + 2 * margin, C.VIEW_H + 2 * margin
        for depth, size, motes in self.layers:
            if (depth >= 1.0) != front:
                continue
            radius = max(2, round(size * 3))
            for m in motes:
                x = (m.x - ox * depth) % span_w - margin
                y = (m.y - oy * depth) % span_h - margin
                view.blit(_mote_sprite(radius, self.colors[m.level]), (x - radius, y - radius),
                          special_flags=pygame.BLEND_RGB_ADD)


_mote_cache: dict[tuple[int, Color], pygame.Surface] = {}


def _mote_sprite(radius: int, color: Color) -> pygame.Surface:
    """A soft glow with a small bright core (a plain glow this small would be too faint)."""
    key = (radius, color)
    if key not in _mote_cache:
        surf = make_glow(radius, color).copy()
        pygame.draw.circle(surf, color, (radius, radius), max(1, radius // 4))
        _mote_cache[key] = surf
    return _mote_cache[key]
