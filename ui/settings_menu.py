"""Settings: volume, screen shake on/off, reduce flashing, and changing the keyboard keys.

To change a key: choose the action, press SPACE, then press the new key (ESC cancels).
If another action already used that key, the two swap. Every change is applied at once
and written to settings.json.
"""
from __future__ import annotations

from typing import Callable

import pygame

import config as C
from core.audio import sfx
from core.settings import Settings
from ui.menus import text

ROW_GAP, TOP = 25, 104
MOUSE_NAMES = {1: "left click", 2: "middle click", 3: "right click"}
PAD_LINE = "Controller:  A jump   X punch   RB slam   LB/LT block   RT cannon   Y meteor   B use   Start pause"


class SettingsMenu:
    def __init__(self, settings: Settings, apply: Callable[[], None], inp) -> None:
        self.settings, self.apply, self.inp = settings, apply, inp
        self.rows = ["volume", "shake", "flashing", *C.REBINDABLE, "reset", "back"]
        self.choice = 0
        self.waiting: str | None = None      # the action waiting for its new key
        self.closed = False

    # --- input -----------------------------------------------------------------------
    def handle(self, pressed: set[str]) -> None:
        if self.waiting is not None:
            self._take_key()
            return
        if pressed & {"quit", "menu_back"}:
            self.closed = True
            return
        step = ("menu_down" in pressed) - ("menu_up" in pressed)
        if step:
            self.choice = (self.choice + step) % len(self.rows)
            sfx.play("menu_move")
        row = self.rows[self.choice]
        side = ("menu_right" in pressed) - ("menu_left" in pressed)
        s = self.settings
        if row == "volume" and side:
            s.volume = round(min(1.0, max(0.0, s.volume + side * C.VOLUME_STEP)), 2)
            self._changed()
        elif row == "shake" and (side or "confirm" in pressed):
            s.screen_shake = not s.screen_shake
            self._changed()
        elif row == "flashing" and (side or "confirm" in pressed):
            s.reduce_flashing = not s.reduce_flashing
            self._changed()
        elif "confirm" in pressed:
            if row in C.REBINDABLE:
                self.waiting = row
            elif row == "reset":
                s.reset_keys()
                self._changed()
            elif row == "back":
                self.closed = True
            sfx.play("menu_confirm")

    def _take_key(self) -> None:
        """The frame after choosing an action: the first key pressed becomes its key."""
        for key in self.inp.frame_keys:
            if key == pygame.K_ESCAPE:
                self.waiting = None
                return
            self.settings.rebind(self.waiting, key)
            self.waiting = None
            self._changed()
            return

    def _changed(self) -> None:
        self.apply()
        sfx.play("menu_move")

    # --- drawing -----------------------------------------------------------------------
    def _value(self, row: str) -> str:
        s = self.settings
        if row == "volume":
            return f"<  {round(s.volume * 100)} %  >"
        if row == "shake":
            return "on" if s.screen_shake else "off"
        if row == "flashing":
            return "on" if s.reduce_flashing else "off"
        if row in C.REBINDABLE:
            if row == self.waiting:
                return "press a key...  (ESC cancels)"
            names = [pygame.key.name(k).title() for k in s.keys[row]]
            names += [MOUSE_NAMES.get(b, f"mouse {b}") for b in C.MOUSE_BUTTONS.get(row, ())]
            return "  /  ".join(names)
        return ""

    def _label(self, row: str) -> str:
        return {"volume": "Volume", "shake": "Screen shake", "flashing": "Reduce flashing", "reset": "Reset keys to default",
                "back": "Back"}.get(row, C.ACTION_NAMES.get(row, row))

    def draw(self, view: pygame.Surface) -> None:
        view.fill(C.COLOR_INK)
        cx = C.VIEW_W / 2
        text(view, "Settings", 30, C.COLOR_MENU_TEXT, (cx, 52))
        pygame.draw.line(view, C.COLOR_MENU_LINE, (cx - 140, 76), (cx + 140, 76), 1)
        for i, row in enumerate(self.rows):
            y = TOP + i * ROW_GAP + (10 if i >= 3 else 0) + (10 if i >= 3 + len(C.REBINDABLE) else 0)
            on = i == self.choice
            color = C.COLOR_MENU_TEXT if on else C.COLOR_MENU_DIM
            value = self._value(row)
            if value:
                lab = text(view, self._label(row), 18, color, (cx - 150, y))
                text(view, value, 18, C.COLOR_DANGER if row == self.waiting else color, (cx + 150, y))
            else:
                lab = text(view, self._label(row), 18, color, (cx, y))
            if on:
                pygame.draw.polygon(view, C.COLOR_MENU_TEXT,
                                    [(lab.left - 22, y - 5), (lab.left - 13, y), (lab.left - 22, y + 5)])
        text(view, PAD_LINE, 14, C.COLOR_MENU_DIM, (cx, C.VIEW_H - 54), italic=True)
        text(view, "W/S choose     A/D change     SPACE select / new key     ESC back", 15,
             C.COLOR_MENU_DIM, (cx, C.VIEW_H - 28))
