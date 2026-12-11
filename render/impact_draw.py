"""Drawing the impact-frame beats (see combat/impact_frames.py for how they are played).

Every beat is drawn once from three layers of the frozen frame, using pygame-ce built-ins
only (no numpy):
- dark        the real frame at ~30 %, a small glow growing at the contact point
- silhouette  paper background, the room as a faint grey shape, every actor solid ink,
              speed lines along the blow, a four-point star in the attack colour
- negative    the silhouette inverted (white on black) with a glow and a white star
- ink         the real frame cut into two tones at its own mid-grey, plus lines and cracks
- tint        the real frame as a duotone from near-black to the attack colour
Beats 2-5 are zoomed in slightly towards the contact point. Lines and cracks come from a
random.Random(seed), so they differ between hits but stay put within one sequence.

A Meteor Strike (IF-3) gets a radial burst of lines instead of streaks, a shockwave ring
around the landing point and the orange tint. With Reduce flashing on, the paper is
mid-grey instead of white (and the director never asks for negative or ink).

IF-4: paper, ink and terrain take the area's tones, and every sequence draws a few numbers
of its own from its seed (line count, a small tilt of the streaks, star and ring size,
zoom), so ten punches in a row never look the same.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import TYPE_CHECKING

import pygame

import config as C

if TYPE_CHECKING:
    from combat.impact_frames import ImpactEvent

Color = tuple[int, int, int]
Point = tuple[float, float]
IMP = C.IMPACT
ZOOMED = ("silhouette", "negative", "ink", "tint")


@dataclass
class Layers:
    """The current frame, drawn once in three parts (all view-sized)."""
    scene: pygame.Surface               # everything, normal colour
    actors: pygame.Surface              # player + enemies only, transparent elsewhere
    terrain: pygame.Surface             # play-layer tiles only, transparent elsewhere


class ImpactRenderer:
    """Draws each beat's image once, from the captured layers of the live scene."""

    def __init__(self, event: ImpactEvent, layers: Layers, tier: int, reduced: bool = False) -> None:
        self.event = event
        self.layers = layers
        self.tier = tier
        self.meteor = event.kind == "meteor"
        self.tint: Color = IMP["tint"][event.kind]
        tones = IMP["area_tones"].get(event.area, IMP["area_tones"][1])
        self.ink: Color = tones["ink"]
        self.paper: Color = IMP["reduced_paper"] if reduced else tones["paper"]
        self.terrain: Color = IMP["reduced_terrain"] if reduced else tones["terrain"]
        self.contact = (round(event.contact[0]), round(event.contact[1]))
        rng = random.Random(event.seed)
        var = IMP["variation"]

        def vary(key: str) -> float:
            return rng.uniform(1.0 - var[key], 1.0 + var[key])

        tilt = math.radians(rng.uniform(-var["angle_deg"], var["angle_deg"]))
        dx, dy = event.direction
        direction = (dx * math.cos(tilt) - dy * math.sin(tilt), dx * math.sin(tilt) + dy * math.cos(tilt))
        self.star_scale = vary("star_scale")
        self.zoom = IMP["zoom"][tier] + rng.uniform(-var["zoom"], var["zoom"])
        # The star lies along the blow; the meteor's lies along the ground it hit.
        self.star_dir = (1.0, 0.0) if self.meteor else direction
        self.ring = round(C.METEOR_RADIUS * IMP["meteor_ring"] * vary("ring_scale")) if self.meteor else 0
        if self.meteor:
            count = max(6, round(IMP["meteor_lines"][tier] * vary("line_count")))
            self.lines = _radial_lines(rng, self.contact, count)
        else:
            count = max(6, round(IMP["lines"][tier] * vary("line_count")))
            self.lines = _speed_lines(rng, self.contact, direction, count)
        self.cracks = _cracks(rng, event.wall_point, event.direction, tier) if event.wall_point else []
        self._base: pygame.Surface | None = None
        self._gray: pygame.Surface | None = None
        self._levels: list[int] | None = None

    def render(self, name: str) -> pygame.Surface:
        image = getattr(self, "_" + name)()
        if name in ZOOMED:
            image = _zoom(image, self.contact, self.zoom)
        return image

    # --- beats ----------------------------------------------------------------------
    def _dark(self) -> pygame.Surface:
        """Anticipation: the real frame at ~30 % brightness, a small glow at the contact point."""
        out = self.layers.scene.copy()
        k = round(255 * IMP["dark_level"])
        out.fill((k, k, k), special_flags=pygame.BLEND_RGB_MULT)
        _add_glow(out, self.contact, IMP["dark_glow_radius"], self.tint)
        return out

    def _silhouette_base(self) -> pygame.Surface:
        """Paper, grey room, cracks, ink actors and speed lines (shared by the negative)."""
        if self._base is None:
            out = pygame.Surface((C.VIEW_W, C.VIEW_H)).convert()
            out.fill(self.paper)
            out.blit(_solid(self.layers.terrain, self.terrain), (0, 0))
            _draw_cracks(out, self.cracks, self.paper, self.ink)
            out.blit(_solid(self.layers.actors, self.ink), (0, 0))
            _draw_lines(out, self.lines, self.ink)
            self._draw_ring(out, self.ink)
            self._base = out
        return self._base

    def _silhouette(self) -> pygame.Surface:
        out = self._silhouette_base().copy()
        _star(out, self.contact, self.star_dir, self.tint, self.star_scale)
        return out

    def _negative(self) -> pygame.Surface:
        """The silhouette inverted, with a soft glow and a white star on the contact point."""
        out = pygame.transform.invert(self._silhouette_base())
        _add_glow(out, self.contact, IMP["negative_glow_radius"], self.tint)
        _star(out, self.contact, self.star_dir, (255, 255, 255), 1.15 * self.star_scale)
        return out

    def _ink(self) -> pygame.Surface:
        """The real frame in two tones (cut at its own mid-grey), actors in ink, lines, cracks."""
        gray = self._grayscale()
        cut = max(1, self._percentile(IMP["ink_cut_percentile"]))
        out = pygame.Surface((C.VIEW_W, C.VIEW_H)).convert()
        out.fill(self.paper)
        # inverse_set=True: set the pixels that ARE within `cut` of black (the darker ones).
        pygame.transform.threshold(out, gray, (0, 0, 0), (cut, cut, cut), self.ink, 1, None, True)
        out.blit(_solid(self.layers.actors, self.ink), (0, 0))
        _draw_lines(out, self.lines, self.ink)
        _draw_cracks(out, self.cracks, self.paper, self.ink, wide=True)
        self._draw_ring(out, self.ink)
        _star(out, self.contact, self.star_dir, self.ink, 0.9 * self.star_scale)
        return out

    def _tint(self) -> pygame.Surface:
        """Duotone from near-black to the attack colour, dark actors, lines and a big glow."""
        out = self._grayscale().copy()
        black, white = self._percentile(IMP["tint_black"]), self._percentile(IMP["tint_white"])
        out.fill((black, black, black), special_flags=pygame.BLEND_RGB_SUB)
        _gain(out, 255 / max(1, white - black))
        out.fill(self.tint, special_flags=pygame.BLEND_RGB_MULT)
        out.fill(IMP["tint_floor"], special_flags=pygame.BLEND_RGB_ADD)
        dark = tuple(round(c * IMP["tint_actor_level"]) for c in self.tint)
        _draw_cracks(out, self.cracks, self.tint, dark)
        out.blit(_solid(self.layers.actors, dark), (0, 0))
        _draw_lines(out, self.lines, dark)
        _add_glow(out, self.contact, IMP["tint_glow_radius"], self.tint)
        pale = tuple(min(255, c + 90) for c in self.tint)
        self._draw_ring(out, pale)                                 # the meteor's pale ring
        return out

    def _draw_ring(self, surface: pygame.Surface, color: Color) -> None:
        """The meteor's shockwave ring around the landing point (nothing for a punch)."""
        if self.ring:
            pygame.draw.circle(surface, color, self.contact, self.ring, IMP["meteor_ring_width"])

    # --- helpers for the real-frame beats ------------------------------------------
    def _grayscale(self) -> pygame.Surface:
        if self._gray is None:
            self._gray = pygame.transform.grayscale(self.layers.scene)
        return self._gray

    def _percentile(self, p: float) -> int:
        """Grey value below which `p` (0-1) of a small copy of the frame lies, so the cuts
        work in dark and light rooms alike."""
        if self._levels is None:
            small = pygame.transform.smoothscale(self._grayscale(), IMP["levels_size"])
            self._levels = sorted(pygame.image.tobytes(small, "RGB")[::3])
        levels = self._levels
        return levels[min(len(levels) - 1, int(p * len(levels)))]


