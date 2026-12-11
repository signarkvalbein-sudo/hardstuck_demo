"""F1 debug overlay: state, velocities, timers, cooldowns, hitboxes, damage numbers, fps."""
from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

import config as C
from combat.hitbox import player_hitboxes
from core.physics import slope_info
from entities.states import CANCELS, State

if TYPE_CHECKING:
    from world.world import World


class DebugOverlay:
    PEAK_WINDOW = 3.0                   # s: the frame-time peak covers this long

    def __init__(self) -> None:
        self.visible = False
        self._font: pygame.font.Font | None = None
        self._small: pygame.font.Font | None = None
        self._big: pygame.font.Font | None = None
        self.frame_ms = 0.0
        self.peak_ms = 0.0              # worst frame in the window
        self._peak_age = 0.0
        self.impact_peak_ms = 0.0       # worst frame while the last impact's still beats played
        self._impact_seen: object = None

    def toggle(self) -> None:
        self.visible = not self.visible

    def _track_frame_time(self, world: World, ms: float) -> None:
        """Keep the worst frame time (always, so it's right when F1 is opened)."""
        self.frame_ms = ms
        self._peak_age += ms / 1000 if ms else 1 / 144
        if ms >= self.peak_ms or self._peak_age > self.PEAK_WINDOW:
            self.peak_ms, self._peak_age = ms, 0.0
        # Worst frame during the last sequence. get_rawtime reports the frame before, so
        # the frame that started the sequence (capture + dark beat) is counted too.
        seq = world.impact
        if seq is not None:
            if seq is not self._impact_seen:
                self._impact_seen, self.impact_peak_ms = seq, 0.0
            self.impact_peak_ms = max(self.impact_peak_ms, ms)

    def draw(self, view: pygame.Surface, world: World, fps: float, ups: int, frame_ms: float = 0.0) -> None:
        self._track_frame_time(world, frame_ms)
        if not self.visible:
            return
        if self._font is None:
            self._font = pygame.font.Font(None, 20)
            self._small = pygame.font.Font(None, 16)
            self._big = pygame.font.Font(None, 30)
        ox, oy = world.camera.offset
        self._draw_grid(view, ox, oy)
        self._draw_hitboxes(view, ox, oy, world)
        self._draw_damage_numbers(view, ox, oy, world)
        self._draw_panel(view, self._lines(world, fps, ups))

    def _draw_grid(self, view: pygame.Surface, ox: int, oy: int) -> None:
        """Faint tile grid with column numbers, so you can measure gaps and distances."""
        t = C.TILE
        for col in range(ox // t, (ox + C.VIEW_W) // t + 1):
            x = col * t - ox
            pygame.draw.line(view, C.COLOR_DEBUG_GRID, (x, 0), (x, C.VIEW_H))
            if col % 5 == 0:
                view.blit(self._small.render(str(col), True, C.COLOR_DEBUG_GRID_TEXT), (x + 2, C.VIEW_H - 14))
        for row in range(oy // t, (oy + C.VIEW_H) // t + 1):
            y = row * t - oy
            pygame.draw.line(view, C.COLOR_DEBUG_GRID, (0, y), (C.VIEW_W, y))

    def _draw_hitboxes(self, view: pygame.Surface, ox: int, oy: int, world: World) -> None:
        p = world.player
        pygame.draw.rect(view, C.COLOR_DEBUG_BOX, p.rect.move(-ox, -oy), 1)
        fx, fy = p.feet
        color = C.COLOR_DEBUG_BOX if p.on_ground else C.COLOR_DEBUG_PROBE
        pygame.draw.line(view, color, (p.body.x - ox, fy + 1 - oy), (p.body.x + p.body.w - ox, fy + 1 - oy), 2)
        if p.state is State.PUNCH_CHARGE:
            # Where the punch would stop if you released now.
            reach = p.punch_distance(p.charge)
            x = (p.body.x + p.body.w if p.facing > 0 else p.body.x) + p.facing * reach - ox
            pygame.draw.line(view, C.COLOR_DEBUG_PREVIEW, (x, p.body.y - oy), (x, fy - oy), 2)
        for box in player_hitboxes(p):                          # white: player attacks
            pygame.draw.rect(view, C.COLOR_WHITE, box.rect.move(-ox, -oy), 1)
        for enemy in world.enemies:                             # green: hurtbox, orange: contact
            pygame.draw.rect(view, C.COLOR_DEBUG_BOX, enemy.hurtbox.move(-ox, -oy), 1)
            smash = getattr(enemy, "smash_rect", None)
            if smash is not None:
                pygame.draw.rect(view, C.COLOR_DANGER_HOT, smash.move(-ox, -oy), 2)
            if enemy.contact_active:
                contact = enemy.hurtbox.inflate(-2 * C.CONTACT_SHRINK, -2 * C.CONTACT_SHRINK)
                pygame.draw.rect(view, C.COLOR_DANGER, contact.move(-ox, -oy), 1)
            label = f"{enemy.state.name} {enemy.hp:.0f}"
            view.blit(self._small.render(label, True, C.COLOR_DEBUG_TEXT),
                      (enemy.body.x - ox - 10, enemy.body.y - oy - 26))

    def _draw_damage_numbers(self, view: pygame.Surface, ox: int, oy: int, world: World) -> None:
        for num in world.damage_numbers:
            font = self._big if num.big else self._font
            color = C.COLOR_DAMAGE_WALL if num.big else C.COLOR_DAMAGE_TEXT
            text = font.render(f"{num.value:.0f}", True, color)
            view.blit(text, (num.x - ox - text.get_width() / 2, num.y - oy))

    def _lines(self, world: World, fps: float, ups: int) -> list[str]:
        p, b, inp = world.player, world.player.body, world.input
        h = p.health
        tech_age = p.time - p.last_tech_time
        history = "  ".join(f"{name}" for _, name in list(p.history)[-5:])
        slope = slope_info(b, world.room)
        slope_text = f"downhill {slope[0]:+d}, steep {slope[1]:.2f}" if slope else "-"
        return [
            f"FPS {fps:5.1f}   UPS {ups}   hit-stop {world.hitstop.ticks}   hurt dim {world.hurt_dim.left:4.2f}",
            f"frame ms {self.frame_ms:4.1f}   peak {self.peak_ms:4.1f} (last {self.PEAK_WINDOW:.0f} s)"
            f"   during last impact {self.impact_peak_ms:4.1f}"
            f"   F2 test mode (Empowered, no punch cd): {'ON' if world.debug_empower else 'off'}",
            *self._impact_lines(world),
            f"room {world.room.id} ({world.room.info.name}, area {world.room.info.area})"
            f"   abilities {','.join(sorted(p.abilities))}   F3 unlock all   F4 test room",
            f"ghost {world.save.ghost.room + ' ' + str(world.save.ghost.currency) if world.save.ghost else '-'}"
            f"   bench {world.save.bench_room or '-'}   maps {world.save.maps}   visited {len(world.save.visited)}"
            f"   fade {world.fade.phase or '-'}",
            f"meteor {p.meteor_meter:4.0f}/{C.METEOR_METER_MAX:.0f} (F5 fill)   zoom {world.zoom:4.2f}"
            f"   target x {p.meteor_x:5.0f}   timer {p.meteor_timer.left:4.2f}" + self._boss_text(world),
            f"STATE  {p.state.name}",
            f"  cancels: {CANCELS[p.state]}",
            f"pos {b.x:7.1f} {b.y:6.1f}   tile {int(p.center[0] // C.TILE)},{int(p.center[1] // C.TILE)}",
            f"vx {b.vx:7.1f}   vy {b.vy:7.1f}   ground {p.on_ground}   facing {p.facing:+d}",
            f"charge {p.charge:4.2f}/{C.PUNCH_CHARGE_TIME:.2f}s -> {p.punch_distance(p.charge):4.0f}px"
            f"   dash left {p.punch_left:4.0f}px",
            f"punch cd {p.punch_cd.left:4.2f}   end {p.end_timer.left:4.2f}"
            f"   jump buf {inp.jump_buffer.left:4.2f}   coyote {inp.coyote.left:4.2f}",
            f"slam cd {p.slam_cd.left:4.2f}"
            f"   land lag {p.slam_land_timer.left:4.2f}   aim {p.slam_aim}",
            f"hp {h.hp:5.1f} ({h.masks}/{C.PLAYER_MASKS} masks)   overhealth {h.overhealth:5.1f}"
            f"   decay in {h.decay_delay.left:4.2f}   invuln {h.invuln.left:4.2f}",
            f"block {p.block_timer.left:4.2f}   block cd {p.block_cd.left:4.2f}"
            f"   absorbed {p.absorbed:5.1f}/{C.EMPOWER_THRESHOLD:.0f}   empowered {p.empowered.left:4.2f}",
            f"cannon {p.cannon_shots}/{C.CANNON_SHOTS}   reload {p.cannon_reload.left:4.2f}"
            f"   enemies {len(world.enemies)}   currency {world.currency}"
            f"   pellets {len(world.pellets)}   quake waves {len(world.quakes)}"
            f"   melee {p.melee_dir} combo {p.melee_combo} cd {p.melee_cd.left:4.2f}",
            f"slope: {slope_text}",
            f"air |vx| peak {p.air_peak_vx:4.0f}   last airtime {p.last_air_peak_vx:4.0f}",
            f"last tech: {p.last_tech}" + (f"  ({tech_age:.1f}s ago)" if p.last_tech != "-" else ""),
            f"history: {history}",
        ]

    @staticmethod
    def _boss_text(world: World) -> str:
        arena = world.arena
        if arena is None:
            return ""
        boss = arena.boss
        if boss is None:
            return f"   arena {arena.state}"
        return (f"   arena {arena.state}   boss {boss.mode} ({boss.mode_timer.left:4.2f})"
                f"   hp {boss.hp:5.0f}   phase {boss.phase}   next {boss.step % 4}")

    @staticmethod
    def _impact_lines(world: World) -> list[str]:
        """Impact frames: tier and why, current beat and tick, render time per beat."""
        seq = world.impact or world.last_impact
        if seq is None:
            return ["impact: -"]
        beat = world.impact.current() if world.impact else None
        name = f"{beat.name} {seq.ticks}/{seq.total}" if beat else "done"
        ev = seq.event
        why = [f"dmg {ev.damage:.0f}", f"targets {len(ev.targets)}"]
        why += ["wall slam"] * ev.wall_slam + ["kill"] * ev.kill
        fatigue = f" (fatigue, was {seq.raw_tier})" if seq.fatigued else ""
        renders = " ".join(f"{b.name}{'<-' + b.swapped if b.swapped else ''} {b.render_ms:.1f}"
                           for b in seq.beats if b.still)
        reduced = "   reduce flashing" if world.reduce_flashing else ""
        return [f"impact: {ev.kind} tier {seq.tier}{fatigue}   score {seq.score:.2f} ({', '.join(why)})"
                f"   {name}   {seq.total * 1000 // C.UPDATE_HZ} ms",
                f"  render ms: {renders}   (max {seq.max_render_ms:.1f})",
                f"  flashes (any 1 s): {seq.flashes} / {C.IMPACT['max_flashes_per_second']}{reduced}"]

    def _draw_panel(self, view: pygame.Surface, lines: list[str]) -> None:
        rendered = [self._font.render(line, True, C.COLOR_DEBUG_TEXT) for line in lines]
        w = max(s.get_width() for s in rendered) + 16
        h = sum(s.get_height() + 2 for s in rendered) + 12
        panel = pygame.Surface((w, h), pygame.SRCALPHA)
        panel.fill((0, 0, 0, 170))
        y = 6
        for surf in rendered:
            panel.blit(surf, (8, y))
            y += surf.get_height() + 2
        view.blit(panel, (C.VIEW_W - w - 8, 8))
