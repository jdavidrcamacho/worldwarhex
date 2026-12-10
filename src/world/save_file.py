"""Read and write local World save files."""

from dataclasses import asdict
import json
from pathlib import Path
import re
from tempfile import NamedTemporaryFile

from .map_model import CAPITAL_CITY, COLUMNS, ROWS, Player, Tile, WorldState, hex_centers

LEGACY_COLUMNS, LEGACY_ROWS = 23, 15


def save_world(path: Path, world: WorldState) -> None:
    """Write the world and replace the destination only after writing succeeds."""
    tiles, players = world
    data = {
        "version": 2,
        "tiles": [asdict(tile) for tile in tiles],
        "players": [
            {"name": p.name, "controller": p.controller, "color": p.color,
             "start": tiles.index(p.start)}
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
        temporary_path.replace(path)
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
    for record, center in zip(records, centers):
        if version == 1:
            record = dict(record)
            record.pop("coast_start", None)
            if record["terrain"] == "Coast":
                record["terrain"] = "Land"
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
        tiles = load_tiles(data["tiles"], version)
        human, computer = data["players"]
        players = []
        for record, controller in ((human, "human"), (computer, "computer")):
            start = record["start"]
            if (
                type(start) is not int or not 0 <= start < len(tiles)
                or tiles[start].terrain != "Land" or tiles[start].structure != CAPITAL_CITY
                or record["controller"] != controller
                or not isinstance(record["name"], str) or not record["name"].strip()
                or not re.fullmatch(r"#[a-fA-F0-9]{6}", record["color"])
            ):
                raise ValueError("The save file has an invalid player.")
            players.append(Player(record["name"], controller, record["color"], tiles[start]))
    except (KeyError, TypeError) as error:
        raise ValueError("This file is missing required game data.") from error

    if players[0].start is players[1].start or sum(t.structure == CAPITAL_CITY for t in tiles) != 2:
        raise ValueError("The save file must contain two separate capitals.")
    return tiles, (players[0], players[1])
