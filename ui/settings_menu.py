"""Settings, in two tabs.

General: sound volume, music volume, screen shake, reduce flashing.
Controls: every action has two keyboard/mouse inputs and two controller inputs. Choose a
cell, press SPACE, then press the new key, mouse button, controller button or trigger
(ESC cancels). DELETE empties a cell. An input taken from another action swaps with
this cell's old one. Every change is applied at once and written to settings.json.
"""
from __future__ import annotations

from typing import Callable

import pygame

import config as C
from core.audio import sfx
from core.settings import Settings, input_name, pad_name
from ui.menus import text

TABS = ("General", "Controls")
GENERAL = ["tabs", "volume", "music", "shake", "flashing", "back"]
CONTROLS = ["tabs", *C.REBINDABLE, "reset", "back"]
COLUMNS = (390, 530, 700, 840)          # x of the cells: keyboard/mouse 1, 2, controller 1, 2
LABEL_X = 200
TOP, GAP = 150, 23
LABELS = {"volume": "Sound volume", "music": "Music volume", "shake": "Screen shake",
          "flashing": "Reduce flashing", "reset": "Reset controls to default", "back": "Back"}


class SettingsMenu:
    def __init__(self, settings: Settings, apply: Callable[[], None], inp) -> None:
        self.settings, self.apply, self.inp = settings, apply, inp
        self.tab = 0
        self.choice = 0
        self.col = 0
        self.waiting: tuple[str, int] | None = None   # (action, column) waiting for an input
        self.note = ""
        self.closed = False

    @property
    def rows(self) -> list[str]:
        return CONTROLS if self.tab else GENERAL

    @staticmethod
    def _cell(col: int) -> tuple[str, int]:
        """Column -> (device, slot)."""
        return ("keys", col) if col < C.BINDING_SLOTS else ("pad", col - C.BINDING_SLOTS)

    # --- input -----------------------------------------------------------------------
    def handle(self, pressed: set[str]) -> None:
        if self.waiting is not None:
            self._take_input()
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
        if row == "tabs":
            if side or "confirm" in pressed:
                self.tab = (self.tab + (side or 1)) % len(TABS)
                self.note = ""
                sfx.play("menu_move")
            return
        if row in C.REBINDABLE:
            self._controls_row(row, side, pressed)
            return
        s = self.settings
        if row in ("volume", "music") and side:
            attr = "volume" if row == "volume" else "music_volume"
            value = getattr(s, attr) + side * C.VOLUME_STEP
            setattr(s, attr, round(min(1.0, max(0.0, value)), 2))
            self._changed()
        elif row == "shake" and (side or "confirm" in pressed):
            s.screen_shake = not s.screen_shake
            self._changed()
        elif row == "flashing" and (side or "confirm" in pressed):
            s.reduce_flashing = not s.reduce_flashing
            self._changed()
        elif "confirm" in pressed:
            if row == "reset":
                s.reset_controls()
                self.note = "Controls reset."
                self._changed()
            elif row == "back":
                self.closed = True
            sfx.play("menu_confirm")

    def _controls_row(self, action: str, side: int, pressed: set[str]) -> None:
        if side:
            self.col = (self.col + side) % len(COLUMNS)
            sfx.play("menu_move")
        if "confirm" in pressed:
            self.waiting = (action, self.col)
            self.note = ""
            sfx.play("menu_confirm")
        elif pygame.K_DELETE in self.inp.frame_keys:
            device, slot = self._cell(self.col)
            if self.settings.clear(device, action, slot):
                self._changed()
            else:
                self.note = "Every action needs at least one key or mouse button."

    def _take_input(self) -> None:
        """The frames after choosing a cell: the first new input fills it."""
        action, col = self.waiting
        device, slot = self._cell(col)
        if pygame.K_ESCAPE in self.inp.frame_keys:
            self.waiting = None
            return
        codes = self.inp.frame_pad if device == "pad" else self.inp.frame_codes
        if not codes:
            return
        code = codes[0]
        if device == "pad" and code in C.PAD_MENU and "quit" in C.PAD_MENU[code]:
            self.waiting = None             # Start always pauses: it can't be bound
            return
        table = self.settings.pad if device == "pad" else self.settings.inputs
        name = pad_name if device == "pad" else input_name
        owner = next((a for a, slots in table.items() if a != action and code in slots), None)
        self.settings.rebind(device, action, slot, code)
        self.note = f"{C.ACTION_NAMES[action]}: {name(code)}"
        if owner is not None:
            self.note += f"   (taken from {C.ACTION_NAMES[owner]})"
        self.waiting = None
        self._changed()

    def _changed(self) -> None:
        self.apply()
        sfx.play("menu_move")

    # --- drawing -----------------------------------------------------------------------
    def _value(self, row: str) -> str:
        s = self.settings
        if row == "volume":
            return f"<  {round(s.volume * 100)} %  >"
        if row == "music":
            return f"<  {round(s.music_volume * 100)} %  >"
        if row == "shake":
            return "on" if s.screen_shake else "off"
        if row == "flashing":
            return "on" if s.reduce_flashing else "off"
        return ""

    def draw(self, view: pygame.Surface) -> None:
        view.fill(C.COLOR_INK)
        cx = C.VIEW_W / 2
        text(view, "Settings", 30, C.COLOR_MENU_TEXT, (cx, 40))
        on_tabs = self.rows[self.choice] == "tabs"
        for i, name in enumerate(TABS):
            x = cx + (i - 0.5) * 160
            active = i == self.tab
            color = C.COLOR_MENU_TEXT if active else C.COLOR_MENU_DIM
            r = text(view, name, 20, color, (x, 84))
            if active:
                pygame.draw.line(view, C.COLOR_MENU_TEXT if on_tabs else C.COLOR_MENU_LINE,
                                 (r.left, r.bottom + 3), (r.right, r.bottom + 3), 2)
        if on_tabs:
            text(view, "<", 20, C.COLOR_MENU_TEXT, (cx - 190, 84))
            text(view, ">", 20, C.COLOR_MENU_TEXT, (cx + 190, 84))
        pygame.draw.line(view, C.COLOR_MENU_LINE, (cx - 300, 108), (cx + 300, 108), 1)
        if self.tab:
            self._draw_controls(view)
        else:
            self._draw_general(view)
        if self.note:
            text(view, self.note, 15, C.COLOR_MENU_TEXT, (cx, C.VIEW_H - 52), italic=True)
        help_line = ("W/S row   A/D column   SPACE new input   DELETE empty   ESC back" if self.tab
                     else "W/S choose     A/D change tab or value     SPACE select     ESC back")
        text(view, help_line, 15, C.COLOR_MENU_DIM, (cx, C.VIEW_H - 26))

    def _marker(self, view: pygame.Surface, rect: pygame.Rect) -> None:
        y = rect.centery
        pygame.draw.polygon(view, C.COLOR_MENU_TEXT,
                            [(rect.left - 22, y - 5), (rect.left - 13, y), (rect.left - 22, y + 5)])

    def _draw_general(self, view: pygame.Surface) -> None:
        cx = C.VIEW_W / 2
        for i, row in enumerate(GENERAL[1:], start=1):
            y = TOP + 10 + (i - 1) * 34 + (14 if row == "back" else 0)
            on = i == self.choice
            color = C.COLOR_MENU_TEXT if on else C.COLOR_MENU_DIM
            value = self._value(row)
            lab = text(view, LABELS[row], 20, color, (cx - 120, y) if value else (cx, y))
            if value:
                text(view, value, 20, color, (cx + 150, y))
            if on:
                self._marker(view, lab)

    def _draw_controls(self, view: pygame.Surface) -> None:
        cx = C.VIEW_W / 2
        dim = C.COLOR_MENU_DIM
        text(view, "Keyboard / mouse", 15, dim, ((COLUMNS[0] + COLUMNS[1]) / 2, TOP - 24), italic=True)
        text(view, "Controller", 15, dim, ((COLUMNS[2] + COLUMNS[3]) / 2, TOP - 24), italic=True)
        for i, row in enumerate(CONTROLS[1:], start=1):
            y = TOP + (i - 1) * GAP + (12 if row in ("reset", "back") else 0)
            on = i == self.choice
            color = C.COLOR_MENU_TEXT if on else dim
            if row not in C.REBINDABLE:
                lab = text(view, LABELS[row], 17, color, (cx, y))
                if on:
                    self._marker(view, lab)
                continue
            lab = text(view, C.ACTION_NAMES[row], 17, color, (LABEL_X, y))
            if on:
                self._marker(view, lab)
            for col, x in enumerate(COLUMNS):
                device, slot = self._cell(col)
                code = (self.settings.pad if device == "pad" else self.settings.inputs)[row][slot]
                waiting = self.waiting == (row, col)
                if waiting:
                    label = "press..." if device == "keys" else "press button"
                else:
                    label = (pad_name if device == "pad" else input_name)(code)
                box = pygame.Rect(0, 0, 128, GAP - 4)
                box.center = (x, y)
                if on and col == self.col:
                    pygame.draw.rect(view, C.COLOR_DANGER if waiting else C.COLOR_MENU_LINE, box, 1,
                                     border_radius=3)
                shade = C.COLOR_DANGER if waiting else (C.COLOR_MENU_TEXT if on else dim)
                text(view, label, 15, shade, (x, y))
        text(view, "The left stick and d-pad always move; Start always pauses.", 14, dim,
             (cx, TOP + (len(CONTROLS) - 1) * GAP + 24), italic=True)
