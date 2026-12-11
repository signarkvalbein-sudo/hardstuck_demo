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
    HURT = auto()
    BLOCK = auto()
    METEOR_RISE = auto()
    METEOR_AIM = auto()
    METEOR_FALL = auto()


# Which inputs may interrupt each state (also shown in the F1 overlay).
CANCELS: dict[State, str] = {
    State.IDLE: "jump, punch, slam, move",
    State.RUN: "jump, punch, slam, stop",
    State.AIR: "punch, slam, coyote jump",
    State.PUNCH_CHARGE: "release J -> flight; jump on ground (keeps charging); a slide keeps sliding",
    State.PUNCH_FLIGHT: "jump -> punch jump cancel",
    State.PUNCH_END: "jump (on ground or coyote)",
    State.SLAM_RISE: "J or L -> slam cancel (keeps vy)",
    State.SLAM_FALL: "none (hold jump on landing = bhop slam)",
    State.SLAM_LAND: "none (landing lag)",
    State.SLIDE: "jump (keeps speed), punch, slam, steer A/D",
    State.HURT: "none (knocked back after a hit)",
    State.BLOCK: "release -> end; jump; J -> punch (Empowered follow-up)",
    State.METEOR_RISE: "none (leaping out of sight)",
    State.METEOR_AIM: "A/D steer; Q, J or Space -> drop now",
    State.METEOR_FALL: "none (crashing down)",
}

# Meteor Strike: you can't be hit and you don't touch anything until the landing.
METEOR_STATES = {State.METEOR_RISE, State.METEOR_AIM, State.METEOR_FALL}

# States where the Hand Cannon and the melee swipe can be used (they never change the state).
CAN_SHOOT = {State.IDLE, State.RUN, State.AIR, State.SLIDE}

# States that stand on the ground and should stay glued to slopes when walking down.
GROUNDED = {State.IDLE, State.RUN, State.SLIDE, State.PUNCH_CHARGE, State.PUNCH_END, State.SLAM_LAND,
            State.BLOCK}
