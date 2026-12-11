"""All tuning numbers, colours and key bindings for Hard plat.

Every value the game uses lives here, so you can change the feel by editing
this one file. Units: distances in pixels, speeds in px/s, accelerations in
px/s^2, times in seconds (unless the name says otherwise).
"""
import os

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
PUNCH_CHARGE_TIME = 1.0      # hold right click (or J) this long for a full charge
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
# Quake wave: every slam landing also sends a wave forward along the floor.
SLAM_WAVE_SPEED = 720.0      # px/s along the floor
SLAM_WAVE_DISTANCE = 288.0   # 9 tiles, then it dies out (also stops at walls and ledge edges)
SLAM_WAVE_DAMAGE = 15.0      # an enemy already hit by the landing shockwave isn't hit again
SLAM_WAVE_KNOCKBACK = 90.0   # slight push in the wave's direction...
SLAM_WAVE_LIFT = 110.0       # ...and a small hop
SLAM_WAVE_WIDTH = 28         # hitbox width at the front of the wave
SLAM_WAVE_HEIGHT = 40        # and height above the floor
SLAM_WAVE_HITSTOP = 2        # a tiny freeze per enemy hit (a punch is 8)
SLAM_WAVE_SHAKE = 0.04
SLAM_WAVE_STEP = 16          # px the wave can climb or drop per step (slopes, stairs, small steps)
SLAM_WAVE_TRAIL_EVERY = 12.0 # a glowing floor crack every N px travelled...
SLAM_WAVE_CRACK_LIFE = 0.4   # ...fading over this long
CONTACT_SHRINK = 4           # enemy bodies hurt you only this far inside their outline

# --- Hand Cannon ----------------------------------------------------------------
CANNON_PELLETS = 5
CANNON_SHOTS = 4
CANNON_RELOAD = 0.65         # one shot refills every this many seconds
CANNON_FIRE_INTERVAL = 0.22  # minimum time between shots
CANNON_RANGE = 192.0         # the old hitscan reach; the falloff distances are based on it
CANNON_SPREAD = 8.0          # degrees from the centre line to the outer pellets
CANNON_PELLET_DAMAGE = 6.0
CANNON_KNOCKBACK = 60.0
# Pellets are projectiles: no gravity, constant speed, damage drops off with distance.
CANNON_PELLET_SPEED = 1500.0
CANNON_FALLOFF_1 = 1.5 * CANNON_RANGE   # 288 px: full damage up to here...
CANNON_FALLOFF_2 = 5.0 * CANNON_RANGE   # 960 px: ...then CANNON_FALLOFF_MULTS[1] up to here...
CANNON_FALLOFF_MULTS = (1.0, 0.5, 0.25) # ...then the last one (also scales knockback)
CANNON_MAX_RANGE = 1600.0    # gone after this far (50 tiles)

# --- Power Block + Empowered Punch -----------------------------------------------
BLOCK_MAX_TIME = 5.0         # hold L / right mouse up to this long
BLOCK_COOLDOWN = 4.0         # starts when the block ends
BLOCK_DAMAGE_MULT = 0.25     # damage taken from the front while blocking (-75 %)
BLOCK_MOVE_MULT = 0.35       # walk speed while blocking
BLOCK_PUSHBACK = 160.0       # shove from a blocked hit (instead of the HURT stun)
BLOCK_PUSHBACK_TIME = 0.12
BLOCK_INVULN = 0.25          # short grace after a blocked hit so one attack counts once
EMPOWER_THRESHOLD = 100.0    # blocked damage (counted before the reduction) needed...
EMPOWER_TIME = 20.0          # ...to be Empowered this long (or until the next punch)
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
AIM_DOT_SPACING = 10         # ...has a dot every N px and ends where the pellet damage first drops off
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

# --- Area palettes (from the brief, dark -> light) + accent and fog -------------
# Each area is one hue in 6 shades. The accent is the colour of its lamps and
# motes; the fog is what the background fades into.
AREA_PALETTES = {
    1: {"name": "abandoned crossroads",
        "shades": ("#090a13", "#0e142b", "#192246", "#2d386b", "#4f5ea1", "#8191d8"),
        "accent": "#c4d2ff", "fog": "#3c4a8a"},
    2: {"name": "overgrown path",
        "shades": ("#010103", "#070d18", "#0b182b", "#172c42", "#284a62", "#3a6e7c"),
        "accent": "#a6f0d2", "fog": "#24525e"},
    3: {"name": "crystal mines",
        "shades": ("#413475", "#6c59aa", "#8c66b6", "#b289d1", "#dbb4e2", "#f6e8f8"),
        "accent": "#ffd6f4", "fog": "#9a7ac4"},
}
TEST_AREA = 1                # the palette the test room uses

