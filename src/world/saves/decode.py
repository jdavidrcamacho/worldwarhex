"""Rebuild a world from JSON records and validate cross-record references."""

import re
from dataclasses import fields, replace

from ..capitals.names import validate_city_name
from ..maps.hexes import CAPITAL_CITY
from ..maps.model import Player, WorldState
from ..maps.player_setup import (
    CONTROLLERS,
    MAX_PLAYERS,
    MIN_PLAYERS,
    PERSONALITIES,
    validate_player_name,
)
from ..maps.production import LEGACY_TANK_PREMIUM, PREVIOUS_COSTS
from ..maps.statistics import PlayerStatistics
from ..rules.game_mode import GameMode, VictorySettings
from .province_state import decode_provinces
from .records import load_tiles, load_units

SAVE_VERSION = 8


def decode_world(data: dict) -> WorldState:
    """Restore a playable world and validate tile, player, and unit references.

    Current-format saves without statistics start tracking at the loaded round.
    """
    try:
        version = data["version"]
        if type(version) is not int or version not in (6, 7, SAVE_VERSION):
            raise ValueError(
                "This save file uses an unsupported version. Start a new game with this build."
            )
        settings = VictorySettings()
        if version >= 7:
            raw = data["victory_settings"]
            settings = VictorySettings(GameMode(raw["mode"]), raw["territory_percent"])
        round_number = data["round"]
        if type(round_number) is not int or round_number < 1:
            raise ValueError("The save file has an invalid round number.")
        tiles = load_tiles(data["tiles"])
        roster = data["players"]
        if (
            not isinstance(roster, list)
            or not MIN_PLAYERS <= len(roster) <= MAX_PLAYERS
        ):
            raise ValueError("The save file must contain two to six players.")
        players = []
        for record in roster:
            start = record["start"]
            controller = record["controller"]
            player_id = record["player_id"]
            personality = record.get("personality", "balanced")
            if (
                type(start) is not int
                or not 0 <= start < len(tiles)
                or tiles[start].terrain != "Land"
                or tiles[start].structure != CAPITAL_CITY
                or controller not in CONTROLLERS
                or personality not in PERSONALITIES
                or not isinstance(player_id, str)
                or not re.fullmatch(rf"player-[1-{MAX_PLAYERS}]", player_id)
                or not isinstance(record["name"], str)
                or not re.fullmatch(r"#[a-fA-F0-9]{6}", record["color"])
            ):
                raise ValueError("The save file has an invalid player.")
            capital_name = record["capital_name"]
            if not isinstance(capital_name, str):
                raise ValueError("The save file has an invalid capital name.")
            players.append(
                Player(
                    validate_player_name(record["name"]),
                    controller,
                    record["color"],
                    tiles[start],
                    validate_city_name(capital_name),
                    player_id=player_id,
                    eliminated=record["eliminated"],
                    personality=personality,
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
        or len({p.color.lower() for p in players}) != len(players)
    ):
        raise ValueError("The save file has invalid player seats or capitals.")
    if type(first_seat) is not int or not 0 <= first_seat < len(players):
        raise ValueError("The save file has an invalid starting player.")
    if (
        type(active_seat) is not int
        or not 0 <= active_seat < len(players)
        or (human_seats and active_seat not in human_seats)
    ):
        raise ValueError("The save file has an invalid active player.")
    try:
        map_units = load_units(
            records, tiles, round_number, player_keys, version=version
        )
    except TypeError as error:
        raise ValueError("The save file has invalid unit data.") from error
    history = data.get("history", [])
    if not isinstance(history, list) or len(history) > 500:
        raise ValueError("Invalid history.")
    for event in history:
        if (
            not isinstance(event, list)
            or len(event) != 4
            or type(event[0]) is not int
            or not 1 <= event[0] <= round_number
            or not all(isinstance(item, str) for item in event[1:])
            or event[1] not in player_keys
            or (event[2] and event[2] not in player_keys)
            or not event[3].isprintable()
            or len(event[3]) > 512
        ):
            raise ValueError("Invalid history entry.")
    world = WorldState(
        tiles,
        tuple(players),
        round_number=round_number,
        units=map_units,
        victory_settings=settings,
        history=tuple(tuple(entry) for entry in history),
        active_seat=active_seat,
        first_seat=first_seat,
    )
    world = decode_provinces(world, data)
    if "statistics" not in data:
        return replace(world, statistics_start_round=round_number)
    statistics = data["statistics"]
    if not isinstance(statistics, dict) or statistics.keys() != {
        "start_round",
        "players",
    }:
        raise ValueError("The save file has invalid match statistics.")
    start = statistics["start_round"]
    entries = statistics["players"]
    if (
        (
            start is not None
            and (type(start) is not int or not 1 <= start <= round_number)
        )
        or not isinstance(entries, list)
        or len(entries) != len(players)
    ):
        raise ValueError("The save file has invalid match statistics.")
    expected = {field.name for field in fields(PlayerStatistics)}
    for entry in entries:
        if (
            not isinstance(entry, dict)
            or entry.keys() != expected
            or any(type(value) is not int or value < 0 for value in entry.values())
        ):
            raise ValueError("The save file has invalid player statistics.")
    world = replace(
        world,
        statistics=tuple(PlayerStatistics(**entry) for entry in entries),
        statistics_start_round=start,
    )
    if (
        data["version"] < 8
        and start is None
        and all("personality" not in p for p in roster)
    ):
        world = _restore_tank_reservations(world)
    return world


def _restore_tank_reservations(world: WorldState) -> WorldState:
    """Early v6 files saved unit kinds but no prices. Require matching history
    and expenditure before assigning the old tank price to pending orders.
    """
    for player, stats in zip(world.players, world.statistics):
        queues = [
            (tile, world.production_at(tile)) for tile in world.controlled_tiles(player)
        ]
        pending = [(tile, q) for tile, q in queues if "tank" in q.pending]
        if not pending or any(q.legacy_tanks for _, q in pending):
            continue
        completed = [k for _, q in queues for k in q.ready + q.deployed]
        orders = completed + [k for _, q in queues for k in q.pending]
        if (
            len(completed) != stats.units_built
            or sum(PREVIOUS_COSTS[k][0] for k in orders) != stats.manpower_used
            or sum(PREVIOUS_COSTS[k][1] for k in orders)
            + orders.count("tank") * LEGACY_TANK_PREMIUM
            != stats.factories_used
            or any(
                world.available_production(tile)[1]
                < q.pending.count("tank") * LEGACY_TANK_PREMIUM
                for tile, q in pending
            )
        ):
            continue
        for tile, queue in pending:
            world = world.with_production(
                tile, replace(queue, legacy_tanks=queue.pending.count("tank"))
            )
    return world
