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
JUMP_HEIGHT = 120.0          # px; tap or hold, every jump (and the bhop slam) is this high
# Take-off speed worked out from the height (~770 px/s). The half-step term makes the
# 120 Hz simulation reach exactly JUMP_HEIGHT instead of a few px less.
_HALF_STEP = GRAVITY / UPDATE_HZ / 2.0
JUMP_SPEED = _HALF_STEP + (_HALF_STEP ** 2 + 2.0 * GRAVITY * JUMP_HEIGHT) ** 0.5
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
# The slam is an arc towards the side the mouse is on. Its shape blends between two
# paths by how high you aim: at or below horizontal = long low arc, straight up =
# high arc that still travels forward. Each is given as apex height and landing
# distance on flat ground (px); the launch speed is worked out from these.
SLAM_LOW_APEX = 112.0        # aim at/below horizontal: rises 3.5 tiles...
SLAM_LOW_DISTANCE = 512.0    # ...and lands 16 tiles away
SLAM_HIGH_APEX = 288.0       # aim straight up: rises 9 tiles...
SLAM_HIGH_DISTANCE = 416.0   # ...and lands 13 tiles away
SLAM_RISE_GRAVITY = 4200.0   # stronger than normal gravity, so a slam cancel (normal gravity) goes higher
SLAM_FALL_GRAVITY = 6000.0   # after the apex it drives down hard...
SLAM_FALL_SPEED = 1800.0     # ...up to this speed
SLAM_FALL_VX_MULT = 0.75     # sideways speed kept after the apex (makes the end of the arc steeper)
SLAM_MOMENTUM_KEEP = 0.5     # share of your speed above RUN_SPEED (in the slam's direction) added to the slam
SLAM_COOLDOWN = 3.0          # starts when the slam starts
SLAM_LAND_TIME = 0.18        # landing lag (skipped by the bhop slam)
SLAM_SHOCKWAVE_RADIUS = 96.0
SLAM_SHOCKWAVE_TIME = 0.15   # time for the shockwave lines to reach the radius

# --- Slam techs ----------------------------------------------------------------
SLIDE_START_SPEED = 750.0    # slope slam: minimum downhill speed when the slide starts
SLIDE_GRAVITY = 1600.0       # downhill acceleration (multiplied by the slope's steepness)
SLIDE_STEER = 900.0          # px/s^2 from holding left/right while sliding
SLIDE_FRICTION = 1200.0      # px/s^2 lost on flat ground; below run speed the slide ends
SLIDE_MAX_SPEED = 1100.0

# --- Combat --------------------------------------------------------------------
HITSTOP_HIT = 8              # ticks the world freezes on a normal hit (8 at 120 Hz ~ 67 ms)
HITSTOP_WALL_SLAM = 14       # ...and on a wall slam
SHAKE_HIT = 0.18
SHAKE_WALL_SLAM = 0.7
ENEMY_FLASH_TIME = 0.08      # white flash on a hit enemy
PUNCH_DAMAGE_MIN = 30.0      # tap punch
PUNCH_DAMAGE_MAX = 80.0      # full charge
PUNCH_KNOCKBACK_MIN = 500.0  # enemy knockback speed, tap -> full charge
PUNCH_KNOCKBACK_MAX = 1100.0
PUNCH_KNOCKBACK_LIFT = 180.0 # small upward pop on punched enemies
PUNCH_HIT_RECOIL = 120.0     # the player bounces back this fast when the punch connects
PUNCH_REACH = 22             # fist hitbox reaches this far in front of the body
WALL_SLAM_DAMAGE = 40.0      # bonus damage for being knocked into a wall
WALL_SLAM_STUN = 0.5
WALL_SLAM_MIN_SPEED = 350.0  # knockback speed needed for a wall impact to count
WALL_SLAM_BOUNCE = 90.0
KNOCKBACK_TIME = 0.35        # knocked-back enemies fly uncontrolled this long
KNOCKBACK_DRAG = 1800.0      # px/s^2 slowdown of knocked-back enemies (full punch flies ~10 tiles)
SLAM_DAMAGE = 25.0
SLAM_KNOCKBACK = 260.0       # pushed away from the landing point
SLAM_KNOCKBACK_LIFT = 380.0
SLAM_HITBOX_HEIGHT = 40      # the shockwave hits things this close to the floor
SLAM_HITBOX_TIME = 0.1
SLAM_SLOW_TIME = 1.5
SLAM_SLOW_MULT = 0.5
CONTACT_SHRINK = 4           # enemy bodies hurt you only this far inside their outline