# --- Depth bands (Stage 5) -----------------------------------------------------
# Parallax: a band at depth d moves d times as fast as the camera.
DEPTH_FAR = 0.3              # faintest shapes dissolving into fog
DEPTH_BG = 0.6               # paler, low contrast, fogged
DEPTH_SHAFTS = 0.8           # light shafts sit between the background and the play layer
DEPTH_FG = 1.3               # near-black blurred silhouettes in front
BG_SEED = 7                  # same seed = same decoration every run
FAR_SPACING = (150, 260)     # px between far-background shapes
BG_SPACING = (110, 220)      # px between background shapes
FAR_FOG_MIX = 0.72           # how far far-background shapes are blended into the fog (0..1)
BG_FOG_MIX = 0.45
FG_SPACING = (260, 520)      # px between foreground clumps along the bottom edge
FG_TALL_EVERY = (900, 1500)  # px between the tall foreground vines that cross the whole screen
FG_BLUR = 6                  # cheap_blur factor for foreground silhouettes
TILE_RIM = 3                 # px pale rim on edges that face the air
TILE_OUTLINE = 3             # px ink line around every edge that faces the air
INK_OUTLINE = 3              # px dark outline around every character sprite

# --- Light and atmosphere (Stage 5) ----------------------------------------------
FOG_MAX_ALPHA = 165          # fog between background and play layer, thicker lower down
VIGNETTE_STRENGTH = 190      # alpha at the very corners
VIGNETTE_START = 0.45        # 0 = darkening starts at the centre, ~0.9 = only at the edges
SHAFT_COUNT_PER_1000PX = 1.4 # diagonal light shafts per 1000 px of room width
SHAFT_WIDTH = (50, 130)
SHAFT_ANGLE = 18             # degrees from vertical
SHAFT_STRENGTH = 0.42        # brightness added at a shaft's centre (0..1 of the accent colour)
LAMP_SPACING = (11, 18)      # tiles between lamp posts on long floors
LAMP_HEIGHT = 84             # px from floor to lantern
LAMP_GLOW_RADIUS = 92
LAMP_GLOW_STRENGTH = 0.80    # 0..1 of the accent colour
LAMP_FLICKER = 0.06          # small brightness wobble
GAUNTLET_GLOW_RADIUS = 30    # normal; grows with charge...
GAUNTLET_GLOW_CHARGED = 54   # ...up to this at full charge
GAUNTLET_GLOW_STRENGTH = 0.75
HURT_DIM_TIME = 0.45         # when you're hit, an extra vignette darkens the screen edges...
HURT_VIGNETTE_STRENGTH = 90  # ...this dark at the corners at first, fading out over HURT_DIM_TIME
HURT_VIGNETTE_START = 0.55   # where the darkening starts (0 = centre, ~0.9 = the edges)

# --- Ambient particles (Stage 5) ---------------------------------------------------
MOTES = ((0.6, 34, 1.2), (1.0, 18, 1.8), (1.3, 8, 3.0))  # (depth, count, size) per layer
MOTE_SPEED = (6.0, 18.0)     # px/s drift
MOTE_RISE = 8.0              # px/s upward drift on average
MOTE_BRIGHTNESS = (0.25, 0.7)

# --- Characters (Stage 5) ------------------------------------------------------------
ANIM_FPS = 10                # characters animate choppier than the camera (like hand-drawn frames)
COLOR_INK = (5, 5, 10)               # outline colour for all ink art
# Player: a gauntlet brawler in Hollow Knight values. Dark ink body, pale bone armour
# plates and a pale mask (the brightest thing in the game); the gauntlet's energy lines
# are the only glowing part (their colour is COLOR_GAUNTLET / COLOR_EMPOWER).
COLOR_PLAYER_FACE = (246, 248, 255)  # mask
COLOR_PLAYER_ARMOR = (218, 222, 238) # chest plate, shoulder pauldron, knee guards, gauntlet plates
COLOR_PLAYER_ARMOR_SHADE = (150, 156, 188)
COLOR_PLAYER_BODY = (36, 38, 58)     # undersuit, arms, legs (near-black ink blue)
COLOR_PLAYER_SASH = (92, 40, 58)     # the cloth at the waist: muted wine, never brighter than the armour
COLOR_GAUNTLET_SHELL = (46, 44, 62)  # dark metal of the gauntlet
COLOR_CANNON = (120, 126, 156)       # Hand Cannon barrel on the left forearm
COLOR_ENEMY_LEGS = (34, 36, 54)
COLOR_ENEMY_SHELL = (74, 82, 128)    # lighter rim on enemy bodies
COLOR_LAMP = (250, 250, 255)         # lantern core: drawn white-hot
COLOR_INK_SPLASH = (6, 6, 12)        # black ink blobs on hits

