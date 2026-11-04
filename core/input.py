"""Keyboard input with edge detection, a jump buffer and coyote time.

Pygame hands us key events once per rendered frame, but the game logic runs in
fixed 120 Hz steps. So a press is stored until a step actually reads it: a quick
tap is never lost, even if no step runs that frame or hit-stop freezes the world.

- pressed:  went down since the last step (true for exactly one step)
- released: went up since the last step
- held:     is down right now
"""
from __future__ import annotations

from collections.abc import Iterable

import pygame

import config as C
from core.timers import Countdown


class Input:
    def __init__(self, bindings: dict[str, tuple[int, ...]] = C.KEYS,
                 mouse: dict[str, tuple[int, ...]] = C.MOUSE_BUTTONS) -> None:
        self._bindings = bindings
        self._mouse = mouse
        self._key_actions: dict[int, list[str]] = {}
        for action, keys in bindings.items():
            for key in keys:
                self._key_actions.setdefault(key, []).append(action)
        self._button_actions: dict[int, list[str]] = {}
        for action, buttons in mouse.items():
            for button in buttons:
                self._button_actions.setdefault(button, []).append(action)

        self._pending_pressed: set[str] = set()   # collected from events, waiting for a step
        self._pending_released: set[str] = set()
        self._pressed: set[str] = set()           # what the current step sees
        self._released: set[str] = set()
        self._held: set[str] = set()

        self.frame_pressed: set[str] = set()      # for frame-level things like F1, not gameplay
        self.quit_requested = False
        # Mouse pointer in view coordinates (0..VIEW_W, 0..VIEW_H), used for aiming.
        self.mouse_view = (C.VIEW_W * 0.75, C.VIEW_H * 0.5)

        # Jump buffer: a jump pressed slightly too early still counts for this long.
        self.jump_buffer = Countdown()
        # Coyote time: a short grace window to jump after walking off a ledge.
        self.coyote = Countdown()

    # --- once per rendered frame ---------------------------------------------
    def poll(self, view_area: pygame.Rect | None = None) -> None:
        """Read events. view_area: where the scaled view sits in the window (for the mouse)."""
        self.frame_pressed.clear()
        if view_area is not None and view_area.w and view_area.h and pygame.mouse.get_focused():
            mx, my = pygame.mouse.get_pos()
            x = (mx - view_area.x) * C.VIEW_W / view_area.w
            y = (my - view_area.y) * C.VIEW_H / view_area.h
            self.mouse_view = (min(max(x, 0.0), C.VIEW_W), min(max(y, 0.0), C.VIEW_H))
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.quit_requested = True
            elif event.type == pygame.KEYDOWN:
                for action in self._key_actions.get(event.key, ()):
                    self._pending_pressed.add(action)
                    self.frame_pressed.add(action)
            elif event.type == pygame.KEYUP:
                for action in self._key_actions.get(event.key, ()):
                    self._pending_released.add(action)
            elif event.type == pygame.MOUSEBUTTONDOWN:
                for action in self._button_actions.get(event.button, ()):
                    self._pending_pressed.add(action)
            elif event.type == pygame.MOUSEBUTTONUP:
                for action in self._button_actions.get(event.button, ()):
                    self._pending_released.add(action)
        keys = pygame.key.get_pressed()
        buttons = pygame.mouse.get_pressed(5)
        self._held = {a for a, ks in self._bindings.items() if any(keys[k] for k in ks)}
        self._held |= {a for a, bs in self._mouse.items() if any(buttons[b - 1] for b in bs if b <= 5)}

    # --- once per simulation step -----------------------------------------------
    def begin_step(self, dt: float) -> None:
        """Hand the stored presses to this step and advance the buffer timers."""
        self._pressed, self._pending_pressed = self._pending_pressed, set()
        self._released, self._pending_released = self._pending_released, set()
        self.jump_buffer.tick(dt)
        self.coyote.tick(dt)
        if "jump" in self._pressed:
            self.jump_buffer.start(C.JUMP_BUFFER_TIME)

    def inject(self, pressed: Iterable[str] = (), held: Iterable[str] = (),
               mouse_view: tuple[float, float] | None = None) -> None:
        """Fake input without a keyboard or mouse (used by automated checks)."""
        self._pending_pressed |= set(pressed)
        self._held = set(held)
        if mouse_view is not None:
            self.mouse_view = mouse_view

    # --- queries ----------------------------------------------------------------
    def pressed(self, action: str) -> bool:
        return action in self._pressed

    def released(self, action: str) -> bool:
        return action in self._released

    def held(self, action: str) -> bool:
        return action in self._held

    def axis_x(self) -> int:
        """-1 for left, +1 for right, 0 for neither (or both)."""
        return int(self.held("right")) - int(self.held("left"))

    # --- jump helpers ----------------------------------------------------------
    @property
    def jump_buffered(self) -> bool:
        return self.jump_buffer.active

    def refresh_coyote(self) -> None:
        """Called by the player every step it stands on the ground."""
        self.coyote.start(C.COYOTE_TIME)

    def consume_jump(self) -> None:
        """A jump happened: empty the buffer and the coyote window so it can't fire twice."""
        self.jump_buffer.clear()
        self.coyote.clear()
