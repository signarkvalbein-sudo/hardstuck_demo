# Hard plat — design notes

2D metroidvania in Python + pygame-ce. Hollow Knight structure and look, a
Doomfist-inspired gauntlet brawler as the player. Full brief: "Hard plat — Build
Instructions for the AI". All numbers live in `config.py`; this file is a copy
of the important ones.

## How to run

```
.venv/bin/python main.py        # Mac
.venv\Scripts\python main.py    # Windows
```

First-time setup (Python 3.11+):

```
/opt/anaconda3/bin/python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

The game opens on the title screen (Continue / New game / Settings / Credits / Quit).
Add `--new` to skip the title and start a new game without reading `save.json`.

Controls: A/D run · Space jump (and cancel) · mouse 5 (or F): melee swipe ·
hold right click (or J), release: Rocket Punch ·
Left Shift (or K): Seismic Slam towards the mouse pointer (once found) · U or left click: Hand Cannon
towards the pointer · hold E (or L): Power Block (once found) · W/Up: rest at a
bench, talk to the vendor, take an altar · M or Tab: map · F1 debug · F2 test mode (stay
Empowered, no punch cooldown) · F3 unlock every ability · F4 test room and back ·
R back to the last safe ground · Q Meteor Strike · Esc closes a menu, otherwise pauses.
Every key, mouse button and controller button can be changed in Settings -> Controls.
Controller: left stick / d-pad run, right stick aims, A jump, X punch, R-stick click melee,
RB slam, LB or LT block, RT cannon, Y meteor, B interact, Back map, Start pause.

## Key numbers

| Thing | Value |
|---|---|
| Simulation | fixed 120 Hz, render capped at 144 fps |
| View | 960x540, scaled to the window (2x = 1920x1080 when it fits) |
| Tile / player hitbox | 32 px / 28x60 px |
| Run speed | 300 px/s, instant start/stop |
| Gravity / jump | 2400 px/s² / every jump 120 px high (3.75 tiles), tap or hold (take-off ~770 px/s) |
| Max fall speed | 1400 px/s |
| Air momentum | speed above 300 kept until landing; braking against it 1500 px/s² |
| Jump buffer / coyote | 0.1 s / 0.1 s |
| Punch charge | 0–1.0 s → 96 px (tap) to 320 px (full); move at 35 % while charging |
| Punch dash | 1200 px/s, gravity off, cooldown 1.5 s (starts at release) |
| Punch end (no cancel) | 0.1 s recovery, speed drops to 300 px/s |
| Punch jump cancel | keep vx capped at 900 px/s, vy = -500 |
| Aiming | mouse pointer for Hand Cannon and Slam; crosshair + cannon line + slam arc preview |
| Slam arc | towards the pointer's side; blends by aim height: at/below horizontal = low arc (apex 112 px, lands 512 px away), straight up = high arc (apex 288, lands 416) |
| Slam physics | rise under 4200 px/s² (normal gravity is 2400), then drive down at 6000 px/s² up to 1800 px/s keeping 75 % of vx; cooldown 3 s |
| Slam landing | 0.18 s lag, shockwave radius 96 px, shake 0.32 |
| Slam momentum | 50 % of your speed above run speed (300) in the slam's direction is added to the slam's vx; moving the other way changes nothing |
| Bhop slam | jump held on landing: a normal 120 px jump that keeps the slam's vx, no lag |
| Slide (slope slam) | starts ≥ 750 px/s downhill, +1600·steepness px/s², steer 900, flat friction 1200, max 1100 |
| Slam cancel | J during the rise → punch charge, keeps vx and vy |
| Slopes | 45° and 22.5° (1:2); feet follow the slope at their middle |
| Hit-stop | 8 ticks on a hit, 14 on a wall slam (frozen steps keep key presses) |
| Shake (trauma) | hit 0.18, slam landing 0.32, hurt 0.35, wall punch 0.45, wall slam 0.7 |
| Punch damage / knockback | 30–80 / 500–1100 px/s by charge, +180 lift; stops at the first enemy |
| Knockback drag | 1800 px/s² → a full punch pushes ~10 tiles |
| Wall slam | impact ≥ 350 px/s: +40 damage, 0.5 s stun (wall within ~9 tiles at full charge) |
| Meteor Strike (Q) | meter fills from damage dealt; rise (no collision) → aim 3 s (hidden, A/D steers the target, camera zooms out to 0.87) → fall; heals 20 hp/s during rise and aim; blast 150 → 50 damage over 160 px, overhealth +60, quake waves both ways |
| Bellwarden (boss) | 1400 HP, phase 2 at 50 % (invulnerable roar); order smash, charge, smash, quake; walk 140/175 px/s up to 5 s, then it charges instead |
| Boss attacks | smash 60 (block = 25 %), quake 30 unblockable (stand on a ledge), charge (hurtbox 26 px lower; jump it) → wall → 2.4/2.0 s stagger; phase 2 smash sends a floor wave |
| Slam shockwave | 25 damage, push 260 + lift 380, 1.5 s slow at 50 %, 96 px radius, 40 px high |
| Impact frames (IF-2) | Empowered punch hit only. Score = damage/100 (+40 if a wall slam is coming) +0.5 per extra target +1 wall slam +1 kill; tier 1 < 1.5 ≤ tier 2 < 3.0 ≤ tier 3; one tier lower if the last sequence started < 1.0 s ago (tier 0) |
| Impact recipes (ticks) | tier 0: dark 4, sil 8, return 16 (233 ms) · tier 1: dark 6, sil 10, neg 6, return 22 (367 ms) · tier 2: + tint 10, return 26 (483 ms) · tier 3: dark, sil, neg, ink 10, tint 10, return 30 (600 ms) |
| Impact feel | world frozen during the still beats; zoom ×1.03/1.04/1.07/1.10 by tier; return: shake 0.25–0.65, bloom, world speed = progress^1.5 (player full speed); jump cancel allowed 0.15 s after the freeze |
| Quake wave | every slam landing: runs forward along the floor at 720 px/s for 288 px (stops at walls and drops, climbs steps ≤ 16 px); 15 damage, slight push 90 + lift 110, 2-tick hit-stop; same attack id as the shockwave (one hit per slam) |
| Hand Cannon | towards the pointer (any direction); 5 pellets × 6 dmg, ±8° cone, 4 shots, +1 per 0.65 s, 0.22 s between shots; pellets are projectiles (no gravity, 1500 px/s, up to 1600 px): full damage to 288 px (1.5× the old 192 px reach), 50 % to 960 px (5×), then 25 % |
| Health | 150 points shown as 5 masks of 30 (partly broken masks show); enemy hit = 30; 1.0 s i-frames; 0.2 s HURT knockback |
| Power Block | hold up to 5 s, cooldown 4 s after; front = pointer side; front hits take 25 % + 160 px/s shove, 0.25 s grace; 35 % walk |
| Empowered | 100 blocked damage (before the reduction) → 20 s or until the next punch; punch ×1.4 speed (1680), ×1.5 distance (480), hits all within 64 px of the target |
| Heavy | 250 HP, 56x64, walk 45; winds up 0.8 s when within 110 px; smash 100 dmg, 96 px in front, 80 high; 1.0 s recover; knockback ×0.5; drops 6–9 |
| Overhealth | +30 per enemy hit by punch/slam, max 150, drains 3/s after 1.5 s; absorbs a whole hit first |
| Walker | 100 HP; patrol 70; notices at 260 px; 0.45 s telegraph; charge 430 for ≤ 1.2 s; 0.7 s recover; drops 3–5 |
| Flyer | 60 HP; keeps 160 px to the side and 96 px above; 0.5 s aim; shot every 2 s at 220 px/s; drops 2–4 |
| Depth bands | far 0.3 · background 0.6 · light shafts 0.8 · play 1.0 · foreground 1.3 (parallax = camera × depth) |
| Palettes | Area 1 #090a13 … #8191d8, accent #c4d2ff, fog #3c4a8a (Areas 2–3 are in config, used from Stage 6) |
| Ink art | 3 px outlines; sprites drawn at 2x and smoothly scaled down; characters animate at 10 fps |
| Light | fog up to alpha 165 (thicker lower down); vignette alpha 190 at the corners; ~1.4 shafts per 1000 px; lamp glow r 92, every 11–18 tiles on long floors |
| Gauntlet glow | r 30 → 54 while charging, warm orange-red; blue-violet r 44 when Empowered |
| Hurt vignette | extra edge vignette (alpha 90 in the corners, smooth fade starting 55 % out) that fades over 0.45 s; glows stay bright |
| Motes | 34 / 18 / 8 at depth 0.6 / 1.0 / 1.3 |
| World (Stage 6) | 23 rooms in 3 areas (8 + 8 + 7), each a text file in `world/rooms/` placed at a world tile position; start in `a1_gate` with punch + cannon |
| Room links | wherever two rooms touch and both are open: walk out of one, arrive in the other with the same position and speed; fade 0.12 s out (world frozen) + 0.20 s in |
| Entering through a floor | upward speed to land beside the hole: at least 860 px/s, enough to lift the feet 28 px above the first floor next to the shaft |
| Pits | falling out of a room with no room below: −30 (one mask), 0.3 s fade, back on the last firm ground, 0.8 s invulnerable |
| Death | 0.5 s freeze, 0.7 s fade, wake at the last bench (or the start) with 0 currency; a shade (90 HP, lunges at 600 px/s after a 0.55 s glow) waits where you died holding the currency |
| Props | bench `=` (refill + respawn point + save), vendor `v` (area maps 15 / 40 / 60), altar `!` (slam in `a2_altar`, block in `a3_altar`), cache `$` (12 currency, any attack opens it) |
| Breakable walls | `C` cracked: any Rocket Punch · `X` reinforced: Empowered punch only (one into the vault, one sealing the Stage 7 throne) |
| Gates | 8-tile pit (jump/punch) · 18-tile gaps (punch + jump cancel) · 8-tile cliff after the slam altar (high slam) · 7-tile well ledge (slam) · 17-tile hall shelf (slam cancel) · reinforced walls (block → Empowered) |

## Measured (scripted runs of the real player code)

| What | Result |
|---|---|
| Plain full punch from the edge | crosses 10 tiles (just) |
| Best reach with no cancel (run, coyote, jump while charging, air punch) — 22,176 tries | 475 px = 14.8 tiles |
| Full punch from the edge + jump cancel | ~22 tiles; for 18 tiles cancel in flight steps 19–31 of 32 |
| Bhop slam (slam forward + hold Space, no punch) | also crosses the 18-tile gap |
| Slam aimed straight up / sideways (measured) | apex 295 / 116 px, lands 427 / 531 px away |
| Highest feet without slam cancel (jump, air punch, punch cancel, slam at 45–90°) — 19,520 tries | 473 px = 14.8 tiles |
| Highest feet with jump + slam straight up + slam cancel | 643 px = 20.1 tiles |
| 17-tile ledge (544 px) | needs the slam cancel (249 working timings) |
| Slam with momentum (low / 45°) | standing or running 16.0 / 14.7 tiles; right after a punch cancel (900) 19.5 / 19.4; out of a full slide (1100) 20.7 / 21.0 |
| Full punch on a walker | 80 damage, 8-tick freeze, shake 0.16; +40 and 14 ticks / shake 0.71 when slammed into a wall |
| Hand Cannon at max fire rate | runs empty after 0.9 s (refill is almost as fast as the fire interval) |
| Blocked hits | walker contact 7.5, projectile 7.5, heavy smash 25; 4 blocked normal hits = 1 mask and Empowered |
| Empowered punch | 1680 px/s, 480 px; hit a target + one 48 px away, not one 192 px away |
| Frame cost (Stage 5, headless) | ~2.3 ms per frame to draw, 0.3 ms per update step; 120 UPS, 144 fps cap reached; world build 0.3 s |
| Impact frames (IF-2, Windows desktop, headless) | beat render: dark 0.6–1.2, silhouette 6–8, negative ~2, ink 8–10, tint 6–8 ms; worst frame during a sequence 7–10.5 ms (hit frame = capture + dark only) |
| Room links (scripted, `s6_links.py`) | all 48 links walked, fallen or jumped through; arrival never inside a wall; the two upward one-ways (canopy → thicket, sink → descent) are on purpose |
| 18-tile gaps (bridge, chasm) | 86 working punch-charge / cancel timings each; the 8-tile gate pit 173 |
| Room build | ~100 ms per room (layers, light, blur), on the black frame of the fade; 4 rooms are kept, so going back is instant |
| Impact tiers (scripted) | full punch on one walker in the open: tier 1 (0.80) · full punch into the pillar: wall slam + kill, tier 3 (3.20) · second Empowered hit 0.4 s later: tier 0 (fatigue) · normal punch: none · jump pressed in the freeze: punch jump cancel on the first return tick (900, -500) |

## Stage log

**Stage 1 — Movement core + Rocket Punch.** 120 Hz fixed-step loop with a
hit-stop hook (unused until Stage 3), 960x540 view scaled into a resizable
window, input layer with stored presses, 0.1 s jump buffer and coyote time, AABB
tile collision (X then Y, sub-stepped), smooth camera with look-ahead and
screen shake. Player state machine: IDLE, RUN, AIR, PUNCH_CHARGE, PUNCH_FLIGHT,
PUNCH_END. Features: run, variable jump, Rocket Punch (usable in the air), punch
jump cancel (buffered from up to 0.1 s before release), uncharged punch boost,
air momentum. Cues: charge ring with white flash at full charge, stretched
sprite + afterimages + speed streaks while dashing, white flash + ring + dust
on jump cancel, cyan trail while carrying momentum, sparks + shake on wall hits.
F1 overlay with state, cancels, velocities, timers, history, hitboxes and grid.

**Stage 2 — Seismic Slam + slam techs.** Slope tiles (45°, 22.5°, and stairs
that collide as 45° ramps) with smooth walking up and down: the middle of the
feet follows the surface, the box corner may dip into the flat tile at a slope's
top, and walking down glues the feet to the ground. New states SLAM_RISE,
SLAM_FALL, SLAM_LAND and SLIDE. Slam aimed by W/S + A/D. Techs: bhop slam
(gold flash + gold dust ring), slope slam into a slide (pink flash, sparks along
the slope, steer with A/D, jump keeps the speed), slam cancel into a punch
(mint flash and ring). Slam landings make a shockwave line both ways, dust, rock
chunks and a short shake. Fix: you can now jump while charging the punch. The
test room grew to 157x28 tiles with a slope valley, a stairs valley and a
tall ledge that needs the slam cancel (now 17 tiles). Code split: `entities/abilities.py`
(punch + slam), `entities/states.py` (State enum and cancel table),
`render/art.py` (player drawing).

**Stage 3 — Combat.** `combat/hitbox.py` (attack ids, so each attack hits a
target once; punch and shockwave hitboxes), `combat/damage.py` (health and
overhealth, hits, knockback, wall slams, hit-stop, shake, Hand Cannon hitscan).
Player: masks with i-frames and a HURT state, The Best Defense overhealth, Hand
Cannon (U / left click). Enemies in `entities/enemies.py`: a walker that charges
after a crouch telegraph and a flyer that keeps its distance and shoots slow
projectiles after an aim telegraph; both can be knocked back, stunned and
wall-slammed, and drop currency that flies to you. Cues: white enemy flash and
spark burst on hits; wall slams add a bigger burst, rings, rock chunks, wall
cracks, longer hit-stop and stronger shake; damage numbers in F1 only. A minimal
`ui/hud.py` shows masks, the overhealth segment and currency. The play scene moved
from main.py to `world/world.py` (the brief's loop uses world.update/draw).

**Stage 4 — Power Block + Empowered Punch.** BLOCK state (hold L or right click)
guarding the pointer's side: front hits take 25 % and a shove instead of HURT,
hits from behind are normal. Blocked damage counts towards Empowered (100 → 4 s):
the next punch is faster, longer and hits everything within 64 px of its target.
Block also works as the slam cancel. Health moved to points behind the masks so
blocked hits break part of a mask. New heavy enemy with an 0.8 s telegraphed
100-damage smash (block it, dodge it, or get behind it during the wind-up). The
HUD gained partly broken masks, three cooldown icons and the Empowered timer.
Cues: see-through shield that flashes white on a block, absorb meter above the
head, blue-violet glowing gauntlet with crackle sparks that flickers in its last
second, blue-violet punch trail and burst rings on the group hit, heavy wind-up
glow and danger zone on the floor. The enemy base class moved to
`entities/enemy_base.py`.

**Stage 5 — The Hollow Knight look.** Everything is drawn from code. `render/palettes.py`
turns the brief's area palettes into named roles. `render/tiles.py` draws the play
layer once per room: near-black stone, a 3 px ink edge and a pale rim on every
surface you can stand on, rounded outer corners. `render/layers.py` builds the other
bands from a seed: a far band of faint columns, arches and stalactites (blurred), a
background of pillars, chains and rubble fogged into the area colour, lamp posts on
long floors, and blurred near-black grass and vines in front. `render/art.py` holds
an ink-sprite toolkit (draw at 2x, stamp a 3 px outline, scale down, cache) and the
player: a heavy brawler with a dark ink body, pale bone armour (chest plate, big
shoulder pauldron, knee guards), a small pale mask with a visor slit, a wine-coloured
waist sash, the Hand Cannon on the left forearm and a torso-sized right gauntlet whose
energy lines glow with the state colour; 20 poses. `render/art_enemies.py` gives the walker (round), flyer (winged) and heavy
(spiky) pale faces and orange eyes. `render/lighting.py` adds glows, diagonal light
shafts, fog, vignette and a hurt vignette. Particles split into a solid pass (dust,
rocks, black ink blobs on hits) and an additive light pass (sparks, rings, streaks),
plus slow motes on three depths. All sprites are built when the world loads.

**Impact frames IF-1 — freeze, capture and two beats** (accepted 2026-12-06; from
"Impact Frames — Research & Build Instructions", now `docs/4-...pdf`). `combat/impact_frames.py` holds `ImpactEvent`, `Beat`,
`ImpactSequence`, `ImpactRenderer` and `build_sequence()`. When an Empowered punch
connects, combat collects the target and everything its splash hit into one event, the
world draws the current frame once as three layers (`scene`, `actors`, `terrain`), and
the sequence plays `dark` then `silhouette` while the world is frozen. `main.py` asks
`world.frozen()` / `world.tick_frozen()` instead of reading hit-stop directly, so
hit-stop and impact frames freeze the same way and key presses wait in the Input
buffer. F1 shows the beat, tick and render time.

**Impact frames IF-2 — full punch recipe + adaptivity** (built 2026-12-06, not yet
accepted). The drawing moved to `render/impact_draw.py` (`ImpactRenderer`, `Layers`, lines,
cracks, zoom, glow); `combat/impact_frames.py` keeps the event, `ImpactSequence`, the new
`ImpactDirector` (tier score, fatigue, same-tick rule) and `build_sequence()`. New beats:
`negative` (silhouette inverted, glow, white star), `ink` (the real frame cut at its own
mid-grey, from grey percentiles of a 96x54 copy), `tint` (duotone near-black → blue-violet),
and `return` (normal play: shake, bloom, time easing back for the world only). Speed lines
are thin wedges along the blow with their tips at the contact point; a four-point star sits
on it. When the hit lands, `Enemy.predict_wall_slam()` runs the knockback ahead on a copy of
the body; a coming wall slam adds its bonus damage to the score and draws cracks into the
wall where the enemy will land. Only `dark` is drawn in the hit's frame; the other beats are
drawn one per rendered frame while earlier ones show. F1 shows tier, score and why, fatigue,
render ms per beat, frame ms, the 3 s peak and the worst frame during the last impact.
F2 is a test mode: stay Empowered and no punch cooldown (to test fatigue).

**Stage 6 — the world** (built 2026-12-06 on the Windows desktop while the user was away,
not yet accepted). Rooms are text files (`world/rooms/*.txt`: a header with name, area, world
position, signs and the altar's ability, then the grid). `world/room.py` loads them (spawns,
props, breakable walls grouped by flood fill); outside a room each edge tile continues
outwards, so an opening leads straight into the neighbour and a wall stays a wall.
`world/atlas.py` reads every header, finds the room at a world point, keeps the last 4
rooms and checks the layout (`python -m world.atlas`: overlaps and openings that run into
a wall). `world/travel.py` has the fades, room changes (position and speed kept; entering
through a floor gives a boost), pits, death and waking at a bench. `world/props.py` does
walls, caches, benches, the vendor and altars; `world/cues.py` took the effect handlers out
of world.py; `world/save.py` is the JSON save. `entities/ghost.py` is the shade,
`entities/cannon.py` the Hand Cannon (moved out of abilities.py). `render/props.py` draws the
props and walls; `ui/menus.py` has banners, prompts and the vendor's shop in a serif font;
`ui/map_screen.py` shows visited rooms of the areas whose map you bought, benches, you and
your shade. Background chains, vines and light shafts are spread over tall rooms now, and
every room has its own decoration seed. The old test room lives on as `world/rooms/test.txt`
(F4). The rooms were generated once by a script and are plain text now: edit them by hand.

**Stage 7 — Meteor Strike and the boss** (built 2026-12-06 on the Windows desktop while the
user was away, not yet accepted). `entities/meteor.py` has the three meteor states
(METEOR_RISE / AIM / FALL) as a player mixin; `combat/meteor_hits.py` the blast;
`render/meteor_draw.py` the aim overlay (darkened world, target ring, timer arc) and the
landing flash. The zoom-out renders the scene to a bigger surface and smooth-scales it down
(`world/impact_hooks.py` holds the impact-frame glue moved out of world.py). The boss is
`entities/boss.py` (an Enemy with its own `mode` state machine), drawn by
`render/art_boss.py` (one pose builder, telegraphs: danger zone, floor glow, charge
arrows, waves). `world/arena.py` runs the fight: walk past column 7 and the gate (G tiles)
shuts, a 2.6 s intro holds you still, the boss bar (`ui/boss_bar.py`) shows, and when it
falls the gate opens and the win is saved (`save.bosses`). Dying resets the fight. The
arena is `world/rooms/a1_throne.txt`, reached through the attic (Lantern Crossing). Scripted checks:
every attack and its answer, phase 2, defeat and save (20/20); both ledges reachable with a
plain slam from 5–8 tiles away at 66–90° aim. Dying with a shade still out now loses that
shade for good (as in the reference game).

**Stage 8 — polish** (built 2026-12-06, not yet accepted). `main.py` now has two scenes:
the title screen and the game. `ui/screens.py` has the title (drifting motes, a pulsing
gauntlet glow), the pause menu (Esc; it also shows a one-line hint towards the next goal,
worked out from your abilities and the save) and the credits; `ui/settings_menu.py` has
volume, screen shake on/off and key rebinding (choose an action, press the new key; a key
taken from another action swaps). Settings live in `settings.json` (`core/settings.py`),
apart from the save, so a new game keeps them. `core/audio.py` is the sound hook: game code
calls `sfx.play("hit")`; every sound is a placeholder built in code at startup (a pitch
sweep plus noise, numbers in `config.SOUNDS`), and a file `assets/sounds/<name>.wav`
replaces one without code changes. `core/input.py` reads controllers (pygame joystick):
buttons send the same actions as keys, sticks and triggers make presses when they start,
the right stick moves the aim. New direction signs in the Crossroads, the Tower Stair and
the Long Hall, and a new-game banner pointing at the pause hint. Checks: 30/30 Stage 8
checks, the real main loop driven by scripted key presses (title → game → pause → quit).

**Impact frames IF-3 — Meteor Strike and flash safety** (built 2026-12-06, accepted
2026-12-11). A Meteor Strike that hits at least one enemy raises an ImpactEvent (kind
`meteor`); one that hits nothing just lands with the old freeze and white flash. The meteor
recipe is longer (617 ms, 700 ms at tier 3), its lines are a radial burst around the landing
point (mostly from above), every beat has a shockwave ring (ink, white in the negative, pale
in the tint) and the tint is orange. `combat/flash_safety.py` measures every beat when it is
drawn (relative luminance of `transform.average_color`) and keeps a rolling history across
sequences; a beat that would make more than 3 flashes in any second is redrawn as tint, or
the previous picture is held. The meteor's plain white flash goes through the same limiter.
Reduce flashing (settings, `settings.json`) turns negative and ink into tint, paper into
mid-grey and skips the white flash. F1 shows the kind, any swapped beats (`tint<-negative`)
and the flash count. Checks: 18/18 (meteor on 3 enemies, on nothing, six rapid impacts stay
at 3, Reduce flashing at most 1 flash and no picture above 0.5 luminance).

Sounds: placeholders are off now (`PLACEHOLDER_SOUNDS`); real files go in `assets/sounds/`
(list in `assets/sounds/README.md`), and a missing file is silent.

Accepted 2026-12-11: Stages 6, 7, 8, IF-2 and IF-3. Changes asked for at the same time: the
Meteor aim lasts 3 s (`METEOR_AIM_TIME`) and the player heals 20 hp/s while rising and
aiming (`METEOR_HEAL_PER_SECOND`, `Health.heal`, capped at max hp).

**Impact frames IF-4 — polish and beat sounds** (built 2026-12-11, not yet accepted).
Every sequence varies a little from its seed (`IMPACT["variation"]`): line count ±20 %,
line tilt ±7°, star size ±15 %, ring size ±12 %, zoom ±0.015, so two punches never look
identical. Paper, ink and terrain tones come from the area (`IMPACT["area_tones"]`: 1 Lantern
Crossing cold blue-violet, 2 Overgrown Reach deep teal, 3 Glass Mines pink-violet); `ImpactEvent.area` is set from the
room. A hit on the boss is always at least tier 2 (`boss_min_tier`). Beats play sounds:
the dark beat ducks the other sounds (to 0.35 for 0.45 s) and plays `impact_dark`, the
silhouette plays `impact_hit`, the return plays `impact_boom` louder at higher tiers.
Checks: 11/11 (variation differs by seed and is stable per seed, area tones, boss tier,
beat sounds in order, duck applied); IF-3 18/18, Stage 8 31/31, boss 20/20 still pass.
Accepted 2026-12-11.

**Melee, Controls tab and music** (built 2026-12-11 on request, not yet accepted).
- Melee swipe (`entities/melee.py`) on mouse 5 (pygame button 7) or F. Like the Hand Cannon
  it never changes the state, so it works while running, jumping and sliding. It swipes
  towards the side you aim at, up when you aim steeply up, and down when you aim steeply
  down in the air; a down swipe that hits bounces you up (pogo). 14 damage, every third
  swipe within 0.55 s is a 22-damage finisher with more knockback. Short hit-stop (3 ticks),
  no overhealth (it is not an ability), fills the Meteor meter, also opens caches. A pale
  crescent shows the swipe. Numbers: `MELEE_*` in config.
- Settings has two tabs. General: sound volume, music volume, screen shake, reduce
  flashing. Controls: every action has two keyboard/mouse cells and two controller cells.
  SPACE on a cell waits for a key, mouse button (not the wheel), controller button or
  trigger; ESC cancels; DELETE empties it (never the last keyboard/mouse input). An input
  taken from another action swaps with the cell's old one. Codes in `settings.json`: key
  codes, minus the mouse button (-7 = mouse 5), controller buttons, 100 + axis for
  triggers. An older settings file (keyboard keys only) still loads. A/B/Start stay fixed
  for menus.
- Music (`core/music.py`): one looping track streamed with `pygame.mixer.music`, chosen
  each frame in `main.music_track` (title, credits, the area's track, boss during the
  fight), faded over 1.2 s, quieter in menus and under impact-frame ducking. Files go in
  `assets/music/` (see its README); a missing file is silence.
- Checks: melee 20/20 (side/up/down, combo and finisher, pogo, running, MB5/F/R-stick
  bindings, music choice), Stage 8 40/40 (tabs, rebinding keys, mouse and controller,
  DELETE, reset, settings file round trip and the old format), IF-2/3/4, boss, Stage 6,
  ledge, meteor and fuzz (with melee) still pass.

## Decisions (made where the brief was open)

- Rocket Punch works in the air (Sjef, Stage 1), so the "needs the cancel" gap is
  18 tiles instead of 16.
- A punch that ends without a cancel drops to run speed; only the cancel keeps
  momentum.
- Jump while charging (Sjef, Stage 2): Space during the charge jumps and you
  keep charging. The jump buffer stays alive, so releasing within 0.1 s of that
  jump still counts as a punch jump cancel (the brief's fix #1 still holds).
- Charging in the air moves at 35 % too (same as the ground). Otherwise a
  pre-charged jump would cross the 18-tile gap without a cancel.
- If jump is held when a slam lands on a slope, the bhop wins over the slide.
- Slam cancel works with J only for now; Block joins in Stage 4.
- Stairs are smooth ramps for collision (like Overwatch stairs) and drawn as steps.
- `entities/states.py` is a small extra file (not in the brief's layout) so that
  player.py and abilities.py can share the State enum without a circular import.
- Player drawing moved to `render/art.py` already (placeholder shapes until Stage 5).
- Stage 5 files not in the brief's layout: `render/art_enemies.py` and `render/ink.py`
  (the sprite toolkit; together with art.py they would pass 400 lines) and
  `render/tiles.py` (the play layer); the aim indicator moved to
  `ui/hud.py`. Tile drawing moved out of `world/room.py`, which now only holds data.
- Value structure from the report: floors are near-black with a pale rim, the
  background gets lighter the further back it is, and the player's mask face is the
  palest shape. Lamp cores are white-hot like the report's lanterns; they are light
  sources, not shapes you play against.
- Only the play layer gets the pale rim and ink edge; background shapes are
  vertical, curved or bumpy and low contrast, so they never read as platforms.
- The gauntlet is the one warm thing besides danger orange (the brief asks for an
  orange-red glow); enemy eyes, telegraphs and shots keep the brighter danger orange.
- Hits splash black ink blobs as well as white sparks (from the report).
- Player look (Sjef, Stage 5): the gauntlet-brawler silhouette from the Doomfist
  report (broad chest and shoulders, small head, one torso-sized fist, normal left
  arm with the cannon, cloth at the waist, glow = state) in Hollow Knight values:
  dark body, pale armour and mask, the energy lines as the only glowing accent. It is
  an original character, as the brief asks: no copy of Blizzard's head, armour,
  horns or gauntlet design. The gauntlet hangs at the side fist-down at rest, is
  cocked back while charging and raised in front of the face when blocking.
- Slam quake wave (Sjef, Stage 5): like the Overwatch slam, a wave runs forward from
  every landing (normal, bhop and slope slams) in the facing direction. It is drawn
  as ink-outlined rock shards edged in the Empowered blue-violet, with a glow and
  fading floor cracks. It shares the shockwave's attack id so it never double-hits.
- Impact frames allow the punch jump cancel after the hit (Sjef, IF-1, option a): an
  Empowered punch that plays impact frames opens a 0.15 s window after the freeze in
  which a jump is still a punch jump cancel (capped speed, the -500 hop). Every other
  punch that hits an enemy still can't be cancelled (the Stage 3 rule).
- Impact `return` slows the world only (Sjef, IF-2): enemies, knockback, projectiles,
  pickups, particles and damage numbers run at `progress^1.5` speed; the player and camera
  run at full speed, so the punch jump cancel stays crisp. A hit-stop during `return`
  (for example the wall slam) pauses the return too.
- A coming wall slam counts in the tier score with its +40 bonus damage; without it a full
  punch that wall-slams and kills scores 2.8 (tier 2), and the spec's test expects tier 3.
- Fatigue below tier 1 gives a short tier 0 (dark, silhouette, return = 233 ms). With the
  1.5 s punch cooldown two Empowered punches can't land within 1 s in normal play, so F2
  test mode removes the cooldown.
- The first beat is drawn in the hit's frame and nothing else that frame; each later frame
  draws at most one beat (the one on screen first if it is missing).
- The test-room signs and lamp posts are part of the play layer, so they show as
  faint grey shapes in the silhouette beat.
- Player hit handling (`take_hit`, `_blocked_hit`) moved to `combat/player_hits.py`
  as a mixin, to bring `entities/player.py` back under 400 lines.
- Hand Cannon pellets are projectiles instead of hitscan (Sjef, Stage 5). Each
  pellet hits one enemy and stops at walls; it gets dimmer after each falloff so
  you can see it is weaker. The aim line ends at the first falloff (288 px).
- Taking damage darkens the screen edges with an extra vignette (Sjef, Stage 5), not
  the whole scene: the first version's full-screen dim turned the screen black.
- Decoration is placed around the view at the bottom of the room (where the test
  room is played); Stage 6 rooms will place it from each room's own shape.
- Colour-keyed layers are not RLE-packed: packing saved 0.6 ms a frame but cost a
  ~45 ms stall on the first frame. `gc.freeze()` after loading avoids garbage
  collector pauses during play.
- One enemy hit = 30 points; overhealth absorbs a hit before a mask, and a
  remainder under 30 still absorbs the whole hit (Sjef, Stage 3).
- Damage numbers aren't in the brief: punch 30–80, wall slam +40, shockwave 25,
  pellet 6; walker 100 HP, flyer 60 HP.
- The punch stops at the first enemy it hits (as in Overwatch) and the player
  bounces back slightly. Jump cancel is no longer possible after a hit.
- Overhealth comes from punch and slam hits only, not the Hand Cannon.
- Touching an enemy doesn't hurt during PUNCH_FLIGHT or SLAM_FALL; projectiles still do.
- Aiming uses the mouse pointer (Sjef, Stage 3): the Hand Cannon fires straight at
  it in any direction; the slam leaps towards the pointer's side and its arc blends
  from Sjef's drawn "red" path (aim at/below horizontal) to the "blue" path (aim
  straight up). W/S no longer aim. Facing still follows movement, so you can shoot
  behind you. The slam rises under stronger gravity than normal, so the slam cancel
  (which switches to normal gravity) still gives extra height.
- No variable jump height (Sjef, Stage 3): tapping and holding jump give the
  same 120 px jump, a bit lower than the old 136 px full jump. This replaces the
  brief's "releasing jump early halves upward speed". The take-off speed is worked
  out from JUMP_HEIGHT so the 120 Hz simulation hits it exactly, and normal jumps,
  coyote jumps, jumps while charging and the bhop slam are all identical.
  The Stage 1 "4-tile ledge" became a 3-tile ledge so a jump still reaches it.
- The slam keeps momentum (Sjef, Stage 4): half of the speed above run speed carries
  into the slam, so punch cancel → slam goes further than a plain slam. Only speed
  above run speed counts, so normal slams keep their tuned distances.
- A punch on the ground hugs it, up and down slopes (Sjef, Stage 4); once you are
  off the ground (punched in the air, or the dash ran off a ledge) it flies straight.
  Uphill used to stop at the top: the slope surface ends a few px below the flat
  floor, and with gravity off during the dash the floor's edge counted as a wall.
- Heavy smash = 100 points (Sjef, Stage 4): 3⅓ masks unblocked, so one blocked
  smash alone makes you Empowered.
- Health is 150 points behind 5 masks; a blocked 30-point hit costs a quarter mask.
  Overhealth still absorbs a whole normal hit; a bigger hit eats the overhealth and
  the rest hits the masks.
- Block's "front" is the pointer's side (like the cannon and slam). Right mouse is
  an extra block button next to left-click cannon. Block works in the air; jump
  or J ends it (J goes straight into a punch charge).
- Empowered lasts 20 s instead of the brief's 4 s (Sjef, Stage 5).
- Power Block lasts up to 5 s instead of 2.5 s, and a hit from behind no longer
  breaks it (Sjef, Stage 5): full damage, i-frames and a shove, but you keep blocking.
- Empowered is counted per block and refreshes if you absorb another 100. It is
  used up by the next punch even if that punch misses.
- Blocked hits give a short grace period but no hurt flicker; only real hits flicker.
- Charging a punch during a slide keeps the slide going (same slide physics) until
  it runs out, you jump, or you release the punch (Sjef, Stage 3).
- Because the high slam arc alone climbs ~9 tiles, the tall ledge was raised from
  12 to 17 tiles and the room got 8 rows of headroom (now 157x36, floor at row 29).
- An enemy killed by a punch finishes its knockback flight first, so the wall
  slam still happens on the killing blow.
- Stage 6: Seismic Slam and Power Block are found at altars (one in Area 2, one in
  Area 3) instead of being there from the start; punch and cannon are the starting kit.
  F3 unlocks everything for testing.
- Stage 6: dying with 0 currency keeps your old shade; dying with currency replaces it
  (and what it held is lost), like the classic rule.
- Stage 6: enemies come back every time you enter a room (no permanent kills yet).
- Stage 6: the vendor sells only area maps for now (no upgrades exist yet). Without the
  area's map the map screen shows nothing for that area.
- Stage 6: R takes you back to the last firm ground (no damage); it used to reset the room.
- Stage 6: rooms change with a short fade, like the reference game, instead of a
  scrolling camera between rooms.
- Stage 7: Meteor Strike needs only a full meter (no altar). The boss is original (the
  Bellwarden); the high ledges are the answer to the quake, and a blocked smash still takes
  25 %, so a no-damage run means backing off from the smash.
- Stage 8: Esc pauses instead of quitting; quitting saves. The pause menu shows a hint
  towards the next goal, so a new player is never fully stuck. Only keyboard keys can be
  rebound (mouse and controller buttons are set in `config.py`). "Reduce flashing" came with
  IF-3.
- The HUD (masks, overhealth, currency) started in Stage 3 because the overhealth
  test needs it; Stage 4 adds cooldown icons and the empowered timer.

## Known issues

- The ink beat thresholds the real frame including the screen vignette, so its corners go
  solid black in an oval frame. It reads like a manga panel, but may want a vignette-free
  capture later.
- `config.py` is past 400 lines (it is only numbers); splitting it would touch every file.
- A new room takes ~100 ms to build. It happens on the black frame of the fade, so it
  shows as a slightly longer black, not a stutter.
- Some rooms are large and quiet (the thicket, the descent). Fine for a vertical slice, but
  they would want more set dressing and enemies in a real game.
- The Hand Cannon arm doesn't rotate towards the pointer (the shots and aim line do).

- The bhop slam can cross the 18-tile gap without a punch. That fits "momentum is
  the fun", but it means the gap no longer proves the punch cancel on its own.
- The landing snap and slope following were tuned for slopes on top of solid
  ground; a slope with air under it (an overhang) is not supported.
- On Mac keyboards F1 may need Fn+F1.
- The boss arena has no spawn marker; the fuzz test drops you in at a fixed spot.
- No real sound files yet: the game is silent until they are added to `assets/sounds/`.
- Signs in the rooms name the default keys; they don't change when you rebind.
- The controller layout is the Xbox one as SDL reports it on Windows; other pads may
  number their buttons differently (change `PAD_BUTTONS` in `config.py`).
