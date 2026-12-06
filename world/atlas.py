"""The atlas: every room's header, where the rooms sit in the world, and a small room cache.

Only headers are read at start (cheap). Full rooms are loaded on demand and the last few
are kept, so walking back and forth between two rooms doesn't reload them.
"""
from __future__ import annotations

from collections import OrderedDict

import pygame

import config as C
from world.room import ROOM_DIR, Room, RoomInfo, read_room_file


class Atlas:
    def __init__(self) -> None:
        self.infos: dict[str, RoomInfo] = {}
        self.benches: dict[str, list[tuple[int, int]]] = {}     # room -> bench tiles (for the map)
        for path in sorted(ROOM_DIR.glob("*.txt")):
            info, rows = read_room_file(path)
            self.infos[info.id] = info
            self.benches[info.id] = [(c, r) for r, row in enumerate(rows) for c, ch in enumerate(row) if ch == "="]
        self.world = [i for i in self.infos.values() if i.pos is not None]
        self._cache: OrderedDict[str, Room] = OrderedDict()

    # --- rooms ---------------------------------------------------------------------
    def room(self, room_id: str) -> Room:
        """A loaded room (fresh walls/props state is applied by the world from the save)."""
        if room_id in self._cache:
            self._cache.move_to_end(room_id)
            return self._cache[room_id]
        room = Room.load(room_id)
        self._cache[room_id] = room
        while len(self._cache) > C.ROOM_CACHE_SIZE:
            self._cache.popitem(last=False)
        return room

    def room_at(self, wx: float, wy: float, exclude: str = "") -> RoomInfo | None:
        """The world room containing the world pixel (wx, wy)."""
        t = C.TILE
        for info in self.world:
            if info.id == exclude:
                continue
            x, y = info.pos
            if x * t <= wx < (x + info.cols) * t and y * t <= wy < (y + info.rows) * t:
                return info
        return None

    def origin(self, room_id: str) -> tuple[int, int]:
        """The room's top-left corner in world pixels ((0, 0) for the test room)."""
        x, y = self.infos[room_id].pos or (0, 0)
        return x * C.TILE, y * C.TILE

    def area_rooms(self, area: int) -> list[RoomInfo]:
        return [i for i in self.world if i.area == area]

    def area_bounds(self, area: int) -> pygame.Rect:
        rects = [i.tile_rect for i in self.area_rooms(area)]
        return rects[0].unionall(rects[1:]) if rects else pygame.Rect(0, 0, 1, 1)

    # --- checks --------------------------------------------------------------------
    def validate(self) -> list[str]:
        """Overlapping rooms and openings that lead into a wall of the next room."""
        problems: list[str] = []
        for i, a in enumerate(self.world):
            for b in self.world[i + 1:]:
                if a.tile_rect.colliderect(b.tile_rect):
                    problems.append(f"{a.id} overlaps {b.id}")
        rooms = {info.id: Room.load(info.id) for info in self.world}
        for info in self.world:
            room, (ox, oy) = rooms[info.id], info.pos
            edges = (
                [(c, 0, 0, -1) for c in range(info.cols)]
                + [(c, info.rows - 1, 0, 1) for c in range(info.cols)]
                + [(0, r, -1, 0) for r in range(info.rows)]
                + [(info.cols - 1, r, 1, 0) for r in range(info.rows)]
            )
            for c, r, dc, dr in edges:
                if room.is_solid(c, r):
                    continue
                wx, wy = ox + c + dc, oy + r + dr
                other = self.room_at((wx + 0.5) * C.TILE, (wy + 0.5) * C.TILE)
                if other is None:
                    if dr == 1:
                        continue        # a pit: falling out of the world hurts and respawns you
                    problems.append(f"{info.id}: opening at ({c},{r}) leads nowhere")
                    continue
                oc, orow = wx - other.pos[0], wy - other.pos[1]
                if rooms[other.id].is_solid(oc, orow):
                    problems.append(f"{info.id}: opening at ({c},{r}) runs into a wall of {other.id}")
        return problems


if __name__ == "__main__":
    atlas = Atlas()
    found = atlas.validate()
    print(f"{len(atlas.world)} world rooms, {len(found)} problems")
    for line in found:
        print("  " + line)
