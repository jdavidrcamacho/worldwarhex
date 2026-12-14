"""Read and write local World War Hex saves."""

import json
from dataclasses import asdict
from os import link
from pathlib import Path
from tempfile import NamedTemporaryFile

from .maps.model import WorldState
from .saves.decode import SAVE_VERSION, decode_world


def save_world(path: Path, world: WorldState, *, overwrite: bool = True) -> None:
    """Write the current save format and publish it atomically at the destination.

    With overwrite disabled, raise FileExistsError if the destination exists.
    """
    tiles, players = world.tiles, world.players
    data = {
        "version": SAVE_VERSION,
        "round": world.round_number,
        "active_seat": world.active_seat,
        "first_seat": world.first_seat,
        "result": asdict(world.result) if world.result else None,
        "statistics": {
            "start_round": world.statistics_start_round,
            "players": [asdict(stats) for stats in world.statistics],
        },
        "provinces": [
            {
                "owner_id": province.owner_id,
                "resources": asdict(province.resources),
                "production": asdict(province.production),
                "increases": sorted(province.increases),
            }
            if province
            else None
            for province in world.provinces
        ],
        "pending_conquests": world.pending_conquests,
        "units": [asdict(unit) for unit in world.units],
        "tiles": [asdict(tile) for tile in tiles],
        "players": [
            {
                "name": p.name,
                "controller": p.controller,
                "player_id": p.player_id,
                "color": p.color,
                "start": tiles.index(p.start),
                "capital_name": p.capital_name,
                "eliminated": p.eliminated,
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


def load_world(path: Path) -> WorldState:
    """Read and validate a world from a UTF-8 JSON save in the current format."""
    return decode_world(json.loads(path.read_text(encoding="utf-8")))