# --- Colours (Area 1 palette from the brief, dark -> light) --------------------
AREA1 = [_hex(c) for c in AREA_PALETTES[1]["shades"]]
COLOR_TILE_EDGE = AREA1[4]
COLOR_DUST = AREA1[5]
COLOR_OUTLINE = COLOR_INK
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
COLOR_ENEMY_BODY = (38, 42, 72)
COLOR_ENEMY_FACE = (205, 210, 228)
COLOR_DANGER = (255, 140, 50)
COLOR_DANGER_HOT = (255, 210, 140)
COLOR_STUN = (255, 240, 170)
COLOR_SLOW = (130, 170, 255)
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

# --- Impact frames (Stages IF-1, IF-2) ------------------------------------------------
# A short burst of stylised ink frames when an Empowered punch connects. The world is
# frozen during the still beats; key presses wait and run on the first tick of `return`,
# where time eases back for the world (the player always runs at full speed).
IMPACT = {
    "enabled": True,
    "tint": {"empowered_punch": (120, 90, 255),   # the attack's colour: blue-violet punch...
             "meteor": (255, 150, 40)},             # ...orange meteor (not red: red flashes are unsafe)
    # Paper (silhouette background), ink (actors) and terrain tones: see "area_tones" below.
    "dark_level": 0.30,                  # the dark beat: the real frame at 30 % brightness
    "dark_glow_radius": 34,              # small glow growing at the contact point in the dark beat
    "negative_glow_radius": 70,
    "tint_glow_radius": 120,
    "return_glow_radius": {0: 90, 1: 110, 2: 140, 3: 170},  # fading bloom during `return`
    "star_length": 74,                   # four-point star on the contact point: long arms along the blow...
    "star_height": 34,                   # ...shorter arms across it...
    "star_waist": 6,                     # ...and this thick in the middle
    # Tier score: damage / 100, +0.5 per extra target, +1 wall slam, +1 kill, +1.5 boss.
    # A wall slam that is going to happen counts its bonus damage (WALL_SLAM_DAMAGE) too.
    "score": {"damage_div": 100.0, "extra_target": 0.5, "wall_slam": 1.0, "kill": 1.0, "boss": 1.5},
    "tier_thresholds": (1.5, 3.0),       # tier 1 below 1.5, tier 2 below 3.0, else tier 3
    "min_seconds_between": 1.0,          # fatigue: a sequence this soon after the last drops a tier
    # Beats per tier, in 120 Hz ticks. Tier 0 only happens when fatigue lowers tier 1.
    "recipes": {
        0: (("dark", 4), ("silhouette", 8), ("return", 16)),                              # 233 ms
        1: (("dark", 6), ("silhouette", 10), ("negative", 6), ("return", 22)),            # 367 ms
        2: (("dark", 6), ("silhouette", 10), ("negative", 6), ("tint", 10), ("return", 26)),  # 483 ms
        3: (("dark", 6), ("silhouette", 10), ("negative", 6), ("ink", 10), ("tint", 10),
            ("return", 30)),                                                              # 600 ms
    },
    # Meteor Strike (IF-3): longer beats, radial lines, a shockwave ring. 617 ms / 700 ms.
    "meteor_recipes": {
        0: (("dark", 6), ("silhouette", 10), ("tint", 10), ("return", 24)),
        1: (("dark", 10), ("silhouette", 12), ("negative", 8), ("tint", 14), ("return", 30)),
        2: (("dark", 10), ("silhouette", 12), ("negative", 8), ("tint", 14), ("return", 30)),
        3: (("dark", 10), ("silhouette", 12), ("negative", 8), ("ink", 10), ("tint", 14), ("return", 30)),
    },
    "meteor_lines": {0: 34, 1: 46, 2: 54, 3: 64},  # radial wedges around the landing point
    "meteor_upper_share": 0.8,           # share of radial lines above the ground
    "meteor_ring": 0.75,                 # shockwave ring radius = METEOR_RADIUS x this (screen px)
    "meteor_ring_width": 5,
    # Flash safety (WCAG 2.3.1): a flash = two opposite luminance changes of >= flash_delta where
    # the darker picture is below flash_dark_below. Never more than 3 in any second.
    "max_flashes_per_second": 3,         # do not raise
    "flash_delta": 0.10,
    "flash_dark_below": 0.80,
    "screen_flash_luminance": 0.9,       # the meteor's white landing flash (when no sequence plays)
    "normal_luminance": 0.05,            # rough brightness of normal play (the game is dark)
    # Reduce flashing (settings): negative and ink become tint, paper-white becomes mid-grey.
    "reduced_paper": (118, 114, 110),
    "reduced_terrain": (92, 88, 86),
    # IF-4: no two impacts look the same. Each sequence draws its own numbers (from its seed):
    "variation": {"line_count": 0.2,     # line count x 0.8 .. 1.2
                  "angle_deg": 7.0,      # the punch streaks tilt up to this much
                  "star_scale": 0.15,    # star size x 0.85 .. 1.15
                  "ring_scale": 0.12,    # meteor ring radius x 0.88 .. 1.12
                  "zoom": 0.015},        # punch-in zoom +- this
    # Paper, ink and terrain tones per area (IF-4): each area's own colour in the drawings.
    "area_tones": {
        1: {"paper": (236, 238, 246), "ink": (10, 10, 22), "terrain": (196, 200, 214)},   # cold blue-violet
        2: {"paper": (232, 240, 236), "ink": (3, 13, 18), "terrain": (190, 206, 202)},    # deep teal
        3: {"paper": (246, 236, 244), "ink": (30, 16, 42), "terrain": (214, 196, 214)},   # pink-violet
    },
    "boss_min_tier": 2,                  # a hit on the boss is never smaller than tier 2 (not even fatigued)
    # Sound hooks on the beats: dark ducks other sounds, silhouette a sharp hit, return the boom.
    "duck_level": 0.35,                  # other sounds play at this volume...
    "duck_time": 0.45,                   # ...for this long after the dark beat starts
    "zoom": {0: 1.03, 1: 1.04, 2: 1.07, 3: 1.10},   # punch-in towards the contact point (beats 2-5)
    "shake": {0: 0.25, 1: 0.35, 2: 0.5, 3: 0.65},   # trauma added when `return` starts
    "return_ease": 1.5,                  # world speed during return = progress ** this
    # Speed lines: thin wedges along the blow, tips pointing at the contact point.
    "lines": {0: 18, 1: 26, 2: 32, 3: 40},
    "line_far": 1100,                    # px: where the wide end starts (off screen)
    "line_behind_share": 0.7,            # share coming from behind the hit
    "line_spread": 120,                  # px: spread across the blow (Gaussian sigma)
    "line_converge": 0.25,               # tips sit this much closer to the blow's axis
    "line_gap": (36, 170),               # px between a tip and the contact point
    "line_width": (1.0, 5.0),            # half width of the wide end
    # Wall cracks (only when the knockback is going to end in a wall slam).
    "crack_count": 6,                    # + tier
    "crack_spread": 1.4,                 # radians either side of "straight into the wall"
    "crack_segments": (3, 6),
    "crack_step": (10, 22),
    # The two real-frame beats.
    "levels_size": (96, 54),             # small copy used to find grey percentiles
    "ink_cut_percentile": 0.5,           # two-tone cut at the frame's own mid-grey
    "tint_black": 0.05,                  # duotone black point...
    "tint_white": 0.97,                  # ...and white point (percentiles)
    "tint_floor": (8, 6, 16),            # lifts black to near-black
    "tint_actor_level": 0.12,            # actors and lines in the tint beat: tint x this
    "cancel_window": 0.15,               # s after the freeze in which a jump still cancels the punch
}

