"""Read and write local World save files."""

import json
import re
from dataclasses import asdict
from os import link
from pathlib import Path
from random import Random
from tempfile import NamedTemporaryFile

from .capitals.names import CITY_NAMES, validate_city_name
from .capitals.resources import RESOURCE_FIELDS, CapitalResources
from .maps.hexes import (
    CAPITAL_CITY,
    COLUMNS,
    ROWS,
    Tile,
    generate_land_resources,
    hex_centers,
)
from .maps.model import Player, WorldState
from .maps.production import UNIT_LABELS, Production

LEGACY_COLUMNS, LEGACY_ROWS = 23, 15


def save_world(path: Path, world: WorldState, *, overwrite: bool = True) -> None:
    """Publish a complete save, optionally requiring an unused destination."""
    tiles, players = world.tiles, world.players
    data = {
        "version": 2,
        "round": world.round_number,
        "increased_resources": sorted(world.increased_resources),
        "production": asdict(world.production),
        "tiles": [asdict(tile) for tile in tiles],
        "players": [
            {
                "name": p.name,
                "controller": p.controller,
                "color": p.color,
                "start": tiles.index(p.start),
                "capital_name": p.capital_name,
                "resources": asdict(p.resources),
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
    elif version == 2 and len(records) == COLUMNS * ROWS:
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
                if resources.food > 100 or resources.energy > 500:
                    raise ValueError("The save file has invalid land resources.")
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


def load_world(path: Path) -> WorldState:
    """Restore the saved world, with player starts linked to its map tiles."""
    data = json.loads(path.read_text(encoding="utf-8"))
    try:
        version = data["version"]
        if version not in (1, 2):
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
                )
            )
    except (KeyError, TypeError) as error:
        raise ValueError("This file is missing required game data.") from error

    if (
        players[0].start is players[1].start
        or sum(t.structure == CAPITAL_CITY for t in tiles) != 2
    ):
        raise ValueError("The save file must contain two separate capitals.")
    saved_production = data.get("production", {})
    if not isinstance(saved_production, dict):
        raise ValueError("The save file has invalid production data.")
    orders = {}
    for stage in ("pending", "ready", "deployed"):
        units = saved_production.get(stage, [])
        if not isinstance(units, list) or any(
            not isinstance(unit, str) or unit not in UNIT_LABELS for unit in units
        ):
            raise ValueError("The save file has invalid production data.")
        orders[stage] = tuple(units)
    production = Production(**orders)
    world = WorldState(
        tiles, (players[0], players[1]), round_number, frozenset(increased), production
    )
    human = players[0]
    if (
        min(production.available(human.resources.manpower, human.resources.factories))
        < 0
    ):
        raise ValueError("The save file has production beyond available resources.")
    if any(
        not world.supports_unit(human.start, unit)
        for unit in set(production.pending + production.ready + production.deployed)
    ):
        raise ValueError("The save file has production unavailable at the capital.")
    return world
