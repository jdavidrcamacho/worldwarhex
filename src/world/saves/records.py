"""Validate individual tiles, units, and production records from saves."""

from ..maps.hexes import CAPITAL_CITY, SUPPORTED_MAP_SIZES, Tile, hex_centers
from ..maps.production import Production
from ..maps.unit_types import UNIT_TYPES
from ..maps.units import (
    ROUND_ACTIONS,
    STAT_ACTIONS,
    UNIT_TERRAIN,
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
            (tile.x, tile.y) != center
            or tile.terrain not in ("Land", "Sea")
            or tile.structure not in (None, CAPITAL_CITY)
        ):
            raise ValueError("The save file has an invalid map.")
        tiles.append(tile)
    return tiles


def load_units(
    records: list[dict], tiles: list[Tile], round_number: int, player_keys: set[str]
) -> tuple[MapUnit, ...]:
    """Decode unit records and validate stats, actions, ownership, and unique placement."""
    if not isinstance(records, list):
        raise ValueError("The save file has invalid units.")
    units = []
    occupied = set()
    for record in records:
        if (
            not isinstance(record, dict)
            or record.keys() != MapUnit.__dataclass_fields__.keys()
        ):
            raise ValueError("The save file has an invalid unit record.")
        record = dict(record)
        kind = record.get("kind")
        if not isinstance(kind, str) or kind not in UNIT_TYPES:
            raise ValueError("The save file has an invalid unit type.")
        spec = UNIT_TYPES[kind]
        for stat in STAT_ACTIONS:
            value = record.get(stat)
            if type(value) is not int or not 0 <= value <= getattr(spec, f"max_{stat}"):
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
            or ("conquer" in used_actions and not spec.can_conquer)
            or ("deploy" in used_actions and not spec.can_deploy)
        ):
            raise ValueError("The save file has invalid unit actions.")
        record["used_actions"] = tuple(used_actions)
        unit = MapUnit(**record)
        if (
            not isinstance(unit.controller, str)
            or unit.controller not in player_keys
            or type(unit.tile_index) is not int
            or not 0 <= unit.tile_index < len(tiles)
            or unit.tile_index in occupied
            or tiles[unit.tile_index].terrain != UNIT_TERRAIN[unit.kind]
            or type(unit.last_moved_round) is not int
            or not 0 <= unit.last_moved_round <= round_number
            or type(unit.deployed_round) is not int
            or not 0 <= unit.deployed_round <= round_number
            or not isinstance(unit.name, str)
        ):
            raise ValueError("The save file has invalid unit placement or movement.")
        occupied.add(unit.tile_index)
        if unit.name:
            validate_unit_name(unit.name)
        units.append(unit)
    return tuple(units)


def load_production(data: dict) -> Production:
    """Restore pending, ready, and deployed lists using current unit kinds."""
    stages = ("pending", "ready", "deployed")
    if not isinstance(data, dict) or data.keys() != set(stages):
        raise ValueError("The save file has invalid production data.")
    orders = {}
    for stage in stages:
        units = data[stage]
        if not isinstance(units, list) or any(
            not isinstance(unit, str) or unit not in UNIT_TYPES for unit in units
        ):
            raise ValueError("The save file has invalid production data.")
        orders[stage] = tuple(units)
    return Production(**orders)
