"""Sound hooks.

Game code only says *what happened*: `sfx.play("hit")`. This module decides what that
sounds like: the file assets/sounds/hit.wav (or hit.ogg) if it exists. Several versions
(hit_01.ogg, hit_02.ogg, ...) are picked at random, never the same one twice in a row. A missing file is
silent, unless config.PLACEHOLDER_SOUNDS is on: then a stand-in is made in code at
startup (a short pitch slide mixed with noise; numbers in config.SOUNDS).

If the computer has no audio device, everything here quietly does nothing.
"""
from __future__ import annotations

import math
import os
import random
from array import array

import pygame

import config as C

SOUND_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "sounds")
MIN_GAP = 0.035                 # the same sound twice within this many seconds plays once


def sound_files(name: str) -> list[str]:
    """name.wav / name.ogg, plus name_01, name_02, ... (stops at the first missing number)."""
    def first(stem: str) -> str | None:
        return next((p for p in (os.path.join(SOUND_DIR, f"{stem}.{ext}") for ext in ("wav", "ogg"))
                     if os.path.exists(p)), None)
    files = [f for f in (first(name),) if f]
    i = 1
    while (f := first(f"{name}_{i:02d}")) is not None:
        files.append(f)
        i += 1
    return files


def _synth(f0: float, f1: float, length: float, noise: float, rate: int) -> array:
    """A 16-bit mono sample: a pitch sweep f0 -> f1 plus noise, with an attack and a decay."""
    n = max(1, int(length * rate))
    out = array("h", bytes(2 * n))
    rng = random.Random(int(f0 * 7 + f1 * 13 + length * 1000))
    phase, low = 0.0, 0.0
    attack = max(1, int(0.004 * rate))
    for i in range(n):
        t = i / n
        freq = f0 + (f1 - f0) * t
        phase += 2.0 * math.pi * freq / rate
        tone = math.sin(phase) + 0.3 * math.sin(phase * 2.0)
        low += (rng.uniform(-1, 1) - low) * min(1.0, freq / rate * 6)   # noise follows the pitch
        env = min(1.0, i / attack) * (1.0 - t) ** 2
        v = ((1.0 - noise) * tone * 0.7 + noise * low * 1.6) * env
        out[i] = int(max(-1.0, min(1.0, v)) * 30000)
    return out


class Audio:
    def __init__(self) -> None:
        self.enabled = False
        self.volume = C.DEFAULT_VOLUME
        self.sounds: dict[str, list[pygame.mixer.Sound]] = {}   # one or more versions each
        self.base: dict[str, float] = {}
        self._last: dict[str, int] = {}
        self._last_pick: dict[str, int] = {}
        self._channels: dict[str, pygame.mixer.Channel] = {}   # where each sound last played
        self._duck_until = 0              # ms: until then, ordinary sounds play quieter
        self._duck_level = 1.0

    def init(self) -> None:
        """Open the audio device and build the sounds (once, at startup)."""
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(C.SOUND_RATE, -16, 2, 512)
            pygame.mixer.set_num_channels(24)
        except pygame.error:
            return
        freq, _, channels = pygame.mixer.get_init()
        for name, (f0, f1, length, noise, vol) in C.SOUNDS.items():
            files = sound_files(name)
            try:
                if files:
                    snd = [pygame.mixer.Sound(f) for f in files]
                elif not C.PLACEHOLDER_SOUNDS:
                    continue
                else:
                    data = _synth(f0, f1, length, noise, freq)
                    if channels == 2:           # the device wants stereo: duplicate each sample
                        st = array("h", bytes(4 * len(data)))
                        st[0::2] = data
                        st[1::2] = data
                        data = st
                    snd = [pygame.mixer.Sound(buffer=data.tobytes())]
            except pygame.error:
                continue
            self.sounds[name] = snd
            self.base[name] = vol
        self.enabled = True

    def set_volume(self, volume: float) -> None:
        self.volume = volume

    def duck(self, level: float, seconds: float) -> None:
        """Make every ordinary sound quieter for a moment (the impact frames' dark beat)."""
        self._duck_level = level
        self._duck_until = pygame.time.get_ticks() + round(seconds * 1000)

    def duck_factor(self) -> float:
        """The ducking level right now (1.0 = not ducked); music follows it too."""
        return self._duck_level if pygame.time.get_ticks() < self._duck_until else 1.0

    def play(self, name: str, scale: float = 1.0, priority: bool = False) -> None:
        """priority: not affected by ducking (the impact sounds themselves)."""
        if not self.enabled or self.volume <= 0:
            return
        versions = self.sounds.get(name)
        if not versions:
            return
        now = pygame.time.get_ticks()
        if now - self._last.get(name, -10_000) < MIN_GAP * 1000:
            return
        self._last[name] = now
        if not priority and now < self._duck_until:
            scale *= self._duck_level
        pick = 0
        if len(versions) > 1:
            last = self._last_pick.get(name)
            if last is None:
                pick = random.randrange(len(versions))
            else:
                pick = random.randrange(len(versions) - 1)
                pick += pick >= last          # skip the one played last time
            self._last_pick[name] = pick
        snd = versions[pick]
        snd.set_volume(min(1.0, self.base[name] * scale * self.volume))
        channel = snd.play()
        if channel is not None:
            self._channels[name] = channel

    def is_playing(self, name: str) -> bool:
        channel = self._channels.get(name)
        return channel is not None and channel.get_busy() and channel.get_sound() in self.sounds.get(name, ())

    def stop(self, name: str, fade: float = 0.06) -> None:
        """Cut a sound that is still playing (the punch charge when you let go), with a tiny
        fade so it doesn't click."""
        channel = self._channels.pop(name, None)
        if channel is not None and channel.get_sound() in self.sounds.get(name, ()):
            channel.fadeout(max(1, round(fade * 1000)))


sfx = Audio()                   # one shared instance: any module can import and play