# --- the return beat: drawn on top of normal play ------------------------------------
def draw_return_bloom(view: pygame.Surface, event: ImpactEvent, tier: int, progress: float,
                      offset: tuple[int, int]) -> None:
    """A fading bloom at the contact point while time eases back."""
    strength = max(0.0, 1.0 - progress) ** 1.5
    if strength <= 0.02:
        return
    wx, wy = event.world_contact
    center = (round(wx - offset[0]), round(wy - offset[1]))
    radius = IMP["return_glow_radius"][tier]
    glow = soft_glow(radius, IMP["tint"][event.kind]).copy()
    k = round(255 * strength)
    glow.fill((k, k, k), special_flags=pygame.BLEND_RGB_MULT)
    view.blit(glow, (center[0] - radius, center[1] - radius), special_flags=pygame.BLEND_RGB_ADD)


# --- shapes ----------------------------------------------------------------------------
def _speed_lines(rng: random.Random, contact: Point, direction: Point, count: int) -> list[list[Point]]:
    """Thin wedges along the blow, their tips pointing at the contact point. Most come from
    behind the hit (where the punch came from), some from the far side."""
    cx, cy = contact
    dx, dy = direction
    px, py = -dy, dx
    far = IMP["line_far"]
    polys = []
    for _ in range(count):
        side = -1 if rng.random() < IMP["line_behind_share"] else 1
        across = rng.gauss(0, IMP["line_spread"])
        gap = rng.uniform(*IMP["line_gap"])
        width = rng.uniform(*IMP["line_width"])
        sx = cx + dx * side * far + px * across
        sy = cy + dy * side * far + py * across
        tip_across = across * IMP["line_converge"]
        tx = cx + dx * side * gap + px * tip_across
        ty = cy + dy * side * gap + py * tip_across
        polys.append([(sx + px * width, sy + py * width), (sx - px * width, sy - py * width), (tx, ty)])
    return polys


