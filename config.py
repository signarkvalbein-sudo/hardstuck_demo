"""All tuning numbers, colours and key bindings for Hard plat.

Every value the game uses lives here, so you can change the feel by editing
this one file. Units: distances in pixels, speeds in px/s, accelerations in
px/s^2, times in seconds (unless the name says otherwise).
"""
import pygame


def _hex(code: str) -> tuple[int, int, int]:
    """Turn '#rrggbb' into an (r, g, b) tuple."""
    code = code.lstrip("#")
    return int(code[0:2], 16), int(code[2:4], 16), int(code[4:6], 16)


# --- Display -----------------------------------------------------------------
VIEW_W = 960                 # internal resolution: everything is drawn at this size
VIEW_H = 540
WINDOW_SCALE = 2             # preferred window = 2x the view (1920x1080), shrunk to fit the screen
WINDOW_TITLE = "Hard plat"
UPDATE_HZ = 120              # fixed simulation rate (game logic steps per second)
FPS_CAP = 144                # max rendered frames per second
MAX_FRAME_TIME = 0.25        # after a lag spike, never simulate more than this at once

# --- World -------------------------------------------------------------------
TILE = 32
FALL_RESPAWN_MARGIN = 96     # fall this far below the room's bottom and you respawn
SLOPE_STEP = 16              # px of a wall's top edge ignored while standing on a slope next to it

# --- Player body ---------------------------------------------------------------
PLAYER_W = 28
PLAYER_H = 60

# --- Movement ------------------------------------------------------------------
RUN_SPEED = 300.0            # instant start and stop, no acceleration
GRAVITY = 2400.0
JUMP_SPEED = 820.0           # about 4 tiles high
JUMP_CUT_MULT = 0.5          # releasing jump while rising multiplies upward speed by this
MAX_FALL_SPEED = 1400.0      # terminal velocity
AIR_MOMENTUM_DECAY = 0.0     # px/s^2 lost while faster than run speed (0 = keep it until landing)
AIR_BRAKE = 1500.0           # px/s^2 lost while holding against your momentum

# --- Input forgiveness ---------------------------------------------------------
JUMP_BUFFER_TIME = 0.1       # a jump pressed this early still counts
COYOTE_TIME = 0.1            # you can still jump this long after walking off a ledge

# --- Rocket Punch --------------------------------------------------------------
PUNCH_CHARGE_TIME = 1.0      # hold J this long for a full charge
PUNCH_MIN_DIST = 96.0        # tap distance (this is what makes the uncharged boost work)
PUNCH_MAX_DIST = 320.0       # full-charge distance
PUNCH_DASH_SPEED = 1200.0    # gravity is off during the dash
PUNCH_COOLDOWN = 1.5         # starts when the dash starts
PUNCH_CHARGE_MOVE_MULT = 0.35  # move speed multiplier while charging (ground and air)
PUNCH_UNCHARGED_TIME = 0.1   # released before this = an "uncharged" tap (for cue + debug)
PUNCH_END_TIME = 0.1         # recovery after a punch that was NOT cancelled
PUNCH_END_SPEED = 300.0      # a normal punch end drops you to this speed (the cancel keeps more)
PUNCH_WALL_RECOIL = 140.0    # bounce-back speed when the dash hits a wall

# --- Punch jump cancel ---------------------------------------------------------
CANCEL_VX_CAP = 900.0        # horizontal speed kept by the cancel
CANCEL_VY = -500.0           # the small hop the cancel gives (negative = up)

# --- Seismic Slam --------------------------------------------------------------
SLAM_LEAP_SPEED = 900.0      # speed along the aimed angle during the rise
SLAM_RISE_TIME = 0.15        # gravity is off during the rise
SLAM_FALL_SPEED = 1800.0     # constant downward speed while driving into the floor
SLAM_FALL_VX_MULT = 1.0      # how much of the rise's sideways speed the fall keeps
SLAM_COOLDOWN = 3.0          # starts when the slam starts
SLAM_LAND_TIME = 0.18        # landing lag (skipped by the bhop slam)
SLAM_SHOCKWAVE_RADIUS = 96.0
SLAM_SHOCKWAVE_TIME = 0.15   # time for the shockwave lines to reach the radius
# Aim angles in degrees above horizontal: W = up, W+A/D = up-forward,
# nothing or A/D = forward (a low leap), S (+A/D) = down-forward.
SLAM_ANGLE_UP = 90.0
SLAM_ANGLE_UP_FORWARD = 50.0
SLAM_ANGLE_FORWARD = 25.0
SLAM_ANGLE_DOWN_FORWARD = -45.0

