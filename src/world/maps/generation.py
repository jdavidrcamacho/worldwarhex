"""Generate terrain and place starting capitals."""

from dataclasses import replace
from random import Random
from typing import Optional

from ..capitals.names import CITY_NAMES
from .hexes import CAPITAL_CITY, generate_land_resources
from .model import Player, WorldState
from .player_setup import (
    DEFAULT_COMPUTER,
    DEFAULT_PLAYER,
    MAX_PLAYERS,
    MIN_PLAYERS,
    PLAYER_COLORS,
    PlayerSetup,
)
from .terrain import generate_terrain


def generate_world(
    rng: Random,
    human: PlayerSetup = DEFAULT_PLAYER,
    computer: PlayerSetup = DEFAULT_COMPUTER,
    *,
    roster: Optional[tuple[PlayerSetup, ...]] = None,
    map_type: Optional[str] = None,
    first_seat: int = 0,
) -> WorldState:
    """Generate a world with distinct land capitals and seeded terrain and resources.

    Use the supplied random generator for map and capital setup. Run any computer
    turns that precede the first human in the selected turn order.
    """
    if roster is None:
        roster = (
            replace(human, controller="human"),
            replace(computer, controller="computer"),
        )
    if not MIN_PLAYERS <= len(roster) <= MAX_PLAYERS:
        raise ValueError("Choose between two and five players.")
    if type(first_seat) is not int or not 0 <= first_seat < len(roster):
        raise ValueError("Choose a valid starting player.")
    if len({setup.color for setup in roster}) != len(roster):
        raise ValueError("Choose different colors for the players.")
    if not any(setup.controller == "human" for setup in roster):
        raise ValueError("Choose Human for at least one player.")
    tiles = generate_terrain(rng, map_type)

    land = [index for index, tile in enumerate(tiles) if tile.terrain == "Land"]
    starts = [rng.choice(land)]
    while len(starts) < len(roster):
        starts.append(
            max(
                (index for index in land if index not in starts),
                key=lambda index: min(
                    (tiles[index].x - tiles[start].x) ** 2
                    + (tiles[index].y - tiles[start].y) ** 2
                    for start in starts
                ),
            )
        )
    for index in starts:
        tiles[index] = replace(tiles[index], structure=CAPITAL_CITY)
    capitals = rng.sample(CITY_NAMES, len(roster))
    resources = {
        index: generate_land_resources(rng) for index in land if index not in starts
    }
    players = []
    for seat, (setup, index, capital) in enumerate(
        zip(roster, starts, capitals), start=1
    ):
        players.append(
            Player(
                setup.name,
                setup.controller,
                PLAYER_COLORS[setup.color],
                tiles[index],
                capital,
                player_id=f"player-{seat}",
            )
        )
    active_seat = next(
        index for index, player in enumerate(players) if player.controller == "human"
    )
    world = WorldState(
        tiles, tuple(players), active_seat=active_seat, first_seat=first_seat
    )
    world = replace(
        world,
        provinces=tuple(
            replace(province, resources=resources[index])
            if index in resources
            else province
            for index, province in enumerate(world.provinces)
        ),
    )
    return world.play_until_human(world.turn_order())
