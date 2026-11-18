"""Axis-aligned box (AABB) movement against the tile grid, plus slopes.

We move along X first and push out of any wall we entered, then along Y and push
out of floors and ceilings. Resolving one axis at a time keeps corners simple and
stops the player snagging on the seams between tiles.

Slopes are not solid boxes. Instead each slope tile has a surface height, and the
point under the middle of the player's feet is kept on that surface. Using the
middle (not the corners) is what makes walking up and down feel smooth.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Protocol

import config as C

EPS = 1e-4                 # keeps a box that exactly touches a tile from counting as inside it
MAX_SUBSTEP = C.TILE / 2   # never move further than this in one go, so nothing tunnels


class TileGrid(Protocol):
    def is_solid(self, col: int, row: int) -> bool: ...

    def slope_at(self, col: int, row: int) -> tuple[float, float] | None:
        """Surface height (px above the tile bottom) at the tile's left and right edge."""
        ...


@dataclass
class Body:
    """A moving box. (x, y) is the top-left corner."""
    x: float
    y: float
    w: int
    h: int
    vx: float = 0.0
    vy: float = 0.0

    @property
    def cx(self) -> float:
        return self.x + self.w / 2

    @property
    def feet(self) -> float:
        return self.y + self.h


@dataclass
class MoveResult:
    hit_x: int = 0          # -1 hit a wall on the left, +1 on the right, 0 none
    hit_floor: bool = False
    hit_ceiling: bool = False
    on_slope: bool = False


def _tiles(lo: float, size: float) -> range:
    """Tile indices covered by the span [lo, lo + size)."""
    return range(math.floor(lo / C.TILE), math.floor((lo + size - EPS) / C.TILE) + 1)


# --- slopes ------------------------------------------------------------------------
def slope_surface(grid: TileGrid, x: float, feet: float) -> tuple[float, int, int] | None:
    """Surface y of a slope under x near the feet, plus its tile (col, row).

    Looks in the tile the feet are in, the one below (stepping onto a slope that
    starts a little lower) and the one above (walking uphill onto the next slope
    tile while the feet are still a pixel inside the lower row).
    """
    col = math.floor(x / C.TILE)
    row = math.floor((feet - EPS) / C.TILE)
    for r in (row, row + 1, row - 1):
        heights = grid.slope_at(col, r)
        if heights:
            left, right = heights
            local = (x - col * C.TILE) / C.TILE
            return (r + 1) * C.TILE - (left + (right - left) * local), col, r
    return None


def slope_info(body: Body, grid: TileGrid) -> tuple[int, float] | None:
    """(downhill direction, steepness dy/dx) of the slope under the feet, or None."""
    found = slope_surface(grid, body.cx, body.feet)
    if found is None or body.feet < found[0] - 1.0:
        return None
    left, right = grid.slope_at(found[1], found[2])  # type: ignore[misc]
    rise = (right - left) / C.TILE
    return (-1 if rise > 0 else 1), abs(rise)


def _on_slope(body: Body, grid: TileGrid) -> bool:
    return slope_surface(grid, body.cx, body.feet) is not None


def _is_slope_step(body: Body, grid: TileGrid, col: int, row: int, on_slope: bool, moved: float) -> bool:
    """Is this solid tile just the floor continuing past the top of the slope we stand on?

    While the middle of the feet is on a slope, the box's corner dips into the flat
    tile at the slope's top (up to half the body width, plus however far we moved
    this step). Those pixels must not count as a wall.
    """
    if not on_slope or grid.is_solid(col, row - 1):
        return False
    return row * C.TILE >= body.feet - C.SLOPE_STEP - moved


# --- axis moves ---------------------------------------------------------------------
def _move_x(body: Body, dx: float, grid: TileGrid) -> int:
    was_on_slope = _on_slope(body, grid)    # judged before moving: one step past a crest is flat
    body.x += dx
    rows = _tiles(body.y, body.h)
    on_slope = was_on_slope or _on_slope(body, grid)
    if dx > 0:
        col = math.floor((body.x + body.w - EPS) / C.TILE)
    else:
        col = math.floor(body.x / C.TILE)
    if any(grid.is_solid(col, r) and not _is_slope_step(body, grid, col, r, on_slope, abs(dx)) for r in rows):
        if dx > 0:
            body.x = col * C.TILE - body.w
            return 1
        body.x = (col + 1) * C.TILE
        return -1
    if was_on_slope and not _on_slope(body, grid):
        _step_onto_crest(body, grid)
    return 0


