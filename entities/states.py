"""The player's states and which inputs may cancel each one.

Kept in its own small file because both entities/player.py and
entities/abilities.py need it.
"""
from enum import Enum, auto


class State(Enum):
    IDLE = auto()
    RUN = auto()
    AIR = auto()
    PUNCH_CHARGE = auto()
    PUNCH_FLIGHT = auto()
    PUNCH_END = auto()
    SLAM_RISE = auto()
    SLAM_FALL = auto()
    SLAM_LAND = auto()
    SLIDE = auto()


# Which inputs may interrupt each state (also shown in the F1 overlay).
CANCELS: dict[State, str] = {
    State.IDLE: "jump, punch, slam, move",
    State.RUN: "jump, punch, slam, stop",
    State.AIR: "punch, slam, coyote jump",
    State.PUNCH_CHARGE: "release J -> flight; jump on ground (keeps charging)",
    State.PUNCH_FLIGHT: "jump -> punch jump cancel",
    State.PUNCH_END: "jump (on ground or coyote)",
    State.SLAM_RISE: "J -> slam cancel (keeps vy)",
    State.SLAM_FALL: "none (hold jump on landing = bhop slam)",
    State.SLAM_LAND: "none (landing lag)",
    State.SLIDE: "jump (keeps speed), punch, slam, steer A/D",
}

# States that stand on the ground and should stay glued to slopes when walking down.
GROUNDED = {State.IDLE, State.RUN, State.SLIDE, State.PUNCH_CHARGE, State.PUNCH_END, State.SLAM_LAND}
