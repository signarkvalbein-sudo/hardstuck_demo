"""Keyboard, mouse and controller input with edge detection, a jump buffer and coyote time.

Pygame hands us key events once per rendered frame, but the game logic runs in
fixed 120 Hz steps. So a press is stored until a step actually reads it: a quick
tap is never lost, even if no step runs that frame or hit-stop freezes the world.

- pressed:  went down since the last step (true for exactly one step)
- released: went up since the last step
- held:     is down right now

A controller (pygame joystick) feeds the same actions: buttons and triggers as in
config.PAD_BUTTONS / PAD_TRIGGERS, the left stick or d-pad runs (and moves through
menus), the right stick aims instead of the mouse.
"""
from __future__ import annotations

import math
from collections.abc import Iterable

import pygame

import config as C
from core.timers import Countdown

TRIGGER_ACTIONS = {a for actions in C.PAD_TRIGGERS.values() for a in actions}


class Input:
    def __init__(self, bindings: dict[str, tuple[int, ...]] = C.KEYS,
                 mouse: dict[str, tuple[int, ...]] = C.MOUSE_BUTTONS) -> None:
        self._mouse = mouse
        self.set_bindings(bindings)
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

        self.frame_keys: list[int] = []           # raw keys pressed this frame (for rebinding)
        self.pads: dict[int, pygame.joystick.JoystickType] = {}
        self.stick_aim: tuple[float, float] | None = None   # right stick direction, if pushed
        self._pad_menu: set[str] = set()          # stick/d-pad directions held last frame

    def set_bindings(self, bindings: dict[str, tuple[int, ...]]) -> None:
        """Use these keys from now on (settings menu)."""
        self._bindings = dict(bindings)
        self._key_actions: dict[int, list[str]] = {}
        for action, keys in self._bindings.items():
            for key in keys:
                self._key_actions.setdefault(key, []).append(action)

    def key_name(self, action: str) -> str:
        """The first key of an action as text, e.g. "W" or "Left Shift"."""
        keys = self._bindings.get(action, ())
        return pygame.key.name(keys[0]).title() if keys else "?"

    def _press(self, action: str) -> None:
        self._pending_pressed.add(action)
        self.frame_pressed.add(action)

    # --- once per rendered frame ---------------------------------------------
    def poll(self, view_area: pygame.Rect | None = None) -> None:
        """Read events. view_area: where the scaled view sits in the window (for the mouse)."""
        self.frame_pressed.clear()
        self.frame_keys.clear()
        if view_area is not None and view_area.w and view_area.h and pygame.mouse.get_focused():
            mx, my = pygame.mouse.get_pos()
            x = (mx - view_area.x) * C.VIEW_W / view_area.w
            y = (my - view_area.y) * C.VIEW_H / view_area.h
            self.mouse_view = (min(max(x, 0.0), C.VIEW_W), min(max(y, 0.0), C.VIEW_H))
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.quit_requested = True
            elif event.type == pygame.KEYDOWN:
                self.frame_keys.append(event.key)
                for action in self._key_actions.get(event.key, ()):
                    self._press(action)
            elif event.type == pygame.KEYUP:
                for action in self._key_actions.get(event.key, ()):
                    self._pending_released.add(action)
            elif event.type == pygame.MOUSEBUTTONDOWN:
                for action in self._button_actions.get(event.button, ()):
                    self._pending_pressed.add(action)
            elif event.type == pygame.MOUSEBUTTONUP:
                for action in self._button_actions.get(event.button, ()):
                    self._pending_released.add(action)
            elif event.type == pygame.JOYDEVICEADDED:
                pad = pygame.joystick.Joystick(event.device_index)
                self.pads[pad.get_instance_id()] = pad
            elif event.type == pygame.JOYDEVICEREMOVED:
                self.pads.pop(event.instance_id, None)
            elif event.type == pygame.JOYBUTTONDOWN:
                for action in C.PAD_BUTTONS.get(event.button, ()):
                    self._press(action)
            elif event.type == pygame.JOYBUTTONUP:
                for action in C.PAD_BUTTONS.get(event.button, ()):
                    self._pending_released.add(action)
        keys = pygame.key.get_pressed()
        buttons = pygame.mouse.get_pressed(5)
        self._held = {a for a, ks in self._bindings.items() if any(keys[k] for k in ks)}
        self._held |= {a for a, bs in self._mouse.items() if any(buttons[b - 1] for b in bs if b <= 5)}
        self._poll_pads()

    def _poll_pads(self) -> None:
        """Buttons held, plus sticks, d-pad and triggers. Those last three send no press events,
        so a press is made here when they start: menu moves and the trigger actions."""
        buttons: set[str] = set()
        analog: set[str] = set()
        aim = None
        for pad in self.pads.values():
            for b, actions in C.PAD_BUTTONS.items():
                if b < pad.get_numbuttons() and pad.get_button(b):
                    buttons.update(actions)
            axes = [pad.get_axis(i) if i < pad.get_numaxes() else 0.0 for i in range(6)]
            lx, ly, rx, ry = (axes[i] for i in C.PAD_AXES)
            hx, hy = pad.get_hat(0) if pad.get_numhats() else (0, 0)
            if lx < -C.PAD_DEADZONE or hx < 0:
                analog.update(("left", "menu_left"))
            if lx > C.PAD_DEADZONE or hx > 0:
                analog.update(("right", "menu_right"))
            if ly < -C.PAD_DEADZONE or hy > 0:
                analog.add("menu_up")
            if ly > C.PAD_DEADZONE or hy < 0:
                analog.add("menu_down")
            for axis, actions in C.PAD_TRIGGERS.items():
                if axis < pad.get_numaxes() and pad.get_axis(axis) > C.PAD_TRIGGER_AT:
                    analog.update(actions)
            if math.hypot(rx, ry) > C.PAD_DEADZONE:
                aim = (rx, ry)
        edges = {a for a in analog if a.startswith("menu_") or a in TRIGGER_ACTIONS}
        for action in edges - self._pad_menu:
            self._press(action)
        for action in (self._pad_menu - edges) & TRIGGER_ACTIONS:
            self._pending_released.add(action)
        self._pad_menu = edges
        self._held |= buttons | analog
        self.stick_aim = aim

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
