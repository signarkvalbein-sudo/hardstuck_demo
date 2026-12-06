"""Impact frames: a split second of stylised ink drawings when a big hit lands.

How it works (Stage IF-1):
1. Combat raises an ImpactEvent when an Empowered punch connects (who was hit, where
   on screen, which way the blow went).
2. The world draws three layers of the current frame once: `scene` (the normal
   picture), `actors` (player + enemies only) and `terrain` (the room's tiles only).
3. build_sequence() turns the event and layers into beats. A beat is one still image
   held for a few 120 Hz ticks: `dark` (the frame darkened, a glow growing at the
   contact point), then `silhouette` (black actors on paper with a star on the hit).
4. While the sequence plays the world is frozen and the game shows the beat images.
   Key presses wait in the Input buffer and run on the first tick afterwards.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import pygame

import config as C

if TYPE_CHECKING:
    from entities.enemy_base import Enemy

Color = tuple[int, int, int]
IMP = C.IMPACT


@dataclass
class ImpactEvent:
    """Everything about one hit that the impact frames react to."""
    kind: str                           # "empowered_punch" (meteor comes in IF-3)
    contact: tuple[float, float]        # where the hit landed, in screen (view) pixels
    direction: tuple[float, float]      # unit vector of the blow
    damage: float
    targets: list[Enemy] = field(default_factory=list)
    wall_slam: bool = False
    kill: bool = False
    boss: bool = False
    seed: int = 0


@dataclass
class Layers:
    """The current frame, drawn once in three parts (all view-sized)."""
    scene: pygame.Surface               # everything, normal colour
    actors: pygame.Surface              # player + enemies only, transparent elsewhere
    terrain: pygame.Surface             # play-layer tiles only, transparent elsewhere


@dataclass
class Beat:
    name: str
    ticks: int
    image: pygame.Surface
    render_ms: float


class ImpactSequence:
    """Plays the beats tick by tick. The world stays frozen until `done`."""

    def __init__(self, event: ImpactEvent, beats: list[Beat]) -> None:
        self.event = event
        self.beats = beats
        self.total = sum(b.ticks for b in beats)
        self.ticks = 0

    @property
    def done(self) -> bool:
        return self.ticks >= self.total

    def tick(self) -> None:
        self.ticks += 1

    def current(self) -> Beat | None:
        t = self.ticks
        for beat in self.beats:
            if t < beat.ticks:
                return beat
            t -= beat.ticks
        return None

    @property
    def render_ms(self) -> float:
        return sum(b.render_ms for b in self.beats)


class ImpactRenderer:
    """Draws each beat's image once, from the captured layers of the live scene."""

    def __init__(self, event: ImpactEvent, layers: Layers) -> None:
        self.event = event
        self.layers = layers
        self.tint: Color = IMP["tint"][event.kind]
        self.contact = (round(event.contact[0]), round(event.contact[1]))

    def dark(self) -> pygame.Surface:
        """Anticipation: the real frame at ~30 % brightness, a small glow at the contact point."""
        out = self.layers.scene.copy()
        k = round(255 * IMP["dark_level"])
        out.fill((k, k, k), special_flags=pygame.BLEND_RGB_MULT)
        r = IMP["dark_glow_radius"]
        out.blit(soft_glow(r, self.tint), (self.contact[0] - r, self.contact[1] - r),
                 special_flags=pygame.BLEND_RGB_ADD)
        return out

    def silhouette(self) -> pygame.Surface:
        """Paper background, the room as a faint grey shape, every actor solid ink,
        and a sharp four-point star in the attack colour on the contact point."""
        out = pygame.Surface((C.VIEW_W, C.VIEW_H)).convert()
        out.fill(IMP["paper"])
        out.blit(_solid(self.layers.terrain, IMP["terrain"]), (0, 0))
        out.blit(_solid(self.layers.actors, IMP["ink"]), (0, 0))
        _star(out, self.contact, self.event.direction, self.tint)
        return out


def build_sequence(event: ImpactEvent, layers: Layers) -> ImpactSequence:
    """Plan the beats and render each one (IF-1: always dark, then silhouette)."""
    renderer = ImpactRenderer(event, layers)
    beats = []
    for name in ("dark", "silhouette"):
        t0 = time.perf_counter()
        image = getattr(renderer, name)()
        beats.append(Beat(name, IMP["beats"][name], image, (time.perf_counter() - t0) * 1000))
    return ImpactSequence(event, beats)


# --- drawing helpers ----------------------------------------------------------------------
def _solid(layer: pygame.Surface, color: Color) -> pygame.Surface:
    """Every drawn pixel of a transparent layer in one flat colour (a silhouette)."""
    mask = pygame.mask.from_surface(layer, 127)
    return mask.to_surface(setcolor=(*color, 255), unsetcolor=(0, 0, 0, 0))


def _star(surface: pygame.Surface, center: tuple[int, int], direction: tuple[float, float], color: Color) -> None:
    """A sharp four-point star: long arms along the blow, short arms across it."""
    cx, cy = center
    length, height, waist = IMP["star_length"], IMP["star_height"], IMP["star_waist"]
    dx, dy = direction
    px, py = -dy, dx                     # perpendicular to the blow
    pts = []
    for along, across in ((length, 0), (waist, waist), (0, height), (-waist, waist),
                          (-length, 0), (-waist, -waist), (0, -height), (waist, -waist)):
        pts.append((cx + dx * along + px * across, cy + dy * along + py * across))
    pygame.draw.polygon(surface, color, pts)


_glow_cache: dict[tuple[int, Color], pygame.Surface] = {}


def soft_glow(radius: int, color: Color) -> pygame.Surface:
    """A smooth glow for additive blending: drawn small, Gaussian-blurred, scaled up.
    (Concentric circles would show hard rings.)"""
    key = (radius, color)
    if key not in _glow_cache:
        size = max(8, radius // 2)
        small = pygame.Surface((size, size)).convert()
        small.fill((0, 0, 0))
        pygame.draw.circle(small, color, (size // 2, size // 2), size * 0.22)
        small = pygame.transform.gaussian_blur(small, max(1, size // 8))
        _glow_cache[key] = pygame.transform.smoothscale(small, (2 * radius, 2 * radius))
    return _glow_cache[key]
