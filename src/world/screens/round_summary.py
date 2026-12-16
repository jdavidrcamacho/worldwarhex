"""Summarize changes at the round boundary, including computer turns."""

from ..maps.model import WorldState
from ..maps.statistics import PlayerStatistics


def round_summary(
    before: WorldState, after: WorldState, baseline: tuple[PlayerStatistics, ...]
) -> str:
    """Count surviving captures, completed production, recoveries and losses per seat."""
    lines = []
    recovered = {unit.tile_index: unit for unit in after.units}
    for player, start, end in zip(before.players, baseline, after.statistics):
        if player.eliminated:
            continue
        captured = sum(
            owner == player.player_id and after.provinces[index].owner_id == owner
            for index, owner in before.pending_conquests
        )
        restored = sum(
            1
            for unit in before.units
            if unit.controller == player.player_id
            and (new := recovered.get(unit.tile_index)) is not None
            and (
                new.health > unit.health
                or new.attack > unit.attack
                or new.defence > unit.defence
            )
        )
        lines.append(
            f"{player.name}\n"
            f"Captured {captured}  ·  Built {end.units_built - start.units_built}  ·  "
            f"Recovered {restored}  ·  Lost {end.units_lost - start.units_lost}"
        )
    return "\n\n".join(lines)
