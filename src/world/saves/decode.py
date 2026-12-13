"""Rebuild a world from JSON records and validate cross-record references."""

import re
from dataclasses import replace
from random import Random

from ..capitals.names import CITY_NAMES, validate_city_name
from ..capitals.resources import RESOURCE_FIELDS, CapitalResources
from ..maps.hexes import CAPITAL_CITY, LAND_RESOURCE_LIMIT
from ..maps.model import Player, WorldState
from ..maps.player_setup import CONTROLLERS, MAX_PLAYERS, MIN_PLAYERS
from .records import load_claimable_tile, load_production, load_tiles, load_units


def decode_world(data: dict) -> WorldState:
    """Restore world state from decoded JSON and validate its relationships."""
    try:
        version = data["version"]
        if version not in (1, 2, 3, 4):
            raise ValueError("This save file uses an unsupported version.")
        round_number = data.get("round", 1)
        if type(round_number) is not int or round_number < 1:
            raise ValueError("The save file has an invalid round number.")
        increased = data.get("increased_resources", [])
        if not isinstance(increased, list) or any(
            name not in RESOURCE_FIELDS for name in increased
        ):
            raise ValueError("The save file has invalid resource increases.")
        tiles = load_tiles(data["tiles"], version)
        roster = data["players"]
        if (
            not isinstance(roster, list)
            or not MIN_PLAYERS <= len(roster) <= MAX_PLAYERS
        ):
            raise ValueError("The save file must contain two to five players.")
        # Older saves get repeatable names until the player next saves.
        defaults = Random(":".join(str(record["start"]) for record in roster)).sample(
            CITY_NAMES, len(roster)
        )
        players = []
        for record, default_name in zip(roster, defaults):
            start = record["start"]
            controller = record["controller"]
            player_id = record.get("player_id", "")
            if (
                type(start) is not int
                or not 0 <= start < len(tiles)
                or tiles[start].terrain != "Land"
                or tiles[start].structure != CAPITAL_CITY
                or controller not in CONTROLLERS
                or not isinstance(player_id, str)
                or (player_id and not re.fullmatch(r"player-[1-5]", player_id))
                or not isinstance(record["name"], str)
                or not record["name"].strip()
                or not re.fullmatch(r"#[a-fA-F0-9]{6}", record["color"])
            ):
                raise ValueError("The save file has an invalid player.")
            capital_name = record.get("capital_name", default_name)
            if not isinstance(capital_name, str):
                raise ValueError("The save file has an invalid capital name.")
            players.append(
                Player(
                    record["name"],
                    controller,
                    record["color"],
                    tiles[start],
                    validate_city_name(capital_name),
                    CapitalResources(**record.get("resources", {})),
                    tuple(
                        load_claimable_tile(tiles, index)
                        for index in record.get("claimed_tiles", [])
                    ),
                    player_id=player_id,
                )
            )
    except (KeyError, TypeError) as error:
        raise ValueError("This file is missing required game data.") from error

    player_keys = {player.key for player in players}
    human_seats = tuple(
        index for index, player in enumerate(players) if player.controller == "human"
    )
    if (
        len({player.start for player in players}) != len(players)
        or sum(t.structure == CAPITAL_CITY for t in tiles) != len(players)
        or len(player_keys) != len(players)
        or not human_seats
    ):
        raise ValueError("The save file has invalid player seats or capitals.")
    active_seat = data.get("active_seat", human_seats[0])
    first_seat = data.get("first_seat")
    if first_seat is not None and (
        type(first_seat) is not int or not 0 <= first_seat < len(players)
    ):
        raise ValueError("The save file has an invalid starting player.")
    if type(active_seat) is not int or active_seat not in human_seats:
        raise ValueError("The save file has an invalid active player.")
    try:
        map_units = load_units(data.get("units", []), tiles, round_number, player_keys)
    except TypeError as error:
        raise ValueError("The save file has invalid unit data.") from error
    claimed = tuple(tile for player in players for tile in player.claimed_tiles)
    if len(set(claimed)) != len(claimed):
        raise ValueError("The save file has overlapping province claims.")
    if any(
        tile.resources is not None
        and (
            tile.resources.food > LAND_RESOURCE_LIMIT
            or tile.resources.energy > LAND_RESOURCE_LIMIT
        )
        for tile in set(tiles) - set(claimed)
    ):
        raise ValueError("The save file has invalid unowned land resources.")
    production = load_production(data.get("production", {}))
    try:
        pending = []
        reserved = set(claimed)
        for index, controller in data.get("pending_conquests", []):
            tile = load_claimable_tile(tiles, index)
            if (
                tile in reserved
                or not isinstance(controller, str)
                or controller not in player_keys
            ):
                raise ValueError("The save file has an invalid queued conquest.")
            reserved.add(tile)
            pending.append((index, controller))
        provinces = {}
        sites = set(claimed) | {player.start for player in players[1:]}
        for index, queue in data.get("province_production", []):
            if (
                type(index) is not int
                or not 0 <= index < len(tiles)
                or tiles[index] not in sites
                or index in provinces
            ):
                raise ValueError(
                    "The save file has production at an unavailable province."
                )
            production_at_site = load_production(queue)
            if version < 3:
                # Existing province orders were already funded under the old rules.
                production_at_site = replace(
                    production_at_site, prepaid=len(production_at_site.pending)
                )
            provinces[index] = production_at_site
        province_increases = []
        seen_increases = set()
        for index, resource in data.get("province_increases", []):
            entry = (index, resource)
            if (
                type(index) is not int
                or not 0 <= index < len(tiles)
                or tiles[index] not in sites
                or resource not in RESOURCE_FIELDS
                or entry in seen_increases
            ):
                raise ValueError("The save file has invalid province increases.")
            seen_increases.add(entry)
            province_increases.append(entry)
    except TypeError as error:
        raise ValueError("The save file has invalid province data.") from error
    world = WorldState(
        tiles,
        tuple(players),
        round_number,
        frozenset(increased),
        production,
        map_units,
        tuple(pending),
        tuple(provinces.items()),
        tuple(province_increases),
        active_seat=active_seat,
        first_seat=first_seat,
    )
    for tile, queue in (
        (players[0].start, production),
        *((tiles[index], queue) for index, queue in provinces.items()),
    ):
        if min(world.available_production(tile)) < 0:
            raise ValueError(
                "The save file has production beyond its province's available resources."
            )
        if any(
            not world.supports_unit(tile, unit)
            for unit in set(queue.pending + queue.ready + queue.deployed)
        ):
            raise ValueError(
                "The save file has production unavailable at its province."
            )
    return world
