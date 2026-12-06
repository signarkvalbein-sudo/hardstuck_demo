"""Player settings: volume, screen shake, reduce flashing and key bindings (settings.json).

Separate from the save file on purpose: starting a new game keeps your settings.
Only the keyboard keys of the actions in config.REBINDABLE can be changed; the mouse
buttons and controller buttons stay as config.py says.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field

import config as C


def default_keys() -> dict[str, list[int]]:
    return {a: list(C.KEYS[a]) for a in C.REBINDABLE}


@dataclass
class Settings:
    volume: float = C.DEFAULT_VOLUME
    screen_shake: bool = True
    reduce_flashing: bool = False
    keys: dict[str, list[int]] = field(default_factory=default_keys)

    def bindings(self) -> dict[str, tuple[int, ...]]:
        """Every action's keys: config.KEYS with the rebound actions replaced."""
        out = dict(C.KEYS)
        for action, keys in self.keys.items():
            out[action] = tuple(keys)
        return out

    def rebind(self, action: str, key: int) -> None:
        """Give `action` this key as its only key. An action that had the key gets the old one,
        so nothing is ever left without a key."""
        old = self.keys[action]
        for other, keys in self.keys.items():
            if other != action and key in keys:
                keys.remove(key)
                if not keys:
                    keys.extend(k for k in old if k != key)
                    if not keys:
                        keys.extend(C.KEYS[other])
        self.keys[action] = [key]

    def reset_keys(self) -> None:
        self.keys = default_keys()

    # --- file ----------------------------------------------------------------------
    def write(self, path: str = C.SETTINGS_FILE) -> None:
        data = {"volume": round(self.volume, 2), "screen_shake": self.screen_shake,
                "reduce_flashing": self.reduce_flashing, "keys": self.keys}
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
        s.volume = min(1.0, max(0.0, float(data.get("volume", s.volume))))
        s.screen_shake = bool(data.get("screen_shake", True))
        s.reduce_flashing = bool(data.get("reduce_flashing", False))
        for action, keys in data.get("keys", {}).items():
            if action in s.keys and isinstance(keys, list) and keys and all(isinstance(k, int) for k in keys):
                s.keys[action] = keys
        return s
