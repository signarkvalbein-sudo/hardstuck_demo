# Music

One looping track per file, named exactly as below: `<name>.ogg` (best), `.mp3` or `.wav`.
A missing file is silence. The game fades between tracks (`config.MUSIC_FADE`) and plays
quieter while a menu is open or impact frames duck the sound.

Format: OGG Vorbis, 44.1 kHz stereo, about quality 5-6 (~160 kbps). Make each track loop
seamlessly: the end should run straight back into the start with no silence at either end.
Normalise to about -14 LUFS (quieter than the sound effects), 1.5-3 minutes per track.

| File name | When it plays | Mood |
|---|---|---|
| `title` | title screen and its menus | quiet, lonely, a little mysterious |
| `area1` | Lantern Crossing (area 1, also the Hall, Tower and Attic) | calm exploration, soft and echoing |
| `area2` | Overgrown Reach (area 2) | organic, greener, a bit more movement |
| `area3` | Glass Mines (area 3) | colder, glassy, tense |
| `boss` | the Bellwarden fight (from the intro until it falls) | heavy, driving, bells |
| `credits` | the credits screen | warm and resolved |
