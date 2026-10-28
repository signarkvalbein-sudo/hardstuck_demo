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

## Key numbers (Stage 1)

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
| Punch charge | 0–1.0 s → 96 px (tap) to 320 px (full) |
| Punch dash | 1200 px/s, gravity off, cooldown 1.5 s (starts at release) |
| Punch end (no cancel) | 0.1 s recovery, speed drops to 300 px/s |
| Punch jump cancel | keep vx capped at 900 px/s, vy = -500 |
| Wall hit | recoil 140 px/s, shake trauma 0.45 |

## Measured distances (scripted checks against the real code)

| Method | Reach |
|---|---|
| Plain full punch from the edge | 10 tiles (just) |
| Best without a cancel (run, coyote jump, air punch) | ~527 px = 16.5 tiles |
| Full punch from the edge + jump cancel | ~22 tiles |
| 18-tile gap, standing at the edge | cancel must come in flight steps 19–31 of 32 (last ~0.11 s) |

## Stage log

**Stage 1 — Movement core + Rocket Punch.** 120 Hz fixed-step loop with a
hit-stop hook (unused until Stage 3), 960x540 view scaled into a resizable
window, input layer with stored presses, 0.1 s jump buffer and coyote time, AABB
tile collision (X then Y, sub-stepped), smooth camera with look-ahead and
screen shake. Player state machine: IDLE, RUN, AIR, PUNCH_CHARGE, PUNCH_FLIGHT,
PUNCH_END. Features: run, variable jump, Rocket Punch (usable in the air), punch
jump cancel (buffered from up to 0.1 s before release), uncharged punch boost,
air momentum. Cues: filling charge ring with white flash at full charge, crouch
and pulled-back gauntlet while charging; stretched sprite, afterimages and speed
streaks during the dash; white flash + ring + dust on jump cancel (extra cyan
puff for the uncharged boost); cyan trail while carrying momentum; sparks +
shake on wall hits. Test room: 10-tile gap, 18-tile gap, pillar and right wall
to punch into, 4-tile ledge (full jump only). F1 overlay: state, allowed
cancels, vx/vy, timers, cooldown, last tech, state history, hitbox, ground
probe, punch-reach preview, tile grid, fps/ups.

## Decisions (made where the brief was open)

- Rocket Punch works in the air (Sjef, Stage 1). Because of that the "needs the
  cancel" gap is 18 tiles instead of 16: a jump + air punch reaches ~16.5 tiles.
- A punch that ends without a cancel drops to run speed. Only the cancel keeps
  momentum, so the tech matters.
- While charging you can walk at 35 % speed and turn to choose the direction.
- A buffered jump (pressed ≤ 0.1 s before release) cancels the moment the flight
  starts, giving the 900 px/s hop with no dash distance.
- The punch can't be buffered: pressing J during the cooldown does nothing.
- Falling into a pit respawns you at the last checkpoint (`S` tiles); R respawns.

## Known issues

- `entities/player.py` is ~420 lines (the limit is about 400). Drawing code moves to
  `render/art.py` in Stage 5, which brings it back under.
- On Mac keyboards F1 may need Fn+F1.
- No sound yet (the full-charge "click" comes with the sound hooks in Stage 8).
