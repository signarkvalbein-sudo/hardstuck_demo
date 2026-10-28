# Hard plat — design notes

2D metroidvania in Python + pygame-ce. Hollow Knight structure and look, a
Doomfist-inspired gauntlet brawler as the player. Full brief: "Hard plat — Build
Instructions for the AI". All numbers live in `config.py`; this file is a copy
of the important ones.

## How to run

```
.venv/bin/python main.py
```

First-time setup (Python 3.11+):

```
/opt/anaconda3/bin/python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Controls: A/D run · W/S aim · Space jump (and cancel) · hold J, release: Rocket
Punch · K (+ W/A/S/D): Seismic Slam · F1 debug · R respawn · Esc quit

## Key numbers

| Thing | Value |
|---|---|
| Simulation | fixed 120 Hz, render capped at 144 fps |
| View | 960x540, scaled to the window (2x = 1920x1080 when it fits) |
| Tile / player hitbox | 32 px / 28x60 px |
| Run speed | 300 px/s, instant start/stop |
| Gravity / jump | 2400 px/s² / 820 px/s (~4.4 tiles), early release x0.5 |
| Max fall speed | 1400 px/s |
| Air momentum | speed above 300 kept until landing; braking against it 1500 px/s² |
| Jump buffer / coyote | 0.1 s / 0.1 s |
| Punch charge | 0–1.0 s → 96 px (tap) to 320 px (full); move at 35 % while charging |
| Punch dash | 1200 px/s, gravity off, cooldown 1.5 s (starts at release) |
| Punch end (no cancel) | 0.1 s recovery, speed drops to 300 px/s |
| Punch jump cancel | keep vx capped at 900 px/s, vy = -500 |
| Slam leap | 900 px/s for 0.15 s along the aim, gravity off |
| Slam aim | W 90°, W+A/D 50°, none/A/D 25°, S 45° down |
| Slam fall | 1800 px/s down, keeps the leap's vx; cooldown 3 s |
| Slam landing | 0.18 s lag, shockwave radius 96 px, shake 0.32 |
| Bhop slam | jump held on landing: keep vx, vy = -820, no lag |
| Slide (slope slam) | starts ≥ 750 px/s downhill, +1600·steepness px/s², steer 900, flat friction 1200, max 1100 |
| Slam cancel | J during the rise → punch charge, keeps vx and vy |
| Slopes | 45° and 22.5° (1:2); feet follow the slope at their middle |

## Measured (scripted runs of the real player code)

| What | Result |
|---|---|
| Plain full punch from the edge | crosses 10 tiles (just) |
| Best reach with no cancel (run, coyote, jump while charging, air punch) — 22,176 tries | 492 px = 15.4 tiles |
| Full punch from the edge + jump cancel | ~22 tiles; for 18 tiles cancel in flight steps 19–31 of 32 |
| Bhop slam (slam forward + hold Space, no punch) | also crosses the 18-tile gap |
| Slam up from the ground | rises 135 px |
| Highest feet without slam cancel (jump, air punch, punch cancel, slam) — 15,368 tries | 338 px above the floor |
| 12-tile ledge (384 px) with jump + slam up + slam cancel | reachable (98 working timings) |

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
12-tile ledge that needs the slam cancel. Code split: `entities/abilities.py`
(punch + slam), `entities/states.py` (State enum and cancel table),
`render/art.py` (player drawing).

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
- "Forward" slam is a low 25° leap (not flat), so it reads as a leap.
- Slam aims: S alone = down-forward in the facing direction (the brief lists
  up, up-forward, forward, down-forward; there is no straight-down slam).
- If jump is held when a slam lands on a slope, the bhop wins over the slide.
- Slam cancel works with J only for now; Block joins in Stage 4.
- Stairs are smooth ramps for collision (like Overwatch stairs) and drawn as steps.
- `entities/states.py` is a small extra file (not in the brief's layout) so that
  player.py and abilities.py can share the State enum without a circular import.
- Player drawing moved to `render/art.py` already (placeholder shapes until Stage 5).

## Known issues

- The bhop slam can cross the 18-tile gap without a punch. That fits "momentum is
  the fun", but it means the gap no longer proves the punch cancel on its own.
- The landing snap and slope following were tuned for slopes on top of solid
  ground; a slope with air under it (an overhang) is not supported.
- On Mac keyboards F1 may need Fn+F1.
- No sound yet (the full-charge "click" comes with the sound hooks in Stage 8).