# --- Slam techs ----------------------------------------------------------------
BHOP_JUMP_SPEED = 820.0      # bhop slam: jump held on landing keeps vx and jumps this hard
SLIDE_START_SPEED = 750.0    # slope slam: minimum downhill speed when the slide starts
SLIDE_GRAVITY = 1600.0       # downhill acceleration (multiplied by the slope's steepness)
SLIDE_STEER = 900.0          # px/s^2 from holding left/right while sliding
SLIDE_FRICTION = 1200.0      # px/s^2 lost on flat ground; below run speed the slide ends
SLIDE_MAX_SPEED = 1100.0

# --- Camera --------------------------------------------------------------------
CAM_FOLLOW_X = 9.0           # how fast the camera catches up (higher = tighter)
CAM_FOLLOW_Y = 6.0
CAM_LOOKAHEAD = 90.0         # px shown ahead in the facing direction
CAM_LOOKAHEAD_RATE = 3.0     # how fast the look-ahead swings when you turn
CAM_AIM_ABOVE = 30.0         # camera aims this far above the player's centre
SHAKE_MAX_OFFSET = 14.0      # px offset at full shake (trauma = 1)
SHAKE_DECAY = 2.5            # trauma lost per second
SHAKE_WALL_PUNCH = 0.45      # trauma added when the punch hits a wall
SHAKE_SLAM = 0.32            # trauma added by a slam landing

# --- Effects -------------------------------------------------------------------
FLASH_TIME = 0.10            # white flash on the player (jump cancel)
FULL_CHARGE_FLASH_TIME = 0.12
AFTERIMAGE_EVERY = 2         # add an afterimage every N simulation steps
TRAIL_LIFE_TAP = 0.07        # afterimage lifetime for a tap punch (short trail)
TRAIL_LIFE_FULL = 0.22       # afterimage lifetime for a full punch (long trail)
MOMENTUM_TRAIL_LIFE = 0.12   # trail while carrying speed above run speed in the air
DASH_STRETCH_X = 1.6         # sprite stretch during the dash
DASH_STRETCH_Y = 0.82
CHARGE_CROUCH = 6            # px the body sinks while charging
CHARGE_RING_RADIUS = 42
LAND_DUST_SPEED = 700.0      # landing faster than this kicks up dust
SLIDE_SPARK_EVERY = 3        # sparks along the slope every N steps while sliding
MAX_PARTICLES = 500

# --- Colours (Area 1 palette from the brief, dark -> light) --------------------
AREA1 = [_hex(c) for c in ("#090a13", "#0e142b", "#192246", "#2d386b", "#4f5ea1", "#8191d8")]
COLOR_BG = AREA1[0]
COLOR_TILE = AREA1[2]
COLOR_TILE_EDGE = AREA1[4]
COLOR_LABEL = AREA1[3]
COLOR_DUST = AREA1[5]
COLOR_OUTLINE = (6, 7, 14)
COLOR_PLAYER = (226, 232, 248)       # the brightest shape on screen
COLOR_PLAYER_ARM = (170, 180, 210)
COLOR_GAUNTLET = (196, 86, 60)       # warm orange-red glow (normal state)
COLOR_GAUNTLET_HOT = (255, 214, 170) # gauntlet colour at full charge
COLOR_WHITE = (255, 255, 255)
COLOR_TRAIL_PUNCH = (230, 236, 255)
COLOR_TRAIL_TECH = (120, 220, 255)   # cancel + kept momentum: a different trail colour
COLOR_CHARGE_RING = (150, 70, 50)
COLOR_ROCK = AREA1[3]                # rock chunks thrown up by a slam
# One flash colour per tech, so you can see which one fired.
COLOR_TECH_JUMP_CANCEL = (255, 255, 255)
COLOR_TECH_SLAM_CANCEL = (140, 255, 190)
COLOR_TECH_BHOP = (255, 226, 120)
COLOR_TECH_SLIDE = (230, 160, 255)
COLOR_SHOCKWAVE = (235, 240, 255)
COLOR_DEBUG_TEXT = (230, 240, 255)
COLOR_DEBUG_BOX = (90, 255, 140)
COLOR_DEBUG_PROBE = (255, 90, 90)
COLOR_DEBUG_GRID = (20, 26, 50)
COLOR_DEBUG_GRID_TEXT = (70, 84, 140)
COLOR_DEBUG_PREVIEW = (255, 230, 120)

# --- Key bindings (each action can have several keys) --------------------------
KEYS = {
    "left": (pygame.K_a,),
    "right": (pygame.K_d,),
    "up": (pygame.K_w,),
    "down": (pygame.K_s,),
    "jump": (pygame.K_SPACE,),
    "punch": (pygame.K_j,),
    "slam": (pygame.K_k,),
    "debug": (pygame.K_F1,),
    "reset": (pygame.K_r,),
    "quit": (pygame.K_ESCAPE,),
}
