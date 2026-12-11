"""Impact frames: a split second of stylised ink drawings when a big hit lands.

How it works (Stages IF-1 to IF-3):
1. Combat raises an ImpactEvent when an Empowered punch connects, or when a Meteor Strike
   lands on at least one enemy: who was hit, where on
   screen, which way the blow went, how much damage, and whether the knockback is going
   to end in a wall slam (predicted when the hit lands) or a kill.
2. The ImpactDirector turns the event into a tier (0-3) from a score, lowers it by one if
   the last sequence started less than a second ago (fatigue), and picks the beat recipe.
3. The world draws three layers of the current frame once: `scene` (the normal picture),
   `actors` (player + enemies only) and `terrain` (the room's tiles only).
4. build_sequence() plans the beats. A beat is one still image held for a few 120 Hz
   ticks: dark, silhouette, negative, ink, tint (render/impact_draw.py draws them). Only
   `dark` is drawn at once; the others are drawn one per rendered frame while earlier
   beats are on screen, so the hit's frame doesn't hitch.
5. While those still beats play the world is frozen and key presses wait in the Input
   buffer. The last beat, `return`, is normal play again: the camera shakes, a bloom fades
   at the contact point and time eases from 0 back to full speed for the world (enemies,
   knockback, particles). The player always runs at full speed, so a jump cancel pressed
   during the freeze happens on the first tick of `return`.
6. Flash safety (combat/flash_safety.py): every beat's brightness is measured when it is
   drawn. If showing it would make more than 3 flashes in any second (counting the
   previous sequence too), a negative or ink beat is redrawn as tint, and if even that is
   too much, the previous picture is simply held a little longer.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Callable

import pygame

import config as C
from combat.flash_safety import FlashTracker, luminance
from render.impact_draw import ImpactRenderer, Layers

if TYPE_CHECKING:
    from entities.enemy_base import Enemy

IMP = C.IMPACT
RETURN = "return"

__all__ = ["ImpactEvent", "Layers", "Beat", "ImpactSequence", "ImpactDirector", "build_sequence"]


@dataclass
class ImpactEvent:
    """Everything about one hit that the impact frames react to."""
    kind: str                           # "empowered_punch" or "meteor"
    contact: tuple[float, float]        # where the hit landed, in screen (view) pixels
    direction: tuple[float, float]      # unit vector of the blow
    damage: float                       # including the wall slam bonus if one is coming
    targets: list[Enemy] = field(default_factory=list)
    wall_slam: bool = False
    wall_point: tuple[float, float] | None = None   # where the wall slam will land (screen px)
    kill: bool = False
    boss: bool = False
    seed: int = 0
    camera: tuple[int, int] = (0, 0)    # camera offset when it happened (screen -> world)
    area: int = 1                       # the room's area: paper and ink tones (IF-4)

    @property
    def world_contact(self) -> tuple[float, float]:
        return self.contact[0] + self.camera[0], self.contact[1] + self.camera[1]


@dataclass
class Beat:
    name: str
    ticks: int
    image: pygame.Surface | None = None   # None until drawn (and always None for `return`)
    render_ms: float = 0.0
    start: int = 0                        # world tick it starts showing on
    lum: float = 0.0                      # measured brightness (flash safety)
    swapped: str = ""                     # what it was before flash safety changed it

    @property
    def still(self) -> bool:
        return self.name != RETURN


class ImpactSequence:
    """Plays the beats tick by tick. The world is frozen during the still beats."""

    def __init__(self, event: ImpactEvent, beats: list[Beat], renderer: ImpactRenderer,
                 tier: int, raw_tier: int, score: float, tracker: FlashTracker | None = None) -> None:
        self.event = event
        self.beats = beats
        self.renderer = renderer
        self.tier = tier                  # after fatigue
        self.raw_tier = raw_tier          # before fatigue
        self.score = score
        self.total = sum(b.ticks for b in beats)
        self.ticks = 0
        self.return_started = False
        self._rest_this_frame = False     # the hit's frame already drew `dark`: draw nothing more
        self.tracker = tracker or FlashTracker()
        self.on_beat: Callable[[str], None] | None = None   # sound hooks: called as a beat starts
        self.flashes = 0                  # most flashes in any second so far (F1 overlay)

    # --- playing --------------------------------------------------------------------
    @property
    def done(self) -> bool:
        return self.ticks >= self.total

    @property
    def fatigued(self) -> bool:
        return self.tier < self.raw_tier

    def tick(self) -> None:
        before = self.current()
        self.ticks += 1
        after = self.current()
        if after is not None and after is not before and self.on_beat is not None:
            self.on_beat(after.name)

    def _locate(self) -> tuple[Beat | None, int]:
        """The beat playing now and how many ticks into it we are."""
        t = self.ticks
        for beat in self.beats:
            if t < beat.ticks:
                return beat, t
            t -= beat.ticks
        return None, 0

    def current(self) -> Beat | None:
        return self._locate()[0]

    @property
    def frozen(self) -> bool:
        """True while a still beat is showing (the world must not move)."""
        beat = self.current()
        return beat is not None and beat.still

    @property
    def in_return(self) -> bool:
        beat = self.current()
        return beat is not None and not beat.still

    @property
    def return_progress(self) -> float:
        """0 at the start of the return beat, 1 at its end."""
        beat, into = self._locate()
        if beat is None:
            return 1.0
        if beat.still:
            return 0.0
        return into / max(1, beat.ticks)

    def time_scale(self) -> float:
        """How fast the world runs during `return`: eases from 0 back to 1."""
        if not self.in_return:
            return 1.0
        return self.return_progress ** IMP["return_ease"]

    # --- drawing the beats one per frame ---------------------------------------------
    def _render(self, beat: Beat) -> None:
        """Draw a beat, measure it, and keep it within the flash limit."""
        t0 = time.perf_counter()
        beat.image = self.renderer.render(beat.name)
        beat.lum = luminance(beat.image)
        if self.tracker.would_exceed(beat.start, beat.lum) and beat.name in ("negative", "ink"):
            beat.swapped, beat.name = beat.name, "tint"
            beat.image = self.renderer.render("tint")
            beat.lum = luminance(beat.image)
        if self.tracker.would_exceed(beat.start, beat.lum):
            prev = self._previous_image(beat)             # hold the last picture instead
            beat.swapped = beat.swapped or beat.name
            beat.name = "hold"
            beat.image, beat.lum = prev
        self.tracker.add(beat.start, beat.lum)
        self.flashes = max(self.flashes, self.tracker.flashes())
        beat.render_ms = (time.perf_counter() - t0) * 1000

    def _previous_image(self, beat: Beat) -> tuple[pygame.Surface, float]:
        i = self.beats.index(beat)
        for b in reversed(self.beats[:i]):
            if b.image is not None:
                return b.image, b.lum
        return self.renderer.layers.scene, luminance(self.renderer.layers.scene)

    def prepare(self) -> None:
        """Called once per rendered frame: make sure the beat on screen is drawn; if it
        already is, draw the next missing one. At most one beat per frame."""
        if self._rest_this_frame:
            self._rest_this_frame = False
            return
        beat = self.current()
        if beat is not None and beat.still and beat.image is None:
            self._render(beat)
            return
        for b in self.beats:
            if b.still and b.image is None:
                self._render(b)
                return

    @property
    def render_ms(self) -> float:
        return sum(b.render_ms for b in self.beats)

    @property
    def max_render_ms(self) -> float:
        return max((b.render_ms for b in self.beats), default=0.0)


class ImpactDirector:
    """Decides whether a sequence plays and which beats it gets (tier and fatigue)."""

    def __init__(self) -> None:
        self.last_start = -10 ** 9        # tick the current/last sequence started
        self.prev_start = -10 ** 9        # tick the one before that started

    @staticmethod
    def score(event: ImpactEvent) -> float:
        w = IMP["score"]
        s = event.damage / w["damage_div"]
        s += w["extra_target"] * max(0, len(event.targets) - 1)
        s += w["wall_slam"] * event.wall_slam
        s += w["kill"] * event.kill
        s += w["boss"] * event.boss
        return s

    @staticmethod
    def tier_for(score: float) -> int:
        low, high = IMP["tier_thresholds"]
        return 1 if score < low else 2 if score < high else 3

    def plan(self, event: ImpactEvent, now: int, playing: ImpactSequence | None) -> tuple[int, int, float] | None:
        """(tier, raw tier, score) for a new sequence, or None if it shouldn't play.
        `now` is the world's tick counter."""
        if not IMP["enabled"] or not event.targets:
            return None
        score = self.score(event)
        raw = self.tier_for(score)
        if now == self.last_start:
            # Two impacts in the same tick: only the stronger one plays.
            if playing is not None and raw <= playing.raw_tier:
                return None
            since = now - self.prev_start
        else:
            since = now - self.last_start
            self.prev_start = self.last_start
        self.last_start = now
        tier = raw
        if since < IMP["min_seconds_between"] * C.UPDATE_HZ:
            tier = max(0, raw - 1)        # fatigue: a second impact right after is shorter
        if event.boss:                    # the boss always gets a proper sequence
            tier = max(tier, IMP["boss_min_tier"])
            raw = max(raw, tier)
        return tier, raw, score

    @staticmethod
    def recipe(kind: str, tier: int, reduced: bool = False) -> list[tuple[str, int]]:
        """The beats for this attack and tier. Reduce flashing turns negative and ink into
        tint (two tints in a row become one longer tint)."""
        beats = list(IMP["meteor_recipes" if kind == "meteor" else "recipes"][tier])
        if not reduced:
            return beats
        out: list[tuple[str, int]] = []
        for name, ticks in beats:
            name = "tint" if name in ("negative", "ink") else name
            if out and out[-1][0] == name:
                out[-1] = (name, out[-1][1] + ticks)
            else:
                out.append((name, ticks))
        return out


def build_sequence(event: ImpactEvent, layers: Layers, tier: int, raw_tier: int, score: float,
                   tracker: FlashTracker | None = None, now: int = 0, reduced: bool = False) -> ImpactSequence:
    """Plan the beats for this tier and draw the first one (`dark`) right away; the rest
    are drawn by ImpactSequence.prepare(), one per rendered frame. `now` is the world tick
    the sequence starts on (for the flash history)."""
    tracker = tracker or FlashTracker()
    renderer = ImpactRenderer(event, layers, tier, reduced)
    beats = []
    start = now
    for name, ticks in ImpactDirector.recipe(event.kind, tier, reduced):
        beats.append(Beat(name, ticks, start=start))
        start += ticks
    # The flash history: forget what an interrupted sequence still planned, then the normal
    # picture just before the hit, and the normal picture again when `return` starts.
    tracker.truncate(now)
    normal = luminance(layers.scene)
    tracker.add(now - 1, normal)
    tracker.add(beats[-1].start, normal)
    seq = ImpactSequence(event, beats, renderer, tier, raw_tier, score, tracker)
    seq.prepare()
    seq._rest_this_frame = True           # capture + dark already cost this frame enough
    return seq
