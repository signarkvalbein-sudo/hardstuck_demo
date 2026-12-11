# Sounds

Put one file per sound here, named exactly as below: `<name>.wav` or `<name>.ogg`.
A missing file is simply silent. Format: WAV (16-bit PCM) or OGG Vorbis, 44.1 kHz,
mono or stereo. Keep them short and trimmed (no silence at the start), and normalise
them to about -1 dB peak; the game sets each sound's volume (`config.SOUNDS`, last number).

Several versions of one sound: name them `<name>_01.ogg`, `<name>_02.ogg`, ... (no gaps).
The game picks one at random each time, never the same one twice in a row. Used now by
`melee_swing` (10), `wall_slam` (4) and `break_wall` (3).

| File name | When it plays |
|---|---|
| `jump` | every jump |
| `land` | landing from a fall (louder when faster) |
| `charge` | plays from the moment the punch starts charging; cut off when the charge ends |
| `charge_hold` | takes over when `charge` has finished and you still hold (starts again if it runs out); cut off too |
| `charge_full` | the punch reaches full charge (a short extra click on top, optional) |
| `punch` | Rocket Punch released |
| `hit` | the slam shockwave, quake waves or the meteor hit an enemy (louder for bigger damage) |
| `punch_hit` | Rocket Punch hits an enemy |
| `cannon_hit` | a Hand Cannon pellet hits an enemy |
| `wall_slam` | an enemy is knocked into a wall |
| `wall_hit` | your punch hits a wall |
| `jump_cancel` | punch jump cancel |
| `slam_start` | Seismic Slam take-off |
| `slam_land` | Seismic Slam landing |
| `slam_cancel` | slam cancel |
| `bhop` | bhop slam |
| `slide` | starting a slope slide |
| `cannon` | Hand Cannon shot |
| `block_start` | raising Power Block |
| `block_hit` | blocking a hit |
| `empowered` | becoming Empowered |
| `hurt` | the player takes damage |
| `enemy_die` | an enemy dies |
| `pickup` | picking up a shard |
| `shoot` | a flyer shoots |
| `heavy_smash` | the heavy enemy's big attack |
| `boss_smash` | Bellwarden: Bell Smash |
| `boss_quake` | Bellwarden: Bell Quake |
| `boss_charge` | Bellwarden: charge starts |
| `boss_wall` | Bellwarden crashes into the wall |
| `boss_roar` | Bellwarden: phase 2 roar |
| `meteor_rise` | Meteor Strike take-off |
| `meteor_land` | Meteor Strike landing |
| `break_wall` | a breakable wall breaks |
| `bench` | resting at a bench |
| `altar` | taking an ability at an altar |
| `door` | walking into the next room |
| `die` | the player dies |
| `menu_move` | moving through a menu |
| `menu_confirm` | choosing in a menu |
| `gate` | the boss gate shuts or opens |
| `impact_dark` | impact frames start (a short inhale / whoosh; other sounds duck under it) |
| `impact_hit` | impact frames: the black-on-paper beat (a sharp, bright crack) |
| `impact_boom` | impact frames end: colour comes back (the big boom and debris) |
| `melee_swing` | melee swipe (a short, quick whoosh; it plays a lot, so keep it light) |
| `melee_hit` | a melee swipe hits an enemy (a dry, snappy smack, lighter than `hit`) |