# --- Hand Cannon ----------------------------------------------------------------
CANNON_PELLETS = 5
CANNON_SHOTS = 4
CANNON_RELOAD = 0.65         # one shot refills every this many seconds
CANNON_FIRE_INTERVAL = 0.22  # minimum time between shots
CANNON_RANGE = 192.0         # ~6 tiles
CANNON_SPREAD = 8.0          # degrees from the centre line to the outer pellets
CANNON_PELLET_DAMAGE = 6.0
CANNON_KNOCKBACK = 60.0
CANNON_TRACER_TIME = 0.04    # tracers vanish within 2-3 frames

# --- Power Block + Empowered Punch -----------------------------------------------
BLOCK_MAX_TIME = 2.5         # hold L / right mouse up to this long
BLOCK_COOLDOWN = 4.0         # starts when the block ends
BLOCK_DAMAGE_MULT = 0.25     # damage taken from the front while blocking (-75 %)
BLOCK_MOVE_MULT = 0.35       # walk speed while blocking
BLOCK_PUSHBACK = 160.0       # shove from a blocked hit (instead of the HURT stun)
BLOCK_PUSHBACK_TIME = 0.12
BLOCK_INVULN = 0.25          # short grace after a blocked hit so one attack counts once
EMPOWER_THRESHOLD = 100.0    # blocked damage (counted before the reduction) needed...
EMPOWER_TIME = 4.0           # ...to be Empowered this long (or until the next punch)
EMPOWER_SPEED_MULT = 1.4     # empowered punch: dash speed...
EMPOWER_DISTANCE_MULT = 1.5  # ...and distance
EMPOWER_SPLASH_RADIUS = 64.0 # also hits every enemy this close to the one it connects with
EMPOWER_FLICKER_TIME = 1.0   # the gauntlet flickers during the last second
EMPOWER_SPARK_EVERY = 6      # crackle sparks on the gauntlet every N steps

# --- Player health ----------------------------------------------------------------
PLAYER_MASKS = 5
MASK_HP = 30.0               # health is in points: 30 per mask (a blocked hit breaks part of one)
ENEMY_HIT_DAMAGE = 30.0      # contact and projectile hits = one mask
OVERHEALTH_PER_HIT = 30.0    # The Best Defense: per enemy hit by punch or slam
OVERHEALTH_MAX = 150.0
OVERHEALTH_DECAY_DELAY = 1.5
OVERHEALTH_DECAY = 3.0       # points per second once the delay has passed
INVULN_TIME = 1.0            # after being hit
HURT_TIME = 0.2              # no control for this long after being hit
HURT_KNOCKBACK_X = 280.0     # kept below run speed so it doesn't count as momentum
HURT_KNOCKBACK_Y = -420.0
HURT_FRICTION = 1600.0

# --- Enemies ---------------------------------------------------------------------
WALKER_HP = 100.0
WALKER_SIZE = (36, 34)
WALKER_PATROL_SPEED = 70.0
WALKER_NOTICE_X = 260.0      # notices you within this horizontal distance...
WALKER_NOTICE_Y = 96.0       # ...and this vertical distance
WALKER_TELEGRAPH = 0.45      # crouch + flashing eyes before the charge
WALKER_CHARGE_SPEED = 430.0
WALKER_CHARGE_TIME = 1.2
WALKER_RECOVER = 0.7         # open to punishment after a charge
WALKER_DROP = (3, 5)         # currency pieces dropped (min, max)

