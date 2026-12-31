"""Read and write local World War Hex saves."""

import json
from os import link
from pathlib import Path
from tempfile import NamedTemporaryFile

from .maps.model import WorldState
from .maps.production import Production
from .saves.decode import SAVE_VERSION, decode_world


def _production_record(queue: Production) -> dict:
    """Persist historical prices only while those orders are pending."""
    if queue.legacy_pending:
        return vars(queue)
    return {"pending": queue.pending, "ready": queue.ready, "deployed": queue.deployed}


def _unit_record(unit) -> dict:
    """Keep a migrated claim separate from the current format's legal orders."""
    if not unit.legacy_claim:
        return vars(unit)
    return {
        **vars(unit),
        "used_actions": [action for action in unit.used_actions if action != "conquer"],
    }


def save_world(path: Path, world: WorldState, *, overwrite: bool = True) -> None:
    """Write the current save format and publish it atomically at the destination.

    With overwrite disabled, raise FileExistsError if the destination exists.
    """
    tiles, players = world.tiles, world.players
    # These frozen leaf records contain only JSON-compatible values. Avoid
    # recursively copying every tile and province on each autosave.
    data = {
        "version": SAVE_VERSION,
        "victory_settings": vars(world.victory_settings),
        "round": world.round_number,
        "history": world.history,
        "active_seat": world.active_seat,
        "first_seat": world.first_seat,
        "result": vars(world.result) if world.result else None,
        "statistics": {
            "start_round": world.statistics_start_round,
            "players": [vars(stats) for stats in world.statistics],
        },
        "provinces": [
            {
                "owner_id": province.owner_id,
                "capital_of": province.capital_of,
                **(
                    {"former_city_name": province.former_city_name}
                    if province.former_city_name
                    else {}
                ),
                "resources": vars(province.resources),
                "production": _production_record(province.production),
                "increases": sorted(province.increases),
                **(
                    {"construction_manpower": province.construction_manpower}
                    if province.construction_manpower
                    else {}
                ),
            }
            if province
            else None
            for province in world.provinces
        ],
        "pending_conquests": world.pending_conquests,
        "units": [_unit_record(unit) for unit in world.units],
        "tiles": [vars(tile) for tile in tiles],
        "players": [
            {
                "name": p.name,
                "controller": p.controller,
                "personality": p.personality,
                "player_id": p.player_id,
                "color": p.color,
                "start": world.graph.index(p.start),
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
            temporary.write(json.dumps(data))
        if overwrite:
            temporary_path.replace(path)
        else:
            link(temporary_path, path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def load_world(path: Path) -> WorldState:
    """Read and validate a world from a UTF-8 JSON save in the current format."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except RecursionError as error:
        raise ValueError("This save file is nested too deeply.") from error
    return decode_world(data)


def autosave(path: Path, world: WorldState) -> Path:
    """Keep a rolling turn checkpoint separate from the original manual save."""
    folder = path.parent
    if folder.name == "autosaves" and path.name.endswith(".autosave.json"):
        checkpoint = path
    else:
        folder = folder / "autosaves"
        folder.mkdir(exist_ok=True)
        checkpoint = folder / f"{path.stem}.autosave.json"
    save_world(checkpoint, world)
    return checkpoint
