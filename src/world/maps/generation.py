"""Generate terrain and place starting capitals."""

from dataclasses import replace
from random import Random
from typing import Optional

from ..capitals.names import CITY_NAMES
from ..rules.game_mode import VictorySettings
from .graph import TileGraph
from .hexes import CAPITAL_CITY, COLUMNS, ROWS, generate_land_resources
from .layouts import ring_sites
from .model import Player, WorldState
from .player_setup import (
    DEFAULT_COMPUTER,
    DEFAULT_PLAYER,
    MAX_PLAYERS,
    MIN_PLAYERS,
    PLAYER_COLORS,
    PlayerSetup,
)
from .terrain import CUSTOM, SYMMETRICAL, generate_terrain


def generate_world(
    rng: Random,
    human: PlayerSetup = DEFAULT_PLAYER,
    computer: PlayerSetup = DEFAULT_COMPUTER,
    *,
    roster: Optional[tuple[PlayerSetup, ...]] = None,
    map_type: Optional[str] = None,
    size: tuple[int, int] = (COLUMNS, ROWS),
    first_seat: int = 0,
    land_percent: int = 50,
    victory_settings: VictorySettings = VictorySettings(),
) -> WorldState:
    """Generate a world with distinct land capitals and seeded terrain and resources.

    Use the supplied random generator for map and capital setup. Run any computer
    turns that precede the first human in the selected turn order. Leave
    computer-only matches at the start of round one for the spectator.
    """
    if roster is None:
        roster = (
            replace(human, controller="human"),
            replace(computer, controller="computer"),
        )
    if not MIN_PLAYERS <= len(roster) <= MAX_PLAYERS:
        raise ValueError("Choose between two and six players.")
    if type(first_seat) is not int or not 0 <= first_seat < len(roster):
        raise ValueError("Choose a valid starting player.")
    if len({setup.color for setup in roster}) != len(roster):
        raise ValueError("Choose different colors for the players.")
    tiles = generate_terrain(
        rng, map_type, size, land_percent=land_percent, players=len(roster)
    )

    land = [index for index, tile in enumerate(tiles) if tile.terrain == "Land"]
    graph = TileGraph(tiles)
    viable = [
        i
        for i in land
        if sum(tiles[j].terrain == "Land" for j in graph.neighbors[i]) >= 2
    ]
    starts = (
        ring_sites(*size, len(roster))
        if map_type in (SYMMETRICAL, CUSTOM) or len(viable) < len(roster)
        else [rng.choice(viable)]
    )
    while len(starts) < len(roster):
        distances = {
            index: min(
                (tiles[index].x - tiles[start].x) ** 2
                + (tiles[index].y - tiles[start].y) ** 2
                for start in starts
            )
            for index in viable
            if index not in starts
        }
        # Keep sites at least 90% as far from their nearest capital as the best site.
        cutoff = max(max(distances.values()) * 0.9**2, 3 * 5**2)
        candidates = [
            index for index, distance in distances.items() if distance >= cutoff
        ]
        if not candidates:
            starts = ring_sites(*size, len(roster))
            break
        starts.append(rng.choice(candidates))
    # Extremely sparse random terrain can lack enough separated sites.
    for index in starts:
        if index not in viable:
            for i in (index - 1, index, index + 1):
                if tiles[i].terrain != "Land":
                    tiles[i] = replace(tiles[i], terrain="Land")
                    land.append(i)
    rng.shuffle(starts)
    for index in starts:
        tiles[index] = replace(tiles[index], structure=CAPITAL_CITY)
    capitals = rng.sample(CITY_NAMES, len(roster))
    resources = {
        index: generate_land_resources(rng) for index in land if index not in starts
    }
    # Keep starting provinces clear and the first ring equally productive in competitive games.
    features = (None, "Hills", "Forest", "Mountain", "River")
    if map_type == SYMMETRICAL:
        shared = generate_land_resources(rng)
        for index in resources:
            x, y = divmod(index, size[1])
            mirror = min(x, size[0] - 1 - x) * size[1] + min(y, size[1] - 1 - y)
            resources[index] = resources.get(mirror, shared)
        for start in starts:
            for neighbor in graph.neighbors[start]:
                resources[neighbor] = shared
    else:
        for index in resources:
            feature = rng.choices(features, weights=(65, 7, 14, 7, 7))[0]
            if feature:
                tiles[index] = replace(tiles[index], feature=feature)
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
                personality=setup.personality,
            )
        )
    world = WorldState(
        tiles,
        tuple(players),
        active_seat=first_seat,
        first_seat=first_seat,
        _graph=graph,
        victory_settings=victory_settings,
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
    return world.play_until_human(world.turn_order()) if world.human_seats else world
