"""Validate individual tiles, units, and production records from saves."""

from random import Random

from ..capitals.resources import CapitalResources
from ..maps.hexes import (
    CAPITAL_CITY,
    COLUMNS,
    ROWS,
    Tile,
    generate_land_resources,
    hex_centers,
)
from ..maps.production import UNIT_LABELS, Production
from ..maps.units import (
    MAX_STAT,
    ROUND_ACTIONS,
    STAT_ACTIONS,
    UNIT_TERRAIN,
    MapUnit,
    validate_unit_name,
)

LEGACY_COLUMNS, LEGACY_ROWS = 23, 15


def load_tiles(records: list[dict], version: int) -> list[Tile]:
    """Read the map and convert legacy coast tiles to land in memory."""
    legacy_tile_count = LEGACY_COLUMNS * LEGACY_ROWS
    if len(records) == legacy_tile_count:
        centers = hex_centers(LEGACY_COLUMNS, LEGACY_ROWS)
    elif version >= 2 and len(records) == COLUMNS * ROWS:
        centers = hex_centers(COLUMNS, ROWS)
    else:
        raise ValueError("The save file has an invalid map size.")

    tiles = []
    legacy_resources = Random("legacy land resources")
    for record, center in zip(records, centers):
        record = dict(record)
        if version == 1:
            record.pop("coast_start", None)
            if record["terrain"] == "Coast":
                record["terrain"] = "Land"
        resources = record.pop("resources", None)
        if record["terrain"] == "Land" and record.get("structure") is None:
            if resources is None:
                resources = generate_land_resources(legacy_resources)
            else:
                resources = CapitalResources(**resources)
        elif resources is not None:
            raise ValueError("Only ordinary land tiles can store tile resources.")
        record["resources"] = resources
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
    if not isinstance(records, list):
        raise ValueError("The save file has invalid units.")
    units = []
    occupied = set()
    for record in records:
        record = dict(record)
        recovery = record.pop("recovery", [])
        if (
            not isinstance(recovery, list)
            or any(
                not isinstance(stat, str) or stat not in STAT_ACTIONS
                for stat in recovery
            )
            or len(set(recovery)) != len(recovery)
        ):
            raise ValueError("The save file has invalid unit recovery.")
        record["recovery"] = tuple(
            stat
            for stat in recovery
            if record.get("kind") != "fleet" or stat != "defence"
        )
        used_actions = record.pop("used_actions", [])
        if (
            not isinstance(used_actions, list)
            or any(action not in ROUND_ACTIONS for action in used_actions)
            or len(set(used_actions)) != len(used_actions)
            or (record.get("kind") == "fleet" and "conquer" in used_actions)
        ):
            raise ValueError("The save file has invalid unit actions.")
        # A previous build mislabeled the land unit's Conquer action as Deploy.
        if record.get("kind") == "division":
            used_actions = list(
                dict.fromkeys(
                    "conquer" if action == "deploy" else action
                    for action in used_actions
                )
            )
        record["used_actions"] = tuple(used_actions)
        unit = MapUnit(**record)
        if (
            not isinstance(unit.kind, str)
            or unit.kind not in UNIT_TERRAIN
            or not isinstance(unit.controller, str)
            or unit.controller not in player_keys
            or type(unit.tile_index) is not int
            or not 0 <= unit.tile_index < len(tiles)
            or unit.tile_index in occupied
            or tiles[unit.tile_index].terrain != UNIT_TERRAIN[unit.kind]
            or type(unit.last_moved_round) is not int
            or not 0 <= unit.last_moved_round <= round_number
            or type(unit.deployed_round) is not int
            or not 0 <= unit.deployed_round <= round_number
            or any(
                type(getattr(unit, stat)) is not int
                or not 0 <= getattr(unit, stat) <= MAX_STAT
                for stat in STAT_ACTIONS
            )
            or not isinstance(unit.name, str)
        ):
            raise ValueError("The save file has invalid unit placement or movement.")
        occupied.add(unit.tile_index)
        if unit.name:
            validate_unit_name(unit.name)
        units.append(unit)
    return tuple(units)


def load_production(data: dict) -> Production:
    if not isinstance(data, dict):
        raise ValueError("The save file has invalid production data.")
    orders = {}
    for stage in ("pending", "ready", "deployed"):
        units = data.get(stage, [])
        if not isinstance(units, list) or any(
            not isinstance(unit, str) or unit not in UNIT_LABELS for unit in units
        ):
            raise ValueError("The save file has invalid production data.")
        orders[stage] = tuple(units)
    prepaid = data.get("prepaid", 0)
    if type(prepaid) is not int or not 0 <= prepaid <= len(orders["pending"]):
        raise ValueError("The save file has invalid prepaid orders.")
    return Production(**orders, prepaid=prepaid)


def load_claimable_tile(tiles: list[Tile], index: int) -> Tile:
    if type(index) is not int or not 0 <= index < len(tiles):
        raise ValueError("The save file has an invalid province index.")
    tile = tiles[index]
    if tile.terrain != "Land" or tile.structure is not None:
        raise ValueError("The save file has an invalid province.")
    return tile
