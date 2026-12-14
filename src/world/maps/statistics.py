"""Cumulative match counters kept separately from spendable resources."""

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .model import WorldState


@dataclass(frozen=True)
class PlayerStatistics:
    """Count completed units, combat kills, unit losses, and production capacity used."""

    units_built: int = 0
    units_destroyed: int = 0
    units_lost: int = 0
    manpower_used: int = 0
    factories_used: int = 0


def record_statistics(
    world: "WorldState", player_id: str, **increments: int
) -> "WorldState":
    """Accumulate counters for the roster seat, even if it is later eliminated."""
    for seat, player in enumerate(world.players):
        if player.player_id == player_id:
            previous = world.statistics[seat]
            updated = replace(
                previous,
                **{
                    name: getattr(previous, name) + count
                    for name, count in increments.items()
                },
            )
            return replace(
                world,
                statistics=(
                    *world.statistics[:seat],
                    updated,
                    *world.statistics[seat + 1 :],
                ),
            )
    return world