def _step_onto_crest(body: Body, grid: TileGrid) -> None:
    """Just moved past the top of a slope onto flat ground: put the feet on that floor.

    The slope surface ends a few px below the flat floor next to it (the feet follow
    the middle of the body). Walking hides this because gravity pushes the feet back
    out of the floor, but a move with no Y part (the punch dash) would then hit the
    floor's edge as a wall on the next step.
    """
    row = math.floor((body.feet - EPS) / C.TILE)
    col = math.floor(body.cx / C.TILE)
    if (grid.is_solid(col, row) and not grid.is_solid(col, row - 1)
            and body.feet - row * C.TILE <= C.SLOPE_STEP):
        body.y = row * C.TILE - body.h


def _move_y(body: Body, dy: float, grid: TileGrid) -> int:
    body.y += dy
    cols = _tiles(body.x, body.w)
    if dy > 0:
        row = math.floor((body.y + body.h - EPS) / C.TILE)
        on_slope = _on_slope(body, grid)
        if any(grid.is_solid(c, row) and not _is_slope_step(body, grid, c, row, on_slope, dy) for c in cols):
            body.y = row * C.TILE - body.h
            return 1
    elif dy < 0:
        row = math.floor(body.y / C.TILE)
        if any(grid.is_solid(c, row) for c in cols):
            body.y = (row + 1) * C.TILE
            return -1
    return 0


def _resolve_slope(body: Body, grid: TileGrid, snap: float, moving_down: bool) -> bool:
    """Keep the feet on a slope surface. Returns True if the body is standing on it.

    Feet below the surface are always pushed up. Feet slightly above it are pulled
    down by up to `snap` px, which keeps you glued to the slope when walking downhill.
    """
    found = slope_surface(grid, body.cx, body.feet)
    if found is None:
        return False
    surface = found[0]
    if body.feet > surface or (moving_down and body.feet >= surface - snap):
        body.y = surface - body.h
        return moving_down
    return False


def move_and_collide(body: Body, dx: float, dy: float, grid: TileGrid, snap: float = 0.0) -> MoveResult:
    """Move the body by (dx, dy), X first then Y, stopping at solid tiles and slopes.

    `snap`: how far down to pull the feet onto a slope (only used when walking).
    """
    result = MoveResult()
    steps = max(1, math.ceil(max(abs(dx), abs(dy)) / MAX_SUBSTEP))
    sx, sy = dx / steps, dy / steps
    moving_down = body.vy >= 0
    for _ in range(steps):
        if sx and not result.hit_x:
            result.hit_x = _move_x(body, sx, grid)
            _resolve_slope(body, grid, 0.0, moving_down)   # walking uphill: lift the feet right away
        if sy and not (result.hit_floor or result.hit_ceiling):
            hit = _move_y(body, sy, grid)
            result.hit_floor = hit == 1
            result.hit_ceiling = hit == -1
        if _resolve_slope(body, grid, snap / steps if sy else snap, moving_down):
            result.hit_floor = True
            result.on_slope = True
    if snap and moving_down and not result.hit_floor and _snap_to_floor(body, grid, snap):
        result.hit_floor = True
    return result


def _snap_to_floor(body: Body, grid: TileGrid, snap: float) -> bool:
    """Pull the feet down onto a flat floor that is at most `snap` px below.

    Needed where a slope ends on flat ground: the slope's last pixel and the
    floor don't meet exactly, and without this you'd fall for a few frames.
    """
    row = math.floor((body.feet + snap) / C.TILE)
    top = row * C.TILE
    if not body.feet <= top <= body.feet + snap:
        return False
    if any(grid.is_solid(c, row) for c in _tiles(body.x, body.w)):
        body.y = top - body.h
        return True
    return False


def touching_ground(body: Body, grid: TileGrid, snap: bool = False) -> bool:
    """Is there floor (a solid tile or a slope) within half a pixel below the feet?

    With snap=True the feet are also moved onto that floor exactly.
    """
    row = math.floor((body.feet + 0.5) / C.TILE)
    if any(grid.is_solid(c, row) for c in _tiles(body.x, body.w)) and body.feet >= row * C.TILE - 0.5:
        if snap and body.feet < row * C.TILE:
            body.y = row * C.TILE - body.h
        return True
    found = slope_surface(grid, body.cx, body.feet)
    if found is not None and body.feet >= found[0] - 0.5:
        if snap:
            body.y = found[0] - body.h
        return True
    return False
