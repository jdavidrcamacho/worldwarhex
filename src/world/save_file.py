"""Read and write local World save files."""

import json
import re
from dataclasses import asdict, replace
from os import link
from pathlib import Path
from random import Random
from tempfile import NamedTemporaryFile

from .capitals.names import CITY_NAMES, validate_city_name
from .capitals.resources import RESOURCE_FIELDS, CapitalResources
from .maps.hexes import (
    CAPITAL_CITY,
    COLUMNS,
    LAND_RESOURCE_LIMIT,
    ROWS,
    Tile,
    generate_land_resources,
    hex_centers,
)
from .maps.model import Player, WorldState
from .maps.production import UNIT_LABELS, Production
from .maps.units import (
    MAX_STAT,
    ROUND_ACTIONS,
    STAT_ACTIONS,
    UNIT_TERRAIN,
    MapUnit,
    validate_unit_name,
)

LEGACY_COLUMNS, LEGACY_ROWS = 23, 15


def save_world(path: Path, world: WorldState, *, overwrite: bool = True) -> None:
    """Publish a complete save, optionally requiring an unused destination."""
    tiles, players = world.tiles, world.players
    data = {
        "version": 3,
        "round": world.round_number,
        "increased_resources": sorted(world.increased_resources),
        "province_increases": world.province_increases,
        "production": asdict(world.production),
        "province_production": [
            [index, asdict(queue)] for index, queue in world.province_production
        ],
        "pending_conquests": world.pending_conquests,
        "units": [asdict(unit) for unit in world.units],
        "tiles": [asdict(tile) for tile in tiles],
        "players": [
            {
                "name": p.name,
                "controller": p.controller,
                "color": p.color,
                "start": tiles.index(p.start),
                "capital_name": p.capital_name,
                "resources": asdict(p.resources),
                "claimed_tiles": [tiles.index(tile) for tile in p.claimed_tiles],
            }
            for p in players
        ],
    }

    temporary_path = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, delete=False
        ) as temporary:
            temporary_path = Path(temporary.name)
            json.dump(data, temporary)
        if overwrite:
            temporary_path.replace(path)
        else:
            link(temporary_path, path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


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
    records: list[dict], tiles: list[Tile], round_number: int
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
            or unit.controller not in ("human", "computer")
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


def load_world(path: Path) -> WorldState:
    """Restore the saved world, with player starts linked to its map tiles."""
    data = json.loads(path.read_text(encoding="utf-8"))
    try:
        version = data["version"]
        if version not in (1, 2, 3):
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
        map_units = load_units(data.get("units", []), tiles, round_number)
        human, computer = data["players"]
        # Older saves get repeatable names until the player next saves.
        defaults = Random(f"{human['start']}:{computer['start']}").sample(CITY_NAMES, 2)
        players = []
        for record, controller, default_name in zip(
            (human, computer), ("human", "computer"), defaults
        ):
            start = record["start"]
            if (
                type(start) is not int
                or not 0 <= start < len(tiles)
                or tiles[start].terrain != "Land"
                or tiles[start].structure != CAPITAL_CITY
                or record["controller"] != controller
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
                )
            )
    except (KeyError, TypeError) as error:
        raise ValueError("This file is missing required game data.") from error

    if (
        players[0].start is players[1].start
        or sum(t.structure == CAPITAL_CITY for t in tiles) != 2
    ):
        raise ValueError("The save file must contain two separate capitals.")
    human, computer = players
    claimed = human.claimed_tiles + computer.claimed_tiles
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
            if tile in reserved or controller not in ("human", "computer"):
                raise ValueError("The save file has an invalid queued conquest.")
            reserved.add(tile)
            pending.append((index, controller))
        provinces = {}
        sites = set(claimed) | {computer.start}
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
        (players[0], players[1]),
        round_number,
        frozenset(increased),
        production,
        map_units,
        tuple(pending),
        tuple(provinces.items()),
        tuple(province_increases),
    )
    for tile, queue in (
        (human.start, production),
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