# --- The world (Stage 6) -------------------------------------------------------------
START_ROOM = "a1_gate"               # where a new game starts (its 'P' tile)
TEST_ROOM_ID = "test"                # the Stage 1-5 test room (F4), not part of the world
SAVE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "save.json")
ALL_ABILITIES = ("punch", "cannon", "slam", "block")
START_ABILITIES = ("punch", "cannon")  # Seismic Slam and Power Block are found at altars
ABILITY_NAMES = {"punch": "Rocket Punch", "cannon": "Hand Cannon", "slam": "Seismic Slam",
                 "block": "Power Block"}
ABILITY_HINTS = {"slam": "Left Shift: leap towards the pointer and drive down. Punch or E while rising: slam cancel",
                 "block": "hold E: guard the pointer's side. Block 100 damage: Empowered"}
PROP_LETTERS = {"=": "bench", "v": "vendor", "!": "altar", "$": "cache"}
PROP_SIZES = {"bench": (60, 26), "vendor": (40, 62), "altar": (44, 56), "cache": (30, 24)}
INTERACT_RANGE = 36          # px: how close (horizontally) you must stand to a bench, vendor or altar
ROOM_CACHE_SIZE = 4          # built rooms (pictures) kept in memory, so going back is instant
TRANSITION_FADE_OUT = 0.12   # walking out of a room: fade to black (world frozen)...
TRANSITION_FADE_IN = 0.20    # ...and back in, in the next room
ARRIVE_UP_SPEED = 860.0      # entering a room through its floor: at least this upward speed...
ARRIVE_UP_MARGIN = 28.0      # ...and enough to lift the feet this far above the top of the shaft
HAZARD_DAMAGE = 30.0         # falling into a pit costs one mask...
HAZARD_FADE = 0.3            # ...and puts you back on the last safe ground after this fade
HAZARD_INVULN = 0.8
DEATH_FREEZE = 0.5           # out of masks: the world stops for a moment...
DEATH_FADE_OUT = 0.7         # ...fades out...
DEATH_FADE_IN = 0.6          # ...and you wake at your last bench
CACHE_DROP = 12              # currency pieces from a cache
MAP_PRICES = {1: 15, 2: 40, 3: 60}
AREA_NAMES = {1: "Lantern Crossing", 2: "Overgrown Reach", 3: "Glass Mines"}
AREA_TITLE_TIME = 2.8        # the area name shown when you enter a new area
BANNER_TIME = 4.5            # messages ("Seismic Slam", "Rested")
WALL_BREAK_SHAKE = 0.55
WALL_BREAK_HITSTOP = 8
# Death ghost: appears where you died and holds the currency you lost.
GHOST_HP = 90.0
GHOST_SIZE = (34, 44)
GHOST_SPEED = 110.0
GHOST_NOTICE = 460.0
GHOST_LUNGE_RANGE = 220.0    # starts a lunge when you're this close...
GHOST_TELEGRAPH = 0.55       # ...after glowing this long...
GHOST_LUNGE_SPEED = 600.0    # ...flying at you this fast...
GHOST_LUNGE_TIME = 0.45
GHOST_RECOVER = 0.9          # ...then it drifts, open to punishment
COLOR_GHOST = (18, 14, 30)
COLOR_GHOST_GLOW = (150, 110, 255)
# Props and menus.
COLOR_BENCH_WOOD = (64, 52, 70)
COLOR_VENDOR_CLOAK = (58, 48, 62)
COLOR_ALTAR = {"slam": (140, 255, 190), "block": (200, 225, 255)}
COLOR_WALL_CRACK = (150, 160, 200)
COLOR_WALL_REINFORCED = (120, 105, 255)
COLOR_MENU_TEXT = (238, 234, 224)    # light serif-style text on black (the brief's menu style)
COLOR_MENU_DIM = (130, 128, 140)
COLOR_MENU_LINE = (170, 166, 180)
MENU_BG_ALPHA = 215
MENU_FONT = "georgia,palatinolinotype,timesnewroman,serif"
MAP_PLAYER_BLINK = 3.0       # blinks per second

