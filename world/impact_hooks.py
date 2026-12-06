"""The world's side of impact frames: start a sequence, run the return beat's slow-down,
and capture the frame as layers. A mixin for World (see world/travel.py for the idea)."""
from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

import config as C
from combat.impact_frames import ImpactEvent, Layers, build_sequence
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
        self.impact = self.last_impact = build_sequence(
            event, self._capture_layers(), *plan, tracker=self.flash_tracker, now=self.ticks,
            reduced=self.reduce_flashing)
        self.player.impact_cancel.start(C.IMPACT["cancel_window"])
        return True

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
