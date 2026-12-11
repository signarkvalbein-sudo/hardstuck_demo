"""Player settings: volumes, screen shake, reduce flashing and the controls (settings.json).

Separate from the save file on purpose: starting a new game keeps your settings.

Controls: every action in config.REBINDABLE has BINDING_SLOTS keyboard/mouse inputs and
BINDING_SLOTS controller inputs; an empty slot is None. Codes are plain ints:
- keyboard/mouse: a pygame key code, or minus the mouse button (-1 left click, -7 mouse 5)
- controller: a button number, or PAD_TRIGGER_CODE + axis for a trigger (104 = LT)
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field

import pygame

import config as C

Slots = list  # list[int | None], always BINDING_SLOTS long
MOUSE_NAMES = {1: "Left click", 2: "Middle click", 3: "Right click", 6: "Mouse 4", 7: "Mouse 5"}


def _slots(codes) -> Slots:
    out = list(codes)[:C.BINDING_SLOTS]
    return out + [None] * (C.BINDING_SLOTS - len(out))


def default_inputs() -> dict[str, Slots]:
    """Keyboard keys first, then mouse buttons (as negative codes)."""
    return {a: _slots([*C.KEYS.get(a, ()), *(-b for b in C.MOUSE_BUTTONS.get(a, ()))])
            for a in C.REBINDABLE}


def default_pad() -> dict[str, Slots]:
    return {a: _slots(C.PAD_DEFAULTS.get(a, ())) for a in C.REBINDABLE}


def input_name(code: int | None) -> str:
    """A keyboard/mouse code as text: "Space", "Left Shift", "Mouse 5"."""
    if code is None:
        return "-"
    if code < 0:
        return MOUSE_NAMES.get(-code, f"Mouse {-code}")
    return pygame.key.name(code).title() or f"Key {code}"


def pad_name(code: int | None) -> str:
    if code is None:
        return "-"
    return C.PAD_NAMES.get(code, f"Button {code}" if code < C.PAD_TRIGGER_CODE
                           else f"Axis {code - C.PAD_TRIGGER_CODE}")


@dataclass
class Settings:
    volume: float = C.DEFAULT_VOLUME
    music_volume: float = C.DEFAULT_MUSIC_VOLUME
    screen_shake: bool = True
    reduce_flashing: bool = False
    inputs: dict[str, Slots] = field(default_factory=default_inputs)
    pad: dict[str, Slots] = field(default_factory=default_pad)

    # --- what core/input.py uses -----------------------------------------------------
    def bindings(self) -> dict[str, tuple[int, ...]]:
        """Every action's keyboard/mouse codes: config.KEYS with the rebindable actions replaced."""
        out = dict(C.KEYS)
        for action, slots in self.inputs.items():
            out[action] = tuple(c for c in slots if c is not None)
        return out

    def pad_bindings(self) -> dict[str, tuple[int, ...]]:
        return {a: tuple(c for c in slots if c is not None) for a, slots in self.pad.items()}

    # --- changing the controls ---------------------------------------------------------
    def _table(self, device: str) -> dict[str, Slots]:
        return self.pad if device == "pad" else self.inputs

    def rebind(self, device: str, action: str, slot: int, code: int) -> None:
        """Put `code` in this slot. Another action that had the code gets this slot's old
        input in its place (a swap). If that would leave it with nothing at all, it gets its
        default back, so no action is ever left without an input by accident."""
        table = self._table(device)
        mine = table[action]
        old = mine[slot]
        for i, c in enumerate(mine):
            if c == code and i != slot:
                mine[i] = None            # the same input twice on one action is pointless
        for other, slots in table.items():
            if other == action or code not in slots:
                continue
            slots[slots.index(code)] = old if old not in slots else None
            if all(c is None for c in slots):
                self._restore(device, other)
        mine[slot] = code

    def _restore(self, device: str, action: str) -> None:
        defaults = (default_pad() if device == "pad" else default_inputs())[action]
        used = {c for slots in self._table(device).values() for c in slots}
        self._table(device)[action] = _slots([c for c in defaults if c is not None and c not in used])

    def clear(self, device: str, action: str, slot: int) -> bool:
        """Empty a slot. Refused (False) for the last keyboard/mouse input of an action;
        controller slots may all be empty (the stick still moves you)."""
        slots = self._table(device)[action]
        if device != "pad" and sum(c is not None for c in slots) <= 1 and slots[slot] is not None:
            return False
        slots[slot] = None
        return True

    def reset_controls(self) -> None:
        self.inputs = default_inputs()
        self.pad = default_pad()

    # --- file ----------------------------------------------------------------------
    def write(self, path: str = C.SETTINGS_FILE) -> None:
        data = {"volume": round(self.volume, 2), "music_volume": round(self.music_volume, 2),
                "screen_shake": self.screen_shake, "reduce_flashing": self.reduce_flashing,
                "inputs": self.inputs, "pad": self.pad}
        tmp = path + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=1)
            os.replace(tmp, path)
        except OSError:
            pass                        # settings are a convenience: never crash over them

    @classmethod
    def read(cls, path: str = C.SETTINGS_FILE) -> Settings:
        s = cls()
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            return s
        s.volume = _unit(data.get("volume"), s.volume)
        s.music_volume = _unit(data.get("music_volume"), s.music_volume)
        s.screen_shake = bool(data.get("screen_shake", True))
        s.reduce_flashing = bool(data.get("reduce_flashing", False))
        for name, table in (("inputs", s.inputs), ("pad", s.pad)):
            for action, slots in data.get(name, {}).items():
                if action in table and _valid(slots):
                    table[action] = _slots(slots)
        # Older settings files had only keyboard keys under "keys": keep them, plus the mouse.
        for action, keys in data.get("keys", {}).items() if "inputs" not in data else ():
            if action in s.inputs and _valid(keys) and keys:
                s.inputs[action] = _slots([*keys, *(-b for b in C.MOUSE_BUTTONS.get(action, ()))])
        return s


def _unit(value, fallback: float) -> float:
    try:
        return min(1.0, max(0.0, float(value)))
    except (TypeError, ValueError):
        return fallback


def _valid(slots) -> bool:
    return isinstance(slots, list) and all(c is None or isinstance(c, int) for c in slots)
