"""One room: a tile grid built from a text map, its spawn points and its labels.

Legend:
    #  solid                .  air
    /  45° slope up to the right        \\  45° slope down to the right
    r  22.5° up-right, lower half       R  22.5° up-right, upper half
    F  22.5° down-right, upper half     f  22.5° down-right, lower half
    [  stairs up to the right (45°)     ]  stairs down to the right (45°)
    P  player start         S  checkpoint (respawn point)
    w  walker enemy         b  flyer enemy (hovers where it is placed)    h  heavy enemy
Spawn letters sit in the air tile right above the floor they stand on.
A slope tile needs a solid tile under it.
"""
from __future__ import annotations

from dataclasses import dataclass

import pygame

import config as C

# Surface height in px above the tile's bottom at its (left edge, right edge).
SLOPES: dict[str, tuple[float, float]] = {
    "/": (0, 32), "\\": (32, 0),
    "r": (0, 16), "R": (16, 32),
    "F": (32, 16), "f": (16, 0),
    "[": (0, 32), "]": (32, 0),
}
STAIRS = "[]"
ENEMY_LETTERS = "wbh"

# Test room (157 x 36 tiles). Left to right:
#   Stage 1: start | 10-tile gap | 18-tile gap | pillar | 3-tile ledge
#   Stage 2: slope valley (45° down, 22.5° up) | stairs valley | 17-tile ledge.
# The gaps are bottomless pits.
TEST_ROOM = [
    "#############################################################################################################################################################",
    "#...........................................................................................................................................................#",
    "#...........................................................................................................................................................#",
    "#...........................................................................................................................................................#",
    "#...........................................................................................................................................................#",
    "#...........................................................................................................................................................#",
    "#...........................................................................................................................................................#",
    "#...........................................................................................................................................................#",
    "#...........................................................................................................................................................#",
    "#...........................................................................................................................................................#",
    "#...........................................................................................................................................................#",
    "#......................................................................................................................................................S....#",
    "#...................................................................................................................................................#########",
    "#...................................................................................................................................................#########",
    "#...................................................................................................................................................#########",
    "#...................................................................................................................................................#########",
    "#...................................................................................................................................................#########",
    "#...................................................................................................................................................#########",
    "#...................................................................................................................................................#########",
    "#...................................................................................................................................................#########",
    "#...................................................................................................................................................#########",
    "#...................................................................................................................................................#########",
    "#...................................................................................................................................................#########",
    "#.....................................................................................b...............................................b.............#########",
    "#.............................b.....................................................................................................................#########",
    "#...................................................................................................................................................#########",
    "#..............................................................##.......########....................................................................#########",
    "#..............................................................##.......########....................................................................#########",
    "#..P......w................S.............................S.....##...w...########....w...Sh.....................................S..h.........w.......#########",
    "###############..........############..................#####################################\\.............rR####]..........[#################################",
    "###############..........############..................######################################\\..........rR#######]........[##################################",
    "###############..........############..................#######################################\\.......rR##########]......[###################################",
    "###############..........############..................########################################\\.w..rR#############]....[####################################",
    "###############..........############..................######################################################################################################",
    "###############..........############..................######################################################################################################",
    "###############..........############..................######################################################################################################",
]

