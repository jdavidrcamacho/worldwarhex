"""Validate individual tiles, units, and production records from saves."""

from dataclasses import replace

from ..maps.hexes import (
    CAPITAL_CITY,
    DEFENCE_BONUS,
    SUPPORTED_MAP_SIZES,
    Tile,
    hex_centers,
)
from ..maps.production import Production
from ..maps.unit_types import UNIT_TYPES
from ..maps.units import (
    ROUND_ACTIONS,
    STAT_ACTIONS,
    TACTICAL_ACTIONS,
    MapUnit,
    validate_unit_name,
)


def load_tiles(records: list[dict]) -> list[Tile]:
    """Decode the full map and verify each hex against the expected grid center and terrain."""
    if not isinstance(records, list):
        raise ValueError("The save file has an invalid map size.")
    # Each supported grid has a distinct tile count in this save format.
    size = next(
        (size for size in SUPPORTED_MAP_SIZES if size[0] * size[1] == len(records)),
        None,
    )
    if size is None:
        raise ValueError("The save file has an invalid map size.")
    tiles = []
    for record, center in zip(records, hex_centers(*size)):
        tile = Tile(**record)
        if (
            type(tile.x) not in (int, float)
            or type(tile.y) not in (int, float)
            or (tile.x, tile.y) != center
            or tile.terrain not in ("Land", "Sea")
            or (
                tile.feature is not None
                and (tile.terrain != "Land" or tile.feature not in DEFENCE_BONUS)
            )
            or tile.structure not in (None, CAPITAL_CITY)
        ):
            raise ValueError("The save file has an invalid map.")
        tiles.append(tile)
    return tiles


def load_units(
    records: list[dict],
    tiles: list[Tile],
    round_number: int,
    player_keys: set[str],
    *,
    version: int = 8,
) -> tuple[MapUnit, ...]:
    """Decode unit records and validate stats, actions, ownership, and unique placement."""
    if not isinstance(records, list):
        raise ValueError("The save file has invalid units.")
    units = []
    occupied = set()
    for record in records:
        if isinstance(record, dict):
            record = {
                "legacy_claim": False,
                "experience": 0,
                "entrenched": False,
                **record,
            }
        if (
            not isinstance(record, dict)
            or record.keys() != MapUnit.__dataclass_fields__.keys()
        ):
            raise ValueError("The save file has an invalid unit record.")
        kind = record.get("kind")
        if not isinstance(kind, str) or kind not in UNIT_TYPES:
            raise ValueError("The save file has an invalid unit type.")
        spec = UNIT_TYPES[kind]
        for stat in STAT_ACTIONS:
            value = record.get(stat)
            minimum = 1 if stat == "health" else 0
            if type(value) is not int or not minimum <= value <= getattr(
                spec, f"max_{stat}"
            ):
                raise ValueError("The save file has invalid unit statistics.")
        recovery = record.get("recovery")
        if (
            not isinstance(recovery, list)
            or any(
                not isinstance(stat, str) or stat not in STAT_ACTIONS
                for stat in recovery
            )
            or len(set(recovery)) != len(recovery)
        ):
            raise ValueError("The save file has invalid unit recovery.")
        if "defence" in recovery and not spec.can_entrench:
            raise ValueError("The save file has invalid unit recovery.")
        record["recovery"] = tuple(recovery)
        used_actions = record.get("used_actions")
        if (
            not isinstance(used_actions, list)
            or any(action not in ROUND_ACTIONS for action in used_actions)
            or len(set(used_actions)) != len(used_actions)
            or ("deploy" in used_actions and not spec.can_deploy)
        ):
            raise ValueError("The save file has invalid unit actions.")
        # A v6/v7 artillery order can resolve once. Subsequent saves carry
        # only a migration marker, never a new artillery conquest order.
        if version < 8:
            record["legacy_claim"] = kind == "artillery" and "conquer" in used_actions
        elif "conquer" in used_actions and not spec.can_conquer:
            raise ValueError("The save file has invalid unit actions.")
        if type(record["legacy_claim"]) is not bool or (
            record["legacy_claim"] and kind != "artillery"
        ):
            raise ValueError("The save file has invalid legacy orders.")
        if version >= 8 and record["legacy_claim"]:
            used_actions = [*used_actions, "conquer"]
        if "conquer" in used_actions and not (
            spec.can_conquer or record["legacy_claim"]
        ):
            raise ValueError("The save file has invalid unit actions.")
        record["used_actions"] = tuple(used_actions)
        unit = MapUnit(**record)
        if (
            type(unit.experience) is not int
            or not 0 <= unit.experience <= 10
            or type(unit.entrenched) is not bool
            or (unit.entrenched and not unit.spec.can_entrench)
            or not isinstance(unit.controller, str)
            or unit.controller not in player_keys
            or type(unit.tile_index) is not int
            or not 0 <= unit.tile_index < len(tiles)
            or unit.tile_index in occupied
            or tiles[unit.tile_index].terrain != spec.terrain
            or type(unit.last_moved_round) is not int
            or not 0 <= unit.last_moved_round <= round_number
            or type(unit.deployed_round) is not int
            or not 0 <= unit.deployed_round <= round_number
            or not isinstance(unit.name, str)
        ):
            raise ValueError("The save file has invalid unit placement or movement.")
        # Earlier releases carried cover to the destination after moving.
        if unit.entrenched and unit.last_moved_round == round_number:
            unit = replace(unit, entrenched=False)
        occupied.add(unit.tile_index)
        if unit.name:
            unit = replace(unit, name=validate_unit_name(unit.name))
        tactical = set(unit.used_actions).intersection(TACTICAL_ACTIONS)
        # Before 1.2.3 a victorious attacker could advance in the same order.
        if len(tactical) > 1 or (
            tactical
            and (
                unit.deployed_round == round_number
                or (unit.last_moved_round == round_number and "attack" not in tactical)
            )
        ):
            raise ValueError("The save file has conflicting unit orders.")
        # Older v6 games allowed recovery alongside orders and multiple recoveries.
        if unit.recovery:
            ready = replace(unit, recovery=())
            unit = ready.queue_recovery(unit.recovery[0], round_number)
        units.append(unit)
    return tuple(units)


def load_production(data: dict, *, version: int) -> Production:
    """Restore pending, ready, and deployed lists using current unit kinds."""
    stages = ("pending", "ready", "deployed")
    if not isinstance(data, dict) or data.keys() - {
        "legacy_tanks",
        "legacy_pending",
    } != set(stages):
        raise ValueError("The save file has invalid production data.")
    orders = {}
    for stage in stages:
        units = data[stage]
        if not isinstance(units, list) or any(
            not isinstance(unit, str) or unit not in UNIT_TYPES for unit in units
        ):
            raise ValueError("The save file has invalid production data.")
        orders[stage] = tuple(units)
    prefix = len(orders["pending"]) if version < 8 else data.get("legacy_pending", 0)
    if type(prefix) is not int or not 0 <= prefix <= len(orders["pending"]):
        raise ValueError("The save file has an invalid production reservation.")
    legacy = data.get("legacy_tanks", 0)
    if type(legacy) is not int or not 0 <= legacy <= orders["pending"][:prefix].count(
        "tank"
    ):
        raise ValueError("The save file has an invalid tank reservation.")
    return Production(**orders, legacy_tanks=legacy, legacy_pending=prefix)
