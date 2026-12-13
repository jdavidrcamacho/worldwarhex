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
    first_seat: Optional[int] = None,
) -> WorldState:
    """Generate terrain and place each player's capital on distinct land tiles."""
    if roster is None:
        roster = (
            replace(human, controller="human"),
            replace(computer, controller="computer"),
        )
    if not MIN_PLAYERS <= len(roster) <= MAX_PLAYERS:
        raise ValueError("Choose between two and five players.")
    if first_seat is not None and not 0 <= first_seat < len(roster):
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
    for index in land:
        if tiles[index].structure is None:
            tiles[index] = replace(tiles[index], resources=generate_land_resources(rng))
    players = []
    existing = set()
    for seat, (setup, index, capital) in enumerate(
        zip(roster, starts, capitals), start=1
    ):
        player_id = f"player-{seat}" if setup.controller in existing else ""
        players.append(
            Player(
                setup.name,
                setup.controller,
                PLAYER_COLORS[setup.color],
                tiles[index],
                capital,
                player_id=player_id,
            )
        )
        existing.add(setup.controller)
    active_seat = next(
        index for index, player in enumerate(players) if player.controller == "human"
    )
    world = WorldState(
        tiles, tuple(players), active_seat=active_seat, first_seat=first_seat
    )
    return world if first_seat is None else world.play_until_human(world.turn_order())