FLYER_HP = 60.0
FLYER_SIZE = (34, 26)
FLYER_SPEED = 160.0
FLYER_STEER = 6.0            # how quickly it turns towards where it wants to be
FLYER_KEEP_DISTANCE = 160.0  # stays about this far to the side of you (5 tiles)
FLYER_HOVER_ABOVE = 96.0
FLYER_NOTICE = 420.0
FLYER_AIM_TIME = 0.5         # eye glows this long before it fires
FLYER_SHOT_COOLDOWN = 2.0
FLYER_DROP = (2, 4)
HEAVY_HP = 250.0
HEAVY_SIZE = (56, 64)
HEAVY_WALK_SPEED = 45.0
HEAVY_NOTICE_X = 320.0       # walks towards you within this distance...
HEAVY_NOTICE_Y = 120.0
HEAVY_ATTACK_RANGE = 110.0   # ...and winds up the smash when you're this close
HEAVY_WINDUP = 0.8           # arm raised, orange glow, danger zone on the floor
HEAVY_SMASH_TIME = 0.12      # the smash hitbox is active this long
HEAVY_SMASH_REACH = 96       # hits this far in front of its body...
HEAVY_SMASH_HEIGHT = 80      # ...and this high above the floor
HEAVY_SMASH_DAMAGE = 100.0   # 3 1/3 masks unblocked; one blocked smash = Empowered
HEAVY_RECOVER = 1.0          # open to punishment after the smash
HEAVY_ATTACK_COOLDOWN = 1.2
HEAVY_KNOCKBACK_MULT = 0.5   # heavy: only a strong punch near a wall slams it
HEAVY_DROP = (6, 9)
SHAKE_HEAVY_SMASH = 0.5

PROJECTILE_SPEED = 220.0     # slow, so it can be dodged
PROJECTILE_RADIUS = 6
PROJECTILE_LIFE = 4.0

# --- Aim indicator ----------------------------------------------------------------
HIDE_SYSTEM_CURSOR = True    # the game draws its own crosshair instead
CROSSHAIR_RADIUS = 7
AIM_LINE_START = 24          # the dotted aim line starts this far from the player...
AIM_DOT_SPACING = 10         # ...has a dot every N px and ends at CANNON_RANGE
SLAM_PREVIEW_EVERY = 3       # the dotted slam-arc preview draws a dot every N simulated steps

# --- Currency ---------------------------------------------------------------------
PICKUP_SIZE = 8
PICKUP_MAGNET_RADIUS = 56.0
PICKUP_MAGNET_SPEED = 600.0
PICKUP_COLLECT_RADIUS = 16.0
PICKUP_BOUNCE = 0.35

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
# Enemies: dark bodies, pale faces, orange = danger (eyes, telegraphs, projectiles).
COLOR_ENEMY_BODY = (52, 56, 92)
COLOR_ENEMY_FACE = (205, 210, 228)
COLOR_DANGER = (255, 140, 50)
COLOR_DANGER_HOT = (255, 210, 140)
COLOR_STUN = (255, 240, 170)
COLOR_SLOW = (130, 170, 255)
COLOR_CRACK = (8, 9, 18)
COLOR_PICKUP = (236, 226, 190)
# HUD: small and monochrome.
COLOR_HUD = (226, 232, 248)
COLOR_HUD_EMPTY = (54, 62, 104)
COLOR_OVERHEALTH = (190, 245, 255)
COLOR_DAMAGE_TEXT = (255, 255, 255)
COLOR_DAMAGE_WALL = (255, 226, 120)
COLOR_EMPOWER = (120, 105, 255)      # empowered gauntlet: blue-violet
COLOR_EMPOWER_HOT = (205, 195, 255)
COLOR_SHIELD = (200, 225, 255)       # Power Block shield (drawn see-through)
COLOR_HUD_DIM = (110, 120, 160)
COLOR_AIM = (235, 240, 255)          # crosshair, aim line, slam arrow (dimmed on cooldown)
COLOR_AIM_DIM = (90, 100, 140)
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
    "jump": (pygame.K_SPACE,),
    "punch": (pygame.K_j,),
    "slam": (pygame.K_k,),
    "cannon": (pygame.K_u,),
    "block": (pygame.K_l,),
    "debug": (pygame.K_F1,),
    "reset": (pygame.K_r,),
    "quit": (pygame.K_ESCAPE,),
}

# Mouse buttons (1 = left, 2 = middle, 3 = right).
MOUSE_BUTTONS = {
    "cannon": (1,),
    "block": (3,),
}