def _radial_lines(rng: random.Random, contact: Point, count: int) -> list[list[Point]]:
    """A burst of thin wedges all around the landing point, tips pointing at it. Most come
    from above: something hit the ground."""
    cx, cy = contact
    far = IMP["line_far"]
    polys = []
    for _ in range(count):
        if rng.random() < IMP["meteor_upper_share"]:
            angle = rng.uniform(math.pi, 2 * math.pi)          # screen y is down: upper half
        else:
            angle = rng.uniform(0, math.pi)
        dx, dy = math.cos(angle), math.sin(angle)
        px, py = -dy, dx
        gap = rng.uniform(*IMP["line_gap"]) + (C.METEOR_RADIUS * IMP["meteor_ring"] * 0.6)
        width = rng.uniform(*IMP["line_width"]) * 1.4
        sx, sy = cx + dx * far, cy + dy * far
        tx, ty = cx + dx * gap, cy + dy * gap
        polys.append([(sx + px * width, sy + py * width), (sx - px * width, sy - py * width), (tx, ty)])
    return polys


def _draw_lines(surface: pygame.Surface, polys: list[list[Point]], color: Color) -> None:
    for poly in polys:
        pygame.draw.polygon(surface, color, poly)


def _cracks(rng: random.Random, start: Point, direction: Point, tier: int) -> list[list[Point]]:
    """Jagged lines spreading into the wall from where the enemy will hit it."""
    sx, sy = start
    into = 0.0 if direction[0] >= 0 else math.pi
    lines = []
    for _ in range(IMP["crack_count"] + tier):
        angle = into + rng.uniform(-IMP["crack_spread"], IMP["crack_spread"])
        x, y = sx, sy
        line = [(x, y)]
        for _ in range(rng.randint(*IMP["crack_segments"])):
            angle += rng.uniform(-0.45, 0.45)
            step = rng.uniform(*IMP["crack_step"])
            x, y = x + math.cos(angle) * step, y + math.sin(angle) * step
            line.append((x, y))
            if rng.random() < 0.25:            # a short side branch
                b = angle + rng.choice((-1, 1)) * rng.uniform(0.6, 1.1)
                lines.append([(x, y), (x + math.cos(b) * step * 0.8, y + math.sin(b) * step * 0.8)])
        lines.append(line)
    return lines


