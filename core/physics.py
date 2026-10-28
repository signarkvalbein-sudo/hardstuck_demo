"""Axis-aligned box (AABB) movement against the tile grid.

We move along X first and push out of any wall we entered, then along Y and push
out of floors and ceilings. Resolving one axis at a time keeps corners simple and
stops the player snagging on the seams between tiles.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Protocol

import config as C

EPS = 1e-4          # keeps a box that exactly touches a tile from counting as inside it
MAX_SUBSTEP = C.TILE / 2  # never move further than this in one go, so nothing tunnels


class TileGrid(Protocol):
    def is_solid(self, col: int, row: int) -> bool: ...


@dataclass
class Body:
    """A moving box. (x, y) is the top-left corner."""
    x: float
    y: float
    w: int
    h: int
    vx: float = 0.0
    vy: float = 0.0


@dataclass
class MoveResult:
    hit_x: int = 0          # -1 hit a wall on the left, +1 on the right, 0 none
    hit_floor: bool = False
    hit_ceiling: bool = False


def _tiles(lo: float, size: float) -> range:
    """Tile indices covered by the span [lo, lo + size)."""
    return range(math.floor(lo / C.TILE), math.floor((lo + size - EPS) / C.TILE) + 1)


def _move_x(body: Body, dx: float, grid: TileGrid) -> int:
    body.x += dx
    rows = _tiles(body.y, body.h)
    if dx > 0:
        col = math.floor((body.x + body.w - EPS) / C.TILE)
        if any(grid.is_solid(col, r) for r in rows):
            body.x = col * C.TILE - body.w
            return 1
    elif dx < 0:
        col = math.floor(body.x / C.TILE)
        if any(grid.is_solid(col, r) for r in rows):
            body.x = (col + 1) * C.TILE
            return -1
    return 0


def _move_y(body: Body, dy: float, grid: TileGrid) -> int:
    body.y += dy
    cols = _tiles(body.x, body.w)
    if dy > 0:
        row = math.floor((body.y + body.h - EPS) / C.TILE)
        if any(grid.is_solid(c, row) for c in cols):
            body.y = row * C.TILE - body.h
            return 1
    elif dy < 0:
        row = math.floor(body.y / C.TILE)
        if any(grid.is_solid(c, row) for c in cols):
            body.y = (row + 1) * C.TILE
            return -1
    return 0


def move_and_collide(body: Body, dx: float, dy: float, grid: TileGrid) -> MoveResult:
    """Move the body by (dx, dy), X first then Y, stopping at solid tiles."""
    result = MoveResult()
    steps = max(1, math.ceil(max(abs(dx), abs(dy)) / MAX_SUBSTEP))
    sx, sy = dx / steps, dy / steps
    for _ in range(steps):
        if sx and not result.hit_x:
            result.hit_x = _move_x(body, sx, grid)
        if sy and not (result.hit_floor or result.hit_ceiling):
            hit = _move_y(body, sy, grid)
            result.hit_floor = hit == 1
            result.hit_ceiling = hit == -1
    return result


def touching_ground(body: Body, grid: TileGrid) -> bool:
    """Is there a solid tile half a pixel below the feet?"""
    row = math.floor((body.y + body.h + 0.5) / C.TILE)
    return any(grid.is_solid(c, row) for c in _tiles(body.x, body.w))