# --- Meteor Strike (Stage 7) ---------------------------------------------------------
METEOR_METER_MAX = 600.0     # damage you must deal to fill the meter (Q when full)
METEOR_RISE_SPEED = 1500.0   # leap straight up and out of sight...
METEOR_RISE_TIME = 0.3
METEOR_AIM_TIME = 3.0        # ...then steer the target circle with A/D for up to 3 s (Sjef: 2 s was too short)...
METEOR_AIM_SPEED = 620.0
METEOR_FALL_SPEED = 2600.0   # ...and crash down (Q, J or Space drops early)
METEOR_DROP_HEIGHT = 9       # tiles above the target you fall from (less under a ceiling)
METEOR_RADIUS = 160.0        # ~5 tiles
METEOR_DAMAGE_CENTER = 150.0 # damage falls off from the centre...
METEOR_DAMAGE_EDGE = 50.0    # ...to the edge
METEOR_KNOCKBACK = 700.0     # outwards, plus lift
METEOR_LIFT = 480.0
METEOR_OVERHEALTH = 60.0     # The Best Defense: more per enemy than a normal hit
METEOR_HEAL_PER_SECOND = 20.0  # masks refill while you rise and aim (a full 3.3 s heals ~2 masks)
METEOR_LAND_TIME = 0.3       # landing lag
METEOR_HITSTOP = 22          # the longest freeze and the biggest shake in the game
METEOR_SHAKE = 1.0
METEOR_FLASH_TIME = 0.14     # one soft white flash on landing (photosensitivity: one flash only)
METEOR_FLASH_ALPHA = 110
METEOR_ZOOM = 0.86           # the camera zooms out to this while aiming...
METEOR_ZOOM_RATE = 9.0       # ...this fast (1/s)
METEOR_AIM_DARKEN = 80       # and the screen darkens (alpha)
COLOR_METEOR = (255, 150, 40)        # orange (never saturated red: photosensitivity)
COLOR_METEOR_HOT = (255, 225, 170)

