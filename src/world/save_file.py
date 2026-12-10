"""Read and write local World save files."""

from dataclasses import asdict
import json
from math import sqrt
from pathlib import Path
import re
from tempfile import NamedTemporaryFile

from .map_model import CAPITAL_CITY, COLUMNS, ROWS, Player, Tile, WorldState


def save_world(path: Path, world: WorldState) -> None:
    """Write the world and replace the destination only after writing succeeds."""
    tiles, players = world
    data = {
        "version": 1,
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


def load_world(path: Path) -> WorldState:
    """Restore the saved world, with player starts linked to its map tiles."""
    data = json.loads(path.read_text(encoding="utf-8"))
    try:
        if data["version"] != 1:
            raise ValueError("This save file uses an unsupported version.")

        tiles = [Tile(**record) for record in data["tiles"]]
        if len(tiles) != COLUMNS * ROWS or any(
            (tile.x, tile.y) != (1.5 * col, sqrt(3) * (row + 0.5 * (col % 2)))
            or tile.terrain not in ("Land", "Sea", "Coast")
            or type(tile.coast_start) is not int
            or not 0 <= tile.coast_start < 6
            or tile.structure not in (None, CAPITAL_CITY)
            for index, tile in enumerate(tiles)
            for col, row in (divmod(index, ROWS),)
        ):
            raise ValueError("The save file has an invalid map.")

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
