"""One room: a tile grid loaded from a text file, its spawn points, props and labels.

A room file (world/rooms/<id>.txt) has a few header lines, a line with `---`, then the grid:

    name: Crossroads Hub        shown on the map and in the debug overlay
    area: 1                     palette and map area (1-3)
    pos: 40 12                  where the room's top-left tile sits in the world (tiles)
    label: 10 4 some text       a faint sign painted into the room (column, row, text)
    altar: slam                 the ability the altar '!' in this room gives
    ---
    ######....

Rooms that sit side by side in the world connect wherever both have air at the shared
edge: walk out of one and you are in the other. A room without `pos` (the test room) is
not part of the world.

Grid legend:
    #  solid                .  air
    /  45° slope up to the right        \\  45° slope down to the right
    r  22.5° up-right, lower half       R  22.5° up-right, upper half
    F  22.5° down-right, upper half     f  22.5° down-right, lower half
    [  stairs up to the right (45°)     ]  stairs down to the right (45°)
    C  cracked wall (any Rocket Punch breaks it)
    X  reinforced wall (only an Empowered punch breaks it)
    P  player start (new game)          S  safe spot (respawn after falling into a pit)
    =  bench    v  vendor    !  ability altar    $  currency cache (punch or slam it)
    w  walker   b  flyer (hovers where placed)   h  heavy
    B  the boss (its arena)             G  arena gate: open, shuts while the boss fight runs
Spawn and prop letters sit in the air tile right above the floor they stand on.
A slope tile needs a solid tile under it.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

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
WALL_LETTERS = "CX"
SOLID_LETTERS = "#" + WALL_LETTERS
ROOM_DIR = Path(__file__).with_name("rooms")


@dataclass
class Spawn:
    x: float    # top-left of the player's body when standing here
    y: float


@dataclass
class Wall:
    """A group of touching breakable tiles that break together."""
    index: int
    kind: str                       # "C" cracked (any punch) or "X" reinforced (Empowered only)
    tiles: list[tuple[int, int]]    # (col, row)
    broken: bool = False

    @property
    def rect(self) -> pygame.Rect:
        cols = [c for c, _ in self.tiles]
        rows = [r for _, r in self.tiles]
        t = C.TILE
        return pygame.Rect(min(cols) * t, min(rows) * t, (max(cols) - min(cols) + 1) * t,
                           (max(rows) - min(rows) + 1) * t)


@dataclass
class Prop:
    """A bench, vendor, altar or cache: something standing on the floor at (x, feet y)."""
    kind: str                       # "bench", "vendor", "altar", "cache"
    x: float                        # centre x
    y: float                        # floor y (feet)
    index: int = 0                  # caches are numbered so the save file can remember them
    used: bool = False              # cache opened (kept in the save file)

    @property
    def rect(self) -> pygame.Rect:
        w, h = C.PROP_SIZES[self.kind]
        return pygame.Rect(round(self.x - w / 2), round(self.y - h), w, h)


@dataclass
class RoomInfo:
    """The header of a room file: enough for the map and for finding neighbours."""
    id: str
    name: str
    area: int
    pos: tuple[int, int] | None
    cols: int
    rows: int
    labels: list[tuple[int, int, str]] = field(default_factory=list)
    altar: str = ""

    @property
    def tile_rect(self) -> pygame.Rect:
        """Where the room sits in the world, in tiles."""
        x, y = self.pos or (0, 0)
        return pygame.Rect(x, y, self.cols, self.rows)


def read_room_file(path: Path) -> tuple[RoomInfo, list[str]]:
    """Parse a room file into its header and grid rows."""
    lines = path.read_text(encoding="utf-8").splitlines()
    try:
        split = lines.index("---")
    except ValueError:
        raise ValueError(f"{path.name}: missing the '---' line between header and grid") from None
    header, rows = lines[:split], [r for r in lines[split + 1:] if r.strip()]
    name, area, pos, altar = path.stem, 1, None, ""
    labels: list[tuple[int, int, str]] = []
    for line in header:
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, _, value = line.partition(":")
        value = value.strip()
        if key == "name":
            name = value
        elif key == "area":
            area = int(value)
        elif key == "pos":
            x, y = value.split()
            pos = (int(x), int(y))
        elif key == "label":
            c, r, text = value.split(" ", 2)
            labels.append((int(c), int(r), text))
        elif key == "altar":
            altar = value
    if not rows or len({len(r) for r in rows}) != 1:
        raise ValueError(f"{path.name}: every grid row must have the same length")
    return RoomInfo(path.stem, name, area, pos, len(rows[0]), len(rows), labels, altar), rows


class Room:
    def __init__(self, info: RoomInfo, rows: list[str]) -> None:
        self.info = info
        self.id = info.id
        self.rows = len(rows)
        self.cols = len(rows[0])
        self.pixel_w = self.cols * C.TILE
        self.pixel_h = self.rows * C.TILE
        self.labels = info.labels
        self._chars = rows
        self._solid = [[ch in SOLID_LETTERS for ch in row] for row in rows]
        self.spawns: list[Spawn] = []
        self.start: Spawn | None = None
        self.enemy_spawns: list[tuple[str, float, float]] = []   # (letter, tile-centre x, tile-bottom y)
        self.props: list[Prop] = []
        self.gates: list[tuple[int, int]] = []
        self.gates_locked = False
        self.boss_spawn: tuple[float, float] | None = None   # (tile-centre x, floor y)
        caches = 0
        for r, row in enumerate(rows):
            for c, ch in enumerate(row):
                floor_x, floor_y = (c + 0.5) * C.TILE, (r + 1) * C.TILE
                if ch in ENEMY_LETTERS:
                    self.enemy_spawns.append((ch, floor_x, floor_y))
                elif ch == "G":
                    self.gates.append((c, r))
                elif ch == "B":
                    self.boss_spawn = (floor_x, floor_y)
                elif ch in "PS":
                    spawn = Spawn(c * C.TILE + (C.TILE - C.PLAYER_W) / 2, floor_y - C.PLAYER_H)
                    self.spawns.append(spawn)
                    if ch == "P":
                        self.start = spawn
                elif ch in C.PROP_LETTERS:
                    kind = C.PROP_LETTERS[ch]
                    self.props.append(Prop(kind, floor_x, floor_y, caches if kind == "cache" else 0))
                    caches += kind == "cache"
        self.walls = self._group_walls()

    @classmethod
    def load(cls, room_id: str) -> Room:
        return cls(*read_room_file(ROOM_DIR / f"{room_id}.txt"))

    def _group_walls(self) -> list[Wall]:
        """Flood-fill touching C (or X) tiles into walls, numbered in reading order."""
        seen: set[tuple[int, int]] = set()
        walls: list[Wall] = []
        for r in range(self.rows):
            for c in range(self.cols):
                kind = self._chars[r][c]
                if kind not in WALL_LETTERS or (c, r) in seen:
                    continue
                tiles, todo = [], [(c, r)]
                seen.add((c, r))
                while todo:
                    tc, tr = todo.pop()
                    tiles.append((tc, tr))
                    for nc, nr in ((tc + 1, tr), (tc - 1, tr), (tc, tr + 1), (tc, tr - 1)):
                        if (nc, nr) not in seen and self.char_at(nc, nr) == kind:
                            seen.add((nc, nr))
                            todo.append((nc, nr))
                walls.append(Wall(len(walls), kind, sorted(tiles)))
        return walls

    def break_wall(self, wall: Wall) -> None:
        wall.broken = True
        for c, r in wall.tiles:
            self._solid[r][c] = False

    def set_gates(self, locked: bool) -> None:
        """Shut (or open) the arena gate."""
        self.gates_locked = locked
        for c, r in self.gates:
            self._solid[r][c] = locked

    # --- collision -------------------------------------------------------------------
    def is_solid(self, col: int, row: int) -> bool:
        """Outside the room, each edge tile continues outwards: a wall stays a wall and an
        opening stays open, so you can walk out into the next room. Below the bottom is open
        (pits, or a room underneath)."""
        if row >= self.rows:
            return False
        inside_c = 0 <= col < self.cols
        if row < 0:
            return self._solid[0][col] if inside_c else True
        if not inside_c:
            return self._solid[row][0 if col < 0 else self.cols - 1]
        return self._solid[row][col]

    def drawn_solid(self, col: int, row: int) -> bool:
        """Solid for drawing the play layer: breakable walls are drawn separately."""
        if 0 <= col < self.cols and 0 <= row < self.rows and self._chars[row][col] in WALL_LETTERS:
            return False
        return self.is_solid(col, row)

    def slope_at(self, col: int, row: int) -> tuple[float, float] | None:
        if 0 <= col < self.cols and 0 <= row < self.rows:
            return SLOPES.get(self._chars[row][col])
        return None

    def char_at(self, col: int, row: int) -> str:
        """The map letter at a tile ('.' outside the room)."""
        if 0 <= col < self.cols and 0 <= row < self.rows:
            return self._chars[row][col]
        return "."

    # --- places ------------------------------------------------------------------------
    def nearest_spawn(self, x: float, y: float) -> Spawn | None:
        """The safe spot closest to (x, y), for respawning after a pit."""
        if not self.spawns:
            return None
        return min(self.spawns, key=lambda s: (s.x - x) ** 2 + (s.y - y) ** 2)

    def props_of(self, kind: str) -> list[Prop]:
        return [p for p in self.props if p.kind == kind]
