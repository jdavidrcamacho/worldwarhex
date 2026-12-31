"""Decode the current province and victory save format."""

from dataclasses import replace

from ..capitals.names import validate_city_name
from ..capitals.resources import (
    CONSTRUCTION_MANPOWER,
    RESOURCE_FIELDS,
    CapitalResources,
)
from ..maps.model import WorldState
from ..maps.production import MAX_UNITS_PER_PLAYER
from ..rules.game_mode import GameMode
from ..rules.territory import surviving_claims
from ..rules.victory import GameResult, evaluate_victory
from .records import load_production

RESOURCE_KEYS = frozenset(RESOURCE_FIELDS)


def decode_provinces(world: WorldState, data: dict) -> WorldState:
    """Restore province economies, pending claims, and the result, validating related records."""
    survivors = {player.player_id for player in world.players if not player.eliminated}
    provinces = []
    capitals = set()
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
            capital = (
                record["capital_of"]
                if data["version"] >= 7
                else (province.capital_of if province.capital_of in survivors else None)
            )
            if capital is not None:
                if (
                    capital != owner
                    or capital in capitals
                    or (
                        world.victory_settings.mode == GameMode.CAPITAL_CONQUEST
                        and capital != province.capital_of
                    )
                ):
                    raise ValueError(
                        "The save file has inconsistent capital ownership."
                    )
                capitals.add(capital)
            former = record.get("former_city_name")
            if former is not None:
                if capital or not isinstance(former, str):
                    raise ValueError("Invalid former city name.")
                former = validate_city_name(former)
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
            # Older mid-round saves may have completed upgrades for free.
            reserved = record.get("construction_manpower", 0)
            costs = [
                CONSTRUCTION_MANPOWER[k]
                for k in increases
                if k in CONSTRUCTION_MANPOWER
            ]
            if type(reserved) is not int or reserved not in (0, *costs, sum(costs)):
                raise ValueError("Invalid construction manpower reservation.")
            provinces.append(
                replace(
                    province,
                    owner_id=owner,
                    capital_of=capital,
                    former_city_name=former,
                    resources=CapitalResources(**resources),
                    production=load_production(
                        record["production"], version=data["version"]
                    ),
                    increases=frozenset(increases),
                    construction_manpower=reserved,
                )
            )
        raw_result = data["result"]
        result = GameResult(**raw_result) if raw_result is not None else None
        if capitals != survivors:
            raise ValueError("The save file has inconsistent capital ownership.")
        if result is None and (
            not survivors
            or (world.human_seats and world.active_seat not in world.human_seats)
        ):
            raise ValueError("The save file has invalid active players.")
        if result and type(result.round_number) is not int:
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
        if result != evaluate_victory(world):
            raise ValueError("The save file has an invalid game result.")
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
        if not orders and not province.construction_manpower:
            continue
        if (
            province.owner_id is None
            or min(world.available_production(tile)) < 0
            or any(not world.supports_unit(tile, unit) for unit in set(orders))
        ):
            raise ValueError("The save file has invalid production at a province.")