# (column, row, text) painted into the room as signs for testing.
TEST_LABELS = [
    (2, 23, "A/D run   SPACE jump   hold J, release: Rocket Punch"),
    (2, 24, "K: Seismic Slam towards the pointer   U / left click: Hand Cannon"),
    (2, 25, "hold L / right click: Power Block   F1 debug   R respawn + reset enemies"),
    (15, 26, "10-tile gap: punch"),
    (38, 25, "18-tile gap:"),
    (38, 26, "punch + jump cancel"),
    (59, 23, "punch the pillar"),
    (72, 23, "3-tile ledge: jump"),
    (90, 23, "slopes: walk, slam onto them to slide"),
    (90, 24, "hold SPACE as a slam lands: bhop"),
    (111, 26, "stairs"),
    (122, 21, "heavy: block its smash to get Empowered"),
    (128, 22, "17-tile ledge:"),
    (128, 23, "jump, aim straight up, K,"),
    (128, 24, "J during the rise = slam cancel"),
    (149, 9, "made it"),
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
        self._chars = rows
        self._solid = [[ch == "#" for ch in row] for row in rows]
        self.spawns: list[Spawn] = []
        self.start: Spawn | None = None
        # (letter, tile-centre x, tile-bottom y) for each enemy.
        self.enemy_spawns: list[tuple[str, float, float]] = []
        for r, row in enumerate(rows):
            for c, ch in enumerate(row):
                if ch in ENEMY_LETTERS:
                    self.enemy_spawns.append((ch, (c + 0.5) * C.TILE, (r + 1) * C.TILE))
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

    def slope_at(self, col: int, row: int) -> tuple[float, float] | None:
        if 0 <= col < self.cols and 0 <= row < self.rows:
            return SLOPES.get(self._chars[row][col])
        return None

    def checkpoint_for(self, x: float, y: float) -> Spawn:
        """The closest spawn point at or left of x that is not far above you."""
        best = self.spawns[0]
        for spawn in self.spawns:
            if spawn.x <= x and spawn.y >= y - C.TILE * 2:
                best = spawn
        return best

    # --- drawing -----------------------------------------------------------------
    def _render(self) -> pygame.Surface:
        """Pre-render the static tiles into one surface so each frame is a single blit."""
        surf = pygame.Surface((self.pixel_w, self.pixel_h)).convert()
        surf.fill(C.COLOR_BG)
        for r in range(self.rows):
            for c in range(self.cols):
                if self._solid[r][c]:
                    self._draw_solid(surf, c, r)
                elif self._chars[r][c] in SLOPES:
                    self._draw_slope(surf, c, r, self._chars[r][c])
        font = pygame.font.Font(None, 22)
        for c, r, text in self.labels:
            surf.blit(font.render(text, True, C.COLOR_LABEL), (c * C.TILE, r * C.TILE + 8))
        return surf

    def _draw_solid(self, surf: pygame.Surface, c: int, r: int) -> None:
        t = C.TILE
        x, y = c * t, r * t
        pygame.draw.rect(surf, C.COLOR_TILE, (x, y, t, t))
        # Light the edges that face air so platforms read clearly.
        if self._open(c, r - 1):
            pygame.draw.line(surf, C.COLOR_TILE_EDGE, (x, y), (x + t - 1, y), 3)
        if self._open(c - 1, r):
            pygame.draw.line(surf, C.COLOR_TILE_EDGE, (x, y), (x, y + t - 1), 2)
        if self._open(c + 1, r):
            pygame.draw.line(surf, C.COLOR_TILE_EDGE, (x + t - 1, y), (x + t - 1, y + t - 1), 2)

    def _open(self, c: int, r: int) -> bool:
        """Air (not solid and not a slope) — the edges facing it get a highlight."""
        return not self.is_solid(c, r) and self.slope_at(c, r) is None

    def _draw_slope(self, surf: pygame.Surface, c: int, r: int, ch: str) -> None:
        t = C.TILE
        x, bottom = c * t, (r + 1) * t
        left, right = SLOPES[ch]
        top_l, top_r = (x, bottom - left), (x + t - 1, bottom - right)
        pygame.draw.polygon(surf, C.COLOR_TILE, [top_l, top_r, (x + t - 1, bottom), (x, bottom)])
        if ch in STAIRS:
            # Stairs collide like a 45° slope but are drawn as four steps.
            step = t // 4
            for i in range(4):
                sx = x + i * step
                h_l = left + (right - left) * i / 4
                h_r = left + (right - left) * (i + 1) / 4
                tread = bottom - max(h_l, h_r)
                pygame.draw.rect(surf, C.COLOR_TILE, (sx, tread, step, bottom - tread))
                pygame.draw.line(surf, C.COLOR_TILE_EDGE, (sx, tread), (sx + step - 1, tread), 2)
        else:
            pygame.draw.line(surf, C.COLOR_TILE_EDGE, top_l, top_r, 3)

    def draw(self, surface: pygame.Surface, ox: int, oy: int) -> None:
        if self._surface is None:
            self._surface = self._render()
        surface.blit(self._surface, (-ox, -oy))