# --- The first boss: the Bellwarden (Stage 7) --------------------------------------------
BOSS_ID = "bellwarden"
BOSS_NAME = "The Bellwarden"
BOSS_TITLE = "keeper of the sealed throne"
BOSS_HP = 1400.0
BOSS_SIZE = (80, 100)
BOSS_WALK_SPEED = (140.0, 175.0)         # (phase 1, phase 2)
BOSS_WALK_TIME = 5.0                     # walks towards you this long before the smash; charges if it can't reach you
BOSS_IDLE_TIME = (0.9, 0.55)             # pause between attacks
BOSS_INTRO_TIME = 2.6                    # gates shut, name shown, you can't move
BOSS_TRIGGER_COLS = 7                    # walk this many tiles into the arena to start the fight
BOSS_ROAR_TIME = 1.4                     # phase 2 starts at 50 % HP with a roar (invulnerable)
BOSS_PHASE2_AT = 0.5
BOSS_CONTACT_DAMAGE = 30.0
BOSS_KNOCKBACK_MULT = 0.0                # can't be pushed... unless staggered:
BOSS_STAGGER_KNOCKBACK_MULT = 0.9
# 1. Bell Smash (block it): hammer raised, then a big hit in front.
BOSS_SMASH_RANGE = 210.0                 # starts the smash when you're this close in front
BOSS_SMASH_WINDUP = (0.95, 0.75)
BOSS_SMASH_TIME = 0.15
BOSS_SMASH_REACH = 230
BOSS_SMASH_HEIGHT = 130
BOSS_SMASH_DAMAGE = 60.0                 # two masks; blocked: 25 % and 60 towards Empowered
BOSS_SMASH_RECOVER = 0.8
BOSS_WAVE_SPEED = 600.0                  # phase 2: the smash also sends a floor wave (jump it)
BOSS_WAVE_DISTANCE = 560.0
BOSS_WAVE_SIZE = (30, 40)
BOSS_WAVE_DAMAGE = 30.0
# 2. Bell Quake (dodge with the slam): the whole floor erupts; the high ledges are safe.
BOSS_QUAKE_WINDUP = (1.2, 1.0)
BOSS_QUAKE_TIME = 0.9
BOSS_QUAKE_HEIGHT = 48                   # px above the arena floor that hurts
BOSS_QUAKE_DAMAGE = 30.0
BOSS_QUAKE_RECOVER = 1.1
# 3. Charge (leaves it open to a wall slam): runs into the wall and staggers.
BOSS_CHARGE_WINDUP = (0.8, 0.65)
BOSS_CHARGE_SPEED = (650.0, 800.0)
BOSS_CHARGE_BOUNCE = 260.0
BOSS_STAGGER_TIME = (2.4, 2.0)           # punch it back into the wall now
BOSS_CHARGE_DUCK = 26                    # the charge is low: its hurtbox is this much shorter (jump it)
BOSS_DROP = (60, 60)
COLOR_BOSS_CLOAK = (26, 22, 34)
COLOR_BOSS_ARMOR = (70, 66, 86)
COLOR_BOSS_BELL = (150, 128, 96)
COLOR_BOSS_BAR = (230, 226, 214)
COLOR_BOSS_BAR_LOSS = (180, 60, 40)
COLOR_GATE = (40, 38, 50)

# --- Key bindings (each action can have several keys) --------------------------
KEYS = {
    "left": (pygame.K_a,),
    "right": (pygame.K_d,),
    "jump": (pygame.K_SPACE,),
    "punch": (pygame.K_j,),
    "slam": (pygame.K_LSHIFT, pygame.K_k),
    "cannon": (pygame.K_u,),
    "block": (pygame.K_e, pygame.K_l),
    "debug": (pygame.K_F1,),
    "debug_empower": (pygame.K_F2,),     # test mode: stay Empowered, no punch cooldown (see F1)
    "debug_unlock": (pygame.K_F3,),      # test aid: unlock every ability
    "debug_test_room": (pygame.K_F4,),   # test aid: go to the Stage 1-5 test room and back
    "debug_meter": (pygame.K_F5,),       # test aid: fill the Meteor Strike meter
    "meteor": (pygame.K_q,),
    "melee": (pygame.K_f,),               # quick gauntlet swipe (mouse 5 too, see MOUSE_BUTTONS)
    "reset": (pygame.K_r,),
    "quit": (pygame.K_ESCAPE,),          # closes a menu first; opens the pause menu otherwise
    "interact": (pygame.K_w, pygame.K_UP),   # rest at a bench, talk, take an altar
    "map": (pygame.K_m, pygame.K_TAB),
    "menu_up": (pygame.K_w, pygame.K_UP),
    "menu_down": (pygame.K_s, pygame.K_DOWN),
    "menu_left": (pygame.K_a, pygame.K_LEFT),
    "menu_right": (pygame.K_d, pygame.K_RIGHT),
    "menu_back": (pygame.K_BACKSPACE,),
    "confirm": (pygame.K_SPACE, pygame.K_RETURN, pygame.K_e, pygame.K_j),
}

