"""The boss arena: walk in, the gate shuts, a short intro, the fight, and the gate opens again.

Made fresh every time the arena room loads, so dying mid-fight resets the fight. Once
the boss is beaten (saved in the save file) the arena stays open and empty.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

import config as C
from core.audio import sfx
from core.timers import Countdown
from entities.boss import Bellwarden

if TYPE_CHECKING:
    from world.world import World


class Arena:
    def __init__(self, world: World) -> None:
        self.room = world.room
        self.room.set_gates(False)
        self.state = "done" if C.BOSS_ID in world.save.bosses else "waiting"
        self.boss: Bellwarden | None = None
        self.timer = Countdown()

    @property
    def cutscene(self) -> bool:
        """During the intro you can't move."""
        return self.state == "intro"

    @property
    def show_bar(self) -> bool:
        return self.state in ("intro", "fight") and self.boss is not None and not self.boss.dead

    def update(self, world: World, dt: float) -> None:
        self.timer.tick(dt)
        p = world.player
        if self.state == "waiting":
            if p.body.x > C.BOSS_TRIGGER_COLS * C.TILE and p.on_ground:
                self._start(world)
        elif self.state == "intro":
            if not self.timer.active:
                self.boss.wake()
                self.state = "fight"
        elif self.state == "fight" and self.boss.dead:
            self.state = "done"
            self.room.set_gates(False)
            sfx.play("gate")
            if C.BOSS_ID not in world.save.bosses:
                world.save.bosses.append(C.BOSS_ID)
            world.write_save()
            world.show_banner(f"{C.BOSS_NAME} falls", "The gate opens.")
            world.camera.add_shake(0.6)

    def _start(self, world: World) -> None:
        room = self.room
        room.set_gates(True)
        sfx.play("gate")
        x, floor = room.boss_spawn
        w, h = C.BOSS_SIZE
        self.boss = Bellwarden(x - w / 2, floor - h, floor, C.TILE, (room.cols - 1) * C.TILE)
        world.enemies.append(self.boss)
        world.player.body.vx = 0.0
        self.state = "intro"
        self.timer.start(C.BOSS_INTRO_TIME)
        world.show_banner(C.BOSS_NAME, C.BOSS_TITLE)
        world.camera.add_shake(0.4)
        for c, r in room.gates:
            world.particles.dust((c + 0.5) * C.TILE, (r + 1) * C.TILE, 4)
