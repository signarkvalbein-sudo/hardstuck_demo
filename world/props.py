"""What the room's props do: breakable walls, currency caches, benches, the vendor and altars.

The world calls these; they change the room, the save file and the player, and leave the
showing (banners, menus) to the world.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

import config as C
from combat.hitbox import player_hitboxes
from core.audio import sfx
from entities.enemies import Pickup
from world.room import Prop

if TYPE_CHECKING:
    from world.world import World


def apply_saved_state(world: World) -> None:
    """Walls broken and caches opened earlier stay that way (the room may be fresh from disk)."""
    room, save = world.room, world.save
    for wall in room.walls:
        if wall.index in save.broken.get(room.id, []) and not wall.broken:
            room.break_wall(wall)
    for prop in room.props_of("cache"):
        prop.used = prop.index in save.caches.get(room.id, [])
    for prop in room.props_of("altar"):
        prop.used = room.info.altar in world.player.abilities


def punch_wall(world: World, x: float, y: float, direction: int) -> bool:
    """A Rocket Punch hit a wall at (x, y). Breaks a cracked wall, or a reinforced one if the
    punch was Empowered. Returns True if something broke."""
    probe = pygame.Rect(round(x + direction * 3) - 2, round(y) - 24, 4, 48)
    for wall in world.room.walls:
        if wall.broken or not wall.rect.colliderect(probe):
            continue
        if wall.kind == "X" and not world.player.punch_empowered:
            world.particles.sparks(x, y, 10, -direction, color=C.COLOR_WALL_REINFORCED)
            world.show_banner("Reinforced. Only an Empowered punch breaks it.", short=True)
            return False
        world.room.break_wall(wall)
        sfx.play("break_wall")
        world.save.mark(world.save.broken, world.room.id, wall.index)
        r = wall.rect
        for ty in range(r.top + 8, r.bottom, 20):
            world.particles.rocks(r.centerx, ty, 4)
            world.particles.dust(r.centerx, ty, 4, direction)
        world.camera.add_shake(C.WALL_BREAK_SHAKE)
        world.hitstop.ticks = max(world.hitstop.ticks, C.WALL_BREAK_HITSTOP)
        return True
    return False


def hit_caches(world: World) -> None:
    """Any player attack (punch, slam shockwave, quake wave) touching a cache bursts it open."""
    caches = [p for p in world.room.props_of("cache") if not p.used]
    if not caches:
        return
    boxes = [box.rect for box in player_hitboxes(world.player)]
    boxes += [wave.hitbox().rect for wave in world.quakes]
    boxes += [pygame.Rect(round(b.x) - 3, round(b.y) - 3, 6, 6) for b in world.pellets]
    for prop in caches:
        if any(box.colliderect(prop.rect) for box in boxes):
            prop.used = True
            world.save.mark(world.save.caches, world.room.id, prop.index)
            r = prop.rect
            for _ in range(C.CACHE_DROP):
                world.pickups.append(Pickup(r.centerx, r.y))
            world.particles.ring(r.centerx, r.centery, 6, 30, 0.2, color=C.COLOR_PICKUP)
            world.particles.rocks(r.centerx, r.centery, 6)
            world.camera.add_shake(0.2)


def nearby_prop(world: World) -> Prop | None:
    """The bench, vendor or altar the player is standing at (if any)."""
    p = world.player
    if not p.on_ground:
        return None
    for prop in world.room.props:
        if prop.kind == "cache":
            continue
        if abs(prop.x - p.body.cx) <= prop.rect.w / 2 + C.INTERACT_RANGE and abs(prop.y - p.body.feet) < C.TILE:
            return prop
    return None


def prompt_for(world: World, prop: Prop) -> str:
    if prop.kind == "bench":
        return "rest"
    if prop.kind == "vendor":
        return "shop"
    return "" if prop.used else "take"


def interact(world: World, prop: Prop) -> None:
    """The interact key was pressed next to a prop."""
    p, save = world.player, world.save
    if prop.kind == "bench":
        p.health.refill()
        p.cannon_shots = C.CANNON_SHOTS
        save.bench_room = world.room.id
        save.bench_x = prop.x - p.body.w / 2
        save.bench_y = prop.y - p.body.h
        world.write_save()
        sfx.play("bench")
        world.particles.ring(prop.x, prop.y - 20, 8, 46, 0.3, color=C.COLOR_LAMP)
        world.show_banner("Rested. Masks restored, game saved.")
    elif prop.kind == "vendor":
        world.open_shop()
    elif prop.kind == "altar" and not prop.used:
        ability = world.room.info.altar
        if ability:
            p.abilities.add(ability)
            if ability not in save.abilities:
                save.abilities.append(ability)
        prop.used = True
        world.write_save()
        sfx.play("altar")
        r = prop.rect
        world.particles.ring(r.centerx, r.y + 9, 10, 80, 0.4, color=C.COLOR_ALTAR.get(ability, C.COLOR_WHITE))
        world.camera.add_shake(0.3)
        world.show_banner(C.ABILITY_NAMES.get(ability, ability), C.ABILITY_HINTS.get(ability, ""))
