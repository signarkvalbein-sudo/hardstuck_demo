"""F1 debug overlay: state, velocities, timers, cooldowns, hitboxes, tile grid, fps."""
from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

import config as C
from core.physics import slope_info
from entities.states import CANCELS, State

if TYPE_CHECKING:
    from main import PlayScene


class DebugOverlay:
    def __init__(self) -> None:
        self.visible = False
        self._font: pygame.font.Font | None = None
        self._small: pygame.font.Font | None = None

    def toggle(self) -> None:
        self.visible = not self.visible

    def draw(self, view: pygame.Surface, scene: PlayScene, fps: float, ups: int) -> None:
        if not self.visible:
            return
        if self._font is None:
            self._font = pygame.font.Font(None, 20)
            self._small = pygame.font.Font(None, 16)
        ox, oy = scene.camera.offset
        self._draw_grid(view, ox, oy)
        self._draw_hitboxes(view, ox, oy, scene)
        self._draw_panel(view, self._lines(scene, fps, ups))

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

    def _draw_hitboxes(self, view: pygame.Surface, ox: int, oy: int, scene: PlayScene) -> None:
        p = scene.player
        pygame.draw.rect(view, C.COLOR_DEBUG_BOX, p.rect.move(-ox, -oy), 1)
        fx, fy = p.feet
        color = C.COLOR_DEBUG_BOX if p.on_ground else C.COLOR_DEBUG_PROBE
        pygame.draw.line(view, color, (p.body.x - ox, fy + 1 - oy), (p.body.x + p.body.w - ox, fy + 1 - oy), 2)
        if p.state is State.PUNCH_CHARGE:
            # Where the punch would stop if you released now.
            reach = p.punch_distance(p.charge)
            x = (p.body.x + p.body.w if p.facing > 0 else p.body.x) + p.facing * reach - ox
            pygame.draw.line(view, C.COLOR_DEBUG_PREVIEW, (x, p.body.y - oy), (x, fy - oy), 2)

    def _lines(self, scene: PlayScene, fps: float, ups: int) -> list[str]:
        p, b, inp = scene.player, scene.player.body, scene.input
        tech_age = p.time - p.last_tech_time
        history = "  ".join(f"{name}" for _, name in list(p.history)[-5:])
        slope = slope_info(b, scene.room)
        slope_text = f"downhill {slope[0]:+d}, steep {slope[1]:.2f}" if slope else "-"
        return [
            f"FPS {fps:5.1f}   UPS {ups}",
            f"STATE  {p.state.name}",
            f"  cancels: {CANCELS[p.state]}",
            f"pos {b.x:7.1f} {b.y:6.1f}   tile {int(p.center[0] // C.TILE)},{int(p.center[1] // C.TILE)}",
            f"vx {b.vx:7.1f}   vy {b.vy:7.1f}   ground {p.on_ground}   facing {p.facing:+d}",
            f"charge {p.charge:4.2f}/{C.PUNCH_CHARGE_TIME:.2f}s -> {p.punch_distance(p.charge):4.0f}px"
            f"   dash left {p.punch_left:4.0f}px",
            f"punch cd {p.punch_cd.left:4.2f}   end {p.end_timer.left:4.2f}"
            f"   jump buf {inp.jump_buffer.left:4.2f}   coyote {inp.coyote.left:4.2f}",
            f"slam cd {p.slam_cd.left:4.2f}   rise {p.slam_timer.left:4.2f}"
            f"   land lag {p.slam_land_timer.left:4.2f}   aim {p.slam_aim}",
            f"slope: {slope_text}",
            f"air |vx| peak {p.air_peak_vx:4.0f}   last airtime {p.last_air_peak_vx:4.0f}",
            f"last tech: {p.last_tech}" + (f"  ({tech_age:.1f}s ago)" if p.last_tech != "-" else ""),
            f"history: {history}",
        ]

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