def _draw_cracks(surface: pygame.Surface, lines: list[list[Point]], edge: Color, core: Color,
                 wide: bool = False) -> None:
    """Each crack twice: a wide pale edge, then a thin dark core, so it reads on light and
    dark ground alike."""
    for line in lines:
        pygame.draw.lines(surface, edge, False, line, 6 if wide else 5)
    for line in lines:
        pygame.draw.lines(surface, core, False, line, 2)


def _star(surface: pygame.Surface, center: tuple[int, int], direction: Point, color: Color, scale: float) -> None:
    """A sharp four-point star: long arms along the blow, short arms across it."""
    cx, cy = center
    length, height, waist = (IMP["star_length"] * scale, IMP["star_height"] * scale, IMP["star_waist"] * scale)
    dx, dy = direction
    px, py = -dy, dx
    pts = []
    for along, across in ((length, 0), (waist, waist), (0, height), (-waist, waist),
                          (-length, 0), (-waist, -waist), (0, -height), (waist, -waist)):
        pts.append((cx + dx * along + px * across, cy + dy * along + py * across))
    pygame.draw.polygon(surface, color, pts)


def _solid(layer: pygame.Surface, color: Color) -> pygame.Surface:
    """Every drawn pixel of a transparent layer in one flat colour (a silhouette)."""
    mask = pygame.mask.from_surface(layer, 127)
    return mask.to_surface(setcolor=(*color, 255), unsetcolor=(0, 0, 0, 0))


def _gain(surface: pygame.Surface, gain: float) -> None:
    """Multiply every pixel by `gain` (> 1): double by adding a copy, then scale back down."""
    if gain <= 1.0:
        return
    doublings = math.ceil(math.log2(gain))
    for _ in range(doublings):
        surface.blit(surface.copy(), (0, 0), special_flags=pygame.BLEND_RGB_ADD)
    k = round(255 * gain / 2 ** doublings)
    surface.fill((k, k, k), special_flags=pygame.BLEND_RGB_MULT)


def _zoom(image: pygame.Surface, center: tuple[int, int], zoom: float) -> pygame.Surface:
    """Punch-in: cut a smaller rectangle around the contact point and scale it back up."""
    if zoom <= 1.0:
        return image
    w, h = round(C.VIEW_W / zoom), round(C.VIEW_H / zoom)
    x = min(max(center[0] - w // 2, 0), C.VIEW_W - w)
    y = min(max(center[1] - h // 2, 0), C.VIEW_H - h)
    return pygame.transform.smoothscale(image.subsurface((x, y, w, h)), (C.VIEW_W, C.VIEW_H))


def _add_glow(surface: pygame.Surface, center: tuple[int, int], radius: int, color: Color) -> None:
    surface.blit(soft_glow(radius, color), (center[0] - radius, center[1] - radius),
                 special_flags=pygame.BLEND_RGB_ADD)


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
