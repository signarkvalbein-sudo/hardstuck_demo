"""Music: one looping track at a time, streamed from assets/music/<name>.ogg (or .mp3 / .wav).

The main loop says which track it wants every frame (`music.want("area1")`); when that
changes, the old track fades out and the new one fades in. A missing file is silence.
Music gets quieter while a menu is open and while sounds are ducked (impact frames).
"""
from __future__ import annotations

import os

import pygame

import config as C

MUSIC_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "music")
MENU_LEVEL = 0.45               # music volume while the pause menu is open


def track_path(name: str) -> str | None:
    for ext in ("ogg", "mp3", "wav"):
        path = os.path.join(MUSIC_DIR, f"{name}.{ext}")
        if os.path.exists(path):
            return path
    return None


class Music:
    def __init__(self) -> None:
        self.enabled = False
        self.volume = C.DEFAULT_MUSIC_VOLUME
        self.wanted: str | None = None      # the track the game asked for
        self.playing: str | None = None     # the track loaded now (may be fading out)
        self._level = 1.0
        self._fading = False                # fading out: start `wanted` when it is quiet

    def init(self) -> None:
        self.enabled = bool(pygame.mixer.get_init())

    def set_volume(self, volume: float) -> None:
        self.volume = volume
        self._apply()

    def want(self, name: str | None) -> None:
        """Ask for a track (None = silence). Changing it starts a fade."""
        if name == self.wanted or not self.enabled:
            return
        self.wanted = name
        if pygame.mixer.music.get_busy():
            pygame.mixer.music.fadeout(round(C.MUSIC_FADE * 1000))
            self._fading = True
        else:
            self._start()

    def update(self, level: float = 1.0) -> None:
        """Once per frame: start the wanted track once the old one has faded out.
        level: extra volume factor (menu open, ducking)."""
        if not self.enabled:
            return
        if abs(level - self._level) > 0.01:
            self._level = level
            self._apply()
        if (self._fading or self.wanted != self.playing) and not pygame.mixer.music.get_busy():
            self._start()

    def _start(self) -> None:
        self.playing = self.wanted
        self._fading = False
        path = track_path(self.wanted) if self.wanted else None
        if path is None:
            return
        try:
            pygame.mixer.music.load(path)
            self._apply()
            pygame.mixer.music.play(loops=-1, fade_ms=round(C.MUSIC_FADE * 1000))
        except pygame.error:
            pass

    def _apply(self) -> None:
        if self.enabled:
            pygame.mixer.music.set_volume(self.volume * self._level)


music = Music()                 # one shared instance, like core.audio.sfx
