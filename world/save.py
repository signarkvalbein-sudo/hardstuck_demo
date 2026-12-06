"""The save file: a small JSON file next to config.py (save.json, not in git).

It is written when you rest at a bench, take an altar, buy a map and when you quit.
Everything is plain lists and numbers, so you can open the file and read it.
"""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field

import config as C


@dataclass
class Ghost:
    """Where you last died, and the currency you lost there."""
    room: str
    x: float
    y: float
    currency: int


@dataclass
class SaveData:
    room: str = C.START_ROOM                # where you are (or where you quit)
    x: float | None = None                  # None: the room's start tile
    y: float | None = None
    bench_room: str = ""                    # last bench you rested at ("" = none yet)
    bench_x: float = 0.0
    bench_y: float = 0.0
    abilities: list[str] = field(default_factory=lambda: list(C.START_ABILITIES))
    currency: int = 0
    ghost: Ghost | None = None
    maps: list[int] = field(default_factory=list)       # areas whose map you bought
    visited: list[str] = field(default_factory=list)    # rooms you have been in
    broken: dict[str, list[int]] = field(default_factory=dict)   # room -> broken wall numbers
    caches: dict[str, list[int]] = field(default_factory=dict)   # room -> opened cache numbers
    bosses: list[str] = field(default_factory=list)     # defeated bosses (Stage 7)

    # --- helpers -------------------------------------------------------------------
    def mark(self, table: dict[str, list[int]], room: str, index: int) -> None:
        items = table.setdefault(room, [])
        if index not in items:
            items.append(index)

    def visit(self, room: str) -> bool:
        """Remember a room; True the first time."""
        if room in self.visited:
            return False
        self.visited.append(room)
        return True

    # --- file ----------------------------------------------------------------------
    def write(self, path: str = C.SAVE_FILE) -> None:
        data = asdict(self)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=1)
        os.replace(tmp, path)               # never leaves a half-written save behind

    @classmethod
    def read(cls, path: str = C.SAVE_FILE) -> SaveData:
        """The saved game, or a new game if there is no (readable) save file."""
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            return cls()
        ghost = data.pop("ghost", None)
        known = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        try:
            save = cls(**known)
            save.ghost = Ghost(**ghost) if ghost else None
        except TypeError:
            return cls()
        return save
