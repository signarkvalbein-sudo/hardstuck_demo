"""The world's side of impact frames: start a sequence, run the return beat's slow-down,
and capture the frame as layers. A mixin for World (see world/travel.py for the idea)."""
from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

import config as C
from combat.impact_frames import ImpactEvent, Layers, build_sequence
from core.audio import sfx
from render.art import draw_player
from render.art_enemies import draw_enemy
from render.props import draw_walls

if TYPE_CHECKING:
    from world.world import World


class ImpactMixin:
    def start_impact(self: World, event: ImpactEvent) -> bool:
        """Ask the director for a tier, capture the frame in layers and start the sequence.
        Returns True if a sequence started."""
        plan = self.impact_director.plan(event, self.ticks, self.impact)
        if plan is None:
            return False
        event.area = self.room.info.area
        self.impact = self.last_impact = build_sequence(
            event, self._capture_layers(), *plan, tracker=self.flash_tracker, now=self.ticks,
            reduced=self.reduce_flashing)
        self.impact.on_beat = self._impact_beat_sound
        self._impact_beat_sound("dark")
        self.player.impact_cancel.start(C.IMPACT["cancel_window"])
        return True

    def _impact_beat_sound(self: World, beat: str) -> None:
        """Sound hooks on the beats: dark ducks everything else, the silhouette is a sharp hit,
        and the return is the boom (bigger for higher tiers)."""
        imp, tier = C.IMPACT, self.impact.tier if self.impact else 1
        if beat == "dark":
            sfx.duck(imp["duck_level"], imp["duck_time"])
            sfx.play("impact_dark", priority=True)
        elif beat == "silhouette":
            sfx.play("impact_hit", priority=True)
        elif beat == "return":
            sfx.play("impact_boom", 0.6 + 0.15 * tier, priority=True)

    def start_screen_flash(self: World, seconds: float) -> None:
        """A plain full-screen white flash (meteor landing without a sequence): counted by the
        flash limiter, skipped with Reduce flashing or when it would break the limit."""
        tracker, imp = self.flash_tracker, C.IMPACT
        if self.reduce_flashing or tracker.would_exceed(self.ticks, imp["screen_flash_luminance"]):
            return
        tracker.add(self.ticks, imp["screen_flash_luminance"])
        tracker.add(self.ticks + round(seconds * C.UPDATE_HZ), imp["normal_luminance"])
        self.screen_flash.start(seconds)

    def _world_time_scale(self: World) -> float:
        """Advance the return beat; the world (not the player) runs this much slower."""
        seq = self.impact
        if seq is None or not seq.in_return:
            return 1.0
        scale = seq.time_scale()
        seq.tick()
        if seq.done:
            self.impact = None
        return scale

    def _capture_layers(self: World) -> Layers:
        ox, oy = self.camera.offset
        scene = pygame.Surface((C.VIEW_W, C.VIEW_H)).convert()
        self._draw_scene(scene, ox, oy)
        actors = pygame.Surface((C.VIEW_W, C.VIEW_H), pygame.SRCALPHA)
        for enemy in self.enemies:
            draw_enemy(actors, enemy, ox, oy)
        draw_player(actors, self.player, ox, oy)
        terrain = pygame.Surface((C.VIEW_W, C.VIEW_H), pygame.SRCALPHA)
        self.layers.draw_play(terrain, ox, oy)
        draw_walls(terrain, self.room, self.palette, ox, oy)
        return Layers(scene, actors, terrain)
