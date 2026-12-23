"""Decode the current province and victory save format."""

from dataclasses import replace

from ..capitals.resources import RESOURCE_FIELDS, CapitalResources
from ..maps.model import WorldState
from ..maps.production import MAX_UNITS_PER_PLAYER
from ..rules.territory import surviving_claims
from ..rules.victory import GameResult
from .records import load_production

RESOURCE_KEYS = frozenset(RESOURCE_FIELDS)


def decode_provinces(world: WorldState, data: dict) -> WorldState:
    """Restore province economies, pending claims, and the result, validating related records."""
    survivors = {player.player_id for player in world.players if not player.eliminated}
    provinces = []
    try:
        records = data["provinces"]
        if not isinstance(records, list) or len(records) != len(world.tiles):
            raise ValueError("The save file has invalid province records.")
        for province, record in zip(world.provinces, records):
            if province is None and record is None:
                provinces.append(None)
                continue
            if province is None or not isinstance(record, dict):
                raise ValueError("The save file has a province on the wrong terrain.")
            owner = record["owner_id"]
            increases = record["increases"]
            resources = record["resources"]
            if (
                (owner is not None and owner not in survivors)
                or not isinstance(resources, dict)
                or resources.keys() != RESOURCE_KEYS
                or not isinstance(increases, list)
                or any(resource not in RESOURCE_KEYS for resource in increases)
                or len(increases) != len(set(increases))
            ):
                raise ValueError(
                    "The save file has invalid province ownership or increases."
                )
            provinces.append(
                replace(
                    province,
                    owner_id=owner,
                    resources=CapitalResources(**resources),
                    production=load_production(record["production"]),
                    increases=frozenset(increases),
                )
            )
        raw_result = data["result"]
        result = GameResult(**raw_result) if raw_result is not None else None
        if result is None:
            if len(survivors) < 2 or (
                world.human_seats and world.active_seat not in world.human_seats
            ):
                raise ValueError("The save file has invalid active players.")
        elif (
            len(survivors) > 1
            or result.winner_id != next(iter(survivors), None)
            or type(result.round_number) is not int
            or result.round_number != world.round_number
        ):
            raise ValueError("The save file has an invalid game result.")
        pending = []
        seen = set()
        if not isinstance(data["pending_conquests"], list):
            raise ValueError("The save file has invalid pending conquests.")
        for index, owner in data["pending_conquests"]:
            if (
                type(index) is not int
                or not 0 <= index < len(provinces)
                or index in seen
                or owner not in survivors
                or result
                or provinces[index] is None
                or provinces[index].owner_id == owner
            ):
                raise ValueError("The save file has an invalid pending conquest.")
            pending.append((index, owner))
            seen.add(index)
        world = replace(
            world,
            provinces=tuple(provinces),
            pending_conquests=tuple(pending),
            result=result,
        )
        if any(unit.controller not in survivors for unit in world.units):
            raise ValueError("The save file contains units of an eliminated player.")
        if surviving_claims(world) != world.pending_conquests:
            raise ValueError("The save file has a conquest without its occupying unit.")
        # A decisive round clears claims but keeps the final unit actions.
        if result is None and any(
            "conquer" in unit.used_actions and unit.tile_index not in seen
            for unit in world.units
        ):
            raise ValueError("The save file has a conquest order without a claim.")
        for player in world.players:
            owner = world.province_at(player.start).owner_id
            if (owner == player.player_id) == player.eliminated:
                raise ValueError("The save file has inconsistent capital ownership.")
    except (KeyError, TypeError) as error:
        raise ValueError("The save file has invalid province data.") from error
    # A player can legitimately exceed the current tile limit after losing
    # land or loading an older campaign, but never the absolute army cap.
    if any(world.unit_count(player) > MAX_UNITS_PER_PLAYER for player in world.players):
        raise ValueError("The save file exceeds the maximum army size.")
    validate_queues(world)
    return world


def validate_queues(world: WorldState) -> None:
    """Reject queues on unowned provinces or beyond their resource and terrain limits."""
    for tile, province in zip(world.tiles, world.provinces):
        if province is None:
            continue
        queue = province.production
        orders = queue.pending + queue.ready + queue.deployed
        if not orders:
            continue
        if (
            province.owner_id is None
            or min(world.available_production(tile)) < 0
            or any(not world.supports_unit(tile, unit) for unit in set(orders))
        ):
            raise ValueError("The save file has invalid production at a province.")
