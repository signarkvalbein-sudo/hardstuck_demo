"""Small timer helpers: countdowns for cooldowns and buffers, and the hit-stop counter."""
from dataclasses import dataclass


@dataclass
class Countdown:
    """Counts down to zero. `active` is True while there is time left."""
    left: float = 0.0

    def start(self, seconds: float) -> None:
        self.left = seconds

    def tick(self, dt: float) -> None:
        if self.left > 0.0:
            self.left = max(0.0, self.left - dt)

    def clear(self) -> None:
        self.left = 0.0

    @property
    def active(self) -> bool:
        # A tiny margin so float rounding (0.15 - 18 * 1/120 = 1e-17) doesn't add an extra step.
        return self.left > 1e-9


@dataclass
class HitStop:
    """Freezes the world for a number of fixed steps.

    The main loop already respects it; nothing triggers it until combat (Stage 3).
    """
    ticks: int = 0

    def freeze(self, ticks: int) -> None:
        self.ticks = max(self.ticks, ticks)
