"""One room: a tile grid built from a text map, its spawn points and its labels.

Legend:  #  solid    .  air    P  player start    S  checkpoint (respawn point)
Spawn letters sit in the air tile right above the floor they stand on.
"""
from __future__ import annotations

from dataclasses import dataclass

import pygame

import config as C

# Stage 1 test room (92 x 20 tiles). Left to right:
#   start floor | 10-tile gap | landing | 18-tile gap | landing, 3-tall pillar,
#   4-tile ledge | right wall. The gaps are bottomless pits.
TEST_ROOM = [
    "############################################################################################",
    "#..........................................................................................#",
    "#..........................................................................................#",
    "#..........................................................................................#",
    "#..........................................................................................#",
    "#..........................................................................................#",
    "#..........................................................................................#",
    "#..........................................................................................#",
    "#..........................................................................................#",
    "#..........................................................................................#",
    "#..........................................................................................#",
    "#.......................................................................########...........#",
    "#..............................................................##.......########...........#",
    "#..............................................................##.......########...........#",
    "#..P.......................S.............................S.....##.......########...........#",
    "###############..........############..................#####################################",
    "###############..........############..................#####################################",
    "###############..........############..................#####################################",
    "###############..........############..................#####################################",
    "###############..........############..................#####################################",
]

# (column, row, text) painted into the room as signs for testing.
TEST_LABELS = [
    (2, 9, "A/D run   SPACE jump   hold J, release: Rocket Punch"),
    (2, 10, "F1 debug overlay   R respawn   ESC quit"),
    (15, 12, "10-tile gap: punch"),
    (38, 11, "18-tile gap:"),
    (38, 12, "punch + jump cancel"),
    (59, 9, "punch the pillar"),
    (72, 8, "4-tile ledge: full jump"),
    (81, 12, "punch wall"),
]


@dataclass
class Spawn:
    x: float    # top-left of the player's body when standing here
    y: float


class Room:
    def __init__(self, rows: list[str], labels: list[tuple[int, int, str]] | None = None) -> None:
        if len({len(r) for r in rows}) != 1:
            raise ValueError("every row of a room must have the same length")
        self.rows = len(rows)
        self.cols = len(rows[0])
        self.pixel_w = self.cols * C.TILE
        self.pixel_h = self.rows * C.TILE
        self.labels = labels or []
        self._solid = [[ch == "#" for ch in row] for row in rows]
        self.spawns: list[Spawn] = []
        self.start: Spawn | None = None
        for r, row in enumerate(rows):
            for c, ch in enumerate(row):
                if ch in "PS":
                    spawn = Spawn(c * C.TILE + (C.TILE - C.PLAYER_W) / 2, (r + 1) * C.TILE - C.PLAYER_H)
                    self.spawns.append(spawn)
                    if ch == "P":
                        self.start = spawn
        if self.start is None:
            raise ValueError("a room needs a 'P' start tile")
        self.spawns.sort(key=lambda s: s.x)
        self._surface: pygame.Surface | None = None   # built on first draw, once

    def is_solid(self, col: int, row: int) -> bool:
        # Outside the sides and top counts as wall; below the bottom is open (pits).
        if col < 0 or col >= self.cols or row < 0:
            return True
        if row >= self.rows:
            return False
        return self._solid[row][col]

    def checkpoint_for(self, x: float) -> Spawn:
        """The last spawn point at or left of x."""
        best = self.spawns[0]
        for spawn in self.spawns:
            if spawn.x <= x:
                best = spawn
        return best

    # --- drawing -----------------------------------------------------------------
    def _render(self) -> pygame.Surface:
        """Pre-render the static tiles into one surface so each frame is a single blit."""
        surf = pygame.Surface((self.pixel_w, self.pixel_h)).convert()
        surf.fill(C.COLOR_BG)
        t = C.TILE
        for r in range(self.rows):
            for c in range(self.cols):
                if not self._solid[r][c]:
                    continue
                pygame.draw.rect(surf, C.COLOR_TILE, (c * t, r * t, t, t))
                # Light the edges that face air so platforms read clearly.
                if not self.is_solid(c, r - 1):
                    pygame.draw.line(surf, C.COLOR_TILE_EDGE, (c * t, r * t), (c * t + t - 1, r * t), 3)
                if not self.is_solid(c - 1, r):
                    pygame.draw.line(surf, C.COLOR_TILE_EDGE, (c * t, r * t), (c * t, r * t + t - 1), 2)
                if not self.is_solid(c + 1, r):
                    pygame.draw.line(surf, C.COLOR_TILE_EDGE, (c * t + t - 1, r * t), (c * t + t - 1, r * t + t - 1), 2)
        font = pygame.font.Font(None, 22)
        for c, r, text in self.labels:
            surf.blit(font.render(text, True, C.COLOR_LABEL), (c * t, r * t + 8))
        return surf

    def draw(self, surface: pygame.Surface, ox: int, oy: int) -> None:
        if self._surface is None:
            self._surface = self._render()
        surface.blit(self._surface, (-ox, -oy))
