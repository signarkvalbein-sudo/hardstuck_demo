# Hard plat (hardstuck)

A 2D metroidvania in Python + pygame-ce: Hollow Knight's look and structure, with a
gauntlet brawler inspired by Doomfist as the player.

Run: `python -m venv .venv`, `pip install -r requirements.txt`, then `python main.py`
(use the venv's python; `--new` ignores the save file). F1 toggles the debug overlay.

## Read these first
- `DESIGN.md`: the current state of the game. It has the key numbers, the stage log,
  the decisions made and the known issues. Keep it updated after every stage or fix.
- `docs/1-build-brief.pdf`: **the binding spec** ("Hard plat — Build Instructions for
  the AI"). It has the 8 stages, their "I will test" checks and the working rules.
- `docs/2-hollow-knight-visual-research.pdf`: the art and lighting reference (Stage 5).
- `docs/3-doomfist-kit-and-visuals.pdf`: the player's kit and look. Use the look only;
  the player is an original character in Hollow Knight colours and lighting.
- `docs/4-impact-frames-research-and-build-plan.pdf`: the impact-frames spec
  (stages IF-1, IF-2, IF-3, ...). Its "Prototype code" tab was never provided.

## Working rules (from the brief)
- Before each stage or big fix, give a 5–10 bullet plan and wait for the user's OK
  before writing code.
- Ask at most one question at a time.
- Build one stage at a time and stay in its scope.
- Write complete files and keep each one under ~400 lines.
- Put every tuning number in `config.py`.
- The game must always run. Don't break earlier stages.
- Before calling a stage done, report each of its "I will test" items and confirm
  that earlier stages' checks still pass.
- A stage is finished only when the user writes "Stage N accepted" (or
  "Stage IF-N accepted").

## Status (2026-12-06)
- Stages 1–4: accepted and committed.
- Stage 5 (Hollow Knight look): built, not yet accepted. Extras added on request:
  slam momentum, punches that follow slopes, the quake wave, Hand Cannon pellets with
  damage falloff, 20 s Empowered, a 5 s block that damage doesn't cancel, and a soft
  hurt vignette.
- Impact frames IF-1: accepted (2026-12-06). IF-2 (full punch recipe, tiers, fatigue,
  wall cracks, zoom, return with time ramp, one beat per frame): built 2026-12-06 on the
  Windows desktop, not yet accepted. IF-3 needs Meteor Strike (Stage 7) and a settings
  screen, so it comes after Stage 7.
- Stage 6 (world: 23 rooms, transitions, benches, save file, shade, map, shop,
  breakable walls, abilities from altars): built 2026-12-06, not yet accepted.
  Rooms are text files in `world/rooms/`; check the layout with `python -m world.atlas`.
- Stage 7 (Meteor Strike on Q, the Bellwarden boss in `a1_throne` above the attic):
  built 2026-12-06, not yet accepted.
- Stage 8 (title, pause, settings with key rebinding, controller, placeholder sounds,
  credits, direction signs): built 2026-12-06, not yet accepted.
- IF-3 (meteor impact frames, flash limiter, Reduce flashing): built 2026-12-06, not yet
  accepted. Next: IF-4 (polish, sound hooks for the beats).
- Sounds: files in `assets/sounds/` (see its README); missing files are silent.
- The user gave permission (2026-12-06) to build through the stages without waiting for
  approval and to collect questions in a list instead; see the commit messages.