# Mouse buttons as pygame numbers them: 1 left, 2 middle, 3 right, 6 side back (mouse 4),
# 7 side forward (mouse 5). 4 and 5 are the scroll wheel and can't be held, so never bound.
MOUSE_BUTTONS = {
    "cannon": (1,),
    "punch": (3,),                       # right click (J also works)
    "melee": (7,),                       # MB5, the front side button (F also works)
}
MOUSE_HELD_INDEX = {1: 0, 2: 1, 3: 2, 6: 3, 7: 4}   # button -> index in mouse.get_pressed(5)

# --- Melee: a quick gauntlet swipe that never changes the player's state ------------------
# Aim above MELEE_VERTICAL_ANGLE degrees swipes up; below minus that, in the air, swipes down
# and bounces you off what you hit (a pogo). Every third swipe in a row is a heavier finisher.
MELEE_DAMAGE = 14.0
MELEE_FINISHER_DAMAGE = 22.0
MELEE_ACTIVE_TIME = 0.10                 # the hitbox lasts this long
MELEE_COOLDOWN = 0.30                    # time between swipes
MELEE_COMBO_WINDOW = 0.55                # a swipe this soon after the last continues the combo
MELEE_REACH = 46                         # px in front of the body (sideways swipe)
MELEE_HEIGHT = 46                        # px tall (sideways swipe)
MELEE_REACH_V = 50                       # px above / below the body (up / down swipe)
MELEE_WIDTH_V = 58                       # px wide (up / down swipe)
MELEE_VERTICAL_ANGLE = 55
MELEE_KNOCKBACK = (160.0, -60.0)         # sideways swipe
MELEE_FINISHER_KNOCKBACK = (420.0, -140.0)
MELEE_UP_KNOCKBACK = -260.0              # vy given by an up swipe
MELEE_POGO_SPEED = 620.0                 # player vy (up) after a down swipe connects
MELEE_HITSTOP = 3                        # freeze ticks per hit (a normal hit is 8)
MELEE_SHAKE = 0.08
MELEE_SLASH_COLOR = (236, 226, 210)      # the pale arc drawn for the swipe

# --- Stage 8: menus, settings, sound, controller ------------------------------------
SETTINGS_FILE = "settings.json"
REBINDABLE = ("left", "right", "jump", "melee", "punch", "slam", "block", "cannon", "meteor", "interact",
              "map")
BINDING_SLOTS = 2                        # inputs per action, for keyboard/mouse and for the controller
ACTION_NAMES = {"left": "Run left", "right": "Run right", "jump": "Jump / cancel", "punch": "Rocket Punch", "melee": "Melee swipe",
                "slam": "Seismic Slam", "block": "Power Block", "cannon": "Hand Cannon",
                "meteor": "Meteor Strike", "interact": "Rest / talk / take", "map": "Map"}
DEFAULT_VOLUME = 0.7                     # 0..1, master volume for every sound
DEFAULT_MUSIC_VOLUME = 0.5               # 0..1, music volume
MUSIC_FADE = 1.2                         # s: one track fades out, the next fades in
# Music: assets/music/<name>.ogg (or .mp3 / .wav), looped. A missing file is silence.
MUSIC_TRACKS = {"title": "title", "credits": "credits", "boss": "boss",
                1: "area1", 2: "area2", 3: "area3"}   # area number -> track
VOLUME_STEP = 0.1
TITLE_NAME = "HARD PLAT"
TITLE_TAGLINE = "a gauntlet in the dark"
TITLE_MOTES = 70                         # drifting specks behind the title
NEW_GAME_CONFIRM_TIME = 2.5              # "press again to start over" stays this long
NEW_GAME_TITLE = "Find the sealed throne"
NEW_GAME_LINE = "Lost? ESC pauses and tells you where to go next."

