"""Rebuild a world from JSON records and validate cross-record references."""

import re

from ..capitals.names import validate_city_name
from ..maps.hexes import CAPITAL_CITY
from ..maps.model import Player, WorldState
from ..maps.player_setup import CONTROLLERS, MAX_PLAYERS, MIN_PLAYERS
from .province_state import decode_provinces
from .records import load_tiles, load_units

SAVE_VERSION = 6


def decode_world(data: dict) -> WorldState:
    """Restore world state from decoded JSON and validate its relationships."""
    try:
        version = data["version"]
        if type(version) is not int or version != SAVE_VERSION:
            raise ValueError(
                "This save file uses an unsupported version. Start a new game with this build."
            )
        round_number = data["round"]
        if type(round_number) is not int or round_number < 1:
            raise ValueError("The save file has an invalid round number.")
        tiles = load_tiles(data["tiles"])
        roster = data["players"]
        if (
            not isinstance(roster, list)
            or not MIN_PLAYERS <= len(roster) <= MAX_PLAYERS
        ):
            raise ValueError("The save file must contain two to five players.")
        players = []
        for record in roster:
            start = record["start"]
            controller = record["controller"]
            player_id = record["player_id"]
            if (
                type(start) is not int
                or not 0 <= start < len(tiles)
                or tiles[start].terrain != "Land"
                or tiles[start].structure != CAPITAL_CITY
                or controller not in CONTROLLERS
                or not isinstance(player_id, str)
                or not re.fullmatch(r"player-[1-5]", player_id)
                or not isinstance(record["name"], str)
                or not record["name"].strip()
                or not re.fullmatch(r"#[a-fA-F0-9]{6}", record["color"])
            ):
                raise ValueError("The save file has an invalid player.")
            capital_name = record["capital_name"]
            if not isinstance(capital_name, str):
                raise ValueError("The save file has an invalid capital name.")
            players.append(
                Player(
                    record["name"],
                    controller,
                    record["color"],
                    tiles[start],
                    validate_city_name(capital_name),
                    player_id=player_id,
                    eliminated=record["eliminated"],
                )
            )
            if type(players[-1].eliminated) is not bool:
                raise ValueError("The save file has an invalid elimination flag.")
        active_seat = data["active_seat"]
        first_seat = data["first_seat"]
        records = data["units"]
    except (KeyError, TypeError) as error:
        raise ValueError("This file is missing required game data.") from error

    player_keys = {player.player_id for player in players}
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
    if type(first_seat) is not int or not 0 <= first_seat < len(players):
        raise ValueError("The save file has an invalid starting player.")
    if type(active_seat) is not int or active_seat not in human_seats:
        raise ValueError("The save file has an invalid active player.")
    try:
        map_units = load_units(records, tiles, round_number, player_keys)
    except TypeError as error:
        raise ValueError("The save file has invalid unit data.") from error
    world = WorldState(
        tiles,
        tuple(players),
        round_number=round_number,
        units=map_units,
        active_seat=active_seat,
        first_seat=first_seat,
    )
    return decode_provinces(world, data)