# Sounds: assets/sounds/<name>.wav (or .ogg). A missing file is silent unless
# PLACEHOLDER_SOUNDS is True; then a sound is made in code from (start Hz, end Hz, length s,
# noise 0..1). The last number is each sound's volume (0..1), used for real files too.
PLACEHOLDER_SOUNDS = False
SOUND_RATE = 44100
SOUNDS = {
    "jump": (300, 520, 0.08, 0.1, 0.35), "land": (120, 70, 0.07, 0.6, 0.3),
    "charge_full": (880, 1320, 0.09, 0.0, 0.35), "punch": (180, 90, 0.14, 0.7, 0.45),
    "hit": (220, 60, 0.12, 0.8, 0.6), "wall_slam": (110, 35, 0.32, 0.9, 0.85),
    "wall_hit": (160, 60, 0.12, 0.8, 0.45), "jump_cancel": (420, 760, 0.07, 0.2, 0.35),
    "slam_start": (200, 420, 0.1, 0.3, 0.35), "slam_land": (90, 30, 0.28, 0.9, 0.75),
    "slam_cancel": (500, 900, 0.08, 0.1, 0.4), "bhop": (360, 720, 0.09, 0.2, 0.4),
    "slide": (900, 700, 0.12, 0.8, 0.25), "cannon": (300, 120, 0.1, 0.9, 0.45),
    "block_start": (600, 500, 0.06, 0.1, 0.3), "block_hit": (700, 300, 0.12, 0.6, 0.5),
    "empowered": (300, 1200, 0.45, 0.1, 0.55), "hurt": (240, 90, 0.2, 0.5, 0.6),
    "enemy_die": (400, 80, 0.25, 0.5, 0.45), "pickup": (1200, 1600, 0.05, 0.0, 0.2),
    "shoot": (500, 300, 0.1, 0.3, 0.25), "heavy_smash": (100, 40, 0.3, 0.9, 0.7),
    "boss_smash": (80, 30, 0.4, 0.9, 0.85), "boss_quake": (60, 30, 0.7, 1.0, 0.8),
    "boss_charge": (140, 220, 0.3, 0.6, 0.6), "boss_wall": (90, 30, 0.45, 1.0, 0.9),
    "boss_roar": (120, 70, 0.9, 0.5, 0.8), "meteor_rise": (200, 900, 0.4, 0.4, 0.55),
    "meteor_land": (70, 20, 0.7, 1.0, 1.0), "break_wall": (150, 40, 0.4, 1.0, 0.7),
    "bench": (440, 660, 0.35, 0.0, 0.35), "altar": (330, 990, 0.8, 0.05, 0.5),
    "door": (200, 150, 0.15, 0.3, 0.2), "die": (300, 60, 0.9, 0.3, 0.6),
    "menu_move": (700, 700, 0.03, 0.0, 0.2), "menu_confirm": (600, 900, 0.07, 0.0, 0.3),
    "gate": (90, 60, 0.5, 0.9, 0.7),
    "impact_dark": (180, 60, 0.12, 0.6, 0.4), "impact_hit": (900, 200, 0.1, 0.9, 0.8),
    "impact_boom": (70, 25, 0.8, 1.0, 1.0),
    "charge": (200, 600, 1.0, 0.3, 0.45),   # plays while the punch charges, cut when it ends
    "charge_hold": (600, 600, 1.0, 0.3, 0.45),  # takes over after "charge" while still held (loops)
    "punch_hit": (220, 60, 0.12, 0.8, 0.6), "cannon_hit": (300, 140, 0.06, 0.8, 0.35),
    "melee_swing": (500, 300, 0.07, 0.8, 0.3), "melee_hit": (260, 120, 0.08, 0.7, 0.5),
}

# Controller (pygame joystick, Xbox-style button numbers as SDL reports them on Windows).
PAD_DEADZONE = 0.35                      # stick movement smaller than this is ignored
PAD_AIM_DISTANCE = 220                   # px from the player: where the right stick puts the aim
PAD_TRIGGER_AT = 0.5                     # a trigger counts as pressed past this
# Controller codes: a button's number, or PAD_TRIGGER_CODE + axis for a trigger (104 = LT).
PAD_TRIGGER_CODE = 100
PAD_MENU = {0: ("confirm",), 1: ("menu_back",), 7: ("quit",)}   # fixed: A, B, Start
PAD_DEFAULTS = {                         # rebindable game actions (settings -> Controls)
    "jump": (0,),                        # A
    "interact": (1,),                    # B
    "punch": (2,),                       # X
    "meteor": (3,),                      # Y
    "block": (4, 104),                   # LB, LT
    "slam": (5,),                        # RB
    "cannon": (105,),                    # RT
    "melee": (9,),                       # right stick click
    "map": (6,),                         # Back / View
}
PAD_NAMES = {0: "A", 1: "B", 2: "X", 3: "Y", 4: "LB", 5: "RB", 6: "Back", 7: "Start", 8: "L-stick",
             9: "R-stick", 104: "LT", 105: "RT"}
PAD_AXES = (0, 1, 2, 3)                  # left x, left y, right x, right y

